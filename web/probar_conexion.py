"""
probar_conexion.py — Diagnóstico de la conexión Flask -> SQL Server.

Ejecútalo en la carpeta del proyecto, con el entorno virtual activado:
    python probar_conexion.py

Revisa, en orden:
  1) que esté instalado el ODBC Driver 18,
  2) que el servidor responda (prueba varios nombres de instancia),
  3) que exista la base MantenimientoIndustrial y el login app_web,
  4) que la autenticación mixta esté activada,
  5) que app_web pueda ejecutar un procedimiento,
  6) que la cuenta de solo lectura app_consulta funcione para «Ver tablas».
No modifica nada y nunca muestra la contraseña.
"""
import os
import re

from dotenv import load_dotenv

load_dotenv()

try:
    import pyodbc
except ImportError:
    print("❌ No está instalado pyodbc. Activa el entorno (venv\\Scripts\\activate) y ejecuta:")
    print("   pip install -r requirements.txt")
    raise SystemExit(1)

DRIVER = "ODBC Driver 18 for SQL Server"
CONN = os.getenv("MTTO_CONN", "")


def ok(t):
    print("  ✅ " + t)


def mal(t):
    print("  ❌ " + t)


def nota(t):
    print("     → " + t)


def con_servidor(cadena, servidor):
    return re.sub(r"SERVER=[^;]*", lambda _: "SERVER=" + servidor, cadena, flags=re.I)


def windows(servidor, base="master"):
    return (f"DRIVER={{{DRIVER}}};SERVER={servidor};DATABASE={base};Trusted_Connection=yes;"
            "Encrypt=yes;TrustServerCertificate=yes;")


def probar(cadena):
    try:
        c = pyodbc.connect(cadena, timeout=5, autocommit=True)
        return c, None
    except pyodbc.Error as e:
        return None, str(e)


print("\n=== 1) Archivo .env ===")
if not CONN:
    mal("No se encontró MTTO_CONN. ¿Copiaste .env.ejemplo como .env en esta misma carpeta?")
    nota("Comando:  copy .env.ejemplo .env")
    raise SystemExit(1)
servidor = (re.search(r"SERVER=([^;]*)", CONN, re.I) or [None, "?"])[1]
ok(f"MTTO_CONN encontrada. SERVER={servidor}  (la contraseña no se muestra)")

print("\n=== 2) Driver ODBC ===")
drivers = pyodbc.drivers()
print("  Drivers instalados:", ", ".join(drivers) or "(ninguno)")
if DRIVER not in drivers:
    mal(f"Falta '{DRIVER}'. Sin él Python no puede hablar con SQL Server.")
    nota("Descárgalo de Microsoft: busca 'Download ODBC Driver for SQL Server', instala la versión x64 y vuelve a probar.")
    raise SystemExit(1)
ok(DRIVER)

print("\n=== 3) ¿Responde el servidor? (con tu usuario de Windows) ===")
candidatos = [servidor] + [s for s in ("localhost", r"localhost\SQLEXPRESS", r".\SQLEXPRESS", "(local)") if s.lower() != servidor.lower()]
servidor_ok, cw = None, None
for s in candidatos:
    cw, err = probar(windows(s))
    if cw:
        servidor_ok = s
        ok(f"Responde: SERVER={s}")
        break
    print(f"  · {s}: no responde")
if not servidor_ok:
    mal("Ningún nombre de servidor respondió.")
    nota("Abre 'Servicios' de Windows y revisa que 'SQL Server (...)' esté En ejecución.")
    nota("En SSMS, el nombre que usas en 'Nombre del servidor' es el que va en SERVER= del .env.")
    raise SystemExit(1)
if servidor_ok.lower() != servidor.lower():
    mal(f"Tu .env dice SERVER={servidor}, pero el servidor que responde es {servidor_ok}.")
    nota(f"Abre .env y cambia SERVER={servidor} por SERVER={servidor_ok}")

cur = cw.cursor()
print("\n=== 4) Base de datos, login y modo de autenticación ===")
existe_bd = cur.execute("SELECT DB_ID('MantenimientoIndustrial')").fetchval() is not None
if existe_bd:
    ok("Existe la base MantenimientoIndustrial")
else:
    mal("NO existe la base MantenimientoIndustrial.")
    nota("Abre MantenimientoIndustrial.sql en SSMS y presiona F5 (crea todo).")
existe_login = cur.execute("SELECT COUNT(*) FROM sys.server_principals WHERE name = 'app_web'").fetchval() > 0
if existe_login:
    ok("Existe el login app_web")
else:
    mal("NO existe el login app_web (lo crea la parte 9 de MantenimientoIndustrial.sql).")
solo_windows = cur.execute("SELECT CAST(SERVERPROPERTY('IsIntegratedSecurityOnly') AS INT)").fetchval() == 1
if solo_windows:
    mal("La autenticación mixta está APAGADA: app_web no puede entrar.")
    nota("SSMS → clic derecho en el servidor → Propiedades → Seguridad → 'Modo de autenticación de SQL Server y de Windows'")
    nota("Aceptar → clic derecho en el servidor → Reiniciar.")
else:
    ok("Autenticación mixta activada")
cw.close()

print("\n=== 5) Conexión real de la app (app_web) ===")
cadena_app = con_servidor(CONN, servidor_ok)
ca, err = probar(cadena_app)
if not ca:
    mal("app_web no pudo conectarse:")
    print("     " + err)
    if "18456" in err:
        nota("Error 18456 = usuario o contraseña incorrectos, o autenticación mixta apagada (ver punto 4).")
        nota("Revisa que PWD= del .env sea la misma contraseña de app_web de la parte 9 del script.")
    elif "4060" in err:
        nota("Error 4060 = la base no existe o app_web no tiene usuario en ella. Vuelve a correr MantenimientoIndustrial.sql.")
    raise SystemExit(1)
try:
    filas = ca.cursor().execute("SET NOCOUNT ON; EXEC dbo.sp_Login_ObtenerUsuario @NombreUsuario = ?", "admin").fetchall()
    ok(f"app_web ejecutó sp_Login_ObtenerUsuario ({len(filas)} usuario encontrado)")
    if not filas:
        nota("No hay usuario 'admin': vuelve a correr MantenimientoIndustrial.sql (la parte 4 carga los datos).")
except pyodbc.Error as e:
    mal("app_web se conectó pero no pudo ejecutar el procedimiento:")
    print("     " + str(e))
    nota("Vuelve a correr MantenimientoIndustrial.sql completo (F5) y revisa que no marque errores.")
    raise SystemExit(1)

print("\n=== 6) Ver tablas: cuenta de solo lectura (app_consulta) ===")
import explorador  # noqa: E402  (misma regla que usa la página para armar la conexión)
cc, err = probar(con_servidor(explorador.cadena_conexion(), servidor_ok))
if not cc:
    print("  ⚠️  app_consulta no pudo conectarse:")
    print("     " + err)
    nota("Si cambiaste su contraseña en el script, ponla en MTTO_CONN_CONSULTA del archivo .env.")
else:
    cuenta = cc.cursor().execute("SELECT SUSER_SNAME()").fetchval()
    ok(f"«Ver tablas» se conecta como {cuenta}")
    try:
        cc.cursor().execute("SELECT TOP (1) PasswordHash FROM dbo.Usuarios").fetchall()
        mal("app_consulta PUEDE leer los hashes de contraseña. Vuelve a correr el script.")
    except pyodbc.Error:
        ok("app_consulta no puede leer los hashes de contraseña (permiso negado, como debe ser)")
    try:
        filas = cc.cursor().execute(explorador.CONSULTA_ESTRUCTURA).fetchall()
        tablas = {f[0] for f in filas if not str(f[0]).lower().startswith("sys")}
        ok(f"«Ver tablas» ve {len(tablas)} tablas y vistas")
        n = cc.cursor().execute("SELECT COUNT_BIG(CASE WHEN IdUsuario IS NULL THEN 0 ELSE 1 END) FROM dbo.Usuarios").fetchval()
        ok(f"Puede contar los usuarios ({n}) sin tocar la columna de contraseñas")
    except pyodbc.Error as e:
        mal("app_consulta no pudo leer la lista de tablas:")
        print("     " + str(e))
        nota("Vuelve a correr el script (la parte 9 le da permiso de lectura).")
    cc.close()

print("\n🎉 Todo listo. Ejecuta:  python app.py")
if servidor_ok.lower() != servidor.lower():
    print(f"   (pero antes cambia SERVER={servidor_ok} en el archivo .env)")
