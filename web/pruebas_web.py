"""
pruebas_web.py — Prueba la página y trata de ROMPERLA, contra tu SQL Server real.

Ejecutar (con el venv activo y la base ya creada con MantenimientoIndustrial.sql):
    python pruebas_web.py

No abre el navegador: usa el "cliente de pruebas" de Flask, que hace las mismas peticiones
que haría un navegador (o alguien tratando de hacer trampa).
Deja en la base 2 órdenes de prueba y 1 cuenta de técnico nueva; para dejarla limpia,
vuelve a correr el script SQL. Al final imprime cuántas salieron OK.
"""
import re
import sys
import time
from html import unescape

from app import _intentos, _registros, app
import repositorio as repo

CLAVE = "Mtto#2025"                         # contraseña de los usuarios de prueba
ADMIN, SUPERVISOR = "admin", "supervisor"
ANA, BRUNO, CARLA = repo.id_acceso_tecnico(1), repo.id_acceso_tecnico(2), repo.id_acceso_tecnico(3)

resultados = []


def anotar(cod, desc, ok, detalle=""):
    resultados.append((cod, desc, "OK" if ok else "FALLÓ", detalle))
    print(f"{cod}  {'OK   ' if ok else 'FALLÓ'}  {desc}  {('-> ' + str(detalle)) if detalle else ''}")


def entrar(c, usuario, clave=CLAVE):
    c.get("/logout")
    return c.post("/login", data={"usuario": usuario, "password": clave})


def mensajes(resp):
    """Los avisos verdes/rojos que muestra la página."""
    html = resp.get_data(as_text=True)
    return " | ".join(unescape(re.sub(r"<[^>]+>", "", m)).strip()
                      for m in re.findall(r'class="aviso color-\w+"[^>]*>\s*<i[^>]*></i>\s*<div>(.*?)</div>', html, re.S))


def uid(usuario):
    return repo.obtener_usuario_login(usuario)["IdUsuario"]


c = app.test_client()
print("=" * 78)
print("PRUEBAS DE LA PÁGINA (y para intentar romperla)")
print("=" * 78)

# ---------------------------------------------------------------- acceso y sesión
r = c.get("/ordenes")
anotar("W01", "Entrar a una página privada sin iniciar sesión", r.status_code == 302 and "/login" in r.location,
       f"{r.status_code} -> {r.location}")
r = c.post("/login", data={"usuario": "' OR '1'='1", "password": "' OR '1'='1"})
anotar("W02", "Inyección SQL en el inicio de sesión", r.status_code == 401, f"HTTP {r.status_code}")
r = c.post("/login", data={"usuario": "admin'--", "password": "x"})
anotar("W03", "Inyección SQL con comentario (admin'--)", r.status_code == 401, f"HTTP {r.status_code}")
codigos = [c.post("/login", data={"usuario": "intruso_prueba", "password": f"mala{i}"}).status_code for i in range(6)]
anotar("W04", "Fuerza bruta: 6 contraseñas seguidas", codigos[-1] == 429, f"respuestas {codigos}")
_intentos.clear()
r = entrar(c, SUPERVISOR)
anotar("W05", "Inicio de sesión correcto (supervisor)", r.status_code == 302, f"HTTP {r.status_code}")
r = c.get("/ordenes")
anotar("W06", "Las páginas privadas no se guardan en el navegador (no-store)",
       "no-store" in r.headers.get("Cache-Control", ""), r.headers.get("Cache-Control", ""))
anotar("W07", "La página no se puede meter dentro de otro sitio (clickjacking)",
       r.headers.get("X-Frame-Options") == "DENY", r.headers.get("X-Frame-Options", ""))
c.get("/logout")
r = c.get("/ordenes")
anotar("W08", "Botón Atrás después de cerrar sesión", r.status_code == 302 and "/login" in r.location,
       "regresa al inicio de sesión")
r = entrar(c, ANA)
anotar("W09", f"El técnico inicia sesión con su ID ({ANA})", r.status_code == 302, f"HTTP {r.status_code}")
c.get("/logout")
r = c.post("/login?next=//sitio-malicioso.com", data={"usuario": SUPERVISOR, "password": CLAVE})
anotar("W10", "Mandar a otro sitio después de iniciar sesión", r.location in ("/", "http://localhost/"),
       f"redirige a {r.location}")

# ---------------------------------------------------------------- crear cuenta (sin administrador)
c.get("/logout")
html = c.get("/login").get_data(as_text=True)
marca = str(int(time.time()))
correo = f"prueba{marca}@planta.mx"
letras = "".join(chr(97 + int(d)) for d in marca[-6:])      # el nombre no puede llevar números
r = c.post("/registro", data={"nombre": f"Técnico de Prueba {letras}", "correo": correo, "password": "Prueba#2025",
                              "password2": "Prueba#2025", "rol": "Administrador"})    # «rol» metido a mano: se ignora
m = re.search(r'id="id-nuevo">(\d+)<', r.get_data(as_text=True))
nuevo = m.group(1) if m else None
anotar("W11", "«Crear cuenta» está abajo del inicio de sesión y crea la cuenta con su ID",
       'href="/registro"' in html and bool(nuevo), f"ID nuevo: {nuevo}")
rol_nuevo = repo.obtener_usuario_login(nuevo)["Rol"] if nuevo else None
r = entrar(c, nuevo, "Prueba#2025") if nuevo else None
anotar("W12", "Aunque mande rol=Administrador a mano, la cuenta nueva es de Técnico",
       rol_nuevo == "Tecnico" and r is not None and r.status_code == 302 and c.get("/usuarios").status_code == 403,
       f"rol en la base: {rol_nuevo}")
c.get("/logout")
r = c.post("/registro", data={"nombre": "Otra Persona", "correo": f"otra{marca}@planta.mx",
                              "password": "Prueba#2025", "password2": "Diferente#2025"})
anotar("W13", "Crear cuenta con contraseñas distintas", r.status_code == 422 and "no son iguales" in mensajes(r),
       mensajes(r))
r = c.post("/registro", data={"nombre": "Otra Persona", "correo": f"otra{marca}@planta.mx",
                              "password": "corta", "password2": "corta"})
anotar("W14", "Crear cuenta con contraseña de 5 letras", "al menos 8" in mensajes(r), mensajes(r))
r = c.post("/registro", data={"nombre": "Copia", "correo": correo, "password": "Prueba#2025",
                              "password2": "Prueba#2025"})
anotar("W15", "Crear cuenta con un correo que ya existe", "ya está registrado" in mensajes(r), mensajes(r))
r = c.post("/registro", data={"nombre": "Sin Arroba", "correo": "correo-sin-arroba", "password": "Prueba#2025",
                              "password2": "Prueba#2025"})
anotar("W16", "Crear cuenta con un correo inválido (la base lo revisa)", "no es válido" in mensajes(r), mensajes(r))
r = c.post("/registro", data={"nombre": f"<script>alert('{letras}')</script>", "correo": f"xss{marca}@planta.mx",
                              "password": "Prueba#2025", "password2": "Prueba#2025"})
html = r.get_data(as_text=True)
anotar("W17", "Código JavaScript como nombre al crear cuenta (XSS)",
       "<script>alert(" not in html and "&lt;script&gt;" in html, "se muestra como texto")
_registros.clear()
codigos = [c.post("/registro", data={"nombre": "Spam", "correo": "x", "password": "1", "password2": "1"}).status_code
           for _ in range(11)]
anotar("W18", "Crear cuentas sin parar desde la misma computadora", codigos[-1] == 429, f"la 11.ª -> {codigos[-1]}")
_registros.clear()

# ---------------------------------------------------------------- datos para las demás pruebas
sup = uid(SUPERVISOR)
asignadas = repo.listar_ordenes(sup, estado="Asignada")
de_ana = next((o for o in asignadas if o["Tecnico"] == "Ana Torres"), None)
if not de_ana:
    print("\n*** No hay órdenes Asignadas a Ana Torres: vuelve a correr el script SQL. ***\n")
    sys.exit(1)
oid = de_ana["IdOrden"]


def reparaciones(id_orden):
    return len(repo.detalle_orden(sup, id_orden)[1])


# ---------------------------------------------------------------- permisos por rol (cambiar la dirección)
entrar(c, BRUNO)
r = c.get(f"/ordenes/{oid}")
anotar("W19", "Técnico abre una orden ajena escribiendo la dirección", r.status_code == 403, f"HTTP {r.status_code}")
antes = reparaciones(oid)
r = c.post(f"/ordenes/{oid}/intervencion", data={"diagnostico": "intruso", "cerrar": "1"})
anotar("W20", "Técnico registra y cierra una orden ajena (envío directo)", reparaciones(oid) == antes,
       "no se guardó nada")
bloqueos = {u: c.get(u).status_code for u in ("/usuarios", "/triggers", "/reportes", "/equipos", "/datos", "/resumen")}
anotar("W21", "Técnico entra a páginas de Administrador o Supervisor", all(v == 403 for v in bloqueos.values()),
       ", ".join(f"{k} {v}" for k, v in bloqueos.items()))
r = c.post("/usuarios", data={"usuario": "hacker", "password": "Hacker#12345", "rol": "Administrador"})
anotar("W22", "Técnico se crea una cuenta de administrador (envío directo)", r.status_code == 403, f"HTTP {r.status_code}")
entrar(c, ADMIN)
r = c.get(f"/ordenes/{oid}")
anotar("W23", "Administrador intenta leer las notas cifradas de una orden", r.status_code == 403, f"HTTP {r.status_code}")
r = c.post(f"/ordenes/{oid}/asignar", data={"tecnico": "2"})
anotar("W24", "Administrador intenta asignar técnicos", r.status_code == 403, f"HTTP {r.status_code}")
entrar(c, SUPERVISOR)
r = c.post("/equipos", data={"area": "1", "codigo": "HACK-01", "nombre": "x"})
anotar("W25", "Supervisor intenta dar de alta un equipo (solo Administrador)", r.status_code == 403, f"HTTP {r.status_code}")

# ---------------------------------------------------------------- formularios cambiados a mano (Ana, su orden)
entrar(c, ANA)
url = f"/ordenes/{oid}/intervencion"
rod = next(x for x in repo.catalogo(sup, "Repuestos") if x["SKU"] == "ROD-6204")
r = c.post(url, data={"diagnostico": "x", "repuesto": [str(rod["IdRepuesto"])], "cantidad": ["-5"], "cerrar": "1"})
sigue = repo.detalle_orden(sup, oid)[0]["EstadoOrden"]
anotar("W26", "Cantidad negativa enviada a mano", sigue == "Asignada", mensajes(r) + f" | la orden sigue {sigue}")
r = c.post(url, data={"diagnostico": "x", "repuesto": ["1", "2", "3", "4"], "cantidad": ["1", "1", "1", "1"]})
anotar("W27", "Más de 3 repuestos enviados a mano", "máximo 3" in mensajes(r).lower(), mensajes(r))
r = c.post(url, data={"diagnostico": "x", "repuesto": ["999999"], "cantidad": ["1"]})
anotar("W28", "Repuesto que no existe enviado a mano", "no existe" in mensajes(r), mensajes(r))
r = c.post(url, data={"diagnostico": "x", "repuesto": ["abc"], "cantidad": ["1"]})
anotar("W29", "Texto en lugar de número (repuesto='abc')", "números" in mensajes(r), mensajes(r))
r = c.post(url, data={"diagnostico": "   ", "cerrar": "1"})
anotar("W30", "Diagnóstico de puros espacios", "obligatorio" in mensajes(r), mensajes(r))
antes = reparaciones(oid)
r = c.post(url, data={"diagnostico": "Se cambiaron rodamientos", "repuesto": [str(rod["IdRepuesto"])],
                      "cantidad": [str(rod["Existencia"] + 5)], "cerrar": "1"})
rod_despues = next(x for x in repo.catalogo(sup, "Repuestos") if x["SKU"] == "ROD-6204")["Existencia"]
anotar("W31", "Pedir más piezas de las que hay: se revierte TODO (Req. 2)",
       "Existencia insuficiente" in mensajes(r) and rod_despues == rod["Existencia"] and reparaciones(oid) == antes
       and repo.detalle_orden(sup, oid)[0]["EstadoOrden"] == "Asignada",
       f"quedan {rod_despues} (igual), sin reparación nueva y la orden sigue Asignada")
r = c.post("/ordenes/nueva", data={"equipo": "abc", "tipo_falla": "-1", "descripcion": "x"})
anotar("W32", "Formulario de falla con datos basura", r.status_code in (200, 302), mensajes(c.get("/")) or f"HTTP {r.status_code}")

entrar(c, SUPERVISOR)
equipos = repo.catalogo(sup, "Equipos", solo_activos=True)
tipos = repo.catalogo(sup, "TiposFalla")
r = c.post("/ordenes/nueva", data={"equipo": equipos[0]["IdEquipo"], "tipo_falla": tipos[0]["IdTipoFalla"],
                                   "descripcion": "PRUEBA-WEB <script>alert('hack')</script>", "prioridad": "4"})
nueva = r.location.rsplit("/", 1)[-1] if r.status_code == 302 else ""
html = c.get(f"/ordenes/{nueva}").get_data(as_text=True) if nueva.isdigit() else ""
anotar("W33", "Código JavaScript escrito en la descripción (XSS)",
       bool(html) and "<script>alert('hack')</script>" not in html and "&lt;script&gt;" in html,
       "se muestra como texto, no se ejecuta")
r = c.post("/ordenes/nueva", data={"equipo": equipos[0]["IdEquipo"], "tipo_falla": tipos[0]["IdTipoFalla"],
                                   "descripcion": "x", "prioridad": "9"}, follow_redirects=True)
anotar("W34", "Prioridad 9 enviada a mano por el supervisor", "prioridad va de 1" in mensajes(r).lower(), mensajes(r))

# ---------------------------------------------------------------- operación completa desde la página
filtro = next(x for x in repo.catalogo(sup, "Repuestos") if x["SKU"] == "FIL-AIRE")
equipo = next((e for e in repo.catalogo(sup, "Equipos", solo_activos=True) if e["Estado"] == "Cerrado"), None)
ok, detalle = False, "no hay un equipo Cerrado para la prueba"
if equipo:
    r = c.post("/ordenes/nueva", data={"equipo": equipo["IdEquipo"], "tipo_falla": tipos[0]["IdTipoFalla"],
                                       "descripcion": "PRUEBA-WEB flujo completo"})
    id_flujo = int(r.location.rsplit("/", 1)[-1])
    estado_1 = next(e for e in repo.catalogo(sup, "Equipos") if e["IdEquipo"] == equipo["IdEquipo"])["Estado"]
    c.post(f"/ordenes/{id_flujo}/asignar", data={"tecnico": "3"})                       # a Carla
    entrar(c, CARLA)
    r = c.post(f"/ordenes/{id_flujo}/intervencion", follow_redirects=True,
               data={"diagnostico": "Filtro tapado", "nota": "Cambiar cada mes", "repuesto": [str(filtro["IdRepuesto"])],
                     "cantidad": ["1"], "cerrar": "1"})
    o = repo.detalle_orden(sup, id_flujo)[0]
    estado_2 = next(e for e in repo.catalogo(sup, "Equipos") if e["IdEquipo"] == equipo["IdEquipo"])["Estado"]
    quedan = next(x for x in repo.catalogo(sup, "Repuestos") if x["SKU"] == "FIL-AIRE")["Existencia"]
    ok = (estado_1 == "En mantenimiento" and o["EstadoOrden"] == "Cerrada" and estado_2 == "Cerrado"
          and quedan == filtro["Existencia"] - 1 and "cerrada" in mensajes(r))
    detalle = (f"orden {o['Folio']}: Abierta -> Asignada -> Cerrada; equipo {equipo['Codigo']}: {estado_1} -> {estado_2}; "
               f"FIL-AIRE {filtro['Existencia']} -> {quedan}")
anotar("W35", "Operación completa: reportar, asignar, reparar con pieza y cerrar (triggers incluidos)", ok, detalle)

entrar(c, BRUNO)
r = c.post(f"/ordenes/{oid}/asignar", data={"tecnico": "2"})
try:
    repo.asignar_tecnico(uid(BRUNO), oid, 2)
    en_base = "la base lo PERMITIÓ"
except repo.ErrorBD as e:
    en_base = e.mensaje
anotar("W36", "Una cuenta sin permiso no puede asignar: la página (403) y la base lo rechazan",
       r.status_code == 403 and "Permiso denegado" in en_base, f"página {r.status_code}; base: {en_base}")

# ---------------------------------------------------------------- ver tablas (sin escribir SQL)
def datos(**parametros):
    r = c.get("/datos", query_string=parametros)
    return r.status_code, r.get_data(as_text=True), r


def total(html):
    m = re.search(r'id="total-registros">(\d+) registro', html)
    return int(m.group(1)) if m else None


entrar(c, SUPERVISOR)
anotar("W37", "El supervisor intenta abrir «Ver tablas»", c.get("/datos?t=Usuarios").status_code == 403)
entrar(c, ANA)
anotar("W38", "El técnico intenta abrir la tabla de usuarios", c.get("/datos?t=Usuarios").status_code == 403)
entrar(c, ADMIN)
cod, html, _ = datos(t="sys.sql_logins")
anotar("W39", "Pedir en la dirección una tabla que no está en la lista (sys.sql_logins)", cod == 404, f"HTTP {cod}")
cod, html, r = datos(t="Usuarios", **{"f.PasswordHash": "a"})
anotar("W40", "Filtrar por la columna de contraseñas escribiéndola en la dirección", cod == 400, mensajes(r)[:90])
trampas = [{"o": "Folio; DROP TABLE dbo.Consumos--"}, {"dir": "asc; DELETE FROM dbo.Ordenes"},
           {"f.Estado] = 1; DROP TABLE dbo.Consumos--": "x"}, {"Estado": "Abierta"}]
rechazadas = sum(datos(t="Ordenes", **x)[0] == 400 for x in trampas)
anotar("W41", "SQL escondido en el orden, la dirección del orden y los nombres de columnas",
       rechazadas == len(trampas), f"{rechazadas} de {len(trampas)} rechazadas antes de llegar a la base")
antes = total(datos(t="Ordenes")[1])
cod, html, _ = datos(t="Ordenes", q="' OR 1=1; DROP TABLE dbo.Ordenes--")
despues = total(datos(t="Ordenes")[1])
anotar("W42", "Búsqueda con SQL escondido ( ' OR 1=1; DROP TABLE ... )",
       cod == 200 and total(html) == 0 and antes == despues and bool(antes),
       f"se buscó como texto: {total(html)} resultados; la tabla sigue con {despues} órdenes")
cod, html, _ = datos(t="Usuarios")
anotar("W43", "La tabla de usuarios no muestra las contraseñas",
       cod == 200 and "no deja consultar esta columna" in html and "scrypt:" not in html and "pbkdf2:" not in html,
       "la columna no aparece y no se puede filtrar")
cod, html, _ = datos(t="Repuestos", o="Existencia", dir="asc")
filas = html.count('class="fila-datos"')
anotar("W44", "Una consulta normal sí funciona (repuestos ordenados por existencia)", cod == 200 and filas > 0,
       f"{filas} registros")
cod, html, _ = datos(t="Ordenes", q="PRUEBA-WEB")
anotar("W45", "La descripción con código JavaScript (W33) se ve como texto en la tabla",
       "<script>alert('hack')</script>" not in html and "&lt;script&gt;" in html, "se muestra como texto")
r = c.get("/datos/descargar", query_string={"t": "Usuarios"})
anotar("W46", "Ya no existe la descarga de tablas para Excel", r.status_code == 404, f"HTTP {r.status_code}")
r = c.post("/datos", data={"t": "Ordenes", "Estado": "Cerrada"})
anotar("W47", "Intentar modificar datos enviando un formulario a «Ver tablas»", r.status_code == 405,
       f"HTTP {r.status_code}: la pantalla solo consulta")

# ---------------------------------------------------------------- entrar a la cuenta de un empleado
adm, ana = uid(ADMIN), uid(ANA)
carla = uid(CARLA)
entrar(c, SUPERVISOR)
r = c.post(f"/usuarios/{ana}/entrar")
anotar("W48", "El supervisor intenta entrar a la cuenta de un técnico", r.status_code == 403, f"HTTP {r.status_code}")
entrar(c, ADMIN)
r = c.post(f"/usuarios/{adm}/entrar", follow_redirects=True)
anotar("W49", "El administrador intenta entrar a una cuenta de Administrador",
       "no se puede entrar" in mensajes(r) and c.get("/usuarios").status_code == 200, mensajes(r))
c.post(f"/usuarios/{carla}/activo")                                      # se desactiva un momento
r = c.post(f"/usuarios/{carla}/entrar", follow_redirects=True)
anotar("W50", "El administrador intenta entrar a una cuenta desactivada", "desactivada" in mensajes(r), mensajes(r))
c.post(f"/usuarios/{carla}/activo")                                      # y se vuelve a activar
r = c.post(f"/usuarios/{ana}/entrar", follow_redirects=True)
html = r.get_data(as_text=True)
anotar("W51", "El administrador entra a la cuenta de Ana para ayudarla", "Estás dentro de la cuenta de" in html
       and "Mis órdenes" in html, mensajes(r))
bloqueos = [c.get(u).status_code for u in ("/usuarios", "/datos", "/triggers")]
anotar("W52", "Dentro de la cuenta de Ana ya no tiene permisos de Administrador", all(b == 403 for b in bloqueos),
       ", ".join(map(str, bloqueos)))
r = c.post("/cuentas/volver", follow_redirects=True)
cod, html, _ = datos(t="AccesosCuentas", o="IdAcceso", dir="desc")
primera = html.split('class="fila-datos"')[1].split("</tr>")[0] if 'class="fila-datos"' in html else ""
anotar("W53", "Volver a su cuenta guarda la hora de salida (tabla AccesosCuentas)",
       c.get("/usuarios").status_code == 200 and primera and "celda-nulo" not in primera, mensajes(r))
entrar(c, ANA)
c.post("/cuentas/volver")
anotar("W54", "Un técnico usa «Volver a mi cuenta» para volverse administrador", c.get("/usuarios").status_code == 403,
       "sigue siendo técnico")

# ---------------------------------------------------------------- reglas del administrador
entrar(c, ADMIN)
r = c.post("/tecnicos/1/activo", follow_redirects=True)                  # Ana tiene órdenes asignadas
anotar("W55", "Desactivar a un técnico que tiene órdenes asignadas", "Regla:" in mensajes(r), mensajes(r))
pendiente = next(e for e in repo.catalogo(adm, "Equipos") if e["Estado"] == "En mantenimiento")
r = c.post(f"/equipos/{pendiente['IdEquipo']}/baja", follow_redirects=True)
anotar("W56", "Dar de baja un equipo con órdenes sin cerrar", "Regla:" in mensajes(r), mensajes(r))
r = c.post("/repuestos", data={"accion": "quitar", "id_repuesto": rod["IdRepuesto"], "cantidad": "999"},
           follow_redirects=True)
quedan = next(x for x in repo.catalogo(adm, "Repuestos") if x["SKU"] == "ROD-6204")["Existencia"]
anotar("W57", "Quitar más piezas de las que hay en almacén", "Existencia insuficiente" in mensajes(r)
       and quedan == rod["Existencia"], mensajes(r))
html = c.get("/triggers").get_data(as_text=True)
anotar("W58", "Triggers: una columna por trigger de auditoría (Órdenes, Reparaciones, Repuestos)",
       html.count('class="columna color-') == 3 and "trg_Ordenes_Auditoria" in html
       and "trg_Repuestos_Auditoria" in html and "Había" in html and "ErroresLog" not in html,
       "sin explicación y sin columna de errores")
r = c.get("/datos")
anotar("W59", "«Ver tablas» abre directo la tabla de órdenes", r.status_code == 302 and "t=Ordenes" in r.location,
       r.location)

# ---------------------------------------------------------------- reglas nuevas
c.get("/logout")
_registros.clear()
r = c.post("/registro", data={"nombre": ANA, "correo": f"id{marca}@planta.mx", "password": "Prueba#2025",
                              "password2": "Prueba#2025"})
anotar("W60", f"Crear cuenta poniendo como nombre el ID de otra cuenta ({ANA})", "no puede llevar números" in mensajes(r),
       mensajes(r))
r = c.post("/registro", data={"nombre": "Ana Torres", "correo": f"ana{marca}@planta.mx", "password": "Prueba#2025",
                              "password2": "Prueba#2025"})
anotar("W61", "Crear cuenta con el nombre de un técnico que ya existe", "Ya hay un técnico" in mensajes(r), mensajes(r))
r = c.post("/registro", data={"nombre": "Supervisor", "correo": f"sup{marca}@planta.mx", "password": "Prueba#2025",
                              "password2": "Prueba#2025"})
anotar("W62", "Crear cuenta con el nombre de usuario de otra cuenta (supervisor)", "otra cuenta" in mensajes(r),
       mensajes(r))
_registros.clear()
entrar(c, SUPERVISOR)
antes = next(x for x in repo.catalogo(sup, "Repuestos") if x["SKU"] == "FIL-AIRE")
c.post("/repuestos", data={"accion": "agregar", "id_repuesto": antes["IdRepuesto"], "cantidad": "5"})
c.post("/repuestos", data={"accion": "quitar", "id_repuesto": antes["IdRepuesto"], "cantidad": "2"})
despues = next(x for x in repo.catalogo(sup, "Repuestos") if x["SKU"] == "FIL-AIRE")["Existencia"]
r = c.post("/repuestos", data={"accion": "nuevo", "sku": "HACK-1", "descripcion": "x", "existencia": "1"})
anotar("W63", "El supervisor agrega y quita piezas (pero no da de alta repuestos)",
       despues == antes["Existencia"] + 3 and r.status_code == 403, f"FIL-AIRE {antes['Existencia']} → {despues}")
entrar(c, ANA)
r = c.post("/repuestos", data={"accion": "agregar", "id_repuesto": antes["IdRepuesto"], "cantidad": "5"})
anotar("W64", "Un técnico intenta agregar piezas", r.status_code == 403, f"HTTP {r.status_code}")
entrar(c, ADMIN)
r = c.post("/usuarios", data={"rol": "Supervisor", "usuario": "1099", "password": "Prueba#2025"}, follow_redirects=True)
anotar("W65", "El administrador crea un supervisor con un usuario de puros números (ID de técnico)",
       "reservado" in mensajes(r), mensajes(r))
html = c.get("/reportes").get_data(as_text=True)
js = c.get("/static/js/reportes.js").get_data(as_text=True)
anotar("W66", "Reportes trae una gráfica de pastel y tres de líneas, fijas y con porcentaje",
       all(f'id="{g}"' in html for g in ("g-areas", "g-meses", "g-ranking", "g-recurrentes")) and "chart.umd.js" in html
       and "Chart.defaults.animation = false" in js and "Chart.defaults.events = []" in js and "textoPorcentaje" in js,
       "pastel con % en cada rebanada; sin animación ni efectos al pasar el mouse")

# ---------------------------------------------------------------- resumen
c.get("/logout")
ok = sum(1 for r in resultados if r[2] == "OK")
print("=" * 78)
print(f"RESULTADO: {ok} de {len(resultados)} pruebas OK")
fallas = [r for r in resultados if r[2] != "OK"]
for f in fallas:
    print("  FALLÓ:", f[0], f[1], "->", f[3])
sys.exit(0 if not fallas else 1)
