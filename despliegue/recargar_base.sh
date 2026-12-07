#!/usr/bin/env bash
# Crea (o vuelve a crear) la base MantenimientoIndustrial en el contenedor de SQL Server.
# Usa el mismo script que en SSMS, pero cambia las contraseñas por las del archivo .env.
#   sudo bash despliegue/recargar_base.sh                 -> borra la base y la crea otra vez
#   sudo bash despliegue/recargar_base.sh --si-no-existe  -> solo la crea si no existe (lo usa instalar.sh)
set -euo pipefail
cd "$(dirname "$0")/.."
set -a
# shellcheck disable=SC1091
. ./.env
set +a

SQLCMD=/opt/mssql-tools18/bin/sqlcmd
sql() {
    docker compose exec -T -e SQLCMDPASSWORD="$SA_PASSWORD" bd \
        "$SQLCMD" -S localhost -U sa -C -x -f 65001 "$@"
}

echo "Esperando a que SQL Server arranque..."
for i in $(seq 1 60); do
    if sql -Q "SELECT 1" >/dev/null 2>&1; then break; fi
    if [ "$i" -eq 60 ]; then
        echo "SQL Server no respondió. Revisa:  sudo docker compose logs bd"
        exit 1
    fi
    sleep 5
done

if [ -z "${1:-}" ]; then
    read -r -p "Esto BORRA la base MantenimientoIndustrial y la crea de nuevo. ¿Continuar? (s/n) " RESPUESTA
    if [ "$RESPUESTA" != "s" ]; then
        echo "No se hizo nada."
        exit 0
    fi
fi

if [ "${1:-}" = "--si-no-existe" ]; then
    EXISTE=$(sql -h -1 -W -Q "SET NOCOUNT ON; SELECT COUNT(*) FROM sys.databases WHERE name = 'MantenimientoIndustrial'" | tr -d '[:space:]')
    if [ "$EXISTE" = "1" ]; then
        echo "La base ya existe; no se toca."
        exit 0
    fi
fi

echo "Preparando el script con las contraseñas del servidor..."
TEMPORAL=$(mktemp)
sed -e "s|AppWeb#Mtto2025_Cambiar!|$APP_WEB_PASSWORD|" \
    -e "s|Lectura#Mtto2025|$APP_CONSULTA_PASSWORD|" \
    -e "s|EvalBD#Mtto2025|$PROFESOR_PASSWORD|" \
    -e "s|Mtto_MasterKey#2025_Cambiar!|$MASTER_KEY_PASSWORD|" \
    sql/MantenimientoIndustrial.sql > "$TEMPORAL"
    chmod 644 "$TEMPORAL"
docker cp "$TEMPORAL" mtto_bd:/tmp/MantenimientoIndustrial.sql
rm -f "$TEMPORAL"

echo "Ejecutando MantenimientoIndustrial.sql (tarda unos segundos)..."
mkdir -p despliegue/logs
BITACORA="despliegue/logs/carga_$(date +%Y%m%d_%H%M%S).txt"
sql -i /tmp/MantenimientoIndustrial.sql > "$BITACORA" 2>&1 || true
docker compose exec -T -u root bd rm -f /tmp/MantenimientoIndustrial.sql || true

# Los logins se crean solo la primera vez; aquí se igualan con el .env por si ya existían.
sql -Q "ALTER LOGIN app_web WITH PASSWORD = '$APP_WEB_PASSWORD';
        ALTER LOGIN app_consulta WITH PASSWORD = '$APP_CONSULTA_PASSWORD';
        ALTER LOGIN profesor WITH PASSWORD = '$PROFESOR_PASSWORD';"

# Los usuarios de prueba de la página dejan de usar la contraseña que aparece en GitHub.
HASH=$(docker compose exec -T -e CLAVE="$WEB_PASSWORD" web \
    python -c "import os; from werkzeug.security import generate_password_hash as g; print(g(os.environ['CLAVE']))" | tr -d '\r\n')
sql -d MantenimientoIndustrial -Q "UPDATE dbo.Usuarios SET PasswordHash = '$HASH'
    WHERE NombreUsuario IN ('admin', 'supervisor', '1001', '1002', '1003');"

OK=$(grep -c "^OK" "$BITACORA" || true)
MAL=$(grep -c "^MAL" "$BITACORA" || true)
ERRORES=$(grep -c "^Msg " "$BITACORA" || true)
echo "Pruebas del script: $OK OK, $MAL MAL.  Mensajes de error de SQL: $ERRORES"
echo "Detalle completo en $BITACORA"
if [ "$MAL" != "0" ] || [ "$ERRORES" != "0" ]; then
    echo "Revisa la bitácora: algo no salió bien."
fi
