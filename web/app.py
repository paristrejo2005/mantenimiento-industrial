"""
app.py — Sistema de Mantenimiento Industrial (Flask + SQL Server)

Qué hace este archivo:
  1. Define las páginas (rutas) y qué plantilla muestra cada una.
  2. Inicio de sesión y "Crear cuenta" (las cuentas nuevas siempre son de Técnico).
  3. Primer candado de permisos: @rol_requerido revisa el rol antes de abrir la página.
     El segundo candado está en la base: cada procedimiento vuelve a revisar el rol.
  4. Si la base rechaza algo, muestra su mensaje en pantalla.

La página nunca escribe SQL: todo pasa por repositorio.py, que solo llama procedimientos.
(La única excepción es «Ver tablas», que solo lee con la cuenta app_consulta; ver explorador.py)

Ejecutar:  python app.py   ->  http://127.0.0.1:5000
"""
import os
import time
from datetime import date, datetime, timedelta
from functools import wraps
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()   # carga MTTO_CONN y FLASK_SECRET del .env ANTES de importar db/repositorio

from flask import (Flask, abort, flash, g, redirect, render_template,  # noqa: E402
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash  # noqa: E402

import explorador  # noqa: E402
import repositorio as repo  # noqa: E402
from repositorio import ErrorBD  # noqa: E402

try:
    import pyodbc  # solo para reconocer fallas de conexión
    ERRORES_CONEXION = (pyodbc.Error,)
except ImportError:  # pragma: no cover
    ERRORES_CONEXION = ()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET", "cambia-esta-clave-en-produccion")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  MAX_CONTENT_LENGTH=2 * 1024 * 1024)   # nadie puede mandar más de 2 MB por formulario

ADMIN, SUPER, TEC = "Administrador", "Supervisor", "Tecnico"
TODOS = (ADMIN, SUPER, TEC)
ROLES = {ADMIN: "Administrador", SUPER: "Supervisor", TEC: "Técnico"}
COLORES_AREAS = ["#2b7fff", "#ff6900", "#00bba7", "#ad46ff", "#f6339a", "#fe9a00"]   # colores de la plantilla
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre",
         "Octubre", "Noviembre", "Diciembre"]

INACTIVIDAD_MAX = 30 * 60              # la sesión se cierra tras 30 minutos sin usarla
MAX_INTENTOS, BLOQUEO = 5, 5 * 60      # 5 contraseñas mal -> 5 minutos bloqueado
MAX_REGISTROS, VENTANA_REGISTRO = 10, 60 * 60   # máximo 10 intentos de "Crear cuenta" por hora desde una computadora
_intentos = {}                         # (ip, usuario) -> horas de los intentos fallidos
_registros = {}                        # ip -> horas de los intentos de crear cuenta


# ============================================================ sesión y permisos
@app.before_request
def cargar_usuario():
    g.usuario = session.get("usuario")
    if g.usuario:
        ahora = time.time()
        if ahora - session.get("ultima_actividad", ahora) > INACTIVIDAD_MAX:
            _cerrar_acceso_cuenta()
            session.clear()
            g.usuario = None
            flash("Tu sesión se cerró porque no la usaste en 30 minutos. Vuelve a entrar.", "alerta")
        else:
            session["ultima_actividad"] = ahora


@app.after_request
def cabeceras_seguridad(resp):
    """no-store: el navegador no guarda copias de las páginas. Así, después de cerrar sesión,
    el botón "Atrás" ya no muestra páginas privadas."""
    if resp.mimetype == "text/html":
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        resp.headers["Pragma"] = "no-cache"
        resp.headers["Expires"] = "0"
    resp.headers["X-Frame-Options"] = "DENY"               # nadie puede meter la página en un iframe
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
    return resp


def uid():
    """El IdUsuario SIEMPRE sale de la sesión, nunca del formulario."""
    return g.usuario["IdUsuario"]


def rol_requerido(*roles):
    """Primer candado (página). La base vuelve a revisar el rol en cada procedimiento."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if not g.usuario:
                return redirect(url_for("login", next=request.path))
            if g.usuario["Rol"] not in roles:
                abort(403)
            return vista(*args, **kwargs)
        return envoltura
    return decorador


@app.context_processor
def variables_globales():
    return {"usuario": g.get("usuario"), "admin_original": session.get("admin_original") if g.get("usuario") else None,
            "PRIORIDADES": repo.PRIORIDADES, "ROLES": ROLES, "id_acceso": repo.id_acceso_tecnico,
            "ADMIN": ADMIN, "SUPER": SUPER, "TEC": TEC}


@app.template_filter("fecha")
def filtro_fecha(valor, con_hora=True):
    if not valor:
        return "—"
    if isinstance(valor, str):
        return valor
    if isinstance(valor, date) and not isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    return valor.strftime("%d/%m/%Y %H:%M" if con_hora else "%d/%m/%Y")


def _int(nombre, defecto=None):
    try:
        return int(request.values.get(nombre, ""))
    except ValueError:
        return defecto


def _fecha(nombre):
    try:
        return date.fromisoformat(request.values.get(nombre, ""))
    except ValueError:
        return None


def _volver(defecto="inicio"):
    """Regresa a la página anterior (después de enviar un formulario)."""
    origen = urlparse(request.referrer or "")
    if origen.netloc == request.host and origen.path.startswith("/"):     # solo a una página de este sitio
        return redirect(origen.path + (f"?{origen.query}" if origen.query else ""))
    return redirect(url_for(defecto))


def _demasiados(registro, clave, maximo, ventana):
    """True si 'clave' ya hizo 'maximo' intentos en los últimos 'ventana' segundos."""
    ahora = time.time()
    recientes = [t for t in registro.get(clave, []) if ahora - t < ventana]
    registro[clave] = recientes
    return len(recientes) >= maximo


def _mensaje(e):
    """El mensaje de la base, más claro cuando es un error técnico de SQL Server."""
    texto = e.mensaje.lower()
    if "unique" in texto or "duplica" in texto:
        return "Ya existe un registro con ese dato (nombre, código, clave, correo o usuario repetido)."
    if "check" in texto and ("constraint" in texto or "restricción" in texto):
        return "El dato no cumple las reglas de la base de datos (revisa cantidades, correo o fechas)."
    return e.mensaje


# ============================================================ errores
@app.errorhandler(ErrorBD)
def error_bd(e):
    """La base rechazó la operación: se muestra su mensaje (ya viene en español)."""
    if e.http == 401:                                   # la cuenta ya no existe o la desactivaron
        _cerrar_acceso_cuenta()
        session.clear()
        flash(e.mensaje, "error")
        return redirect(url_for("login"))
    if request.method == "POST":
        flash(_mensaje(e), "error")
        return _volver()
    titulos = {403: "No tienes permiso", 404: "No se encontró", 409: "No se puede hacer eso"}
    return render_template("error.html", codigo=e.http, titulo=titulos.get(e.http, "No se pudo"),
                           mensaje=_mensaje(e)), e.http


if ERRORES_CONEXION:
    @app.errorhandler(ERRORES_CONEXION[0])
    def error_conexion(e):
        app.logger.error("Fallo de conexión a SQL Server: %s", e)
        return render_template("error.html", codigo=503, titulo="Sin conexión a la base de datos",
                               mensaje="No se pudo conectar a SQL Server. Ejecuta  python probar_conexion.py  "
                                       "para saber la causa exacta.",
                               detalle=str(e) if app.debug else None), 503


@app.errorhandler(403)
def prohibido(_):
    return render_template("error.html", codigo=403, titulo="No tienes permiso",
                           mensaje="Tu rol no puede entrar a esta página."), 403


@app.errorhandler(404)
def no_encontrado(_):
    return render_template("error.html", codigo=404, titulo="No se encontró",
                           mensaje="La página o el registro que buscas no existe."), 404


@app.errorhandler(405)
def metodo_no_permitido(_):
    return render_template("error.html", codigo=405, titulo="Acción no permitida",
                           mensaje="Esta página no acepta esa acción."), 405


@app.errorhandler(413)
def muy_grande(_):
    flash("Lo que enviaste es demasiado grande (máximo 2 MB).", "error")
    return _volver()


# ============================================================ inicio de sesión y registro
def _datos_sesion(u):
    """Lo que la página guarda del usuario (nunca el hash de la contraseña)."""
    return {"IdUsuario": u["IdUsuario"], "Usuario": u["NombreUsuario"],
            "Nombre": u.get("NombreTecnico") or u["NombreUsuario"].capitalize(),
            "Rol": u["Rol"], "IdTecnico": u["IdTecnico"]}


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.usuario:
        return redirect(url_for("inicio"))
    if request.method == "POST":
        nombre = request.form.get("usuario", "").strip().lower()[:50]
        clave = (request.remote_addr, nombre)
        if _demasiados(_intentos, clave, MAX_INTENTOS, BLOQUEO):
            flash("Demasiados intentos con contraseña equivocada. Espera 5 minutos.", "error")
            return render_template("login.html", usuario_previo=nombre), 429
        u = repo.obtener_usuario_login(nombre) if nombre else None
        if u and check_password_hash(u["PasswordHash"], request.form.get("password", "")):
            _intentos.pop(clave, None)
            session.clear()                       # no se reutiliza una sesión anterior
            session["usuario"] = _datos_sesion(u)
            session["ultima_actividad"] = time.time()
            destino = request.args.get("next", "")
            if not destino.startswith("/") or destino.startswith("//"):
                destino = url_for("inicio")
            return redirect(destino)
        _intentos.setdefault(clave, []).append(time.time())
        flash("Usuario o contraseña incorrectos.", "error")
        return render_template("login.html", usuario_previo=nombre), 401
    return render_template("login.html", usuario_previo=request.args.get("usuario", "")[:50])


@app.route("/registro", methods=["GET", "POST"])
def registro():
    """Crear cuenta sin ayuda del administrador. La base SIEMPRE la crea como Técnico."""
    if g.usuario:
        return redirect(url_for("inicio"))
    if request.method == "GET":
        return render_template("registro.html", datos={})
    datos = {"nombre": request.form.get("nombre", "").strip()[:100],
             "correo": request.form.get("correo", "").strip().lower()[:150]}
    password, password2 = request.form.get("password", ""), request.form.get("password2", "")
    if _demasiados(_registros, request.remote_addr, MAX_REGISTROS, VENTANA_REGISTRO):
        flash("Se intentaron crear muchas cuentas desde esta computadora. Espera una hora.", "error")
        return render_template("registro.html", datos=datos), 429
    _registros.setdefault(request.remote_addr, []).append(time.time())
    if len(password) < 8:
        flash("La contraseña debe tener al menos 8 caracteres.", "error")
    elif password != password2:
        flash("Las dos contraseñas no son iguales.", "error")
    else:
        try:
            nuevo = repo.registrar(datos["nombre"], datos["correo"], generate_password_hash(password))
            return render_template("registro.html", creado=nuevo, datos={})
        except ErrorBD as e:
            flash(_mensaje(e), "error")
    return render_template("registro.html", datos=datos), 422


@app.route("/logout")
def logout():
    _cerrar_acceso_cuenta()        # si el Administrador estaba dentro de otra cuenta, se registra la salida
    session.clear()
    flash("Cerraste sesión.", "exito")
    return redirect(url_for("login"))


# ============================================================ menú de inicio
def _mosaico(titulo, texto, icono, color, url, cuenta=None):
    return {"titulo": titulo, "texto": texto, "icono": icono, "color": color, "url": url, "cuenta": cuenta}


@app.route("/")
@rol_requerido(*TODOS)
def inicio():
    """Los botones grandes de colores. Cada rol ve solo lo que puede usar."""
    rol = g.usuario["Rol"]
    k = repo.tablero(uid())[0] if rol != ADMIN else {}      # los números chiquitos de algunos botones
    if rol == ADMIN:
        mosaicos = [
            _mosaico("Resumen", "Los números más importantes de la planta", "list-numbers", "indigo", url_for("resumen")),
            _mosaico("Equipos", "Máquinas: agregar, ver su historial o darlas de baja", "engine", "turquesa",
                     url_for("equipos")),
            _mosaico("Repuestos", "Piezas en almacén: cuántas hay, agregar o quitar", "packages", "cian",
                     url_for("repuestos")),
            _mosaico("Técnicos", "Personal de mantenimiento", "users", "ambar", url_for("tecnicos")),
            _mosaico("Áreas y fallas", "Áreas de la planta y tipos de falla", "building-factory-2", "azul",
                     url_for("areas")),
            _mosaico("Usuarios", "Cuentas, roles y quién puede entrar", "user-cog", "rosa", url_for("usuarios")),
            _mosaico("Reportes", "Fallas por área, por mes y los equipos que más fallan", "report-analytics",
                     "morado", url_for("reportes")),
            _mosaico("Triggers", "Lo que la base guarda sola cuando algo cambia", "bolt", "verde", url_for("triggers")),
            _mosaico("Ver tablas", "Todas las tablas de la base, solo para consultar", "table", "gris",
                     url_for("datos")),
        ]
    elif rol == SUPER:
        mosaicos = [
            _mosaico("Resumen", "Los números más importantes de hoy", "list-numbers", "indigo", url_for("resumen"),
                     f"Urgentes sin cerrar: {k['UrgentesPendientes']}"),
            _mosaico("Por asignar", "Fallas nuevas que todavía no tienen técnico", "user-plus", "naranja",
                     url_for("ordenes", estado="Abierta"), f"Sin técnico: {k['Abiertas']}"),
            _mosaico("Órdenes", "Todas las órdenes y cómo van", "clipboard-list", "azul", url_for("ordenes"),
                     f"En reparación: {k['Asignadas']}"),
            _mosaico("Reportar falla", "Avisar que un equipo falló", "alert-triangle", "rojo", url_for("orden_nueva")),
            _mosaico("Equipos", "Máquinas de la planta y su historial", "engine", "turquesa", url_for("equipos")),
            _mosaico("Repuestos", "Piezas en almacén: cuántas hay, agregar o quitar", "packages", "cian", url_for("repuestos")),
            _mosaico("Técnicos", "Personal y cuántas órdenes tiene cada uno", "users", "ambar", url_for("tecnicos")),
            _mosaico("Reportes", "Fallas por área, por mes y los equipos que más fallan", "report-analytics",
                     "morado", url_for("reportes")),
        ]
    else:
        mosaicos = [
            _mosaico("Mis órdenes", "Las fallas que te asignaron", "clipboard-list", "azul", url_for("ordenes"),
                     f"Por atender: {k['Asignadas']}"),
            _mosaico("Reportar falla", "Avisar que un equipo falló", "alert-triangle", "rojo", url_for("orden_nueva")),
            _mosaico("Repuestos", "Ver cuántas piezas hay en almacén", "packages", "cian", url_for("repuestos")),
        ]
    return render_template("inicio.html", mosaicos=mosaicos)


@app.route("/resumen")
@rol_requerido(ADMIN, SUPER)
def resumen():
    """Solo números: órdenes, equipos, repuestos y lo que más falla."""
    k, _ = repo.tablero(uid())
    equipos_ = repo.catalogo(uid(), "Equipos")
    repuestos_ = repo.catalogo(uid(), "Repuestos")
    estados = {"Cerrado": 0, "En mantenimiento": 0, "Dado de baja": 0}
    for e in equipos_:
        estados[e["Estado"]] = estados.get(e["Estado"], 0) + 1
    por_area = [a for a in repo.fallas_por_area(uid()) if a["TotalFallas"]]
    ranking = repo.ranking_equipos(uid(), top=1)
    usuarios_activos = None
    if g.usuario["Rol"] == ADMIN:
        usuarios_activos = sum(1 for u in repo.catalogo(uid(), "Usuarios") if u["Activo"])
    return render_template(
        "resumen.html", k=k, equipos=estados, total_repuestos=len(repuestos_), stock_bajo=repo.STOCK_BAJO,
        poca=[r for r in repuestos_ if r["Existencia"] <= repo.STOCK_BAJO],
        tecnicos_activos=sum(1 for t in repo.catalogo(uid(), "Tecnicos") if t["Activo"]),
        usuarios_activos=usuarios_activos,
        area_top=por_area[0] if por_area else None, equipo_top=ranking[0] if ranking else None)


# ============================================================ órdenes
TITULOS_ORDENES = {"Abierta": ("Por asignar", "Fallas nuevas que todavía no tienen técnico"),
                   "Asignada": ("En reparación", "Órdenes que un técnico está atendiendo"),
                   "Cerrada": ("Órdenes cerradas", "Órdenes que ya quedaron")}


@app.route("/ordenes")
@rol_requerido(*TODOS)
def ordenes():
    todas = repo.listar_ordenes(uid())       # el técnico solo recibe las suyas (lo decide la base)
    if g.usuario["Rol"] == TEC:
        return render_template(
            "ordenes.html", titulo="Mis órdenes", subtitulo="Las fallas que te asignaron", estado=None,
            pendientes=sorted([o for o in todas if o["EstadoOrden"] == "Asignada"],
                              key=lambda o: (o["Prioridad"], o["Apertura"])),
            terminadas=[o for o in todas if o["EstadoOrden"] == "Cerrada"])
    estado = request.args.get("estado")
    if estado not in repo.ESTADOS_ORDEN:
        estado = None
    lista = [o for o in todas if not estado or o["EstadoOrden"] == estado]
    if estado == "Abierta":                  # primero las más urgentes
        lista.sort(key=lambda o: (o["Prioridad"], o["Apertura"]))
    cuentas = {e: sum(1 for o in todas if o["EstadoOrden"] == e) for e in repo.ESTADOS_ORDEN}
    cuentas["Todas"] = len(todas)
    titulo, subtitulo = TITULOS_ORDENES.get(estado, ("Órdenes", "Todas las órdenes y cómo van"))
    return render_template(
        "ordenes.html", titulo=titulo, subtitulo=subtitulo, estado=estado, lista=lista, cuentas=cuentas,
        pestanas=[("Abierta", "Por asignar"), ("Asignada", "En reparación"), ("Cerrada", "Cerradas"), (None, "Todas")],
        tecnicos=repo.catalogo(uid(), "Tecnicos", solo_activos=True) if g.usuario["Rol"] == SUPER else [])


@app.route("/ordenes/nueva", methods=["GET", "POST"])
@rol_requerido(*TODOS)                      # cualquier rol puede reportar una falla
def orden_nueva():
    if request.method == "POST":
        prioridad = _int("prioridad") if g.usuario["Rol"] == SUPER else None
        o = repo.abrir_orden(uid(), _int("equipo"), _int("tipo_falla"), request.form.get("descripcion", ""), prioridad)
        flash(f"Se abrió la orden {o['Folio']} con prioridad {o['ClasificacionPrioridad']}.", "exito")
        if g.usuario["Rol"] == SUPER:
            return redirect(url_for("orden_detalle", id_orden=o["IdOrden"]))
        return redirect(url_for("inicio"))
    return render_template("orden_nueva.html", equipos=repo.catalogo(uid(), "Equipos", solo_activos=True),
                           tipos=repo.catalogo(uid(), "TiposFalla"), equipo_sel=_int("equipo"))


@app.route("/ordenes/<int:id_orden>")
@rol_requerido(SUPER, TEC)                  # el Administrador no puede leer las notas cifradas
def orden_detalle(id_orden):
    o, intervenciones = repo.detalle_orden(uid(), id_orden)
    if not o:
        abort(404)
    tecnicos_ = repo.catalogo(uid(), "Tecnicos", solo_activos=True) if g.usuario["Rol"] == SUPER else []
    return render_template("orden_detalle.html", o=o, intervenciones=intervenciones, tecnicos=tecnicos_)


@app.route("/ordenes/<int:id_orden>/asignar", methods=["POST"])
@rol_requerido(SUPER)
def orden_asignar(id_orden):
    r = repo.asignar_tecnico(uid(), id_orden, _int("tecnico"))
    flash(f"La orden {r['Folio']} quedó asignada a {r['Tecnico']}.", "exito")
    if request.form.get("volver") == "lista":
        return _volver()
    return redirect(url_for("orden_detalle", id_orden=id_orden))


@app.route("/ordenes/<int:id_orden>/prioridad", methods=["POST"])
@rol_requerido(SUPER)
def orden_prioridad(id_orden):
    r = repo.cambiar_prioridad(uid(), id_orden, _int("prioridad"))
    flash(f"Prioridad cambiada a {repo.PRIORIDADES.get(r['Prioridad'], r['Prioridad'])}.", "exito")
    return redirect(url_for("orden_detalle", id_orden=id_orden))


@app.route("/ordenes/<int:id_orden>/intervencion", methods=["GET", "POST"])
@rol_requerido(TEC)
def orden_intervencion(id_orden):
    """El técnico registra su reparación: qué tenía, notas, piezas usadas y si ya se cierra."""
    o, _ = repo.detalle_orden(uid(), id_orden)
    if not o:
        abort(404)
    if o["EstadoOrden"] != "Asignada":
        flash(f"La orden {o['Folio']} está {o['EstadoOrden']}: solo se registran reparaciones en órdenes asignadas.",
              "alerta")
        return redirect(url_for("orden_detalle", id_orden=id_orden))
    previo = {"diagnostico": "", "nota": "", "repuestos": [""] * repo.MAX_REPUESTOS,
              "cantidades": [1] * repo.MAX_REPUESTOS, "cerrar": False}
    if request.method == "POST":
        ids = request.form.getlist("repuesto")[:repo.MAX_REPUESTOS]
        cantidades = request.form.getlist("cantidad")[:repo.MAX_REPUESTOS]
        previo = {"diagnostico": request.form.get("diagnostico", ""), "nota": request.form.get("nota", ""),
                  "repuestos": (ids + [""] * repo.MAX_REPUESTOS)[:repo.MAX_REPUESTOS],
                  "cantidades": (cantidades + [1] * repo.MAX_REPUESTOS)[:repo.MAX_REPUESTOS],
                  "cerrar": request.form.get("cerrar") == "1"}
        piezas, dato_malo = [], False
        for id_rep, cant in zip(ids, cantidades):
            if not id_rep:
                continue
            try:
                piezas.append((int(id_rep), int(cant)))
            except ValueError:                         # alguien cambió el formulario a mano
                dato_malo = True
        if dato_malo or len(request.form.getlist("repuesto")) > repo.MAX_REPUESTOS:
            flash(f"Los repuestos y las cantidades deben ser números (máximo {repo.MAX_REPUESTOS} piezas).", "error")
        else:
            try:
                r = repo.registrar_intervencion(uid(), id_orden, previo["diagnostico"], previo["nota"], piezas,
                                                previo["cerrar"])
                if previo["cerrar"]:
                    flash(f"Reparación guardada y orden {r['Folio']} cerrada. El equipo {r['Equipo']} quedó "
                          f"{r['EstadoEquipo']}.", "exito")
                else:
                    flash("Reparación guardada. Cuando el equipo quede, cierra la orden.", "exito")
                return redirect(url_for("orden_detalle", id_orden=id_orden))
            except ErrorBD as e:
                if e.http == 401:
                    raise
                flash(_mensaje(e), "error")       # se vuelve a mostrar el formulario con lo que escribió
    return render_template("intervencion.html", o=o, previo=previo, max_rep=repo.MAX_REPUESTOS,
                           repuestos=repo.catalogo(uid(), "Repuestos"))


@app.route("/ordenes/<int:id_orden>/cerrar", methods=["POST"])
@rol_requerido(TEC)
def orden_cerrar(id_orden):
    r = repo.cerrar_orden(uid(), id_orden)
    flash(f"Orden {r['Folio']} cerrada. El equipo {r['Equipo']} quedó {r['EstadoEquipo']}.", "exito")
    return redirect(url_for("orden_detalle", id_orden=id_orden))


# ============================================================ equipos y catálogos
@app.route("/equipos", methods=["GET", "POST"])
@rol_requerido(ADMIN, SUPER)
def equipos():
    if request.method == "POST":
        if g.usuario["Rol"] != ADMIN:
            abort(403)
        repo.guardar_equipo(uid(), _int("area"), request.form.get("codigo", "").strip().upper(),
                            request.form.get("nombre", "").strip())
        flash("Equipo guardado.", "exito")
        return redirect(url_for("equipos"))
    area_sel = _int("area")
    todos = repo.catalogo(uid(), "Equipos")
    fallas = {r["Codigo"]: r["TotalFallas"] for r in repo.ranking_equipos(uid(), top=1000)}
    lista = [e for e in todos if not area_sel or e["IdArea"] == area_sel]
    for e in lista:
        e["Fallas"] = fallas.get(e["Codigo"], 0)
    cuenta = {"Cerrado": 0, "En mantenimiento": 0, "Dado de baja": 0}
    for e in lista:
        cuenta[e["Estado"]] = cuenta.get(e["Estado"], 0) + 1
    return render_template("equipos.html", equipos=lista, areas=repo.catalogo(uid(), "Areas"), area_sel=area_sel,
                           cuenta=cuenta)


@app.route("/equipos/<int:id_equipo>/baja", methods=["POST"])
@rol_requerido(ADMIN)
def equipo_baja(id_equipo):
    """Dar de baja o reactivar (el botón cambia según el estado)."""
    e = next((x for x in repo.catalogo(uid(), "Equipos") if x["IdEquipo"] == id_equipo), None)
    if not e:
        abort(404)
    baja = e["Estado"] != "Dado de baja"
    repo.guardar_equipo(uid(), e["IdArea"], e["Codigo"], e["Nombre"], id_equipo=id_equipo, dar_de_baja=baja)
    flash(f"El equipo {e['Codigo']} {'quedó dado de baja' if baja else 'se reactivó'}.", "exito")
    return redirect(url_for("equipos"))


@app.route("/equipos/<int:id_equipo>")
@rol_requerido(ADMIN, SUPER)
def equipo_historial(id_equipo):
    resumen_, ordenes_ = repo.historial_equipo(uid(), id_equipo)
    if not resumen_:
        abort(404)
    return render_template("equipo_historial.html", e=resumen_, ordenes=ordenes_)


@app.route("/areas", methods=["GET", "POST"])
@rol_requerido(ADMIN, SUPER)
def areas():
    if request.method == "POST":
        if g.usuario["Rol"] != ADMIN:
            abort(403)
        nombre = request.form.get("nombre", "").strip()
        if request.form.get("tipo") == "falla":
            repo.guardar_tipo_falla(uid(), nombre)
            flash(f"Tipo de falla «{nombre}» agregado.", "exito")
        else:
            repo.guardar_area(uid(), nombre)
            flash(f"Área «{nombre}» agregada.", "exito")
        return redirect(url_for("areas"))
    equipos_ = repo.catalogo(uid(), "Equipos")
    lista = repo.catalogo(uid(), "Areas")
    for a in lista:
        a["Equipos"] = sum(1 for e in equipos_ if e["IdArea"] == a["IdArea"] and e["Estado"] != "Dado de baja")
    return render_template("areas.html", areas=lista, tipos=repo.catalogo(uid(), "TiposFalla"))


@app.route("/tecnicos", methods=["GET", "POST"])
@rol_requerido(ADMIN, SUPER)
def tecnicos():
    if request.method == "POST":
        if g.usuario["Rol"] != ADMIN:
            abort(403)
        repo.guardar_tecnico(uid(), request.form.get("nombre", "").strip(),
                             request.form.get("correo", "").strip().lower())
        flash("Técnico guardado. Para que pueda entrar, créale su cuenta en Usuarios.", "exito")
        return redirect(url_for("tecnicos"))
    carga = {}                                   # órdenes en reparación de cada técnico
    for o in repo.listar_ordenes(uid(), estado="Asignada"):
        carga[o["Tecnico"]] = carga.get(o["Tecnico"], 0) + 1
    cuentas = {}
    if g.usuario["Rol"] == ADMIN:                # solo el Administrador puede ver las cuentas
        cuentas = {u["IdTecnico"]: u["NombreUsuario"] for u in repo.catalogo(uid(), "Usuarios") if u["IdTecnico"]}
    return render_template("tecnicos.html", tecnicos=repo.catalogo(uid(), "Tecnicos"), carga=carga, cuentas=cuentas)


@app.route("/tecnicos/<int:id_tecnico>/activo", methods=["POST"])
@rol_requerido(ADMIN)
def tecnico_activo(id_tecnico):
    t = next((x for x in repo.catalogo(uid(), "Tecnicos") if x["IdTecnico"] == id_tecnico), None)
    if not t:
        abort(404)
    repo.guardar_tecnico(uid(), t["Nombre"], t["Correo"], id_tecnico=id_tecnico, activo=not t["Activo"])
    flash(f"{t['Nombre']} ahora está {'inactivo' if t['Activo'] else 'activo'}.", "exito")
    return redirect(url_for("tecnicos"))


@app.route("/repuestos", methods=["GET", "POST"])
@rol_requerido(*TODOS)
def repuestos():
    if request.method == "POST":
        accion = request.form.get("accion")
        if g.usuario["Rol"] == TEC or (accion not in ("agregar", "quitar") and g.usuario["Rol"] != ADMIN):
            abort(403)                       # Administrador y Supervisor mueven piezas; dar de alta, solo Administrador
        if accion in ("agregar", "quitar"):
            cantidad = _int("cantidad", 0)
            if cantidad <= 0:
                flash("Escribe cuántas piezas (un número mayor que cero).", "error")
                return redirect(url_for("repuestos"))
            r = repo.ajustar_existencia(uid(), _int("id_repuesto"), cantidad if accion == "agregar" else -cantidad)
            flash(f"Listo: de {r['SKU']} ahora hay {r['Existencia']}.", "exito")
        else:
            repo.guardar_repuesto(uid(), request.form.get("sku", "").strip().upper(),
                                  request.form.get("descripcion", "").strip(), _int("existencia", -1))
            flash("Repuesto guardado.", "exito")
        return redirect(url_for("repuestos"))
    lista = repo.catalogo(uid(), "Repuestos")
    for r in lista:
        r["Bajo"] = r["Existencia"] <= repo.STOCK_BAJO
    return render_template("repuestos.html", repuestos=lista, stock_bajo=repo.STOCK_BAJO)


# ============================================================ reportes y triggers
@app.route("/reportes")
@rol_requerido(ADMIN, SUPER)
def reportes():
    hoy = date.today()
    anio = _int("anio", hoy.year)
    hasta = _fecha("hasta") or hoy
    desde = _fecha("desde") or (hasta - timedelta(days=365))
    if desde > hasta:
        desde, hasta = hasta, desde
    pivot = repo.cierres_por_area_mes(uid(), anio)
    por_area = repo.fallas_por_area(uid(), desde, hasta)
    ranking = repo.ranking_equipos(uid(), desde, hasta, top=10)
    recurrentes = repo.fallas_recurrentes(uid())
    # Cada área conserva su color en todas las gráficas (se reparte por orden alfabético)
    colores = {a["Nombre"]: COLORES_AREAS[n] if n < len(COLORES_AREAS) else "#99a1af"
               for n, a in enumerate(repo.catalogo(uid(), "Areas"))}
    con_fallas = [a for a in por_area if a["TotalFallas"]]
    graficas = {
        "areas": {"etiquetas": [a["Area"] for a in con_fallas],
                  "valores": [a["TotalFallas"] for a in con_fallas],
                  "colores": [colores.get(a["Area"], "#99a1af") for a in con_fallas]},
        "meses": {"etiquetas": [m[:3] for m in MESES], "valores": [sum(f[m] for f in pivot) for m in MESES]},
        "ranking": {"etiquetas": [r["Codigo"] for r in ranking], "valores": [r["TotalFallas"] for r in ranking]},
        "recurrentes": {"etiquetas": [f"{r['Codigo']} · {r['TipoFalla']}" for r in recurrentes],
                        "valores": [r["Repeticiones"] for r in recurrentes]},
    }
    return render_template(
        "reportes.html", anio=anio, anios=list(range(hoy.year, hoy.year - 4, -1)), desde=desde, hasta=hasta,
        meses=MESES, pivot=pivot, por_area=por_area, ranking=ranking, recurrentes=recurrentes, graficas=graficas,
        id_por_codigo={e["Codigo"]: e["IdEquipo"] for e in repo.catalogo(uid(), "Equipos")})


COLUMNAS_TRIGGERS = [   # (entidad para sp_Auditoria_Consultar, título, trigger, color)
    ("Ordenes", "Órdenes", "trg_Ordenes_Auditoria", "azul"),
    ("Intervenciones", "Reparaciones", "trg_Intervenciones_Auditoria", "naranja"),
    ("Repuestos", "Repuestos", "trg_Repuestos_Auditoria", "cian"),
]


@app.route("/triggers")
@rol_requerido(ADMIN)
def triggers():
    """Una columna por trigger de auditoría con lo último que guardó (sale de las tablas Auditoria...)."""
    columnas = [{"titulo": titulo, "origen": trigger, "color": color, "registros": repo.auditoria(uid(), entidad)}
                for entidad, titulo, trigger, color in COLUMNAS_TRIGGERS]
    return render_template("triggers.html", columnas=columnas)


@app.route("/auditoria")
def auditoria_anterior():
    """Dirección de la versión anterior."""
    return redirect(url_for("triggers"))


# ============================================================ ver tablas (solo Administrador, solo lectura)
def _url_datos(args, quitar=(), **cambios):
    """La misma consulta con algún parámetro cambiado o quitado (filtros, orden y páginas)."""
    nuevos = {k: v for k, v in args.items() if k not in quitar and v != ""}
    nuevos.update({k: v for k, v in cambios.items() if v is not None})
    return url_for("datos", **nuevos)


@app.route("/datos")
@rol_requerido(ADMIN)
def datos():
    """Todas las tablas de la base en una pantalla: se elige, se busca, se filtra y se ordena con clics."""
    try:
        tablas = explorador.catalogo()
        grupos = explorador.grupos(tablas)
    except explorador.ErrorDatos as e:
        return render_template("datos.html", error=e, grupos=[], tabla=None, resultado=None)
    nombre = request.args.get("t")
    if not nombre:
        return redirect(url_for("datos", t="Ordenes"))       # abre directo la tabla de órdenes
    tabla = tablas.get(nombre)
    if not tabla:
        abort(404)
    args = request.args.to_dict()
    try:
        resultado = explorador.consultar(tabla, request.args)
    except explorador.ErrorDatos as e:
        return render_template("datos.html", error=e, grupos=grupos, tabla=tabla, resultado=None, args=args,
                               controles=[], url=_url_datos), 400 if e.origen == "pagina" else 200
    return render_template("datos.html", error=None, grupos=grupos, tabla=tabla, resultado=resultado, args=args,
                           controles=explorador.controles(tabla), url=_url_datos)


# ============================================================ usuarios y entrar a la cuenta de un empleado
@app.route("/usuarios", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def usuarios():
    if request.method == "POST":
        password = request.form.get("password", "")
        if len(password) < 8:
            flash("La contraseña debe tener al menos 8 caracteres.", "error")
            return redirect(url_for("usuarios") + "#nuevo")
        rol, id_tec = request.form.get("rol", ""), _int("tecnico")
        nombre = request.form.get("usuario", "").strip().lower()
        if rol == TEC:
            if not id_tec:
                flash("Elige el técnico al que pertenece la cuenta.", "error")
                return redirect(url_for("usuarios") + "#nuevo")
            nombre = repo.id_acceso_tecnico(id_tec)           # los técnicos entran con su ID
        elif not nombre:
            flash("Escribe el nombre de usuario.", "error")
            return redirect(url_for("usuarios") + "#nuevo")
        repo.guardar_usuario(uid(), nombre, rol, password_hash=generate_password_hash(password),  # el hash lo hace Flask
                             id_tecnico=id_tec if rol == TEC else None)
        flash(f"Cuenta creada. Entra con: {nombre}", "exito")
        return redirect(url_for("usuarios"))
    lista = repo.catalogo(uid(), "Usuarios")
    con_cuenta = {u["IdTecnico"] for u in lista if u["IdTecnico"]}
    sin_cuenta = [t for t in repo.catalogo(uid(), "Tecnicos", solo_activos=True) if t["IdTecnico"] not in con_cuenta]
    return render_template("usuarios.html", usuarios=lista, tecnicos_sin_cuenta=sin_cuenta)


@app.route("/usuarios/<int:id_objetivo>/activo", methods=["POST"])
@rol_requerido(ADMIN)
def usuario_activo(id_objetivo):
    u = next((x for x in repo.catalogo(uid(), "Usuarios") if x["IdUsuario"] == id_objetivo), None)
    if not u:
        abort(404)
    repo.guardar_usuario(uid(), u["NombreUsuario"], u["Rol"], id_tecnico=u["IdTecnico"],
                         activo=not u["Activo"], id_objetivo=id_objetivo)
    flash(f"La cuenta {u['NombreUsuario']} quedó {'desactivada' if u['Activo'] else 'activa'}.", "exito")
    return redirect(url_for("usuarios"))


@app.route("/usuarios/<int:id_objetivo>/entrar", methods=["POST"])
@rol_requerido(ADMIN)
def cuenta_entrar(id_objetivo):
    """El Administrador entra a la cuenta de un Supervisor o Técnico para ayudarlo. La base valida y lo registra."""
    u = repo.acceso_iniciar(uid(), id_objetivo)          # ErrorBD si no se permite
    if not u:
        abort(404)
    session["admin_original"] = dict(g.usuario)
    session["acceso_cuenta"] = u["IdAcceso"]
    session["usuario"] = _datos_sesion(u)
    session["ultima_actividad"] = time.time()
    flash(f"Entraste a la cuenta de {session['usuario']['Nombre']}. Para salir usa «Volver a mi cuenta».", "alerta")
    return redirect(url_for("inicio"))


def _cerrar_acceso_cuenta():
    """Guarda en la base la hora de salida (si el Administrador estaba dentro de otra cuenta)."""
    admin, id_acceso = session.get("admin_original"), session.get("acceso_cuenta")
    if not admin or not id_acceso:
        return None
    try:
        return repo.acceso_terminar(admin["IdUsuario"], id_acceso)
    except ErrorBD:
        return None


@app.route("/cuentas/volver", methods=["POST"])
def cuenta_volver():
    """Regresa a la cuenta del Administrador."""
    admin = session.get("admin_original")
    if not g.usuario or not admin:
        return redirect(url_for("inicio"))
    nombre = g.usuario["Nombre"]
    resumen_ = _cerrar_acceso_cuenta()
    session.pop("admin_original", None)
    session.pop("acceso_cuenta", None)
    session["usuario"] = admin
    minutos = f" Estuviste {resumen_['Minutos']} minuto(s)." if resumen_ else ""
    flash(f"Saliste de la cuenta de {nombre} y regresaste a la tuya.{minutos}", "exito")
    return redirect(url_for("usuarios"))


if __name__ == "__main__":
    # Local:              python app.py                     -> solo esta computadora
    # Para otros equipos:  $env:HOST="0.0.0.0"; python app.py  -> (modo depuración apagado)
    host = os.getenv("HOST", "127.0.0.1")
    local = host in ("127.0.0.1", "localhost")
    app.run(host=host, port=int(os.getenv("PORT", "5000")), debug=local)
