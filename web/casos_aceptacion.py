"""
casos_aceptacion.py — Corre los casos de aceptación USANDO LA PÁGINA, igual que lo haría una persona
con el navegador (inicia sesión, llena formularios y da clic en Guardar).

  CASO 1  Concurrencia: Ana y Bruno guardan AL MISMO TIEMPO una reparación que usa 2 rodamientos
          ROD-6204 y solo hay 3. Una se confirma, la otra se revierte y queda 1 pieza.
  CASO 2  Operación completa: el supervisor reporta una falla y la asigna a Carla, Carla la repara
          y la cierra. Antes, cuentas sin permiso intentan hacerlo y no pueden.
  CASO 3  Cifrado: el texto de la reparación solo lo leen Supervisor y el Técnico de la orden;
          el Administrador y otro técnico no, y en la base está guardado cifrado.

Cómo correrlo:
  1) En una ventana:  python app.py        (la página encendida)
  2) En otra ventana: python casos_aceptacion.py
     (si la página está en otra dirección: python casos_aceptacion.py http://127.0.0.1:5000)

Solo usa la librería estándar de Python. Deja en la base las órdenes que crea; para empezar de cero
vuelve a correr MantenimientoIndustrial.sql.
"""
import os
import re
import sys
import threading
import time
from html import unescape
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, build_opener

PAGINA = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")
CLAVE = os.getenv("MTTO_CLAVE", "Mtto#2025")   # en el servidor de AWS: la WEB_PASSWORD del .env
resultado_final = []


# ================================================================ un "navegador" sencillo
class Navegador:
    """Cada uno guarda su propia cookie de sesión, como dos navegadores distintos."""

    def __init__(self, usuario):
        self.usuario = usuario
        self.abrir = build_opener(HTTPCookieProcessor(CookieJar())).open
        r = self.post("/login", {"usuario": usuario, "password": CLAVE})
        if "/login" in r["url"]:
            raise SystemExit(f"No se pudo iniciar sesión como {usuario}: {r['avisos']}")

    def _pedir(self, ruta, datos=None):
        cuerpo = urlencode(datos, doseq=True).encode() if datos is not None else None
        try:
            with self.abrir(PAGINA + ruta, data=cuerpo, timeout=60) as r:
                codigo, url, html = r.status, r.geturl(), r.read().decode("utf-8")
        except HTTPError as e:                       # 403, 404, ... también traen página
            codigo, url, html = e.code, PAGINA + ruta, e.read().decode("utf-8")
        return {"codigo": codigo, "url": url, "html": html, "avisos": avisos(html)}

    def get(self, ruta):
        return self._pedir(ruta)

    def post(self, ruta, datos):
        return self._pedir(ruta, datos)


def avisos(html):
    """Los mensajes verdes/rojos que muestra la página (y el texto de las páginas de error)."""
    textos = re.findall(r'class="aviso color-\w+"[^>]*>\s*<i[^>]*></i>\s*<div>(.*?)</div>', html, re.S)
    if not textos:
        m = re.search(r'<div class="tarjeta borde">\s*<h2>(.*?)</h2>\s*<p>(.*?)</p>', html, re.S)
        if m:
            textos = [m.group(1) + ": " + m.group(2)]
    return " | ".join(unescape(re.sub(r"<[^>]+>", "", t)).strip() for t in textos)


def titulo(texto):
    print("\n" + "=" * 78 + "\n" + texto + "\n" + "=" * 78)


def paso(texto):
    print("  • " + texto)


def en_ssms(*consultas):
    print("  Para verlo en SQL (SSMS):")
    for c in consultas:
        print("      " + c)


def errores(admin, texto):
    """¿Aparece 'texto' en la tabla ErroresLog? (pantalla Ver tablas del Administrador)"""
    return texto in admin.get("/datos?t=ErroresLog&o=IdError&dir=desc&n=100")["html"]


def revisar(nombre, ok, detalle=""):
    resultado_final.append((nombre, ok))
    print(f"  {'✔ CUMPLE' if ok else '✘ NO CUMPLE'}: {nombre}" + (f"  ({detalle})" if detalle else ""))


def existencia(admin, sku):
    """Lee la pantalla Repuestos del Administrador: (IdRepuesto, cuántas hay)."""
    html = admin.get("/repuestos")["html"]
    fila = re.search(r"<tr>\s*<td><strong>" + re.escape(sku) + r"</strong></td>(.*?)</tr>", html, re.S)
    hay = int(re.search(r'<td class="num[^"]*">(\d+)</td>', fila.group(1)).group(1))
    id_rep = int(re.search(r'name="id_repuesto" value="(\d+)"', fila.group(1)).group(1))
    return id_rep, hay


def estado_orden(supervisor, id_orden):
    html = supervisor.get(f"/ordenes/{id_orden}")["html"]
    m = re.search(r'<div class="etiquetas-orden">.*?<span class="etiqueta [^"]*">([^<]+)</span>\s*</div>', html, re.S)
    return m.group(1) if m else "?"


def opcion(html, select, texto):
    """value de la opción de un <select> cuyo texto contiene 'texto'."""
    bloque = re.search(r'<select[^>]*name="' + select + r'"[^>]*>(.*?)</select>', html, re.S).group(1)
    for valor, etiqueta in re.findall(r'<option value="([^"]*)"[^>]*>(.*?)</option>', bloque, re.S):
        if texto.lower() in unescape(etiqueta).lower():
            return valor
    raise SystemExit(f"No encontré «{texto}» en la lista {select}.")


def orden_de(tecnico, supervisor, nombre_tecnico, codigo_equipo, descripcion):
    """Una orden Asignada al técnico que hable de rodamientos; si ya no hay, el supervisor la crea y la asigna."""
    for id_orden in re.findall(r'href="/ordenes/(\d+)/intervencion"', tecnico.get("/ordenes")["html"]):
        if "rodamientos" in tecnico.get(f"/ordenes/{id_orden}")["html"].lower():
            return int(id_orden)
    forma = supervisor.get("/ordenes/nueva")["html"]
    r = supervisor.post("/ordenes/nueva", {"equipo": opcion(forma, "equipo", codigo_equipo),
                                           "tipo_falla": opcion(forma, "tipo_falla", "Mecánica"),
                                           "descripcion": descripcion, "prioridad": "2"})
    id_orden = int(r["url"].rstrip("/").rsplit("/", 1)[-1])
    supervisor.post(f"/ordenes/{id_orden}/asignar",
                    {"tecnico": opcion(r["html"], "tecnico", nombre_tecnico)})
    paso(f"Preparación: el supervisor creó la orden {id_orden} y se la asignó a {nombre_tecnico}.")
    return id_orden


# ================================================================ CASO 1
def caso_concurrencia(admin, supervisor):
    titulo("CASO 1 · Dos técnicos piden 2 piezas cada uno y solo hay 3")
    ana, bruno = Navegador("1001"), Navegador("1002")
    paso("Ana (1001) y Bruno (1002) iniciaron sesión, cada uno en su propio «navegador».")

    id_rod, hay = existencia(admin, "ROD-6204")
    if hay != 3:
        accion = "agregar" if hay < 3 else "quitar"
        admin.post("/repuestos", {"accion": accion, "id_repuesto": id_rod, "cantidad": abs(3 - hay)})
        paso(f"Preparación: el administrador dejó ROD-6204 en 3 piezas (había {hay}).")
        id_rod, hay = existencia(admin, "ROD-6204")
    paso(f"En almacén hay {hay} rodamientos ROD-6204.")

    orden_ana = orden_de(ana, supervisor, "Ana Torres", "ENS-001", "Caso de aceptación: cambiar rodamientos de la banda")
    orden_bruno = orden_de(bruno, supervisor, "Bruno Díaz", "ENS-002",
                           "Caso de aceptación: cambiar rodamientos de la atornilladora")
    paso(f"Orden de Ana: {orden_ana}.  Orden de Bruno: {orden_bruno}.  Los dos van a usar 2 rodamientos.")

    salida = {}
    arranque = threading.Barrier(2)

    def guardar(navegador, quien, id_orden):
        datos = {"diagnostico": f"Rodamientos dañados (caso de aceptación, {quien})", "nota": "",
                 "repuesto": [str(id_rod), "", ""], "cantidad": ["2", "1", "1"], "cerrar": "1"}
        arranque.wait()                                   # los dos dan clic en «Guardar» al mismo tiempo
        inicio = time.perf_counter()
        r = navegador.post(f"/ordenes/{id_orden}/intervencion", datos)
        salida[quien] = (r, time.perf_counter() - inicio)

    hilos = [threading.Thread(target=guardar, args=(ana, "Ana", orden_ana)),
             threading.Thread(target=guardar, args=(bruno, "Bruno", orden_bruno))]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()

    ganador = None
    for quien in ("Ana", "Bruno"):
        r, segundos = salida[quien]
        bien = "cerrada" in r["avisos"]
        ganador = quien if bien else ganador
        paso(f"{quien} dio clic en Guardar → {'SE CONFIRMÓ' if bien else 'SE REVIRTIÓ'} en {segundos:.2f} s: {r['avisos']}")

    _, quedan = existencia(admin, "ROD-6204")
    estados = {"Ana": estado_orden(supervisor, orden_ana), "Bruno": estado_orden(supervisor, orden_bruno)}
    paso(f"Estado de las órdenes: Ana → {estados['Ana']}, Bruno → {estados['Bruno']}.  ROD-6204 quedó en {quedan}.")
    triggers = admin.get("/triggers")["html"]
    revisar("Una operación se confirma", sorted(estados.values()) == ["Asignada", "Cerrada"], f"ganó {ganador}")
    revisar("La otra se revierte completa (sin reparación ni descuento)",
            errores(admin, "Existencia insuficiente") and sorted(estados.values()) == ["Asignada", "Cerrada"],
            "su error quedó en ErroresLog después del ROLLBACK")
    revisar("Queda una pieza", quedan == 1, f"ROD-6204 = {quedan}")
    revisar("El trigger de repuestos lo auditó", "ahora hay 1" in triggers, "Triggers → Repuestos: «Había 3, ahora hay 1»")
    en_ssms("SELECT TOP 3 Fecha, SKU, ExistenciaAnterior, ExistenciaNueva, UsuarioApp FROM AuditoriaRepuestos ORDER BY IdAuditoria DESC;",
            "SELECT TOP 3 Fecha, UsuarioApp, Procedimiento, Mensaje FROM ErroresLog ORDER BY IdError DESC;")


# ================================================================ CASO 2
def caso_operacion_completa(admin, supervisor):
    titulo("CASO 2 · Operación completa desde la página y cuentas sin permiso")
    bruno, carla = Navegador("1002"), Navegador("1003")

    html = supervisor.get("/equipos")["html"]
    filas = re.findall(r"<tr>\s*<td><strong>([^<]+)</strong></td>(.*?)</tr>", html, re.S)
    codigo, fila = next((c, f) for c, f in filas if ">Cerrado<" in f)
    id_equipo = re.search(r'href="/equipos/(\d+)"', fila).group(1)
    id_filtro, filtros_antes = existencia(admin, "FIL-AIRE")

    forma = supervisor.get("/ordenes/nueva")["html"]
    r = supervisor.post("/ordenes/nueva", {"equipo": id_equipo, "tipo_falla": opcion(forma, "tipo_falla", "Neumática"),
                                           "descripcion": "Caso de aceptación: el equipo pierde presión de aire",
                                           "prioridad": "2"})
    id_orden = int(r["url"].rstrip("/").rsplit("/", 1)[-1])
    paso(f"1) Supervisor → Reportar falla en {codigo}: {r['avisos']}")
    estado_equipo = re.search(r'<span>Estado</span><p class="arriba-chico"><span class="etiqueta [^"]*">([^<]+)<',
                              supervisor.get(f"/equipos/{id_equipo}")["html"]).group(1)
    paso(f"   El trigger cambió el equipo {codigo} a «{estado_equipo}».")

    r_admin = admin.post(f"/ordenes/{id_orden}/asignar", {"tecnico": "3"})
    r_bruno = bruno.post(f"/ordenes/{id_orden}/asignar", {"tecnico": "2"})
    paso(f"   Sin permiso: el Administrador intenta asignarla → {r_admin['codigo']} {r_admin['avisos']}")
    paso(f"   Sin permiso: el técnico Bruno intenta asignársela → {r_bruno['codigo']} {r_bruno['avisos']}")

    r = supervisor.post(f"/ordenes/{id_orden}/asignar",
                        {"tecnico": opcion(supervisor.get(f"/ordenes/{id_orden}")["html"], "tecnico", "Carla")})
    paso(f"2) Supervisor → Asignar a Carla: {r['avisos']}")

    r_bruno2 = bruno.post(f"/ordenes/{id_orden}/intervencion",
                          {"diagnostico": "Intento de otro técnico", "repuesto": [str(id_filtro)], "cantidad": ["1"],
                           "cerrar": "1"})
    paso(f"   Sin permiso: Bruno intenta registrar la reparación y cerrar la orden de Carla → {r_bruno2['avisos']}")
    sigue = estado_orden(supervisor, id_orden)

    r = carla.post(f"/ordenes/{id_orden}/intervencion",
                   {"diagnostico": "Manguera de aire rota y filtro tapado", "nota": "Revisar la presión en 15 días",
                    "repuesto": [str(id_filtro), "", ""], "cantidad": ["1", "1", "1"], "cerrar": "1"})
    paso(f"3) Carla (1003) → Registrar reparación con 1 filtro y «Ya quedó»: {r['avisos']}")

    final = estado_orden(supervisor, id_orden)
    _, filtros_despues = existencia(admin, "FIL-AIRE")
    triggers = admin.get("/triggers")["html"]
    revisar("La orden pasó por Abierta → Asignada → Cerrada", final == "Cerrada", f"quedó {final}")
    revisar("El equipo regresó a Cerrado (trigger)", "quedó Cerrado" in r["avisos"], codigo)
    revisar("Se descontó la pieza usada", filtros_despues == filtros_antes - 1,
            f"FIL-AIRE {filtros_antes} → {filtros_despues}")
    folio = re.search(r"orden (\d{10})", r["avisos"]).group(1) if re.search(r"orden (\d{10})", r["avisos"]) else ""
    revisar("Los triggers lo guardaron", f"Orden {folio}" in triggers and "Asignada → Cerrada" in triggers
            and f"ahora hay {filtros_despues}" in triggers, "Triggers → Órdenes, Reparaciones y Repuestos")
    revisar("Cuentas sin permiso no pudieron hacerlo",
            r_admin["codigo"] == 403 and r_bruno["codigo"] == 403 and "Permiso denegado" in r_bruno2["avisos"]
            and sigue == "Asignada" and errores(admin, "Permiso denegado"),
            "Administrador y Bruno rechazados; la orden siguió Asignada")
    en_ssms(f"SELECT Fecha, Operacion, EstadoAnterior, EstadoNuevo, UsuarioApp FROM AuditoriaOrdenes WHERE Folio = {folio or '<folio>'};",
            "SELECT TOP 3 Fecha, UsuarioApp, Procedimiento, Mensaje FROM ErroresLog ORDER BY IdError DESC;")
    return id_orden


# ================================================================ CASO 3
def caso_cifrado(admin, supervisor, id_orden):
    titulo("CASO 3 · Solo los roles autorizados leen el texto cifrado")
    carla, bruno = Navegador("1003"), Navegador("1002")
    texto = "Manguera de aire rota y filtro tapado"
    lecturas = {
        "Supervisor": supervisor.get(f"/ordenes/{id_orden}"),
        "Técnico de la orden (Carla)": carla.get(f"/ordenes/{id_orden}"),
        "Otro técnico (Bruno)": bruno.get(f"/ordenes/{id_orden}"),
        "Administrador": admin.get(f"/ordenes/{id_orden}"),
    }
    for quien, r in lecturas.items():
        lee = texto in r["html"]
        paso(f"{quien}: {'LEE el texto: «' + texto + '»' if lee else 'NO puede → ' + str(r['codigo']) + ' ' + r['avisos']}")
    tabla = admin.get("/datos?t=NotasIntervencion&n=100")["html"]
    vista = admin.get("/datos?t=vIntervencionesCompleta&n=100")["html"]
    paso("En «Ver tablas» → NotasIntervencion, Diagnóstico y Notas aparecen como «Cifrado» (bytes AES-256).")
    paso("En «Ver tablas» → vIntervencionesCompleta salen vacíos: esa cuenta no puede abrir la llave.")
    revisar("Supervisor y técnico de la orden recuperan el texto",
            texto in lecturas["Supervisor"]["html"] and texto in lecturas["Técnico de la orden (Carla)"]["html"])
    revisar("Administrador y otro técnico no", lecturas["Administrador"]["codigo"] == 403
            and lecturas["Otro técnico (Bruno)"]["codigo"] == 403)
    revisar("En la base el texto está cifrado", texto not in tabla and "Cifrado" in tabla and texto not in vista)
    en_ssms("SELECT TOP 3 IdIntervencion, Diagnostico FROM NotasIntervencion ORDER BY IdIntervencion DESC;   -- bytes",
            "Parte 10, prueba 9 del script: usr_supervisor lee el texto y usr_admin no puede abrir la llave.")


if __name__ == "__main__":
    print(f"Página: {PAGINA}")
    try:
        admin, supervisor = Navegador("admin"), Navegador("supervisor")
    except OSError as e:
        raise SystemExit(f"No contesta la página en {PAGINA}. ¿Está corriendo python app.py?  ({e})")
    caso_concurrencia(admin, supervisor)
    orden = caso_operacion_completa(admin, supervisor)
    caso_cifrado(admin, supervisor, orden)
    titulo(f"RESULTADO: {sum(ok for _, ok in resultado_final)} de {len(resultado_final)} puntos cumplen")
