# Casos de aceptación desde la página

Hay dos formas de hacerlos. Las dos usan la página y dan el mismo resultado:

- **A mano en el navegador**: es lo que se le enseña al profesor, paso por paso.
- **Automático**: con la página encendida, en otra ventana `python casos_aceptacion.py`. Hace los tres
  casos, da los clics de los dos técnicos al mismo tiempo exacto, imprime si cada punto cumple y
  qué consulta correr en SSMS para verlo en las tablas de auditoría.

Antes de empezar: corre `MantenimientoIndustrial.sql` (F5) y enciende la página con `python app.py`.
Todos entran con la contraseña `Mtto#2025`.

> Cada navegador guarda una sola sesión. Para tener a dos personas al mismo tiempo usa dos ventanas
> distintas: una normal y otra de **incógnito** (Ctrl + Shift + N), o Chrome y Edge.

---

## Caso 1 · Dos técnicos, 2 piezas cada uno, solo quedan 3

**Lo que pide:** una operación se confirma, la otra se revierte y queda una pieza.

| Paso | Ventana 1 (normal) | Ventana 2 (incógnito) |
|---|---|---|
| 1 | Entra como `admin` → **Repuestos**: ROD-6204 debe tener **3**. Si no, ajústalo con Agregar / Quitar. Luego **Cerrar sesión**. | — |
| 2 | Entra como `1001` (Ana) → **Mis órdenes** → «Cambio de rodamientos en la banda» → **Registrar reparación** | Entra como `1002` (Bruno) → **Mis órdenes** → «Cambio de rodamientos en la atornilladora» → **Registrar reparación** |
| 3 | Qué tenía: «Rodamientos dañados». Repuesto: **ROD-6204 (hay 3)**, cuántas: **2**. Marca **Ya quedó** | Lo mismo: **ROD-6204 (hay 3)**, cuántas: **2**, **Ya quedó** |
| 4 | Clic en **Guardar reparación** | Clic en **Guardar reparación** enseguida |

**Resultado:**
- La primera que llega dice «Reparación guardada y orden … cerrada».
- La segunda dice **«Existencia insuficiente: no hay suficientes piezas. No se guardó nada.»** y su orden sigue Asignada.
- Como `admin`: **Repuestos** → ROD-6204 = **1**.
- **Triggers** → columna **Repuestos**: «Había 3, ahora hay 1». Solo hay un descuento porque el otro se revirtió.
- **Ver tablas** → *Errores*: el intento que se revirtió, con su mensaje.

**En SQL (SSMS):**
```sql
SELECT SKU, Existencia FROM Repuestos WHERE SKU = 'ROD-6204';                          -- 1
SELECT TOP 3 Fecha, SKU, ExistenciaAnterior, ExistenciaNueva, UsuarioApp
FROM AuditoriaRepuestos ORDER BY IdAuditoria DESC;                                     -- 3 → 1, por quien ganó
SELECT TOP 3 Fecha, UsuarioApp, Procedimiento, Mensaje FROM ErroresLog ORDER BY IdError DESC;  -- el que perdió
```

**Qué explicar:** las dos pantallas decían «hay 3» porque se abrieron antes. Al guardar, todo pasa en una sola
transacción dentro de `sp_RegistrarIntervencion`. El `UPDATE` que descuenta las piezas solo se hace si
`Existencia >= Cantidad`. La segunda transacción espera a que la primera termine; para entonces solo queda 1 pieza,
así que hace `ROLLBACK` de todo (reparación, notas y cierre) y el error queda en `ErroresLog`.

Para demostrar que los dos clics llegan **al mismo tiempo exacto**, corre `python casos_aceptacion.py`:
lanza a Ana y a Bruno en paralelo y muestra cuál se confirmó y cuál se revirtió.
Desde SSMS está la parte 11 del script.

---

## Caso 2 · Operación completa y una cuenta sin permiso

| Paso | Quién | Qué hace | Qué se ve |
|---|---|---|---|
| 1 | `supervisor` | **Reportar falla** en un equipo «Cerrado» (por ejemplo EMP-001) | «Se abrió la orden …». En **Equipos**, el equipo pasa a «En mantenimiento» (trigger) |
| 2 | `1002` (Bruno, técnico) | Escribe en la dirección `/ordenes/<número>` de esa orden | «No tienes permiso»: un técnico no puede ver ni asignar órdenes ajenas |
| 3 | `supervisor` | **Por asignar** → elige **Carla Méndez** → **Asignar** | «La orden … quedó asignada a Carla Méndez» |
| 4 | `1002` (Bruno) | Intenta abrir `/ordenes/<número>/intervencion` | «Permiso denegado»: lo rechaza la base y queda en **Ver tablas → Errores** |
| 5 | `1003` (Carla) | **Mis órdenes** → **Registrar reparación**, 1 «Filtro de aire», marca **Ya quedó** → Guardar | «Reparación guardada y orden … cerrada. El equipo … quedó Cerrado.» |
| 6 | `admin` | **Triggers** | Órdenes: «Se abrió», «Abierta → Asignada», «Asignada → Cerrada». Reparaciones: la de Carla. Repuestos: «Había 15, ahora hay 14» |

**En SQL (SSMS)**, cambia `<folio>` por el de la orden:
```sql
SELECT Fecha, Operacion, EstadoAnterior, EstadoNuevo, IdTecnicoNuevo, Usuario, UsuarioApp
FROM AuditoriaOrdenes WHERE Folio = <folio> ORDER BY IdAuditoria;      -- INSERT, UPDATE (asignar), UPDATE (cerrar)
SELECT TOP 3 Fecha, UsuarioApp, Procedimiento, Mensaje FROM ErroresLog ORDER BY IdError DESC;  -- los intentos de Bruno
```
En `Usuario` sale `app_web` (la cuenta de la página) y en `UsuarioApp` quién lo hizo: supervisor o 1003.

**Qué explicar:**
- Hay dos candados. La página no muestra el botón y responde 403 si se escribe la dirección.
- La base vuelve a revisar el rol en cada procedimiento (`sp_ValidarRol`) aunque alguien llame al procedimiento directo.

---

## Caso 3 · Cifrado: solo los roles autorizados recuperan el texto

`Diagnostico` y `NotaTecnica` de la reparación se guardan cifrados con AES-256 en `NotasIntervencion`
(es el fragmento vertical de `Intervenciones`). Usa la orden del caso 2:

| Quién | Qué hace | Resultado |
|---|---|---|
| `supervisor` | Abre la orden | **Lee** «Qué tenía» y «Notas» |
| `1003` (Carla, su técnico) | Abre la orden | **Lee** el texto |
| `1002` (Bruno, otro técnico) | Escribe la dirección de la orden | «Permiso denegado» |
| `admin` | Escribe la dirección de la orden | «No tienes permiso» |
| `admin` | **Ver tablas** → *Notas de las reparaciones (cifradas)* | Diagnóstico y Notas dicen «Cifrado»: en la base solo hay bytes |
| `admin` | **Ver tablas** → *Reparaciones con sus notas* | El texto sale vacío: la cuenta de lectura no puede abrir la llave |

**En SSMS** (parte 10, prueba 9 del script): con `EXECUTE AS USER = 'usr_supervisor'` la llave se abre y se lee el texto.
Con `usr_admin`, `OPEN SYMMETRIC KEY` falla y la vista devuelve NULL.

**Qué explicar:**
- MASTER KEY → CERTIFICATE `CertMantenimiento` → SYMMETRIC KEY `ClaveNotas` (AES_256).
- Solo `rol_supervisor` y `rol_tecnico` tienen permiso sobre la llave y el certificado; `rol_administrador` no.
- En la página, `sp_Orden_Detalle` solo deja leer al Supervisor y al técnico de esa orden.
- La auditoría y `ErroresLog` nunca copian el texto.

---

## La auditoría en SQL

La pantalla **Triggers** solo lee lo que los triggers guardan en SQL Server. La parte 12 del script trae las
consultas para verlo directo en SSMS: selecciónalas y presiona F5.

| Pantalla Triggers | Tabla en SQL | Trigger |
|---|---|---|
| Órdenes | `AuditoriaOrdenes` | `trg_Ordenes_Auditoria` |
| Reparaciones | `AuditoriaIntervenciones` | `trg_Intervenciones_Auditoria` |
| Repuestos | `AuditoriaRepuestos` | `trg_Repuestos_Auditoria` |

Cada renglón trae la operación (INSERT, UPDATE o DELETE), la fecha, `Usuario` (cuenta de SQL Server),
`UsuarioApp` (usuario de la página) y los valores de antes y de después.

La parte 12 también trae una prueba: un `UPDATE` hecho directo en SSMS, sin la página. El trigger también lo
guarda; en `Usuario` sale tu cuenta y `UsuarioApp` queda vacío.
