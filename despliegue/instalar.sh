#!/usr/bin/env bash
# Instala y levanta el Sistema de Mantenimiento Industrial en un servidor Ubuntu (AWS EC2).
# Uso (dentro de la carpeta del repositorio):   sudo bash despliegue/instalar.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1. Docker =="
if ! command -v docker >/dev/null 2>&1; then
    apt-get update
    apt-get install -y docker.io docker-compose-v2
    systemctl enable --now docker
fi
docker --version

echo "== 2. Contraseñas del servidor (archivo .env) =="
if [ ! -f .env ]; then
    clave() { echo "Mtto_$(openssl rand -hex 6)_S9"; }
    {
        echo "SA_PASSWORD=$(clave)"
        echo "APP_WEB_PASSWORD=$(clave)"
        echo "APP_CONSULTA_PASSWORD=$(clave)"
        echo "PROFESOR_PASSWORD=$(clave)"
        echo "MASTER_KEY_PASSWORD=$(clave)"
        echo "WEB_PASSWORD=Mtto-$(openssl rand -hex 3)"
        echo "FLASK_SECRET=$(openssl rand -hex 32)"
    } > .env
    chmod 600 .env
    echo "Se creó .env con contraseñas nuevas."
else
    echo "Ya existe .env; se usan esas contraseñas."
fi

echo "== 3. Construir y levantar los contenedores =="
docker compose up -d --build

echo "== 4. Cargar la base (solo si no existe) =="
bash despliegue/recargar_base.sh --si-no-existe

IP=$(curl -s --max-time 5 https://checkip.amazonaws.com || echo "TU-IP-PUBLICA")
set -a
# shellcheck disable=SC1091
. ./.env
set +a
echo
echo "================================================================"
echo " Página:      http://$IP"
echo " Usuarios de la página: admin, supervisor, 1001, 1002, 1003"
echo " Contraseña de esos usuarios: $WEB_PASSWORD"
echo " SSMS (si abriste el puerto 1433): servidor $IP,1433"
echo "      usuario profesor   contraseña $PROFESOR_PASSWORD"
echo " Las demás contraseñas están en el archivo .env (no se suben a GitHub)."
echo " La contraseña de sa no se le da a nadie."
echo "================================================================"
