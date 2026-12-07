# Plan de pruebas — qué prueba cada requerimiento

Hay tres lugares donde se prueba:

- **Script SQL, parte 10**: 12 pruebas que se corren solas al presionar F5 (salen OK o MAL en «Mensajes»).
- **Script SQL, parte 11**: caso de aceptación de concurrencia (se corre a mano en dos pestañas).
- **`casos_aceptacion.py`**: los tres casos de aceptación hechos desde la página (ver `CASOS_DE_ACEPTACION.md`).
- **`pruebas_web.py`**: 66 pruebas de la página (W01 a W66), contra tu SQL Server.

## Requerimientos

| Req. | Qué pide | Dónde está | Cómo se prueba |
|---|---|---|---|
| 1 | Triggers que auditan Órdenes, Intervenciones y Repuestos, y que cambian el estado del equipo al cerrar | Parte 6: `trg_Ordenes_Auditoria`, `trg_Intervenciones_Auditoria`, `trg_Repuestos_Auditoria`, `trg_Ordenes_EstadoEquipo` | Prueba 1 (el equipo regresa a Cerrado), Prueba 12, W35, W58 y la pantalla **Triggers** |
| 2 | Transacción: reparación + piezas + descuento + cierre; si falta una pieza se revierte todo | `sp_RegistrarIntervencion` (una sola transacción) | Prueba 6, W31 y la parte 11 |
| 3 | Procedimientos: abrir orden, asignar técnico, cerrar orden, reporte de fallas por área | `sp_AbrirOrden`, `sp_AsignarTecnico`, `sp_CerrarOrden`, `sp_ReporteFallasPorArea` | Prueba 1, W35 y la pantalla **Reportes** |
| 4 | Una tabla de auditoría por entidad: operación, fecha, usuario, valores antes y después | `AuditoriaOrdenes`, `AuditoriaIntervenciones`, `AuditoriaRepuestos` | Prueba 12, pantalla **Triggers**, **Ver tablas** y la parte 12 del script (consultas en SSMS) |
| 5 | SEQUENCE para folios, fragmentación vertical y PIVOT | `seq_FolioOrden`; `Intervenciones` + `NotasIntervencion`; `sp_ReporteCierresPorAreaMes` | Folios 2026000001…; **Reportes → Órdenes cerradas por mes** |
| 6 | CASE para prioridades, JOIN equipos-áreas-órdenes, DENSE_RANK | `vHistorialEquipos` (CASE), `sp_AbrirOrden` (prioridad automática), `vRankingEquiposFallas`, `sp_RankingEquiposFallas` | **Reportes**, **Equipos → Historial** |
| 7 | Índices en correo y en estado/fecha; plan antes y después | Parte 8 (con Ctrl + M se ve Scan → Seek) | Pestaña «Plan de ejecución» de SSMS |
| 8 | TRY/CATCH, ROLLBACK y registrar el error después de revertir | `sp_RegistrarError` y `ErroresLog` | Pruebas 2 a 8, W31 y **Ver tablas → Errores** |
| 9 | Cifrado (MASTER KEY, CERTIFICATE, AES_256); solo roles autorizados leen el texto; hash de contraseñas; permisos mínimos | Partes 3 y 9 | Pruebas 9 y 10, W12, W21 a W25, W43 y `casos_aceptacion.py` (caso 3) |
| 10 | Documentación | `README.md`, la carpeta `docs/` (documentación, diagramas, despliegue) y este archivo | — |

## Casos de aceptación

| Caso | Prueba |
|---|---|
| Dos técnicos piden 2 piezas cada uno y solo hay 3: uno termina, el otro se revierte y queda 1 | `casos_aceptacion.py` caso 1 (desde la página) y parte 11 del script (en SSMS) |
| Una operación completa desde la página | `casos_aceptacion.py` caso 2 y W35: reportar → asignar → reparar con pieza y cerrar → el equipo vuelve a Cerrado |
| Una cuenta sin permiso no puede hacerlo | `casos_aceptacion.py` caso 2, Prueba 2 y W36 (la página responde 403 y la base dice «Permiso denegado») |

## Roles

| Regla | Prueba |
|---|---|
| El técnico solo ve y cierra sus propias órdenes | W19, W20, Prueba 8 |
| Solo el Supervisor asigna y prioriza | Prueba 2, W24, W36 |
| Solo el Administrador da de alta catálogos y cuentas | W22, W25 |
| El Administrador no puede leer las notas cifradas | Prueba 9, W23 |
| «Crear cuenta» siempre crea Técnicos | Prueba 11, W11, W12 |
| «Crear cuenta» no acepta como nombre un ID, un usuario que ya existe ni el nombre de otro técnico | W60, W61, W62 |
| Los usuarios de puros números quedan reservados para los ID de técnicos | W65 |
| Supervisor y Administrador agregan o quitan piezas; el técnico no | W57, W63, W64 |

## Demostración rápida para el profesor (5 minutos)

1. Entrar como `supervisor` → **Reportar falla** en un equipo «Cerrado».
2. **Por asignar** → asignar la orden a Carla.
3. Salir y entrar como `1003` (Carla) → **Mis órdenes** → **Registrar reparación**, usar 1 «Filtro de aire»
   y marcar «Ya quedó». La orden se cierra y el equipo vuelve a «Cerrado».
4. Entrar como `admin` → **Triggers**: aparecen la orden, la reparación y el repuesto (había 15, ahora hay 14).
5. Como `1003`, cambiar la dirección a `/usuarios` → «No tienes permiso».
6. En SSMS, correr la parte 11 (concurrencia).
