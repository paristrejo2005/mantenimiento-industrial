"""
repositorio.py
--------------
Aquí está todo lo que la página le pide a la base. Cada función llama UN procedimiento
almacenado (dbo.sp_...) del script MantenimientoIndustrial.sql.

Reglas:
  * Aquí no se escribe SQL: todo pasa por db.ejecutar("sp_...", {...}).
  * El primer parámetro casi siempre es IdUsuario (sale de la sesión, no del formulario)
    para que la base revise el rol en cada procedimiento.
  * Si la base rechaza algo, db.ejecutar lanza ErrorBD con el mensaje en español;
    app.py lo atrapa y lo muestra en pantalla.
"""
from db import ErrorBD, ejecutar  # noqa: F401  (ErrorBD se usa también en app.py)

PRIORIDADES = {1: "Urgente", 2: "Alta", 3: "Normal", 4: "Baja", 5: "Puede esperar"}   # igual que el CASE de la vista
ESTADOS_ORDEN = ["Abierta", "Asignada", "Cerrada"]
MAX_REPUESTOS = 3          # la base acepta hasta 3 repuestos por reparación
STOCK_BAJO = 5             # 5 piezas o menos = "por acabarse"
ID_BASE_TECNICO = 1000     # el ID para entrar de un técnico es 1000 + IdTecnico


def id_acceso_tecnico(id_tecnico):
    """Ana (IdTecnico 1) -> '1001'. Es su usuario para iniciar sesión."""
    return str(ID_BASE_TECNICO + int(id_tecnico))


# ------------------------------------------------------------------ inicio de sesión y registro
def obtener_usuario_login(nombre_usuario):
    """sp_Login_ObtenerUsuario -> el usuario con su hash (o None). Flask compara la contraseña."""
    filas = ejecutar("sp_Login_ObtenerUsuario", {"NombreUsuario": nombre_usuario.strip().lower()})
    return filas[0] if filas else None


def registrar(nombre, correo, password_hash):
    """sp_Usuario_Registrar -> {NombreUsuario, Nombre}. La base siempre la crea como Técnico."""
    return ejecutar("sp_Usuario_Registrar", {"Nombre": nombre, "Correo": correo, "PasswordHash": password_hash})[0]


# ------------------------------------------------------------------ catálogos
def catalogo(uid, nombre, solo_activos=False):
    """sp_Catalogo_Listar: Areas | Equipos | Tecnicos | Repuestos | TiposFalla | Usuarios"""
    return ejecutar("sp_Catalogo_Listar", {"IdUsuario": uid, "Catalogo": nombre,
                                           "SoloActivos": 1 if solo_activos else 0})


def guardar_area(uid, nombre, id_area=None):
    return ejecutar("sp_Area_Guardar", {"IdUsuario": uid, "IdArea": id_area, "Nombre": nombre})


def guardar_tipo_falla(uid, nombre, id_tipo=None):
    return ejecutar("sp_TipoFalla_Guardar", {"IdUsuario": uid, "IdTipoFalla": id_tipo, "Nombre": nombre})


def guardar_equipo(uid, id_area, codigo, nombre, id_equipo=None, dar_de_baja=False):
    return ejecutar("sp_Equipo_Guardar", {"IdUsuario": uid, "IdEquipo": id_equipo, "IdArea": id_area,
                                          "Codigo": codigo, "Nombre": nombre,
                                          "DarDeBaja": 1 if dar_de_baja else 0})


def guardar_tecnico(uid, nombre, correo, id_tecnico=None, activo=True):
    return ejecutar("sp_Tecnico_Guardar", {"IdUsuario": uid, "IdTecnico": id_tecnico, "Nombre": nombre,
                                           "Correo": correo, "Activo": 1 if activo else 0})


def guardar_repuesto(uid, sku, descripcion, existencia_inicial=0, id_repuesto=None):
    return ejecutar("sp_Repuesto_Guardar", {"IdUsuario": uid, "IdRepuesto": id_repuesto, "SKU": sku,
                                            "Descripcion": descripcion, "ExistenciaInicial": existencia_inicial})


def ajustar_existencia(uid, id_repuesto, cantidad):
    """Cantidad positiva = agregar piezas; negativa = quitar. Devuelve el repuesto ya actualizado."""
    return ejecutar("sp_Repuesto_AjustarExistencia", {"IdUsuario": uid, "IdRepuesto": id_repuesto,
                                                      "Cantidad": cantidad})[0]


def guardar_usuario(uid, nombre_usuario, rol, password_hash=None, id_tecnico=None, activo=True, id_objetivo=None):
    return ejecutar("sp_Usuario_Guardar", {"IdUsuario": uid, "IdUsuarioObjetivo": id_objetivo,
                                           "NombreUsuario": nombre_usuario, "PasswordHash": password_hash,
                                           "Rol": rol, "IdTecnico": id_tecnico, "Activo": 1 if activo else 0})


# ------------------------------------------------------------------ órdenes
def tablero(uid):
    """sp_Tablero -> (números del día, órdenes pendientes)"""
    numeros, pendientes = ejecutar("sp_Tablero", {"IdUsuario": uid}, todos=True)
    fila = numeros[0] if numeros else {}
    return {k: (v or 0) for k, v in fila.items()}, pendientes


def listar_ordenes(uid, estado=None, id_equipo=None):
    """Las más recientes primero. Al técnico la base solo le devuelve las suyas."""
    return ejecutar("sp_Ordenes_Listar", {"IdUsuario": uid, "Estado": estado, "IdEquipo": id_equipo})


def detalle_orden(uid, id_orden):
    """sp_Orden_Detalle -> (orden, reparaciones con sus piezas). Al Administrador la base se lo niega."""
    orden, reparaciones, piezas = ejecutar("sp_Orden_Detalle", {"IdUsuario": uid, "IdOrden": id_orden}, todos=True)
    for r in reparaciones:
        r["Consumos"] = [p for p in piezas if p["IdIntervencion"] == r["IdIntervencion"]]
    return (orden[0] if orden else None), reparaciones


def abrir_orden(uid, id_equipo, id_tipo_falla, descripcion, prioridad=None):
    """Devuelve IdOrden, Folio, Prioridad y ClasificacionPrioridad."""
    return ejecutar("sp_AbrirOrden", {"IdUsuario": uid, "IdEquipo": id_equipo, "IdTipoFalla": id_tipo_falla,
                                      "DescripcionFalla": descripcion, "Prioridad": prioridad})[0]


def asignar_tecnico(uid, id_orden, id_tecnico):
    return ejecutar("sp_AsignarTecnico", {"IdUsuario": uid, "IdOrden": id_orden, "IdTecnico": id_tecnico})[0]


def cambiar_prioridad(uid, id_orden, prioridad):
    return ejecutar("sp_CambiarPrioridad", {"IdUsuario": uid, "IdOrden": id_orden, "Prioridad": prioridad})[0]


def registrar_intervencion(uid, id_orden, diagnostico, nota, piezas, cerrar):
    """piezas: lista de (IdRepuesto, Cantidad), máximo 3 -> IdRepuesto1/Cantidad1 ... IdRepuesto3/Cantidad3.
    Todo va en UNA transacción dentro de la base: si una pieza no alcanza, no se guarda nada."""
    if len(piezas) > MAX_REPUESTOS:
        raise ErrorBD(f"Máximo {MAX_REPUESTOS} repuestos por reparación.", 422)
    parametros = {"IdUsuario": uid, "IdOrden": id_orden, "Diagnostico": diagnostico,
                  "NotaTecnica": nota or None, "Cerrar": 1 if cerrar else 0}
    for n, (id_rep, cantidad) in enumerate(piezas, start=1):
        parametros[f"IdRepuesto{n}"] = id_rep
        parametros[f"Cantidad{n}"] = cantidad
    return ejecutar("sp_RegistrarIntervencion", parametros)[0]


def cerrar_orden(uid, id_orden):
    return ejecutar("sp_CerrarOrden", {"IdUsuario": uid, "IdOrden": id_orden})[0]


# ------------------------------------------------------------------ historial y reportes
def historial_equipo(uid, id_equipo):
    resumen, ordenes = ejecutar("sp_HistorialEquipo", {"IdUsuario": uid, "IdEquipo": id_equipo}, todos=True)
    return (resumen[0] if resumen else None), ordenes


def fallas_por_area(uid, desde=None, hasta=None):
    """sp_ReporteFallasPorArea devuelve 2 resultados: (1) resumen por área y (2) área x tipo de falla.
    Al resumen se le agrega la falla más común de cada área (sale del resultado 2)."""
    resumen, detalle = ejecutar("sp_ReporteFallasPorArea", {"IdUsuario": uid, "Desde": desde, "Hasta": hasta},
                                todos=True)
    for a in resumen:
        tipos = [d for d in detalle if d["Area"] == a["Area"]]
        mayor = max(tipos, key=lambda d: d["Total"]) if tipos else None
        a["FallaMasFrecuente"] = mayor["TipoFalla"] if mayor else None
        a["VecesFallaMasFrecuente"] = mayor["Total"] if mayor else None
    return resumen


def cierres_por_area_mes(uid, anio=None):
    return ejecutar("sp_ReporteCierresPorAreaMes", {"IdUsuario": uid, "Anio": anio})


def ranking_equipos(uid, desde=None, hasta=None, top=10):
    return ejecutar("sp_RankingEquiposFallas", {"IdUsuario": uid, "Desde": desde, "Hasta": hasta, "Top": top})


def fallas_recurrentes(uid, dias=90, min_repeticiones=3):
    return ejecutar("sp_FallasRecurrentes", {"IdUsuario": uid, "Dias": dias, "MinRepeticiones": min_repeticiones})


def auditoria(uid, entidad):
    """Lo último que guardó cada trigger. entidad: Ordenes | Intervenciones | Repuestos | Errores"""
    return ejecutar("sp_Auditoria_Consultar", {"IdUsuario": uid, "Entidad": entidad})


# ------------------------------------------------------------------ entrar a la cuenta de un empleado
def acceso_iniciar(uid, id_objetivo):
    """sp_Acceso_Iniciar: revisa que se pueda, guarda la entrada y devuelve la cuenta (sin hash) + IdAcceso."""
    filas = ejecutar("sp_Acceso_Iniciar", {"IdUsuario": uid, "IdUsuarioObjetivo": id_objetivo})
    return filas[0] if filas else None


def acceso_terminar(uid_admin, id_acceso):
    """sp_Acceso_Terminar: guarda la hora de salida y devuelve cuántos minutos estuvo."""
    filas = ejecutar("sp_Acceso_Terminar", {"IdUsuario": uid_admin, "IdAcceso": id_acceso})
    return filas[0] if filas else None
