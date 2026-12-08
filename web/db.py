"""
db.py - Capa de acceso a datos para la app Flask del Sistema de Mantenimiento.

Analogía: la base de datos es una ventanilla de banco. Flask NO entra a la
bóveda (tablas); solo entrega "formatos" (procedimientos almacenados) en la
ventanilla y recibe la respuesta. Este módulo es esa ventanilla.

Uso:
    from db import ejecutar, ErrorBD
    filas = ejecutar("sp_Ordenes_Listar", {"IdUsuario": 2, "Estado": "Abierta"})
    orden, intervenciones, consumos = ejecutar("sp_Orden_Detalle",
                                               {"IdUsuario": 2, "IdOrden": 10},
                                               todos=True)
"""
import os
import re

import pyodbc

# Cadena de conexión: se toma de la variable de entorno MTTO_CONN (archivo .env).
CONN_STR = os.getenv(
    "MTTO_CONN",
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost\\SQLEXPRESS;"
    "DATABASE=MantenimientoIndustrial;"
    "UID=app_web;PWD=AppWeb#Mtto2025_Cambiar!;"
    "Encrypt=yes;TrustServerCertificate=yes;",
)

# Si la cadena del .env no conecta, se prueban los nombres de servidor más comunes
# y el driver ODBC que sí esté instalado. Así no hay que editar el .env en otra computadora.
SERVIDORES_COMUNES = ["localhost\\SQLEXPRESS", "localhost", ".\\SQLEXPRESS", "(local)"]
DRIVERS_COMUNES = ["ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server"]
_cadena_buena = None


def _es_falla_de_red(error: pyodbc.Error) -> bool:
    """True si el servidor no respondió (nombre o puerto equivocado), no si rechazó la cuenta."""
    estado = error.args[0] if error.args else ""
    return estado in ("08001", "HYT00", "08S01")


def cadena_conexion() -> str:
    """Devuelve una cadena que sí conecta. La primera vez la busca; después la recuerda."""
    global _cadena_buena
    if _cadena_buena:
        return _cadena_buena

    cadena = CONN_STR
    instalados = pyodbc.drivers()
    driver_actual = (re.search(r"DRIVER=\{([^}]*)\}", cadena, re.I) or [None, ""])[1]
    if driver_actual not in instalados:
        for driver in DRIVERS_COMUNES:
            if driver in instalados:
                cadena = re.sub(r"DRIVER=\{[^}]*\}", "DRIVER={" + driver + "}", cadena, flags=re.I)
                break

    servidor_actual = (re.search(r"SERVER=([^;]*)", cadena, re.I) or [None, ""])[1]
    candidatos = [cadena] + [
        re.sub(r"SERVER=[^;]*", lambda _, s=s: "SERVER=" + s, cadena, flags=re.I)
        for s in SERVIDORES_COMUNES if s.lower() != servidor_actual.lower()
    ]
    ultimo_error = None
    for candidato in candidatos:
        try:
            pyodbc.connect(candidato, timeout=5).close()
            _cadena_buena = candidato
            return candidato
        except pyodbc.Error as e:
            ultimo_error = e
            if not _es_falla_de_red(e):
                break      # el servidor sí respondió pero rechazó la cuenta: no sirve probar otro
    raise ultimo_error


# Los procedimientos avisan los errores con RAISERROR y un mensaje en español.
# Según el inicio del mensaje se elige el código HTTP.
HTTP_POR_MENSAJE = [
    ("Usuario inexistente", 401),
    ("Permiso denegado", 403),
    ("no existe", 404),
    ("Existencia insuficiente", 409),
    ("Regla:", 409),
    ("ya está cerrada", 409),
    ("debe estar en estado", 409),
    ("No se puede cerrar", 409),
]

_PROC_VALIDO = re.compile(r"^sp_[A-Za-z0-9_]+$")
_PARAM_VALIDO = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


class ErrorBD(Exception):
    """Error de negocio o de base de datos ya traducido para la app."""

    def __init__(self, mensaje: str, http: int):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.http = http


def _traducir(error: pyodbc.Error) -> ErrorBD:
    """Convierte el texto de pyodbc en un mensaje limpio y un código HTTP.

    pyodbc entrega algo como:
    [42000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Permiso denegado: ... (50000) (SQLExecDirectW)
    """
    texto = str(error.args[1]) if len(error.args) > 1 else str(error)
    numero = re.search(r"\((\d{3,6})\)\s*\(SQL", texto)
    numero = int(numero.group(1)) if numero else 0
    mensaje = texto.split("[SQL Server]")[-1]
    mensaje = re.sub(r"\s*\(\d{3,6}\)\s*\(SQL\w+\)\s*$", "", mensaje).strip()

    if numero == 50000:  # error lanzado por nuestros procedimientos con RAISERROR
        for texto_clave, http in HTTP_POR_MENSAJE:
            if texto_clave.lower() in mensaje.lower():
                return ErrorBD(mensaje, http)
        return ErrorBD(mensaje, 422)  # dato inválido
    if numero == 1205:
        return ErrorBD("La operación chocó con otra al mismo tiempo. Intenta de nuevo.", 503)
    # Errores técnicos: no mostrar detalles internos al usuario
    return ErrorBD("Ocurrió un error en la base de datos. Revisa la bitácora.", 500)


def ejecutar(procedimiento: str, parametros: dict | None = None, todos: bool = False):
    """Ejecuta el procedimiento con parámetros NOMBRADOS.

    - Devuelve una lista de diccionarios (primer conjunto de resultados), o
      una lista de listas si todos=True (procedimientos con varios SELECT).
    - autocommit=True es OBLIGATORIO: las transacciones viven dentro de los
      procedimientos (BEGIN TRAN / COMMIT / ROLLBACK). Si pyodbc abriera su
      propia transacción, los ROLLBACK internos se mezclarían.
    """
    parametros = parametros or {}
    if not _PROC_VALIDO.match(procedimiento):
        raise ValueError("Nombre de procedimiento inválido")
    if not all(_PARAM_VALIDO.match(k) for k in parametros):
        raise ValueError("Nombre de parámetro inválido")

    asignaciones = ", ".join(f"@{k} = ?" for k in parametros)
    sql = f"SET NOCOUNT ON; EXEC dbo.{procedimiento} {asignaciones}"

    # Nota: el "with" de pyodbc NO cierra la conexión, por eso se cierra en finally.
    # pyodbc reutiliza conexiones (pooling), así que abrir/cerrar por llamada es barato.
    conexion = pyodbc.connect(cadena_conexion(), autocommit=True, timeout=10)
    try:
        cursor = conexion.cursor()
        cursor.execute(sql, list(parametros.values()))
        conjuntos = []
        while True:
            if cursor.description:  # este paso trae filas
                columnas = [c[0] for c in cursor.description]
                conjuntos.append([dict(zip(columnas, fila)) for fila in cursor.fetchall()])
            if not cursor.nextset():  # errores tardíos también salen aquí
                break
    except pyodbc.Error as e:
        raise _traducir(e) from None
    finally:
        conexion.close()

    if todos:
        return conjuntos
    return conjuntos[0] if conjuntos else []
