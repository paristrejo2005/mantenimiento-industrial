# Publicar la página con IP pública (AWS EC2)

La página y la base corren en una máquina virtual de AWS (EC2) con **Ubuntu 24.04**.
Se usan dos contenedores de Docker: uno con **SQL Server 2022 Express** y otro con la página
(Flask + gunicorn). La IP no cambia porque se le asigna una **IP elástica**.

```
Navegador ──http (80)──► EC2 Ubuntu (IP elástica)
                           ├─ contenedor mtto_web : Flask + gunicorn
                           └─ contenedor mtto_bd  : SQL Server 2022 Express (1433, solo IPs permitidas)
```

## 1. Crear la instancia

En la consola de AWS → **EC2 → Lanzar instancia**:

| Opción | Valor |
|---|---|
| Nombre | `mantenimiento-industrial` |
| Imagen (AMI) | Ubuntu Server 24.04 LTS (64 bits x86) |
| Tipo | **t3.medium** (2 vCPU, 4 GB). SQL Server pide mínimo 2 GB de RAM; con t3.small no arranca |
| Par de claves | Crear uno nuevo: `mtto-clave` (formato .pem) y guardarlo |
| Almacenamiento | 20 GiB gp3 |

**Grupo de seguridad** (reglas de entrada):

| Tipo | Puerto | Origen | Para qué |
|---|---|---|---|
| SSH | 22 | Mi IP | Entrar a la máquina |
| HTTP | 80 | 0.0.0.0/0 (cualquiera) | La página |
| MS SQL | 1433 | Mi IP (y la del profesor si la pide) | Conectarse con SSMS |

> No abrir el puerto 1433 a todo internet: solo a las IP que lo necesiten.

## 2. Asignar la IP elástica

EC2 → **Direcciones IP elásticas** → **Asignar dirección IP elástica** → **Asignar**.
Después: **Acciones → Asociar dirección IP elástica** → elegir la instancia `mantenimiento-industrial`.

Esa es la IP pública del proyecto. Si la instancia se apaga y se vuelve a prender, la IP sigue siendo la misma.

## 3. Entrar a la máquina

Desde PowerShell, en la carpeta donde está la llave:

```powershell
icacls mtto-clave.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"
ssh -i mtto-clave.pem ubuntu@TU-IP-ELASTICA
```

Si se prefiere **EC2 Instance Connect** (la terminal en el navegador), la regla de SSH también
debe permitir el rango de IPs de AWS de esa región; con `ssh` y «Mi IP» es más sencillo.

## 4. Instalar

Ya dentro de la máquina:

```bash
git clone https://github.com/TU-USUARIO/mantenimiento-industrial.git
cd mantenimiento-industrial
sudo bash despliegue/instalar.sh
```

La primera vez tarda entre 5 y 10 minutos. El script:

1. Instala Docker.
2. Crea el archivo `.env` con **contraseñas nuevas y aleatorias** (sa, app_web, app_consulta, profesor,
   llave maestra y la de los usuarios de la página). Así las contraseñas que aparecen en GitHub no sirven en el servidor.
3. Construye y levanta los dos contenedores.
4. Ejecuta `sql/MantenimientoIndustrial.sql` (el mismo de SSMS) y cuenta cuántas pruebas salieron OK.
5. Muestra la dirección de la página y las contraseñas para el profesor.

Para volver a ver las contraseñas: `sudo cat .env`

## 5. Probar

- Abrir `http://TU-IP-ELASTICA` en el navegador (es **http**, no https).
- Entrar con `admin` y la contraseña `WEB_PASSWORD` que mostró el script.
- En SSMS: servidor `TU-IP-ELASTICA,1433`, autenticación de SQL Server, usuario `profesor`.
  En «Opciones» marcar **Trust server certificate** (Confiar en el certificado del servidor).
- Casos de aceptación contra el servidor, desde tu computadora:

```powershell
$env:MTTO_CLAVE="(la WEB_PASSWORD)"; python casos_aceptacion.py http://TU-IP-ELASTICA
```

## Comandos útiles (dentro de la carpeta del repositorio)

| Para qué | Comando |
|---|---|
| Ver si los contenedores están corriendo | `sudo docker compose ps` |
| Ver los errores de la página | `sudo docker compose logs web --tail 50` |
| Subir cambios nuevos de GitHub | `git pull && sudo docker compose up -d --build` |
| Dejar la base como nueva (después de que el profesor la pruebe) | `sudo bash despliegue/recargar_base.sh` |
| Ver el resultado de la última carga del script | `ls despliegue/logs` y `cat despliegue/logs/ARCHIVO` |

## Costos y cuidados

| Recurso | Precio aproximado (us-east-1) |
|---|---|
| t3.medium | $0.0416 USD por hora encendida (~$1 al día) |
| IP pública / elástica | $0.005 USD por hora (se cobra aunque la instancia esté apagada) |
| Disco 20 GB gp3 | ~$1.60 USD al mes |

- Si no se está usando, **detener** la instancia (no terminarla). Al prenderla, Docker levanta la página solo.
- Si tu laboratorio de AWS Academy apaga la instancia al terminar la sesión, la IP elástica no cambia.
- Cuando ya no se necesite: **terminar** la instancia y **liberar** la IP elástica (si no, se sigue cobrando).
- La página usa http sin certificado (no hay dominio). Es suficiente para el proyecto escolar, pero en
  una empresa real se usaría un dominio con https.
