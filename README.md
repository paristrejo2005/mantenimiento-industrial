# Sistema de Mantenimiento Industrial

Proyecto final de la materia **Gestión de Bases de Datos** — Ingeniería en Sistemas Computacionales.

Es una página web para llevar el mantenimiento de las máquinas de una planta: se reporta una falla,
el supervisor la asigna a un técnico, el técnico registra la reparación y las piezas que usó, y al
final la orden se cierra. Toda la lógica importante está en la base de datos de **SQL Server**
(procedimientos almacenados, triggers, transacciones, cifrado y permisos); la página en **Flask**
solo llama a los procedimientos.

- **Servidor de prueba:** se publicó en AWS EC2 con IP elástica (ya no está activo); ver [despliegue](docs/DESPLIEGUE_AWS.md)- **Alumnos:** _Trejo Márquez Paris Uriel , Ocampo Ramírez Ian_ · **Profesor:** _Aguilar Cruz Miguel Ángel_ · Diciembre 2026

- **Documentación completa:** [Doc_Sistema_Mantenimiento_Industrial.pdf](docs/Doc_Sistema_Mantenimiento_Industrial.pdf)

![Menú del administrador](docs/capturas/03_menu_administrador.png)

## Tecnologías

| Parte | Qué se usó |
|---|---|
| Base de datos | SQL Server 2022 Express (T-SQL), SQL Server Management Studio |
| Página web | Python 3.12, Flask, Jinja2, pyodbc (ODBC Driver 18) |
| Gráficas | Chart.js (solo en Reportes) |
| Servidor | AWS EC2 (Ubuntu 24.04) con IP elástica, Docker y gunicorn |
| Control de versiones | Git y GitHub |

## Carpetas

```
mantenimiento-industrial/
├── sql/MantenimientoIndustrial.sql   ← todo lo de la base en un solo script (F5 en SSMS)
├── web/                              ← la página en Flask
│   ├── app.py                        ← rutas, inicio de sesión y permisos por rol
│   ├── repositorio.py                ← una función por cada procedimiento almacenado
│   ├── db.py                         ← conexión a SQL Server y manejo de errores
│   ├── explorador.py                 ← «Ver tablas» (solo lectura)
│   ├── templates/  static/           ← pantallas, estilos y Chart.js
│   ├── pruebas_web.py                ← 66 pruebas automáticas de la página
│   └── casos_aceptacion.py           ← casos de aceptación hechos desde la página
├── docs/                             ← plan de pruebas, casos de aceptación, despliegue y capturas
├── despliegue/                       ← scripts para el servidor de AWS
└── docker-compose.yml                ← SQL Server + página en el servidor
```

## Qué hay en la base de datos

| Objeto | Cantidad | Ejemplos |
|---|---|---|
| Tablas | 15 | `Ordenes`, `Intervenciones`, `NotasIntervencion`, `Consumos`, `Repuestos`, 3 de auditoría, `ErroresLog` |
| Vistas | 3 | `vHistorialEquipos` (CASE de prioridades), `vRankingEquiposFallas` (DENSE_RANK) |
| Triggers | 5 | Reglas de las órdenes, estado del equipo y auditoría de órdenes, reparaciones y repuestos |
| Procedimientos | 28 | `sp_AbrirOrden`, `sp_AsignarTecnico`, `sp_RegistrarIntervencion`, `sp_CerrarOrden`, reportes |
| Índices | 6 | Correo de técnicos, estado y fecha de órdenes |
| Otros | — | `SEQUENCE` para folios, `PIVOT`, fragmentación vertical, cifrado AES_256, 5 roles |

La tabla de qué requerimiento cubre cada cosa está en [docs/PLAN_DE_PRUEBAS.md](docs/PLAN_DE_PRUEBAS.md).

## Roles

| Rol | Qué puede hacer |
|---|---|
| Administrador | Equipos, repuestos, técnicos, áreas, usuarios, reportes, triggers y ver tablas |
| Supervisor | Reportar fallas, asignar técnicos, cambiar prioridad, repuestos y reportes |
| Técnico | Ver sus órdenes, registrar la reparación con las piezas usadas y cerrar la orden |

«Crear cuenta» siempre crea un Técnico; el rol lo decide la base, no la página.

## Requisitos

- SQL Server 2022 (Express o Developer) con **autenticación mixta** activada
  (SSMS → Propiedades del servidor → Seguridad → «Modo de autenticación de SQL Server y de Windows»
  → reiniciar el servicio).
- ODBC Driver 18 (o 17) for SQL Server.
- Python 3.12.
- `python probar_conexion.py` revisa todo esto y dice qué falta.

## Cómo correrlo en tu computadora (Windows)

1. En SSMS abre `sql/MantenimientoIndustrial.sql` y presiona **F5**. En «Mensajes» las 12 pruebas deben decir **OK**.
2. En la carpeta `web`:

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.ejemplo .env
python probar_conexion.py
python app.py
```

3. Abre http://127.0.0.1:5000

| Usuario | Rol | Contraseña (solo en la copia local) |
|---|---|---|
| `admin` | Administrador | `Mtto#2025` |
| `supervisor` | Supervisor | `Mtto#2025` |
| `1001`, `1002`, `1003` | Técnico (Ana, Bruno, Carla) | `Mtto#2025` |

En el servidor de AWS **todas las contraseñas son otras**: `despliegue/instalar.sh` las cambia al instalar,
así que las que aparecen en este repositorio no sirven para entrar a la página publicada.

## Seguridad

- **Dos candados:** la página revisa el rol y cada procedimiento lo vuelve a revisar con `sp_ValidarRol`.
- La cuenta de la página (`app_web`) solo puede ejecutar procedimientos: no puede leer ni modificar tablas.
- El diagnóstico y las notas del técnico se guardan cifrados (MASTER KEY → CERTIFICATE → AES_256);
  solo el Supervisor y el Técnico los pueden leer.
- Las contraseñas de los usuarios se guardan como hash.
- Todo error se revierte con `ROLLBACK` y se guarda en `ErroresLog`.
- El archivo `.env` con las contraseñas reales **no se sube a GitHub** (está en `.gitignore`).

## Pruebas

- **SQL:** la parte 10 del script corre 12 pruebas al presionar F5; la parte 11 es la prueba de concurrencia.
- **Página:** `python pruebas_web.py` (66 pruebas) y `python casos_aceptacion.py` (3 casos de aceptación).
- Detalle en [docs/PLAN_DE_PRUEBAS.md](docs/PLAN_DE_PRUEBAS.md) y [docs/CASOS_DE_ACEPTACION.md](docs/CASOS_DE_ACEPTACION.md).

## Diagramas

Hechos en draw.io; están todos en [docs/diagramas](docs/diagramas).

| Arquitectura | Modelo entidad-relación |
|---|---|
| ![Arquitectura](docs/diagramas/fig01_arquitectura.png) | ![Modelo E-R](docs/diagramas/fig02_modelo_er.jpg) |

## Capturas

| Reportes | Triggers |
|---|---|
| ![Reportes](docs/capturas/11_reportes.png) | ![Triggers](docs/capturas/12_triggers.png) |
