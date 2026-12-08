"""
explorador.py — «Ver tablas»: todas las tablas de la base en una pantalla, SIN escribir SQL.

El Administrador elige una tabla y busca, filtra y ordena con clics. La página arma la consulta
por él, con tres candados:
  1) Página: solo el rol Administrador entra (@rol_requerido en app.py).
  2) Este archivo: los nombres de tablas y columnas solo pueden ser los que existen en la base
     (se leen de INFORMATION_SCHEMA); cualquier otro nombre se rechaza. Lo que el usuario escribe
     (búsquedas, fechas, números) viaja como PARÁMETRO (?), nunca pegado al texto SQL.
  3) SQL Server: todo se ejecuta con la cuenta app_consulta (parte 9 del script), que solo puede
     leer, no ve los hashes de las contraseñas y no puede abrir la llave de cifrado.
"""
import math
import os
import re
import time
from datetime import date, datetime, timedelta
from decimal import Decimal

POR_PAGINA = (25, 50, 100)        # filas por página que se pueden elegir
TIEMPO_MAX = 15                    # segundos antes de cancelar una consulta lenta
CACHE_SEG = 60                     # la lista de tablas y los valores de los filtros se reutilizan 1 minuto

_NOMBRE_OK = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")   # candado extra para nombres de tablas y columnas


class ErrorDatos(Exception):
    """Consulta rechazada por la página (origen='pagina') o por SQL Server (origen='base')."""

    def __init__(self, mensaje, origen="pagina"):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.origen = origen


# ====================================================================== cómo se ve cada tabla
# nombre en la base: (nombre para el administrador, grupo, ícono, descripción, orden inicial)
TABLAS_INFO = {
    "Ordenes": ("Órdenes", "Trabajo diario", "clipboard-list",
                "Cada falla reportada: folio, equipo, prioridad, estado y fechas.", ("Apertura", "desc")),
    "Intervenciones": ("Reparaciones", "Trabajo diario", "tool",
                       "Cada reparación: a qué orden pertenece, quién la hizo y cuándo.", None),
    "NotasIntervencion": ("Notas de las reparaciones (cifradas)", "Trabajo diario", "lock",
                          "Qué tenía el equipo y las notas del técnico, guardadas con cifrado AES-256.", None),
    "Consumos": ("Piezas usadas", "Trabajo diario", "package-export",
                 "Qué repuestos y cuántas piezas se usaron en cada reparación.", None),
    "Equipos": ("Equipos", "Catálogos", "engine", "Máquinas de la planta, su área y su estado.", ("Codigo", "asc")),
    "Areas": ("Áreas", "Catálogos", "building-factory-2", "Áreas de la planta.", ("Nombre", "asc")),
    "TiposFalla": ("Tipos de falla", "Catálogos", "alert-triangle", "Clasificación de las fallas.", ("Nombre", "asc")),
    "Tecnicos": ("Técnicos", "Catálogos", "users", "Personal de mantenimiento y si está activo.", ("Nombre", "asc")),
    "Repuestos": ("Repuestos", "Catálogos", "packages", "Cuántas piezas hay de cada repuesto.", ("SKU", "asc")),
    "Usuarios": ("Usuarios", "Cuentas", "user-cog",
                 "Cuentas para entrar y su rol. La contraseña está protegida y no se puede consultar.",
                 ("NombreUsuario", "asc")),
    "AccesosCuentas": ("Entradas a cuentas de empleados", "Cuentas", "user-shield",
                       "Cada vez que el Administrador entró a la cuenta de un empleado y cuándo salió.", None),
    "vHistorialEquipos": ("Historial de equipos", "Vistas", "history",
                          "Cada orden con su equipo, área, tipo de falla, técnico y tiempos.", ("Apertura", "desc")),
    "vRankingEquiposFallas": ("Equipos que más fallan", "Vistas", "list-numbers",
                              "Equipos ordenados por número de fallas (DENSE_RANK).", ("Ranking", "asc")),
    "vIntervencionesCompleta": ("Reparaciones con sus notas", "Vistas", "file-text",
                                "Une cada reparación con sus notas. El texto solo lo pueden leer Supervisor y Técnico.",
                                None),
    "AuditoriaOrdenes": ("Cambios en órdenes", "Triggers y errores", "bolt",
                         "Lo que guarda el trigger de órdenes: cada alta, cambio o baja con los valores antes y después.",
                         None),
    "AuditoriaIntervenciones": ("Cambios en reparaciones", "Triggers y errores", "bolt",
                                "Lo que guarda el trigger de reparaciones (sin el texto cifrado).", None),
    "AuditoriaRepuestos": ("Cambios en repuestos", "Triggers y errores", "bolt",
                           "Lo que guarda el trigger de repuestos: cuántas piezas había y cuántas quedaron.", None),
    "ErroresLog": ("Errores", "Triggers y errores", "alert-circle",
                   "Cada operación que la base rechazó y quién la intentó.", None),
}
GRUPOS = ["Trabajo diario", "Catálogos", "Cuentas", "Vistas", "Triggers y errores", "Otras"]
ICONO_GRUPO = {"Trabajo diario": "tool", "Catálogos": "books", "Cuentas": "users", "Vistas": "eye",
               "Triggers y errores": "bolt", "Otras": "table"}

# Columnas con nombre técnico -> nombre para el administrador
ETIQUETAS = {
    "IdOrden": "N.º de orden", "Folio": "Folio", "IdEquipo": "N.º de equipo", "IdTecnico": "N.º de técnico",
    "IdTipoFalla": "N.º de tipo de falla", "DescripcionFalla": "Descripción de la falla", "Apertura": "Abierta el",
    "FechaAsignacion": "Asignada el", "Cierre": "Cerrada el", "Estado": "Estado", "Prioridad": "Prioridad",
    "UltimoUsuario": "Último cambio por", "IdArea": "N.º de área", "Codigo": "Código", "Nombre": "Nombre",
    "Correo": "Correo", "Activo": "Activo", "SKU": "Clave (SKU)", "Descripcion": "Descripción", "Existencia": "Hay",
    "IdUsuario": "N.º de usuario", "NombreUsuario": "Usuario", "PasswordHash": "Contraseña", "Rol": "Rol",
    "FechaAlta": "Fecha de alta", "Fecha": "Fecha", "IdIntervencion": "N.º de reparación", "IdConsumo": "N.º",
    "IdRepuesto": "N.º de repuesto", "Cantidad": "Cantidad", "Diagnostico": "Qué tenía", "NotaTecnica": "Notas",
    "IdAuditoria": "N.º", "Operacion": "Operación", "Usuario": "Cuenta de SQL Server",
    "UsuarioApp": "Usuario de la página", "EstadoAnterior": "Estado antes", "EstadoNuevo": "Estado después",
    "IdTecnicoAnterior": "N.º de técnico antes", "IdTecnicoNuevo": "N.º de técnico después",
    "PrioridadAnterior": "Prioridad antes", "PrioridadNueva": "Prioridad después",
    "CierreAnterior": "Cierre antes", "CierreNuevo": "Cierre después", "Observacion": "Observación",
    "ExistenciaAnterior": "Había", "ExistenciaNueva": "Quedaron",
    "IdError": "N.º", "Procedimiento": "Procedimiento", "Numero": "N.º de error", "Severidad": "Severidad",
    "Linea": "Línea", "Mensaje": "Mensaje", "IdAcceso": "N.º de acceso", "IdAdministrador": "N.º de administrador",
    "IdUsuarioObjetivo": "N.º de cuenta", "Inicio": "Entró", "Fin": "Salió",     "CodigoEquipo": "Código de equipo", "Equipo": "Equipo", "EstadoEquipo": "Estado del equipo", "Area": "Área",
    "TipoFalla": "Tipo de falla", "EstadoOrden": "Estado de la orden", "ClasificacionPrioridad": "Clasificación",
    "HorasObjetivo": "Horas objetivo", "Tecnico": "Técnico", "HorasResolucion": "Horas para resolver",
    "TotalFallas": "Fallas", "Ranking": "Lugar", "IdOrdenAnterior": "N.º de orden antes", "IdOrdenNuevo": "N.º de orden después",
    "FechaAnterior": "Fecha antes", "FechaNueva": "Fecha después", "DescripcionAnterior": "Descripción antes",
    "DescripcionNueva": "Descripción después",
}

# Columnas que guardan el número de otro registro: se muestra su nombre
# columna: (tabla, clave, columnas a mostrar, nombre de la columna cuando se muestra el nombre)
REFERENCIAS = {
    "IdArea": ("Areas", "IdArea", ("Nombre",), "Área"),
    "IdEquipo": ("Equipos", "IdEquipo", ("Codigo", "Nombre"), "Equipo"),
    "IdTecnico": ("Tecnicos", "IdTecnico", ("Nombre",), "Técnico"),
    "IdTecnicoAnterior": ("Tecnicos", "IdTecnico", ("Nombre",), "Técnico antes"),
    "IdTecnicoNuevo": ("Tecnicos", "IdTecnico", ("Nombre",), "Técnico después"),
    "IdTipoFalla": ("TiposFalla", "IdTipoFalla", ("Nombre",), "Tipo de falla"),
    "IdRepuesto": ("Repuestos", "IdRepuesto", ("SKU", "Descripcion"), "Repuesto"),
    "IdOrden": ("Ordenes", "IdOrden", ("Folio",), "Orden (folio)"),
    "IdOrdenAnterior": ("Ordenes", "IdOrden", ("Folio",), "Orden antes (folio)"),
    "IdOrdenNuevo": ("Ordenes", "IdOrden", ("Folio",), "Orden después (folio)"),
    "IdUsuario": ("Usuarios", "IdUsuario", ("NombreUsuario",), "Usuario"),
    "IdAdministrador": ("Usuarios", "IdUsuario", ("NombreUsuario",), "Administrador"),
    "IdUsuarioObjetivo": ("Usuarios", "IdUsuario", ("NombreUsuario",), "Cuenta del empleado"),
}
PROTEGIDAS = {("Usuarios", "PasswordHash")}                        # nunca se piden a la base
VISTAS_CON_REFERENCIAS = {"vIntervencionesCompleta"}               # las demás vistas ya traen los nombres
SIN_REFERENCIA = {("AuditoriaOrdenes", "IdOrden"), ("AuditoriaRepuestos", "IdRepuesto")}   # ya guardan folio / SKU
CIFRADAS = {("vIntervencionesCompleta", "Diagnostico"), ("vIntervencionesCompleta", "NotaTecnica")}
PRIORIDADES = {1: "Urgente", 2: "Alta", 3: "Normal", 4: "Baja", 5: "Puede esperar"}
COLUMNAS_PRIORIDAD = {"Prioridad", "PrioridadAnterior", "PrioridadNueva"}
COLUMNAS_ESTADO = {"Estado", "EstadoOrden", "EstadoEquipo", "EstadoAnterior", "EstadoNuevo", "Operacion", "Resultado"}
TEXTOS = {"Tecnico": "Técnico"}
COLOR_ESTADO = {"Abierta": "rojo", "Asignada": "ambar", "Cerrada": "verde", "Cerrado": "verde",
                "En mantenimiento": "ambar", "Dado de baja": "gris", "INSERT": "verde", "UPDATE": "ambar",
                "DELETE": "rojo"}

_TIPOS = {"int": "entero", "bigint": "entero", "smallint": "entero", "tinyint": "entero",
          "decimal": "decimal", "numeric": "decimal", "float": "decimal", "real": "decimal", "money": "decimal",
          "char": "texto", "varchar": "texto", "nchar": "texto", "nvarchar": "texto",
          "date": "fecha", "datetime": "fecha", "datetime2": "fecha", "smalldatetime": "fecha",
          "bit": "sino", "varbinary": "binario", "binary": "binario"}


# ====================================================================== conexión (cuenta de solo lectura)
CUENTA = "app_consulta"
CLAVE_EJEMPLO = "Lectura#Mtto2025"      # la de la parte 9 del script; si la cambias, usa MTTO_CONN_CONSULTA en .env


def _partes(cadena):
    """Separa 'A=1;B={x;y};C=3' en sus partes, respetando las llaves {...}."""
    partes, actual, llaves = [], "", 0
    for ch in cadena:
        if ch == "{":
            llaves += 1
        elif ch == "}":
            llaves = max(0, llaves - 1)
        if ch == ";" and llaves == 0:
            partes.append(actual)
            actual = ""
        else:
            actual += ch
    partes.append(actual)
    return [p.strip() for p in partes if p.strip()]


def cadena_conexion():
    """MTTO_CONN_CONSULTA del .env; si no existe, la misma de MTTO_CONN pero con la cuenta app_consulta."""
    propia = os.getenv("MTTO_CONN_CONSULTA")
    if propia:
        return propia
    try:
        import db                     # usa la misma cadena que ya encontró la página
        base = db.cadena_conexion()
    except Exception:                 # noqa: BLE001  (si no conecta, el error sale abajo al abrir)
        base = os.getenv("MTTO_CONN", "")
    if not base:
        raise ErrorDatos("Falta la cadena de conexión MTTO_CONN en el archivo .env.", "base")
    quitar = {"UID", "PWD", "USER ID", "PASSWORD", "TRUSTED_CONNECTION"}
    partes = [p for p in _partes(base) if p.split("=", 1)[0].strip().upper() not in quitar]
    return ";".join(partes + [f"UID={CUENTA}", f"PWD={CLAVE_EJEMPLO}"]) + ";"


def conectar():
    """Abre una conexión con app_consulta. Las pruebas la reemplazan por una simulada."""
    import pyodbc
    conexion = pyodbc.connect(cadena_conexion(), autocommit=True, timeout=10)
    conexion.timeout = TIEMPO_MAX
    return conexion


def _limpiar(error):
    """'[42000] [Microsoft][ODBC Driver 18...][SQL Server]Texto (229) (SQLExecDirectW)' -> 'Texto'."""
    texto = str(error.args[1]) if len(getattr(error, "args", ())) > 1 else str(error)
    if "HYT00" in texto or "timeout expired" in texto.lower():
        return f"La consulta tardó más de {TIEMPO_MAX} segundos y se canceló. Agrega un filtro."
    if "18456" in texto or "Login failed" in texto or "Error de inicio de sesión" in texto:
        return (f"SQL Server no aceptó la cuenta {CUENTA}. ¿Ya corriste el script MantenimientoIndustrial.sql? "
                "Si cambiaste su contraseña, ponla en MTTO_CONN_CONSULTA del archivo .env.")
    if "08001" in texto:
        return "No se pudo conectar con SQL Server. Revisa SERVER= en el archivo .env."
    mensaje = texto.split("[SQL Server]")[-1]
    mensaje = re.sub(r"\s*\(\d{1,6}\)\s*\(SQL\w+\)\s*$", "", mensaje).strip()
    return mensaje or "SQL Server rechazó la consulta."


def _leer(sql, parametros=(), maximo=None):
    """Ejecuta una consulta armada por la página y devuelve las filas como tuplas."""
    try:
        conexion = conectar()
    except ErrorDatos:
        raise
    except Exception as e:                  # noqa: BLE001  (cualquier falla del controlador)
        raise ErrorDatos(_limpiar(e), "base") from None
    try:
        cursor = conexion.cursor()
        try:
            cursor.execute("SET LANGUAGE Spanish; SET LOCK_TIMEOUT 5000;")   # mensajes de error en español
        except Exception:                   # noqa: BLE001
            pass
        cursor.execute(sql, list(parametros))
        filas = cursor.fetchmany(maximo) if maximo else cursor.fetchall()
        return [tuple(f) for f in filas]
    except Exception as e:                  # noqa: BLE001
        raise ErrorDatos(_limpiar(e), "base") from None
    finally:
        conexion.close()


_cache = {}


def _en_cache(clave, funcion):
    ahora = time.time()
    if clave in _cache and ahora - _cache[clave][0] < CACHE_SEG:
        return _cache[clave][1]
    valor = funcion()
    _cache[clave] = (ahora, valor)
    return valor


def limpiar_cache():
    _cache.clear()


# ====================================================================== qué tablas y columnas hay
CONSULTA_ESTRUCTURA = """
SELECT t.TABLE_NAME, t.TABLE_TYPE, c.COLUMN_NAME, c.DATA_TYPE, c.CHARACTER_MAXIMUM_LENGTH,
       HAS_PERMS_BY_NAME(QUOTENAME(c.TABLE_SCHEMA) + '.' + QUOTENAME(c.TABLE_NAME),
                         'OBJECT', 'SELECT', c.COLUMN_NAME, 'COLUMN') AS PuedeLeer
FROM INFORMATION_SCHEMA.COLUMNS c
INNER JOIN INFORMATION_SCHEMA.TABLES t
        ON t.TABLE_SCHEMA = c.TABLE_SCHEMA AND t.TABLE_NAME = c.TABLE_NAME
WHERE c.TABLE_SCHEMA = 'dbo'
ORDER BY t.TABLE_NAME, c.ORDINAL_POSITION
"""


def _etiqueta(columna):
    if columna in ETIQUETAS:
        return ETIQUETAS[columna]
    texto = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", columna)          # FechaAlta -> Fecha Alta
    return texto[:1].upper() + texto[1:].lower()


def _cargar_catalogo():
    filas = _leer(CONSULTA_ESTRUCTURA)
    tablas = {}
    for nombre, tipo_tabla, columna, tipo, largo, puede in filas:
        if not _NOMBRE_OK.match(nombre or "") or not _NOMBRE_OK.match(columna or "") or nombre.lower().startswith("sys"):
            continue
        info = TABLAS_INFO.get(nombre)
        t = tablas.setdefault(nombre, {
            "Nombre": nombre, "Vista": str(tipo_tabla).upper() == "VIEW",
            "Etiqueta": info[0] if info else _etiqueta(nombre), "Grupo": info[1] if info else "Otras",
            "Icono": info[2] if info else "table", "Descripcion": info[3] if info else "",
            "OrdenInicial": info[4] if info else None, "Columnas": []})
        t["Columnas"].append({
            "Nombre": columna, "Etiqueta": _etiqueta(columna), "Tipo": _TIPOS.get(str(tipo).lower(), "otro"),
            "Largo": largo, "Protegida": (nombre, columna) in PROTEGIDAS or puede == 0,
            "Cifrada": (nombre, columna) in CIFRADAS, "Referencia": None})
    # Columnas protegidas que SQL Server no lista para esta cuenta: se agregan solo para avisar que existen
    for nombre, columna in PROTEGIDAS:
        if nombre in tablas and all(c["Nombre"] != columna for c in tablas[nombre]["Columnas"]):
            tablas[nombre]["Columnas"].append({"Nombre": columna, "Etiqueta": _etiqueta(columna), "Tipo": "otro",
                                               "Largo": None, "Protegida": True, "Cifrada": False, "Referencia": None})
    # Referencias a otras tablas (en vistas solo donde hacen falta: las demás ya traen los nombres)
    for t in tablas.values():
        for i, c in enumerate(t["Columnas"]):
            ref = REFERENCIAS.get(c["Nombre"])
            if (t["Vista"] and t["Nombre"] not in VISTAS_CON_REFERENCIAS) or not ref or ref[0] == t["Nombre"] \
                    or i == 0 or ref[0] not in tablas or (t["Nombre"], c["Nombre"]) in SIN_REFERENCIA:
                continue
            destino = {x["Nombre"] for x in tablas[ref[0]]["Columnas"] if not x["Protegida"]}
            if ref[1] in destino and all(d in destino for d in ref[2]):
                c["Referencia"] = {"Tabla": ref[0], "Clave": ref[1], "Mostrar": list(ref[2])}
                c["Etiqueta"] = ref[3]
    return tablas


def catalogo():
    """{nombre: tabla} con todas las tablas y vistas que puede leer app_consulta."""
    return _en_cache("catalogo", _cargar_catalogo)


def grupos(tablas):
    """Tablas agrupadas para la lista de la izquierda, con su número de registros."""
    conteo = conteos(tablas)
    salida = []
    for g in GRUPOS:
        orden = list(TABLAS_INFO)            # el orden en que están en TABLAS_INFO; las demás, por nombre
        lista = sorted((t for t in tablas.values() if t["Grupo"] == g),
                       key=lambda t: (orden.index(t["Nombre"]) if t["Nombre"] in orden else len(orden), t["Etiqueta"]))
        if lista:
            salida.append({"Nombre": g, "Icono": ICONO_GRUPO[g],
                           "Tablas": [dict(t, Filas=conteo.get(t["Nombre"])) for t in lista]})
    return salida


def _contar(tabla):
    """Cuenta renglones SIN COUNT(*): en SQL Server, COUNT(*) pide permiso sobre TODAS las columnas y falla
    en Usuarios porque PasswordHash está negada. Se cuenta con una columna permitida (la expresión nunca es NULL)."""
    c = next(x for x in tabla["Columnas"] if not x["Protegida"])
    return f"COUNT_BIG(CASE WHEN t.[{c['Nombre']}] IS NULL THEN 0 ELSE 1 END)"


def conteos(tablas):
    """Registros de cada tabla. Si la consulta de todas juntas falla, se cuentan una por una."""
    def cargar():
        nombres = sorted(tablas)
        if not nombres:
            return {}
        sql = " UNION ALL ".join(f"SELECT ? AS Tabla, {_contar(tablas[n])} AS Filas FROM dbo.[{n}] AS t"
                                 for n in nombres)
        try:
            return {n: int(f) for n, f in _leer(sql, nombres)}
        except ErrorDatos:
            salida = {}
            for n in nombres:
                try:
                    salida[n] = int(_leer(f"SELECT {_contar(tablas[n])} FROM dbo.[{n}] AS t")[0][0])
                except ErrorDatos:
                    pass                    # esa tabla se muestra sin número
            return salida
    return _en_cache("conteos", cargar)


# ====================================================================== filtros
def _filtro_de(tabla, c, indice):
    """Qué control de filtro le toca a cada columna."""
    if c["Protegida"] or c["Cifrada"] or c["Tipo"] in ("binario", "otro"):
        return None
    if c["Referencia"]:
        return "lista"
    if c["Tipo"] == "sino":
        return "sino"
    if c["Tipo"] == "fecha":
        return "fecha"
    if c["Tipo"] == "entero" and (indice == 0 or c["Nombre"] == "Folio" or c["Nombre"].startswith("Id")):
        return "exacto"
    if c["Tipo"] in ("entero", "decimal"):
        return "lista" if c["Nombre"] in COLUMNAS_PRIORIDAD else "rango"
    if c["Tipo"] == "texto":
        corto = c["Largo"] is not None and 0 < int(c["Largo"]) <= 40
        return "lista" if corto and indice != 0 else "contiene"
    return None


def _opciones(tabla):
    """Valores para los filtros de lista: catálogos referenciados y columnas con pocos valores."""
    def cargar():
        salida = {}
        for i, c in enumerate(tabla["Columnas"]):
            if _filtro_de(tabla, c, i) != "lista":
                continue
            ref = c["Referencia"]
            if ref:
                cols = ", ".join(f"[{x}]" for x in [ref["Clave"]] + ref["Mostrar"])
                filas = _leer(f"SELECT TOP (301) {cols} FROM dbo.[{ref['Tabla']}] ORDER BY [{ref['Mostrar'][0]}]")
                if len(filas) <= 300:
                    salida[c["Nombre"]] = [(str(f[0]), " · ".join(str(x) for x in f[1:] if x is not None)) for f in filas]
            else:
                filas = _leer(f"SELECT DISTINCT TOP (16) t.[{c['Nombre']}] FROM dbo.[{tabla['Nombre']}] AS t "
                              f"WHERE t.[{c['Nombre']}] IS NOT NULL ORDER BY t.[{c['Nombre']}]")
                if len(filas) <= 15:
                    salida[c["Nombre"]] = [(str(f[0]), _texto_simple(c["Nombre"], f[0])) for f in filas]
        return salida
    return _en_cache(("opciones", tabla["Nombre"]), cargar)


def _texto_simple(columna, valor):
    if columna in COLUMNAS_PRIORIDAD and isinstance(valor, int):
        return f"{valor} · {PRIORIDADES.get(valor, '')}"
    return TEXTOS.get(str(valor), str(valor))


def controles(tabla):
    """Lista de filtros para dibujar el formulario."""
    opciones = _opciones(tabla)
    salida = []
    for i, c in enumerate(tabla["Columnas"]):
        tipo = _filtro_de(tabla, c, i)
        if tipo == "lista" and c["Nombre"] not in opciones:
            tipo = "contiene" if (c["Tipo"] == "texto" or c["Referencia"]) else ("rango" if c["Tipo"] != "texto" else None)
        if tipo:
            salida.append({"Columna": c["Nombre"], "Etiqueta": c["Etiqueta"], "Tipo": tipo,
                           "Opciones": opciones.get(c["Nombre"], [])})
    return salida


def _patron(texto):
    """Texto del usuario para LIKE: los comodines se toman como letras normales."""
    texto = texto.replace("[", "[[]").replace("%", "[%]").replace("_", "[_]")
    return f"%{texto}%"


def _numero(valor, entero=True):
    texto = str(valor)[:30]
    try:
        numero = int(valor) if entero else float(valor)
    except (TypeError, ValueError):
        raise ErrorDatos(f"«{texto}» no es un número válido.") from None
    if (entero and abs(numero) > 2 ** 63 - 1) or (not entero and not math.isfinite(numero)):
        raise ErrorDatos(f"«{texto}» está fuera del rango permitido.")
    return numero


def _fecha(valor):
    try:
        dia = date.fromisoformat(valor)
    except (TypeError, ValueError):
        raise ErrorDatos(f"«{str(valor)[:30]}» no es una fecha válida.") from None
    if not 1900 <= dia.year <= 2100:
        raise ErrorDatos("La fecha debe estar entre los años 1900 y 2100.")
    return dia


PREFIJOS = ("f.", "c.", "d.", "h.", "min.", "max.")
OTROS_PARAMETROS = {"t", "q", "o", "dir", "p", "n"}


def _armar(tabla, args):
    """Convierte lo que el administrador eligió en pantalla en una consulta con parámetros."""
    columnas = {c["Nombre"]: c for c in tabla["Columnas"]}
    lista_controles = {x["Columna"]: x for x in controles(tabla)}
    visibles = [c for c in tabla["Columnas"] if not c["Protegida"]]
    referencias = [c for c in visibles if c["Referencia"]]
    alias = {c["Nombre"]: f"r{i}" for i, c in enumerate(referencias)}

    select = [f"t.[{c['Nombre']}]" for c in visibles]
    for c in referencias:
        select += [f"{alias[c['Nombre']]}.[{m}] AS [{alias[c['Nombre']]}_{m}]" for m in c["Referencia"]["Mostrar"]]
    joins = [f"LEFT JOIN dbo.[{c['Referencia']['Tabla']}] AS {alias[c['Nombre']]} "
             f"ON {alias[c['Nombre']]}.[{c['Referencia']['Clave']}] = t.[{c['Nombre']}]" for c in referencias]

    where, params, chips = [], [], []
    for clave in args:
        if clave in OTROS_PARAMETROS:
            continue
        prefijo = next((p for p in PREFIJOS if clave.startswith(p)), None)
        nombre = clave[len(prefijo):] if prefijo else None
        if not prefijo or nombre not in columnas or nombre not in lista_controles:
            raise ErrorDatos(f"Parámetro no permitido: «{clave[:40]}».")
        valor = (args.get(clave) or "").strip()
        if not valor:
            continue
        c, control = columnas[nombre], lista_controles[nombre]
        campo = f"t.[{nombre}]"
        if prefijo == "f." and control["Tipo"] in ("lista", "exacto", "sino"):
            if c["Tipo"] == "sino":
                if valor not in ("0", "1"):
                    raise ErrorDatos("El filtro Sí/No solo acepta 1 o 0.")
                params.append(int(valor))
                texto = "Sí" if valor == "1" else "No"
            elif c["Tipo"] == "entero":
                params.append(_numero(valor))
                texto = dict(control["Opciones"]).get(valor, valor)
            else:
                params.append(valor[:200])
                texto = TEXTOS.get(valor, valor)
            where.append(f"{campo} = ?")
            chips.append((clave, f"{c['Etiqueta']}: {texto}"))
        elif prefijo == "c." and control["Tipo"] == "contiene":
            if c["Referencia"]:
                r = alias[nombre]
                partes = [f"CAST({r}.[{m}] AS NVARCHAR(200)) LIKE ?" for m in c["Referencia"]["Mostrar"]]
                where.append("(" + " OR ".join(partes) + ")")
                params += [_patron(valor[:100])] * len(partes)
            else:
                where.append(f"{campo} LIKE ?")
                params.append(_patron(valor[:100]))
            chips.append((clave, f"{c['Etiqueta']} contiene «{valor[:40]}»"))
        elif prefijo in ("d.", "h.") and control["Tipo"] == "fecha":
            dia = _fecha(valor)
            if prefijo == "d.":
                where.append(f"{campo} >= ?")
                params.append(dia)
                chips.append((clave, f"{c['Etiqueta']} desde {dia:%d/%m/%Y}"))
            else:
                where.append(f"{campo} < ?")
                params.append(dia + timedelta(days=1))
                chips.append((clave, f"{c['Etiqueta']} hasta {dia:%d/%m/%Y}"))
        elif prefijo in ("min.", "max.") and control["Tipo"] == "rango":
            numero = _numero(valor, entero=c["Tipo"] == "entero")
            where.append(f"{campo} {'>=' if prefijo == 'min.' else '<='} ?")
            params.append(numero)
            chips.append((clave, f"{c['Etiqueta']} {'≥' if prefijo == 'min.' else '≤'} {valor}"))
        else:
            raise ErrorDatos(f"Parámetro no permitido: «{clave[:40]}».")

    busqueda = (args.get("q") or "").strip()[:100]
    if busqueda:
        partes, extra = [], []
        for c in visibles:
            if c["Cifrada"]:
                continue
            if c["Tipo"] == "texto":
                partes.append(f"t.[{c['Nombre']}] LIKE ?")
                extra.append(_patron(busqueda))
            elif c["Tipo"] == "entero" and re.fullmatch(r"[0-9]{1,15}", busqueda):
                partes.append(f"t.[{c['Nombre']}] = ?")
                extra.append(int(busqueda))
        for c in referencias:
            for m in c["Referencia"]["Mostrar"]:
                partes.append(f"CAST({alias[c['Nombre']]}.[{m}] AS NVARCHAR(200)) LIKE ?")
                extra.append(_patron(busqueda))
        if partes:
            where.append("(" + " OR ".join(partes) + ")")
            params += extra

    # Orden: solo una columna que exista y se pueda ordenar
    orden, direccion = args.get("o"), (args.get("dir") or "").lower()
    ordenables = {c["Nombre"] for c in visibles if c["Tipo"] not in ("binario", "otro") and not c["Cifrada"]}
    if orden is not None and orden not in ordenables:
        raise ErrorDatos(f"No se puede ordenar por «{str(orden)[:40]}».")
    if direccion not in ("asc", "desc", ""):
        raise ErrorDatos("La dirección del orden solo puede ser asc o desc.")
    if not orden:
        inicial = tabla["OrdenInicial"]
        if inicial and inicial[0] in ordenables:
            orden, direccion = inicial[0], direccion or inicial[1]
        else:
            orden, direccion = visibles[0]["Nombre"], direccion or "desc"
    direccion = direccion or "asc"
    c_orden = columnas[orden]
    expr = (f"{alias[orden]}.[{c_orden['Referencia']['Mostrar'][0]}]" if c_orden["Referencia"] else f"t.[{orden}]")
    desempate = f"t.[{visibles[0]['Nombre']}]"
    order_by = f"{expr} {direccion.upper()}" + (f", {desempate} {direccion.upper()}" if desempate != expr else "")

    desde = f"FROM dbo.[{tabla['Nombre']}] AS t " + " ".join(joins)
    condicion = (" WHERE " + " AND ".join(where)) if where else ""
    return {"select": ", ".join(select), "desde": desde, "condicion": condicion, "params": params,
            "order_by": order_by, "chips": chips, "orden": orden, "dir": direccion, "busqueda": busqueda,
            "visibles": visibles, "referencias": referencias, "alias": alias}


# ====================================================================== cómo se muestra cada valor
def _celda(tabla, c, valor, extras):
    """(texto, clase) de cada celda. extras = valores de la tabla referenciada."""
    if c["Cifrada"] and valor is None:
        return ("Solo Supervisor y Técnico", "cifrado")
    if c["Referencia"]:
        nombre = " · ".join(str(x) for x in extras if x is not None)
        if valor is None:
            return ("—", "nulo")
        return (nombre or str(valor), "texto")
    if valor is None:
        return ("—", "nulo")
    if isinstance(valor, (bytes, bytearray, memoryview)):
        return ("Cifrado", "binario")
    if c["Tipo"] == "sino" or isinstance(valor, bool):
        return ("Sí", "si") if valor in (True, 1, "1") else ("No", "no")
    if c["Nombre"] in COLUMNAS_PRIORIDAD and isinstance(valor, int):
        return (f"{valor} · {PRIORIDADES.get(valor, '')}", f"prioridad-{valor}")
    if c["Nombre"] in COLUMNAS_ESTADO and isinstance(valor, str):
        return (TEXTOS.get(str(valor), str(valor)), "estado-" + COLOR_ESTADO.get(str(valor).strip(), "secondary"))
    if isinstance(valor, datetime):
        return (valor.strftime("%d/%m/%Y %H:%M"), "fecha")
    if isinstance(valor, date):
        return (valor.strftime("%d/%m/%Y"), "fecha")
    if isinstance(valor, (int, float, Decimal)):
        return (str(valor), "numero")
    texto = TEXTOS.get(str(valor), str(valor))
    return (texto if len(texto) <= 300 else texto[:300] + "…", "texto")


def _filas(tabla, armado, crudas):
    visibles, referencias = armado["visibles"], armado["referencias"]
    n = len(visibles)
    salida = []
    for f in crudas:
        extras_por_col, pos = {}, n
        for c in referencias:
            k = len(c["Referencia"]["Mostrar"])
            extras_por_col[c["Nombre"]] = f[pos:pos + k]
            pos += k
        celdas = [_celda(tabla, c, f[i], extras_por_col.get(c["Nombre"], ())) for i, c in enumerate(visibles)]
        salida.append({"Celdas": celdas})
    return salida


# ====================================================================== consultar
def consultar(tabla, args):
    armado = _armar(tabla, args)
    try:
        por_pagina = int(args.get("n") or 50)
    except ValueError:
        por_pagina = 50
    por_pagina = min(max(por_pagina, POR_PAGINA[0]), POR_PAGINA[-1])          # nunca más de 100 por página
    total = _leer(f"SELECT {_contar(tabla)} {armado['desde']}{armado['condicion']}", armado["params"])[0][0]
    total = int(total or 0)
    paginas = max(1, -(-total // por_pagina))
    try:
        pagina = int(args.get("p") or 1)
    except ValueError:
        pagina = 1
    pagina = min(max(pagina, 1), paginas)
    crudas = _leer(f"SELECT {armado['select']} {armado['desde']}{armado['condicion']} "
                   f"ORDER BY {armado['order_by']} OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
                   armado["params"] + [(pagina - 1) * por_pagina, por_pagina])
    return {"filas": _filas(tabla, armado, crudas), "total": total, "pagina": pagina, "paginas": paginas,
            "por_pagina": por_pagina, "orden": armado["orden"], "dir": armado["dir"], "chips": armado["chips"],
            "busqueda": armado["busqueda"], "columnas": armado["visibles"],
            "protegidas": [c for c in tabla["Columnas"] if c["Protegida"]]}
