-- Sistema de Mantenimiento Industrial (SQL Server 2022)

-- ==================== 1. BASE DE DATOS Y SECUENCIA (Req. 5) ====================
USE master;
GO

IF DB_ID('MantenimientoIndustrial') IS NOT NULL
BEGIN
    ALTER DATABASE MantenimientoIndustrial SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE MantenimientoIndustrial;
END
GO

CREATE DATABASE MantenimientoIndustrial;
GO

USE MantenimientoIndustrial;
GO

CREATE SEQUENCE seq_FolioOrden
    AS BIGINT
    START WITH 2026000001
    INCREMENT BY 1;
GO

-- ==================== 2. TABLAS (Req. 4 y 5) ====================
CREATE TABLE Areas (
    IdArea INT IDENTITY(1,1) PRIMARY KEY,
    Nombre NVARCHAR(80) NOT NULL UNIQUE CHECK (LEN(Nombre) > 0)
);

CREATE TABLE TiposFalla (
    IdTipoFalla INT IDENTITY(1,1) PRIMARY KEY,
    Nombre      NVARCHAR(80) NOT NULL UNIQUE CHECK (LEN(Nombre) > 0)
);

CREATE TABLE Tecnicos (
    IdTecnico INT IDENTITY(1,1) PRIMARY KEY,
    Nombre    NVARCHAR(100) NOT NULL CHECK (LEN(Nombre) > 0),
    Correo    VARCHAR(150)  NOT NULL CHECK (Correo LIKE '%@%.%'),
    Activo    BIT NOT NULL DEFAULT 1
);

CREATE TABLE Repuestos (
    IdRepuesto    INT IDENTITY(1,1) PRIMARY KEY,
    SKU           VARCHAR(30)   NOT NULL UNIQUE CHECK (LEN(SKU) > 0),
    Descripcion   NVARCHAR(120) NOT NULL CHECK (LEN(Descripcion) > 0),
    Existencia    INT NOT NULL DEFAULT 0 CHECK (Existencia >= 0),
    UltimoUsuario NVARCHAR(50) NULL
);

CREATE TABLE Equipos (
    IdEquipo INT IDENTITY(1,1) PRIMARY KEY,
    IdArea   INT NOT NULL FOREIGN KEY REFERENCES Areas(IdArea),
    Codigo   VARCHAR(20)   NOT NULL UNIQUE CHECK (LEN(Codigo) > 0),
    Nombre   NVARCHAR(100) NOT NULL CHECK (LEN(Nombre) > 0),
    Estado   VARCHAR(20)   NOT NULL DEFAULT 'Cerrado'
             CHECK (Estado IN ('Cerrado', 'En mantenimiento', 'Dado de baja'))
);

CREATE TABLE Usuarios (
    IdUsuario     INT IDENTITY(1,1) PRIMARY KEY,
    NombreUsuario VARCHAR(50)  NOT NULL UNIQUE CHECK (LEN(NombreUsuario) > 0),
    PasswordHash  VARCHAR(255) NOT NULL,
    Rol           VARCHAR(20)  NOT NULL CHECK (Rol IN ('Administrador', 'Supervisor', 'Tecnico')),
    IdTecnico     INT NULL FOREIGN KEY REFERENCES Tecnicos(IdTecnico),
    Activo        BIT NOT NULL DEFAULT 1,
    FechaAlta     DATETIME NOT NULL DEFAULT GETDATE(),
    CHECK (Rol <> 'Tecnico' OR IdTecnico IS NOT NULL)
);

CREATE TABLE Ordenes (
    IdOrden          INT IDENTITY(1,1) PRIMARY KEY,
    Folio            BIGINT NOT NULL UNIQUE DEFAULT (NEXT VALUE FOR seq_FolioOrden),
    IdEquipo         INT NOT NULL FOREIGN KEY REFERENCES Equipos(IdEquipo),
    IdTecnico        INT NULL FOREIGN KEY REFERENCES Tecnicos(IdTecnico),
    IdTipoFalla      INT NOT NULL FOREIGN KEY REFERENCES TiposFalla(IdTipoFalla),
    DescripcionFalla NVARCHAR(500) NOT NULL CHECK (LEN(DescripcionFalla) > 0),
    Apertura         DATETIME2 NOT NULL DEFAULT GETDATE(),
    FechaAsignacion  DATETIME2 NULL,
    Cierre           DATETIME2 NULL,
    Estado           VARCHAR(20) NOT NULL DEFAULT 'Abierta'
                     CHECK (Estado IN ('Abierta', 'Asignada', 'Cerrada')),
    Prioridad        TINYINT NOT NULL DEFAULT 3 CHECK (Prioridad BETWEEN 1 AND 5),
    UltimoUsuario    NVARCHAR(50) NULL,

    CHECK (Estado = 'Abierta' OR IdTecnico IS NOT NULL),
    CHECK ((Estado = 'Cerrada' AND Cierre IS NOT NULL) OR (Estado <> 'Cerrada' AND Cierre IS NULL)),
    CHECK (Cierre IS NULL OR Cierre >= Apertura)
);

CREATE TABLE Intervenciones (
    IdIntervencion INT IDENTITY(1,1) PRIMARY KEY,
    IdOrden        INT NOT NULL FOREIGN KEY REFERENCES Ordenes(IdOrden),
    IdTecnico      INT NOT NULL FOREIGN KEY REFERENCES Tecnicos(IdTecnico),
    Fecha          DATETIME2 NOT NULL DEFAULT GETDATE(),
    UltimoUsuario  NVARCHAR(50) NULL
);

CREATE TABLE NotasIntervencion (
    IdIntervencion INT PRIMARY KEY FOREIGN KEY REFERENCES Intervenciones(IdIntervencion),
    Diagnostico    VARBINARY(8000) NOT NULL,
    NotaTecnica    VARBINARY(8000) NULL
);

CREATE TABLE Consumos (
    IdConsumo      INT IDENTITY(1,1) PRIMARY KEY,
    IdIntervencion INT NOT NULL FOREIGN KEY REFERENCES Intervenciones(IdIntervencion),
    IdRepuesto     INT NOT NULL FOREIGN KEY REFERENCES Repuestos(IdRepuesto),
    Cantidad       INT NOT NULL CHECK (Cantidad > 0)
);

CREATE TABLE AuditoriaOrdenes (
    IdAuditoria       INT IDENTITY(1,1) PRIMARY KEY,
    Operacion         VARCHAR(10) NOT NULL,
    Fecha             DATETIME NOT NULL DEFAULT GETDATE(),
    Usuario           NVARCHAR(100) NOT NULL DEFAULT SUSER_SNAME(),
    UsuarioApp        NVARCHAR(50) NULL,
    IdOrden           INT,
    Folio             BIGINT,
    EstadoAnterior    VARCHAR(20),
    EstadoNuevo       VARCHAR(20),
    IdTecnicoAnterior INT,
    IdTecnicoNuevo    INT,
    PrioridadAnterior TINYINT,
    PrioridadNueva    TINYINT,
    CierreAnterior    DATETIME2,
    CierreNuevo       DATETIME2
);

CREATE TABLE AuditoriaIntervenciones (
    IdAuditoria       INT IDENTITY(1,1) PRIMARY KEY,
    Operacion         VARCHAR(10) NOT NULL,
    Fecha             DATETIME NOT NULL DEFAULT GETDATE(),
    Usuario           NVARCHAR(100) NOT NULL DEFAULT SUSER_SNAME(),
    UsuarioApp        NVARCHAR(50) NULL,
    IdIntervencion    INT,
    IdOrdenAnterior   INT,
    IdOrdenNuevo      INT,
    IdTecnicoAnterior INT,
    IdTecnicoNuevo    INT,
    FechaAnterior     DATETIME2,
    FechaNueva        DATETIME2
);

CREATE TABLE AuditoriaRepuestos (
    IdAuditoria         INT IDENTITY(1,1) PRIMARY KEY,
    Operacion           VARCHAR(10) NOT NULL,
    Fecha               DATETIME NOT NULL DEFAULT GETDATE(),
    Usuario             NVARCHAR(100) NOT NULL DEFAULT SUSER_SNAME(),
    UsuarioApp          NVARCHAR(50) NULL,
    IdRepuesto          INT,
    SKU                 VARCHAR(30),
    DescripcionAnterior NVARCHAR(120),
    DescripcionNueva    NVARCHAR(120),
    ExistenciaAnterior  INT,
    ExistenciaNueva     INT
);

CREATE TABLE ErroresLog (
    IdError       INT IDENTITY(1,1) PRIMARY KEY,
    Fecha         DATETIME NOT NULL DEFAULT GETDATE(),
    Usuario       NVARCHAR(100) NOT NULL DEFAULT SUSER_SNAME(),
    UsuarioApp    NVARCHAR(50) NULL,
    Procedimiento NVARCHAR(128) NULL,
    Numero        INT NULL,
    Severidad     INT NULL,
    Estado        INT NULL,
    Linea         INT NULL,
    Mensaje       NVARCHAR(4000) NULL
);

CREATE TABLE AccesosCuentas (
    IdAcceso          INT IDENTITY(1,1) PRIMARY KEY,
    IdAdministrador   INT NOT NULL FOREIGN KEY REFERENCES Usuarios(IdUsuario),
    IdUsuarioObjetivo INT NOT NULL FOREIGN KEY REFERENCES Usuarios(IdUsuario),
    Inicio            DATETIME NOT NULL DEFAULT GETDATE(),
    Fin               DATETIME NULL
);
GO

-- ==================== 3. CIFRADO (Req. 9) ====================
CREATE MASTER KEY ENCRYPTION BY PASSWORD = 'Mtto_MasterKey#2025_Cambiar!';

CREATE CERTIFICATE CertMantenimiento
    WITH SUBJECT = 'Certificado para cifrar las notas técnicas';

CREATE SYMMETRIC KEY ClaveNotas
    WITH ALGORITHM = AES_256
    ENCRYPTION BY CERTIFICATE CertMantenimiento;
GO

-- ==================== 4. DATOS DE PRUEBA ====================
INSERT INTO Areas (Nombre) VALUES
    (N'Prensado'), (N'Soldadura'), (N'Pintura'), (N'Ensamble'), (N'Empaque'), (N'Servicios Generales');

INSERT INTO TiposFalla (Nombre) VALUES
    (N'Eléctrica'), (N'Mecánica'), (N'Hidráulica'), (N'Neumática'),
    (N'Lubricación'), (N'Sensores y control'), (N'Seguridad');

INSERT INTO Equipos (IdArea, Codigo, Nombre) VALUES
    (1, 'PRE-001', N'Prensa hidráulica 400 t'),
    (1, 'PRE-002', N'Prensa mecánica 250 t'),
    (2, 'SOL-001', N'Robot de soldadura MIG'),
    (2, 'SOL-002', N'Soldadora por puntos'),
    (3, 'PIN-001', N'Cabina de pintura'),
    (3, 'PIN-002', N'Horno de curado'),
    (4, 'ENS-001', N'Banda transportadora'),
    (4, 'ENS-002', N'Atornilladora automática'),
    (5, 'EMP-001', N'Envolvedora de tarimas'),
    (5, 'EMP-002', N'Selladora de cajas'),
    (6, 'SRV-001', N'Subestación eléctrica'),
    (6, 'SRV-002', N'Compresor de aire 50 HP');

INSERT INTO Tecnicos (Nombre, Correo, Activo) VALUES
    (N'Ana Torres',   'ana.torres@planta.mx',   1),
    (N'Bruno Díaz',   'bruno.diaz@planta.mx',   1),
    (N'Carla Méndez', 'carla.mendez@planta.mx', 1),
    (N'Diego Ruiz',   'diego.ruiz@planta.mx',   1),
    (N'Luis Herrera', 'luis.herrera@planta.mx', 0);

INSERT INTO Repuestos (SKU, Descripcion, Existencia, UltimoUsuario) VALUES
    ('ROD-6204',  N'Rodamiento 6204',              3, 'carga_inicial'),
    ('BND-A42',   N'Banda en V A42',              25, 'carga_inicial'),
    ('FUS-30A',   N'Fusible 30 A',                40, 'carga_inicial'),
    ('SEN-IND12', N'Sensor inductivo M12',        18, 'carga_inicial'),
    ('VAL-SOL24', N'Válvula solenoide 24 V',      10, 'carga_inicial'),
    ('ACE-HID68', N'Aceite hidráulico ISO 68 (L)', 60, 'carga_inicial'),
    ('FIL-AIRE',  N'Filtro de aire',              15, 'carga_inicial'),
    ('CON-3P40',  N'Contactor de 40 A',            4, 'carga_inicial');

INSERT INTO Usuarios (NombreUsuario, PasswordHash, Rol, IdTecnico) VALUES
    ('admin',      'scrypt:32768:8:1$eNhIjbaDyOE9ZEXi$7e16f68681f37618412af3152f0859f4bd433fcfd78d87a1c90b857a6e5d8f35cb9bd273803c77c43287fa267b7177ab76b80c640afdcd8980a0c0d4df740181', 'Administrador', NULL),
    ('supervisor', 'scrypt:32768:8:1$HNs66OmTbybUX9xZ$2ab6a700e6353cb6a4c77d7c80126e28e6a73fb1129e8adf92a72f0e05c0203928bd620a536b1edd13ee2b277477363d2d2473df614d5f7f47dfc860e21f90d4', 'Supervisor', NULL),
    ('1001',       'scrypt:32768:8:1$3GZUVa0FpnaljOBs$c27d6d7c047f5a28e865a9d9918cb0e4b54f31ee28d7de2234ca4cd43ff5db68b7ef591b40f96fa9ec7ddf80867c347aff949f3e19e28e1038f2f546accc534f', 'Tecnico', 1),
    ('1002',       'scrypt:32768:8:1$Y9x8IS6SgVynbCeI$13677954c35fcc11d33d22f4ed1db3dfbe85e80b487d6b053d3b8051b500701f324d6f3c7a1681649e1ab2a3fd71a7543c62743707ccb82366d124ac2eaaeaec', 'Tecnico', 2),
    ('1003',       'scrypt:32768:8:1$PKcqqRZwv843bstZ$ed7d33a80798e686427735cd00d1b6aca0bbde046cf9455906d5d1b07418549a27a17d50eaf56c4fd3725187a0c20440d406ba17ac46c22da0aa989544f23dff', 'Tecnico', 3);

INSERT INTO Ordenes (IdEquipo, IdTecnico, IdTipoFalla, DescripcionFalla, Apertura, Estado, Prioridad, UltimoUsuario) VALUES
    ( 1, 5, 3, N'Fuga de aceite en el cilindro principal', DATEADD(DAY, -340, GETDATE()), 'Asignada', 2, 'carga_inicial'),
    (11, 5, 1, N'Se dispara el interruptor general',       DATEADD(DAY, -320, GETDATE()), 'Asignada', 1, 'carga_inicial'),
    ( 3, 1, 6, N'El robot no detecta la pieza',            DATEADD(DAY, -300, GETDATE()), 'Asignada', 3, 'carga_inicial'),
    ( 7, 2, 2, N'La banda se detiene sola',                DATEADD(DAY, -280, GETDATE()), 'Asignada', 2, 'carga_inicial'),
    ( 5, 3, 4, N'Baja presión en las pistolas de pintura', DATEADD(DAY, -255, GETDATE()), 'Asignada', 3, 'carga_inicial'),
    (12, 4, 5, N'El compresor se calienta demasiado',      DATEADD(DAY, -230, GETDATE()), 'Asignada', 2, 'carga_inicial'),
    ( 2, 1, 2, N'Golpeteo en el volante de la prensa',     DATEADD(DAY, -210, GETDATE()), 'Asignada', 3, 'carga_inicial'),
    ( 9, 2, 1, N'La envolvedora no enciende',              DATEADD(DAY, -190, GETDATE()), 'Asignada', 2, 'carga_inicial'),
    ( 6, 3, 6, N'El termopar marca mal la temperatura',    DATEADD(DAY, -170, GETDATE()), 'Asignada', 3, 'carga_inicial'),
    ( 4, 4, 1, N'Los electrodos se pegan al soldar',       DATEADD(DAY, -150, GETDATE()), 'Asignada', 4, 'carga_inicial'),
    ( 8, 1, 4, N'La atornilladora pierde fuerza',          DATEADD(DAY, -130, GETDATE()), 'Asignada', 3, 'carga_inicial'),
    (10, 2, 7, N'Guarda de seguridad rota',                DATEADD(DAY, -110, GETDATE()), 'Asignada', 1, 'carga_inicial'),
    ( 1, 3, 2, N'Desgaste en las guías del pistón',        DATEADD(DAY,  -85, GETDATE()), 'Asignada', 3, 'carga_inicial'),
    (11, 4, 1, N'Variación de voltaje en los tableros',    DATEADD(DAY,  -70, GETDATE()), 'Asignada', 2, 'carga_inicial'),
    ( 1, 1, 2, N'Ruido metálico al bajar el pistón',       DATEADD(DAY,  -55, GETDATE()), 'Asignada', 2, 'carga_inicial'),
    ( 3, 2, 6, N'Falla en el sensor de posición',          DATEADD(DAY,  -40, GETDATE()), 'Asignada', 3, 'carga_inicial'),
    ( 7, 3, 2, N'Rodillos de la banda trabados',           DATEADD(DAY,  -28, GETDATE()), 'Asignada', 3, 'carga_inicial'),
    ( 5, 4, 3, N'Fuga en la manguera hidráulica',          DATEADD(DAY,  -20, GETDATE()), 'Asignada', 2, 'carga_inicial'),
    ( 1, 2, 2, N'Vibración fuerte en la prensa',           DATEADD(DAY,  -12, GETDATE()), 'Asignada', 1, 'carga_inicial'),
    ( 9, 1, 5, N'Falta de lubricación en las cadenas',     DATEADD(DAY,   -6, GETDATE()), 'Asignada', 4, 'carga_inicial');

UPDATE Ordenes
SET FechaAsignacion = DATEADD(HOUR, 1, Apertura),
    Cierre          = DATEADD(HOUR, 3 + IdOrden % 20, Apertura),
    Estado          = 'Cerrada'
WHERE Estado = 'Asignada';

INSERT INTO Intervenciones (IdOrden, IdTecnico, Fecha, UltimoUsuario)
SELECT IdOrden, IdTecnico, DATEADD(MINUTE, -30, Cierre), 'carga_inicial'
FROM Ordenes
WHERE Estado = 'Cerrada';

OPEN SYMMETRIC KEY ClaveNotas DECRYPTION BY CERTIFICATE CertMantenimiento;

INSERT INTO NotasIntervencion (IdIntervencion, Diagnostico, NotaTecnica)
SELECT i.IdIntervencion,
       ENCRYPTBYKEY(KEY_GUID('ClaveNotas'), N'Se revisó: ' + o.DescripcionFalla + N'. Se corrigió la causa.'),
       ENCRYPTBYKEY(KEY_GUID('ClaveNotas'), N'Se probó el equipo con carga y quedó funcionando.')
FROM Intervenciones i
INNER JOIN Ordenes o ON o.IdOrden = i.IdOrden;

CLOSE SYMMETRIC KEY ClaveNotas;

INSERT INTO Consumos (IdIntervencion, IdRepuesto, Cantidad)
SELECT i.IdIntervencion,
       r.IdRepuesto,
       CASE WHEN o.IdTipoFalla = 3 THEN 4 ELSE 1 END
FROM Intervenciones i
INNER JOIN Ordenes o   ON o.IdOrden = i.IdOrden
INNER JOIN Repuestos r ON r.SKU = CASE o.IdTipoFalla
                                      WHEN 1 THEN 'FUS-30A'
                                      WHEN 2 THEN 'BND-A42'
                                      WHEN 3 THEN 'ACE-HID68'
                                      WHEN 4 THEN 'VAL-SOL24'
                                      WHEN 5 THEN 'ACE-HID68'
                                      WHEN 6 THEN 'SEN-IND12'
                                  END;

INSERT INTO Ordenes (IdEquipo, IdTecnico, IdTipoFalla, DescripcionFalla, Apertura, FechaAsignacion, Estado, Prioridad, UltimoUsuario) VALUES
    ( 1, NULL, 2, N'Ruido fuerte al bajar el pistón',            DATEADD(HOUR,  -5, GETDATE()), NULL,                          'Abierta',  1, 'supervisor'),
    ( 6, NULL, 1, N'El horno no llega a la temperatura',         DATEADD(HOUR, -20, GETDATE()), NULL,                          'Abierta',  2, 'supervisor'),
    (10, NULL, 6, N'El sensor de cajas no detecta',              DATEADD(DAY,   -2, GETDATE()), NULL,                          'Abierta',  3, '1002'),
    ( 7, 1,    2, N'Cambio de rodamientos en la banda',          DATEADD(DAY,   -1, GETDATE()), DATEADD(HOUR, -20, GETDATE()), 'Asignada', 2, 'supervisor'),
    ( 8, 2,    2, N'Cambio de rodamientos en la atornilladora',  DATEADD(DAY,   -1, GETDATE()), DATEADD(HOUR, -20, GETDATE()), 'Asignada', 2, 'supervisor'),
    ( 3, 3,    6, N'Calibrar el sensor de la pinza',             DATEADD(HOUR, -30, GETDATE()), DATEADD(HOUR, -28, GETDATE()), 'Asignada', 3, 'supervisor'),
    (11, 1,    1, N'Revisar tierras físicas del tablero',        DATEADD(DAY,   -2, GETDATE()), DATEADD(HOUR, -40, GETDATE()), 'Asignada', 3, 'supervisor'),
    ( 1, 4,    5, N'Engrasar la corona de la prensa',            DATEADD(DAY,   -3, GETDATE()), DATEADD(DAY,   -2, GETDATE()), 'Asignada', 5, 'supervisor');

UPDATE Equipos
SET Estado = 'En mantenimiento'
WHERE IdEquipo IN (SELECT IdEquipo FROM Ordenes WHERE Estado <> 'Cerrada');
GO

-- ==================== 5. VISTAS (Req. 5 y 6) ====================
CREATE VIEW vHistorialEquipos
AS
SELECT e.IdEquipo,
       e.Codigo   AS CodigoEquipo,
       e.Nombre   AS Equipo,
       e.Estado   AS EstadoEquipo,
       a.IdArea,
       a.Nombre   AS Area,
       o.IdOrden,
       o.Folio,
       tf.Nombre  AS TipoFalla,
       o.DescripcionFalla,
       o.Estado   AS EstadoOrden,
       o.Prioridad,
       CASE o.Prioridad
           WHEN 1 THEN 'Urgente'
           WHEN 2 THEN 'Alta'
           WHEN 3 THEN 'Normal'
           WHEN 4 THEN 'Baja'
           ELSE 'Puede esperar'
       END        AS ClasificacionPrioridad,
       CASE o.Prioridad
           WHEN 1 THEN 4
           WHEN 2 THEN 24
           WHEN 3 THEN 72
           WHEN 4 THEN 168
           ELSE 336
       END        AS HorasObjetivo,
       o.IdTecnico,
       t.Nombre   AS Tecnico,
       o.Apertura,
       o.FechaAsignacion,
       o.Cierre,
       DATEDIFF(HOUR, o.Apertura, o.Cierre) AS HorasResolucion
FROM Equipos e
INNER JOIN Areas a       ON a.IdArea = e.IdArea
INNER JOIN Ordenes o     ON o.IdEquipo = e.IdEquipo
INNER JOIN TiposFalla tf ON tf.IdTipoFalla = o.IdTipoFalla
LEFT JOIN Tecnicos t     ON t.IdTecnico = o.IdTecnico;
GO

CREATE VIEW vIntervencionesCompleta
AS
SELECT i.IdIntervencion,
       i.IdOrden,
       i.IdTecnico,
       i.Fecha,
       CONVERT(NVARCHAR(2000), DECRYPTBYKEY(n.Diagnostico)) AS Diagnostico,
       CONVERT(NVARCHAR(2000), DECRYPTBYKEY(n.NotaTecnica)) AS NotaTecnica
FROM Intervenciones i
INNER JOIN NotasIntervencion n ON n.IdIntervencion = i.IdIntervencion;
GO

CREATE VIEW vRankingEquiposFallas
AS
SELECT e.IdEquipo,
       e.Codigo,
       e.Nombre         AS Equipo,
       a.Nombre         AS Area,
       COUNT(o.IdOrden) AS TotalFallas,
       DENSE_RANK() OVER (ORDER BY COUNT(o.IdOrden) DESC) AS Ranking
FROM Equipos e
INNER JOIN Areas a  ON a.IdArea = e.IdArea
LEFT JOIN Ordenes o ON o.IdEquipo = e.IdEquipo
GROUP BY e.IdEquipo, e.Codigo, e.Nombre, a.Nombre;
GO

-- ==================== 6. TRIGGERS (Req. 1 y 4) ====================
CREATE TRIGGER trg_Ordenes_Reglas
ON Ordenes
AFTER INSERT, UPDATE
AS
BEGIN
    IF EXISTS (SELECT 1 FROM inserted i
               WHERE NOT EXISTS (SELECT 1 FROM deleted d WHERE d.IdOrden = i.IdOrden)
                 AND (i.Estado <> 'Abierta' OR i.IdTecnico IS NOT NULL))
    BEGIN
        RAISERROR('Regla: una orden nueva debe registrarse como Abierta y sin técnico.', 16, 1);
        ROLLBACK TRANSACTION;
    END
    ELSE IF EXISTS (SELECT 1 FROM inserted i
                    INNER JOIN deleted d ON d.IdOrden = i.IdOrden
                    WHERE d.Estado = 'Cerrada'
                       OR (d.Estado = 'Abierta'  AND i.Estado NOT IN ('Abierta', 'Asignada'))
                       OR (d.Estado = 'Asignada' AND i.Estado NOT IN ('Asignada', 'Cerrada')))
    BEGIN
        RAISERROR('Regla: la orden solo avanza de Abierta a Asignada y de Asignada a Cerrada.', 16, 1);
        ROLLBACK TRANSACTION;
    END
    ELSE IF EXISTS (SELECT 1 FROM inserted i
                    INNER JOIN deleted d  ON d.IdOrden = i.IdOrden
                    INNER JOIN Tecnicos t ON t.IdTecnico = i.IdTecnico
                    WHERE t.Activo = 0
                      AND (d.IdTecnico IS NULL OR d.IdTecnico <> i.IdTecnico))
    BEGIN
        RAISERROR('Regla: solo se puede asignar a un técnico activo.', 16, 1);
        ROLLBACK TRANSACTION;
    END
    ELSE IF EXISTS (SELECT 1 FROM inserted i
                    INNER JOIN deleted d ON d.IdOrden = i.IdOrden
                    WHERE i.Estado = 'Cerrada' AND d.Estado <> 'Cerrada'
                      AND NOT EXISTS (SELECT 1 FROM Intervenciones v WHERE v.IdOrden = i.IdOrden))
    BEGIN
        RAISERROR('Regla: no se puede cerrar una orden sin una reparación registrada.', 16, 1);
        ROLLBACK TRANSACTION;
    END
END
GO

CREATE TRIGGER trg_Ordenes_EstadoEquipo
ON Ordenes
AFTER INSERT, UPDATE
AS
BEGIN
    UPDATE Equipos
    SET Estado = CASE
                     WHEN EXISTS (SELECT 1 FROM Ordenes o
                                  WHERE o.IdEquipo = Equipos.IdEquipo
                                    AND o.Estado IN ('Abierta', 'Asignada'))
                         THEN 'En mantenimiento'
                     ELSE 'Cerrado'
                 END
    WHERE Estado <> 'Dado de baja'
      AND IdEquipo IN (SELECT IdEquipo FROM inserted
                       UNION
                       SELECT IdEquipo FROM deleted);
END
GO

CREATE TRIGGER trg_Ordenes_Auditoria
ON Ordenes
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    DECLARE @DesdeLaPagina BIT = 0;
    IF UPDATE(UltimoUsuario) SET @DesdeLaPagina = 1;

    INSERT INTO AuditoriaOrdenes (Operacion, UsuarioApp, IdOrden, Folio,
                                  EstadoAnterior, EstadoNuevo,
                                  IdTecnicoAnterior, IdTecnicoNuevo,
                                  PrioridadAnterior, PrioridadNueva,
                                  CierreAnterior, CierreNuevo)
    SELECT CASE WHEN d.IdOrden IS NULL THEN 'INSERT' ELSE 'UPDATE' END,
           CASE WHEN @DesdeLaPagina = 1 THEN i.UltimoUsuario END, i.IdOrden, i.Folio,
           d.Estado,    i.Estado,
           d.IdTecnico, i.IdTecnico,
           d.Prioridad, i.Prioridad,
           d.Cierre,    i.Cierre
    FROM inserted i
    LEFT JOIN deleted d ON d.IdOrden = i.IdOrden;

    INSERT INTO AuditoriaOrdenes (Operacion, IdOrden, Folio,
                                  EstadoAnterior, IdTecnicoAnterior, PrioridadAnterior, CierreAnterior)
    SELECT 'DELETE', d.IdOrden, d.Folio,
           d.Estado, d.IdTecnico, d.Prioridad, d.Cierre
    FROM deleted d
    WHERE NOT EXISTS (SELECT 1 FROM inserted i WHERE i.IdOrden = d.IdOrden);
END
GO

CREATE TRIGGER trg_Intervenciones_Auditoria
ON Intervenciones
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    DECLARE @DesdeLaPagina BIT = 0;
    IF UPDATE(UltimoUsuario) SET @DesdeLaPagina = 1;

    INSERT INTO AuditoriaIntervenciones (Operacion, UsuarioApp, IdIntervencion,
                                         IdOrdenAnterior, IdOrdenNuevo,
                                         IdTecnicoAnterior, IdTecnicoNuevo,
                                         FechaAnterior, FechaNueva)
    SELECT CASE WHEN d.IdIntervencion IS NULL THEN 'INSERT' ELSE 'UPDATE' END,
           CASE WHEN @DesdeLaPagina = 1 THEN i.UltimoUsuario END, i.IdIntervencion,
           d.IdOrden,   i.IdOrden,
           d.IdTecnico, i.IdTecnico,
           d.Fecha,     i.Fecha
    FROM inserted i
    LEFT JOIN deleted d ON d.IdIntervencion = i.IdIntervencion;

    INSERT INTO AuditoriaIntervenciones (Operacion, IdIntervencion,
                                         IdOrdenAnterior, IdTecnicoAnterior, FechaAnterior)
    SELECT 'DELETE', d.IdIntervencion,
           d.IdOrden, d.IdTecnico, d.Fecha
    FROM deleted d
    WHERE NOT EXISTS (SELECT 1 FROM inserted i WHERE i.IdIntervencion = d.IdIntervencion);
END
GO

CREATE TRIGGER trg_Repuestos_Auditoria
ON Repuestos
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    DECLARE @DesdeLaPagina BIT = 0;
    IF UPDATE(UltimoUsuario) SET @DesdeLaPagina = 1;

    INSERT INTO AuditoriaRepuestos (Operacion, UsuarioApp, IdRepuesto, SKU,
                                    DescripcionAnterior, DescripcionNueva,
                                    ExistenciaAnterior, ExistenciaNueva)
    SELECT CASE WHEN d.IdRepuesto IS NULL THEN 'INSERT' ELSE 'UPDATE' END,
           CASE WHEN @DesdeLaPagina = 1 THEN i.UltimoUsuario END, i.IdRepuesto, i.SKU,
           d.Descripcion, i.Descripcion,
           d.Existencia,  i.Existencia
    FROM inserted i
    LEFT JOIN deleted d ON d.IdRepuesto = i.IdRepuesto;

    INSERT INTO AuditoriaRepuestos (Operacion, IdRepuesto, SKU,
                                    DescripcionAnterior, ExistenciaAnterior)
    SELECT 'DELETE', d.IdRepuesto, d.SKU,
           d.Descripcion, d.Existencia
    FROM deleted d
    WHERE NOT EXISTS (SELECT 1 FROM inserted i WHERE i.IdRepuesto = d.IdRepuesto);
END
GO

-- ==================== 7. PROCEDIMIENTOS ALMACENADOS (Req. 2, 3, 6 y 8) ====================
CREATE PROCEDURE sp_RegistrarError
    @IdUsuario     INT = NULL,
    @Procedimiento NVARCHAR(128) = NULL
AS
BEGIN
    DECLARE @Mensaje NVARCHAR(4000) = ERROR_MESSAGE();
    DECLARE @Usuario VARCHAR(50) = (SELECT NombreUsuario FROM Usuarios WHERE IdUsuario = @IdUsuario);

    INSERT INTO ErroresLog (UsuarioApp, Procedimiento, Numero, Severidad, Estado, Linea, Mensaje)
    VALUES (@Usuario, @Procedimiento, ERROR_NUMBER(), ERROR_SEVERITY(), ERROR_STATE(), ERROR_LINE(), @Mensaje);

    RAISERROR('%s', 16, 1, @Mensaje);
END
GO

CREATE PROCEDURE sp_ValidarRol
    @IdUsuario INT,
    @Rol1      VARCHAR(20),
    @Rol2      VARCHAR(20) = '',
    @Rol3      VARCHAR(20) = ''
AS
BEGIN
    DECLARE @Rol VARCHAR(20) = (SELECT Rol FROM Usuarios WHERE IdUsuario = @IdUsuario AND Activo = 1);

    IF @Rol IS NULL
        RAISERROR('Usuario inexistente o desactivado. Vuelve a iniciar sesión.', 16, 1);
    ELSE IF @Rol NOT IN (@Rol1, @Rol2, @Rol3)
        RAISERROR('Permiso denegado: tu rol (%s) no puede hacer esto.', 16, 1, @Rol);
END
GO

-- Inicio de sesión y registro

CREATE PROCEDURE sp_Login_ObtenerUsuario
    @NombreUsuario VARCHAR(50)
AS
BEGIN
    SELECT u.IdUsuario, u.NombreUsuario, u.PasswordHash, u.Rol, u.IdTecnico, t.Nombre AS NombreTecnico
    FROM Usuarios u
    LEFT JOIN Tecnicos t ON t.IdTecnico = u.IdTecnico
    WHERE u.NombreUsuario = @NombreUsuario
      AND u.Activo = 1;
END
GO

CREATE PROCEDURE sp_Usuario_Registrar
    @Nombre       NVARCHAR(100),
    @Correo       VARCHAR(150),
    @PasswordHash VARCHAR(255)
AS
BEGIN
    BEGIN TRY
        DECLARE @IdTecnico INT, @Usuario VARCHAR(50);
        SET @Nombre = TRIM(@Nombre);
        SET @Correo = LOWER(TRIM(@Correo));

        IF LEN(ISNULL(@Nombre, '')) < 3
            RAISERROR('Escribe tu nombre completo.', 16, 1);

        IF @Nombre LIKE '%[0-9]%'
            RAISERROR('El nombre no puede llevar números: los números son los ID para entrar.', 16, 1);
        IF EXISTS (SELECT 1 FROM Usuarios WHERE NombreUsuario = @Nombre)
            RAISERROR('Ese nombre ya es el usuario de otra cuenta.', 16, 1);
        IF EXISTS (SELECT 1 FROM Tecnicos WHERE Nombre = @Nombre)
            RAISERROR('Ya hay un técnico registrado con ese nombre.', 16, 1);
        IF ISNULL(@Correo, '') NOT LIKE '%@%.%'
            RAISERROR('El correo no es válido (ejemplo: nombre@planta.mx).', 16, 1);
        IF EXISTS (SELECT 1 FROM Tecnicos WHERE Correo = @Correo)
            RAISERROR('Ese correo ya está registrado.', 16, 1);

        IF ISNULL(@PasswordHash, '') NOT LIKE 'scrypt:%' AND ISNULL(@PasswordHash, '') NOT LIKE 'pbkdf2:%'
            RAISERROR('La contraseña debe llegar como hash desde la página, no en texto plano.', 16, 1);

        BEGIN TRANSACTION;
            INSERT INTO Tecnicos (Nombre, Correo, Activo) VALUES (@Nombre, @Correo, 1);
            SET @IdTecnico = SCOPE_IDENTITY();
            SET @Usuario = CAST(1000 + @IdTecnico AS VARCHAR(50));

            INSERT INTO Usuarios (NombreUsuario, PasswordHash, Rol, IdTecnico)
            VALUES (@Usuario, @PasswordHash, 'Tecnico', @IdTecnico);
        COMMIT TRANSACTION;

        SELECT @Usuario AS NombreUsuario, @Nombre AS Nombre;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError NULL, 'sp_Usuario_Registrar';
    END CATCH
END
GO

-- Catálogos (Administrador)

CREATE PROCEDURE sp_Area_Guardar
    @IdUsuario INT,
    @IdArea    INT = NULL,
    @Nombre    NVARCHAR(80)
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador';
        IF LEN(ISNULL(@Nombre, '')) = 0
            RAISERROR('El nombre del área es obligatorio.', 16, 1);

        IF @IdArea IS NULL
        BEGIN
            INSERT INTO Areas (Nombre) VALUES (@Nombre);
            SET @IdArea = SCOPE_IDENTITY();
        END
        ELSE
        BEGIN
            UPDATE Areas SET Nombre = @Nombre WHERE IdArea = @IdArea;
            IF @@ROWCOUNT = 0
                RAISERROR('El área no existe.', 16, 1);
        END

        SELECT @IdArea AS IdArea;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Area_Guardar';
    END CATCH
END
GO

CREATE PROCEDURE sp_TipoFalla_Guardar
    @IdUsuario   INT,
    @IdTipoFalla INT = NULL,
    @Nombre      NVARCHAR(80)
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador';
        IF LEN(ISNULL(@Nombre, '')) = 0
            RAISERROR('El nombre del tipo de falla es obligatorio.', 16, 1);

        IF @IdTipoFalla IS NULL
        BEGIN
            INSERT INTO TiposFalla (Nombre) VALUES (@Nombre);
            SET @IdTipoFalla = SCOPE_IDENTITY();
        END
        ELSE
        BEGIN
            UPDATE TiposFalla SET Nombre = @Nombre WHERE IdTipoFalla = @IdTipoFalla;
            IF @@ROWCOUNT = 0
                RAISERROR('El tipo de falla no existe.', 16, 1);
        END

        SELECT @IdTipoFalla AS IdTipoFalla;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_TipoFalla_Guardar';
    END CATCH
END
GO

CREATE PROCEDURE sp_Equipo_Guardar
    @IdUsuario INT,
    @IdEquipo  INT = NULL,
    @IdArea    INT,
    @Codigo    VARCHAR(20),
    @Nombre    NVARCHAR(100),
    @DarDeBaja BIT = 0
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador';
        IF NOT EXISTS (SELECT 1 FROM Areas WHERE IdArea = @IdArea)
            RAISERROR('El área indicada no existe.', 16, 1);
        IF @DarDeBaja = 1 AND EXISTS (SELECT 1 FROM Ordenes WHERE IdEquipo = @IdEquipo AND Estado <> 'Cerrada')
            RAISERROR('Regla: el equipo tiene órdenes sin cerrar; ciérralas antes de darlo de baja.', 16, 1);

        IF @IdEquipo IS NULL
        BEGIN
            INSERT INTO Equipos (IdArea, Codigo, Nombre) VALUES (@IdArea, @Codigo, @Nombre);
            SET @IdEquipo = SCOPE_IDENTITY();
        END
        ELSE
        BEGIN
            UPDATE Equipos SET IdArea = @IdArea, Codigo = @Codigo, Nombre = @Nombre WHERE IdEquipo = @IdEquipo;
            IF @@ROWCOUNT = 0
                RAISERROR('El equipo no existe.', 16, 1);
        END

        IF @DarDeBaja = 1
            UPDATE Equipos SET Estado = 'Dado de baja' WHERE IdEquipo = @IdEquipo;
        ELSE
            UPDATE Equipos SET Estado = 'Cerrado' WHERE IdEquipo = @IdEquipo AND Estado = 'Dado de baja';

        SELECT @IdEquipo AS IdEquipo;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Equipo_Guardar';
    END CATCH
END
GO

CREATE PROCEDURE sp_Tecnico_Guardar
    @IdUsuario INT,
    @IdTecnico INT = NULL,
    @Nombre    NVARCHAR(100),
    @Correo    VARCHAR(150),
    @Activo    BIT = 1
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador';

        IF @Activo = 0 AND EXISTS (SELECT 1 FROM Ordenes WHERE IdTecnico = @IdTecnico AND Estado = 'Asignada')
            RAISERROR('Regla: el técnico tiene órdenes asignadas; reasígnalas antes de desactivarlo.', 16, 1);

        IF @Nombre LIKE '%[0-9]%'
            RAISERROR('El nombre no puede llevar números: los números son los ID para entrar.', 16, 1);
        IF EXISTS (SELECT 1 FROM Tecnicos WHERE Nombre = @Nombre AND IdTecnico <> ISNULL(@IdTecnico, 0))
            RAISERROR('Ya hay un técnico registrado con ese nombre.', 16, 1);

        IF @IdTecnico IS NULL
        BEGIN
            INSERT INTO Tecnicos (Nombre, Correo, Activo) VALUES (@Nombre, @Correo, @Activo);
            SET @IdTecnico = SCOPE_IDENTITY();
        END
        ELSE
        BEGIN
            UPDATE Tecnicos SET Nombre = @Nombre, Correo = @Correo, Activo = @Activo WHERE IdTecnico = @IdTecnico;
            IF @@ROWCOUNT = 0
                RAISERROR('El técnico no existe.', 16, 1);
        END

        SELECT @IdTecnico AS IdTecnico;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Tecnico_Guardar';
    END CATCH
END
GO

CREATE PROCEDURE sp_Repuesto_Guardar
    @IdUsuario         INT,
    @IdRepuesto        INT = NULL,
    @SKU               VARCHAR(30),
    @Descripcion       NVARCHAR(120),
    @ExistenciaInicial INT = 0
AS
BEGIN
    BEGIN TRY
        DECLARE @Usuario VARCHAR(50);
        EXEC sp_ValidarRol @IdUsuario, 'Administrador';
        SELECT @Usuario = NombreUsuario FROM Usuarios WHERE IdUsuario = @IdUsuario;

        IF @IdRepuesto IS NULL
        BEGIN
            INSERT INTO Repuestos (SKU, Descripcion, Existencia, UltimoUsuario)
            VALUES (@SKU, @Descripcion, @ExistenciaInicial, @Usuario);
            SET @IdRepuesto = SCOPE_IDENTITY();
        END
        ELSE
        BEGIN
            UPDATE Repuestos SET SKU = @SKU, Descripcion = @Descripcion, UltimoUsuario = @Usuario
            WHERE IdRepuesto = @IdRepuesto;
            IF @@ROWCOUNT = 0
                RAISERROR('El repuesto no existe.', 16, 1);
        END

        SELECT @IdRepuesto AS IdRepuesto;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Repuesto_Guardar';
    END CATCH
END
GO

CREATE PROCEDURE sp_Repuesto_AjustarExistencia
    @IdUsuario  INT,
    @IdRepuesto INT,
    @Cantidad   INT
AS
BEGIN
    BEGIN TRY
        DECLARE @Usuario VARCHAR(50);
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor';
        SELECT @Usuario = NombreUsuario FROM Usuarios WHERE IdUsuario = @IdUsuario;

        IF ISNULL(@Cantidad, 0) = 0
            RAISERROR('Escribe una cantidad distinta de cero.', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM Repuestos WHERE IdRepuesto = @IdRepuesto)
            RAISERROR('El repuesto no existe.', 16, 1);

        UPDATE Repuestos
        SET Existencia    = Existencia + @Cantidad,
            UltimoUsuario = @Usuario
        WHERE IdRepuesto = @IdRepuesto
          AND Existencia + @Cantidad >= 0;

        IF @@ROWCOUNT = 0
            RAISERROR('Existencia insuficiente: no puedes quitar más piezas de las que hay.', 16, 1);

        SELECT IdRepuesto, SKU, Existencia FROM Repuestos WHERE IdRepuesto = @IdRepuesto;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Repuesto_AjustarExistencia';
    END CATCH
END
GO

CREATE PROCEDURE sp_Usuario_Guardar
    @IdUsuario         INT,
    @IdUsuarioObjetivo INT = NULL,
    @NombreUsuario     VARCHAR(50),
    @PasswordHash      VARCHAR(255) = NULL,
    @Rol               VARCHAR(20),
    @IdTecnico         INT = NULL,
    @Activo            BIT = 1
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador';

        IF @Rol NOT IN ('Administrador', 'Supervisor', 'Tecnico')
            RAISERROR('Rol inválido.', 16, 1);
        IF @Rol = 'Tecnico' AND NOT EXISTS (SELECT 1 FROM Tecnicos WHERE IdTecnico = @IdTecnico)
            RAISERROR('Una cuenta de técnico debe ligarse a un técnico que exista.', 16, 1);
        IF @Rol = 'Tecnico' AND EXISTS (SELECT 1 FROM Usuarios
                                        WHERE IdTecnico = @IdTecnico
                                          AND IdUsuario <> ISNULL(@IdUsuarioObjetivo, 0))
            RAISERROR('Ese técnico ya tiene una cuenta.', 16, 1);
        IF @IdUsuarioObjetivo = @IdUsuario AND (@Activo = 0 OR @Rol <> 'Administrador')
            RAISERROR('Regla: un administrador no puede quitarse su propio acceso.', 16, 1);
        IF @PasswordHash IS NOT NULL AND @PasswordHash NOT LIKE 'scrypt:%' AND @PasswordHash NOT LIKE 'pbkdf2:%'
            RAISERROR('La contraseña debe llegar como hash desde la página, no en texto plano.', 16, 1);

        IF @Rol <> 'Tecnico'
            SET @IdTecnico = NULL;

        IF @Rol = 'Tecnico'
            SET @NombreUsuario = CAST(1000 + @IdTecnico AS VARCHAR(50));
        ELSE IF @NombreUsuario NOT LIKE '%[^0-9]%'
            RAISERROR('Un usuario de puros números está reservado para el ID de un técnico.', 16, 1);

        IF @IdUsuarioObjetivo IS NULL
        BEGIN
            IF @PasswordHash IS NULL
                RAISERROR('La contraseña es obligatoria al crear una cuenta.', 16, 1);
            INSERT INTO Usuarios (NombreUsuario, PasswordHash, Rol, IdTecnico, Activo)
            VALUES (@NombreUsuario, @PasswordHash, @Rol, @IdTecnico, @Activo);
            SET @IdUsuarioObjetivo = SCOPE_IDENTITY();
        END
        ELSE
        BEGIN
            UPDATE Usuarios
            SET NombreUsuario = @NombreUsuario,
                PasswordHash  = ISNULL(@PasswordHash, PasswordHash),
                Rol           = @Rol,
                IdTecnico     = @IdTecnico,
                Activo        = @Activo
            WHERE IdUsuario = @IdUsuarioObjetivo;
            IF @@ROWCOUNT = 0
                RAISERROR('La cuenta no existe.', 16, 1);
        END

        SELECT @IdUsuarioObjetivo AS IdUsuario;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Usuario_Guardar';
    END CATCH
END
GO

CREATE PROCEDURE sp_Catalogo_Listar
    @IdUsuario   INT,
    @Catalogo    VARCHAR(20),
    @SoloActivos BIT = 0
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor', 'Tecnico';

        IF @Catalogo = 'Areas'
            SELECT IdArea, Nombre FROM Areas ORDER BY Nombre;
        ELSE IF @Catalogo = 'TiposFalla'
            SELECT IdTipoFalla, Nombre FROM TiposFalla ORDER BY Nombre;
        ELSE IF @Catalogo = 'Equipos'
            SELECT e.IdEquipo, e.Codigo, e.Nombre, e.Estado, e.IdArea, a.Nombre AS Area
            FROM Equipos e
            INNER JOIN Areas a ON a.IdArea = e.IdArea
            WHERE @SoloActivos = 0 OR e.Estado <> 'Dado de baja'
            ORDER BY e.Codigo;
        ELSE IF @Catalogo = 'Tecnicos'
            SELECT IdTecnico, Nombre, Correo, Activo FROM Tecnicos
            WHERE @SoloActivos = 0 OR Activo = 1
            ORDER BY Nombre;
        ELSE IF @Catalogo = 'Repuestos'
            SELECT IdRepuesto, SKU, Descripcion, Existencia FROM Repuestos ORDER BY SKU;
        ELSE IF @Catalogo = 'Usuarios'
        BEGIN
            EXEC sp_ValidarRol @IdUsuario, 'Administrador';
            SELECT u.IdUsuario, u.NombreUsuario, u.Rol, u.IdTecnico, t.Nombre AS Tecnico, u.Activo, u.FechaAlta
            FROM Usuarios u
            LEFT JOIN Tecnicos t ON t.IdTecnico = u.IdTecnico
            ORDER BY u.Rol, u.NombreUsuario;
        END
        ELSE
            RAISERROR('Ese catálogo no existe.', 16, 1);
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Catalogo_Listar';
    END CATCH
END
GO

-- Órdenes (Req. 3)

CREATE PROCEDURE sp_AbrirOrden
    @IdUsuario        INT,
    @IdEquipo         INT,
    @IdTipoFalla      INT,
    @DescripcionFalla NVARCHAR(500),
    @Prioridad        TINYINT = NULL
AS
BEGIN
    BEGIN TRY
        DECLARE @Rol VARCHAR(20), @Usuario VARCHAR(50), @FallasRecientes INT, @IdOrden INT;
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor', 'Tecnico';
        SELECT @Rol = Rol, @Usuario = NombreUsuario FROM Usuarios WHERE IdUsuario = @IdUsuario;

        IF NOT EXISTS (SELECT 1 FROM Equipos WHERE IdEquipo = @IdEquipo AND Estado <> 'Dado de baja')
            RAISERROR('El equipo no existe o está dado de baja.', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM TiposFalla WHERE IdTipoFalla = @IdTipoFalla)
            RAISERROR('El tipo de falla no existe.', 16, 1);
        IF LEN(ISNULL(@DescripcionFalla, '')) = 0
            RAISERROR('La descripción de la falla es obligatoria.', 16, 1);

        IF @Rol <> 'Supervisor' OR @Prioridad IS NULL
        BEGIN
            SELECT @FallasRecientes = COUNT(*)
            FROM Ordenes
            WHERE IdEquipo = @IdEquipo
              AND Apertura >= DATEADD(DAY, -30, GETDATE());

            SET @Prioridad = CASE
                                 WHEN @FallasRecientes >= 3 THEN 1
                                 WHEN @FallasRecientes = 2 THEN 2
                                 ELSE 3
                             END;
        END

        IF @Prioridad NOT BETWEEN 1 AND 5
            RAISERROR('La prioridad va de 1 (urgente) a 5 (puede esperar).', 16, 1);

        INSERT INTO Ordenes (IdEquipo, IdTipoFalla, DescripcionFalla, Prioridad, UltimoUsuario)
        VALUES (@IdEquipo, @IdTipoFalla, @DescripcionFalla, @Prioridad, @Usuario);
        SET @IdOrden = SCOPE_IDENTITY();

        SELECT IdOrden, Folio, Prioridad, ClasificacionPrioridad
        FROM vHistorialEquipos
        WHERE IdOrden = @IdOrden;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_AbrirOrden';
    END CATCH
END
GO

CREATE PROCEDURE sp_AsignarTecnico
    @IdUsuario INT,
    @IdOrden   INT,
    @IdTecnico INT
AS
BEGIN
    BEGIN TRY
        DECLARE @Estado VARCHAR(20), @Usuario VARCHAR(50);
        EXEC sp_ValidarRol @IdUsuario, 'Supervisor';
        SELECT @Usuario = NombreUsuario FROM Usuarios WHERE IdUsuario = @IdUsuario;

        SELECT @Estado = Estado FROM Ordenes WHERE IdOrden = @IdOrden;
        IF @Estado IS NULL
            RAISERROR('La orden no existe.', 16, 1);
        IF @Estado = 'Cerrada'
            RAISERROR('La orden ya está cerrada.', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM Tecnicos WHERE IdTecnico = @IdTecnico AND Activo = 1)
            RAISERROR('Regla: solo se puede asignar a un técnico activo.', 16, 1);

        UPDATE Ordenes
        SET IdTecnico       = @IdTecnico,
            Estado          = 'Asignada',
            FechaAsignacion = GETDATE(),
            UltimoUsuario   = @Usuario
        WHERE IdOrden = @IdOrden;

        SELECT o.IdOrden, o.Folio, o.Estado, o.IdTecnico, t.Nombre AS Tecnico, t.Correo
        FROM Ordenes o
        INNER JOIN Tecnicos t ON t.IdTecnico = o.IdTecnico
        WHERE o.IdOrden = @IdOrden;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_AsignarTecnico';
    END CATCH
END
GO

CREATE PROCEDURE sp_CambiarPrioridad
    @IdUsuario INT,
    @IdOrden   INT,
    @Prioridad TINYINT
AS
BEGIN
    BEGIN TRY
        DECLARE @Usuario VARCHAR(50);
        EXEC sp_ValidarRol @IdUsuario, 'Supervisor';
        SELECT @Usuario = NombreUsuario FROM Usuarios WHERE IdUsuario = @IdUsuario;

        IF ISNULL(@Prioridad, 0) NOT BETWEEN 1 AND 5
            RAISERROR('La prioridad va de 1 (urgente) a 5 (puede esperar).', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden)
            RAISERROR('La orden no existe.', 16, 1);
        IF EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND Estado = 'Cerrada')
            RAISERROR('La orden ya está cerrada.', 16, 1);

        UPDATE Ordenes
        SET Prioridad     = @Prioridad,
            UltimoUsuario = @Usuario
        WHERE IdOrden = @IdOrden;

        SELECT IdOrden, Folio, Prioridad FROM Ordenes WHERE IdOrden = @IdOrden;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_CambiarPrioridad';
    END CATCH
END
GO

CREATE PROCEDURE sp_RegistrarIntervencion
    @IdUsuario   INT,
    @IdOrden     INT,
    @Diagnostico NVARCHAR(2000),
    @NotaTecnica NVARCHAR(2000) = NULL,
    @IdRepuesto1 INT = NULL, @Cantidad1 INT = NULL,
    @IdRepuesto2 INT = NULL, @Cantidad2 INT = NULL,
    @IdRepuesto3 INT = NULL, @Cantidad3 INT = NULL,
    @Cerrar      BIT = 0
AS
BEGIN
    BEGIN TRY
        DECLARE @IdTecnico INT, @Usuario VARCHAR(50), @IdIntervencion INT, @Descontados INT;
        DECLARE @Piezas TABLE (IdRepuesto INT, Cantidad INT);

        EXEC sp_ValidarRol @IdUsuario, 'Tecnico';
        SELECT @IdTecnico = IdTecnico, @Usuario = NombreUsuario FROM Usuarios WHERE IdUsuario = @IdUsuario;

        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden)
            RAISERROR('La orden no existe.', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND IdTecnico = @IdTecnico)
            RAISERROR('Permiso denegado: la orden no está asignada a este técnico.', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND Estado = 'Asignada')
            RAISERROR('La orden debe estar en estado Asignada.', 16, 1);
        IF LEN(ISNULL(@Diagnostico, '')) = 0
            RAISERROR('El diagnóstico es obligatorio.', 16, 1);

        INSERT INTO @Piezas (IdRepuesto, Cantidad)
        VALUES (@IdRepuesto1, @Cantidad1), (@IdRepuesto2, @Cantidad2), (@IdRepuesto3, @Cantidad3);
        DELETE FROM @Piezas WHERE IdRepuesto IS NULL;

        IF EXISTS (SELECT 1 FROM @Piezas WHERE Cantidad IS NULL OR Cantidad <= 0)
            RAISERROR('La cantidad consumida debe ser positiva.', 16, 1);
        IF EXISTS (SELECT IdRepuesto FROM @Piezas GROUP BY IdRepuesto HAVING COUNT(*) > 1)
            RAISERROR('Elegiste el mismo repuesto dos veces; pon la cantidad total en un solo renglón.', 16, 1);
        IF EXISTS (SELECT 1 FROM @Piezas WHERE IdRepuesto NOT IN (SELECT IdRepuesto FROM Repuestos))
            RAISERROR('El repuesto indicado no existe.', 16, 1);

        BEGIN TRANSACTION;

            INSERT INTO Intervenciones (IdOrden, IdTecnico, UltimoUsuario)
            VALUES (@IdOrden, @IdTecnico, @Usuario);
            SET @IdIntervencion = SCOPE_IDENTITY();

            OPEN SYMMETRIC KEY ClaveNotas DECRYPTION BY CERTIFICATE CertMantenimiento;
            INSERT INTO NotasIntervencion (IdIntervencion, Diagnostico, NotaTecnica)
            VALUES (@IdIntervencion,
                    ENCRYPTBYKEY(KEY_GUID('ClaveNotas'), @Diagnostico),
                    ENCRYPTBYKEY(KEY_GUID('ClaveNotas'), @NotaTecnica));
            CLOSE SYMMETRIC KEY ClaveNotas;

            UPDATE r
            SET r.Existencia    = r.Existencia - p.Cantidad,
                r.UltimoUsuario = @Usuario
            FROM Repuestos r
            INNER JOIN @Piezas p ON p.IdRepuesto = r.IdRepuesto
            WHERE r.Existencia >= p.Cantidad;

            SET @Descontados = @@ROWCOUNT;
            IF @Descontados < (SELECT COUNT(*) FROM @Piezas)
                RAISERROR('Existencia insuficiente: no hay suficientes piezas. No se guardó nada.', 16, 1);

            INSERT INTO Consumos (IdIntervencion, IdRepuesto, Cantidad)
            SELECT @IdIntervencion, IdRepuesto, Cantidad FROM @Piezas;

            IF @Cerrar = 1
                UPDATE Ordenes
                SET Estado = 'Cerrada', Cierre = GETDATE(), UltimoUsuario = @Usuario
                WHERE IdOrden = @IdOrden;
        COMMIT TRANSACTION;

        SELECT o.IdOrden, o.Folio, o.Estado, o.Cierre, @IdIntervencion AS IdIntervencion,
               e.Codigo AS Equipo, e.Estado AS EstadoEquipo
        FROM Ordenes o
        INNER JOIN Equipos e ON e.IdEquipo = o.IdEquipo
        WHERE o.IdOrden = @IdOrden;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_RegistrarIntervencion';
    END CATCH
END
GO

CREATE PROCEDURE sp_CerrarOrden
    @IdUsuario INT,
    @IdOrden   INT
AS
BEGIN
    BEGIN TRY
        DECLARE @IdTecnico INT, @Usuario VARCHAR(50);
        EXEC sp_ValidarRol @IdUsuario, 'Tecnico';
        SELECT @IdTecnico = IdTecnico, @Usuario = NombreUsuario FROM Usuarios WHERE IdUsuario = @IdUsuario;

        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden)
            RAISERROR('La orden no existe.', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND IdTecnico = @IdTecnico)
            RAISERROR('Permiso denegado: la orden no está asignada a este técnico.', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND Estado = 'Asignada')
            RAISERROR('La orden debe estar en estado Asignada.', 16, 1);
        IF NOT EXISTS (SELECT 1 FROM Intervenciones WHERE IdOrden = @IdOrden)
            RAISERROR('No se puede cerrar: la orden no tiene una reparación registrada.', 16, 1);

        UPDATE Ordenes
        SET Estado = 'Cerrada', Cierre = GETDATE(), UltimoUsuario = @Usuario
        WHERE IdOrden = @IdOrden;

        SELECT o.IdOrden, o.Folio, o.Estado, o.Cierre, e.Codigo AS Equipo, e.Estado AS EstadoEquipo
        FROM Ordenes o
        INNER JOIN Equipos e ON e.IdEquipo = o.IdEquipo
        WHERE o.IdOrden = @IdOrden;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_CerrarOrden';
    END CATCH
END
GO

-- Consultas

CREATE PROCEDURE sp_Ordenes_Listar
    @IdUsuario INT,
    @Estado    VARCHAR(20) = NULL,
    @IdEquipo  INT = NULL
AS
BEGIN
    BEGIN TRY
        DECLARE @Rol VARCHAR(20), @IdTecnico INT;
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor', 'Tecnico';
        SELECT @Rol = Rol, @IdTecnico = IdTecnico FROM Usuarios WHERE IdUsuario = @IdUsuario;

        SELECT IdOrden, Folio, CodigoEquipo, Equipo, Area, TipoFalla, DescripcionFalla,
               EstadoOrden, Prioridad, ClasificacionPrioridad, Tecnico,
               Apertura, FechaAsignacion, Cierre, HorasResolucion
        FROM vHistorialEquipos
        WHERE (@Estado IS NULL OR EstadoOrden = @Estado)
          AND (@IdEquipo IS NULL OR IdEquipo = @IdEquipo)
          AND (@Rol <> 'Tecnico' OR IdTecnico = @IdTecnico)
        ORDER BY Apertura DESC;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Ordenes_Listar';
    END CATCH
END
GO

CREATE PROCEDURE sp_Orden_Detalle
    @IdUsuario INT,
    @IdOrden   INT
AS
BEGIN
    BEGIN TRY
        DECLARE @Rol VARCHAR(20), @IdTecnico INT;
        EXEC sp_ValidarRol @IdUsuario, 'Supervisor', 'Tecnico';
        SELECT @Rol = Rol, @IdTecnico = IdTecnico FROM Usuarios WHERE IdUsuario = @IdUsuario;

        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden)
            RAISERROR('La orden no existe.', 16, 1);
        IF @Rol = 'Tecnico' AND NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND IdTecnico = @IdTecnico)
            RAISERROR('Permiso denegado: solo puedes ver tus propias órdenes.', 16, 1);

        SELECT IdOrden, Folio, CodigoEquipo, Equipo, Area, TipoFalla, DescripcionFalla, EstadoOrden,
               Prioridad, ClasificacionPrioridad, Tecnico, Apertura, FechaAsignacion, Cierre, HorasResolucion
        FROM vHistorialEquipos
        WHERE IdOrden = @IdOrden;

        OPEN SYMMETRIC KEY ClaveNotas DECRYPTION BY CERTIFICATE CertMantenimiento;

        SELECT v.IdIntervencion, v.Fecha, t.Nombre AS Tecnico, v.Diagnostico, v.NotaTecnica
        FROM vIntervencionesCompleta v
        INNER JOIN Tecnicos t ON t.IdTecnico = v.IdTecnico
        WHERE v.IdOrden = @IdOrden
        ORDER BY v.Fecha;

        CLOSE SYMMETRIC KEY ClaveNotas;

        SELECT c.IdIntervencion, r.SKU, r.Descripcion, c.Cantidad
        FROM Consumos c
        INNER JOIN Intervenciones i ON i.IdIntervencion = c.IdIntervencion
        INNER JOIN Repuestos r      ON r.IdRepuesto = c.IdRepuesto
        WHERE i.IdOrden = @IdOrden
        ORDER BY c.IdIntervencion, r.SKU;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Orden_Detalle';
    END CATCH
END
GO

CREATE PROCEDURE sp_HistorialEquipo
    @IdUsuario INT,
    @IdEquipo  INT
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor';

        SELECT e.IdEquipo, e.Codigo, e.Nombre, e.Estado, a.Nombre AS Area,
               COUNT(o.IdOrden) AS TotalOrdenes,
               SUM(CASE WHEN o.Estado <> 'Cerrada' THEN 1 ELSE 0 END) AS Pendientes,
               MAX(o.Apertura) AS UltimaFalla,
               AVG(CASE WHEN o.Estado = 'Cerrada' THEN DATEDIFF(HOUR, o.Apertura, o.Cierre) END) AS PromedioHorasReparacion
        FROM Equipos e
        INNER JOIN Areas a  ON a.IdArea = e.IdArea
        LEFT JOIN Ordenes o ON o.IdEquipo = e.IdEquipo
        WHERE e.IdEquipo = @IdEquipo
        GROUP BY e.IdEquipo, e.Codigo, e.Nombre, e.Estado, a.Nombre;

        SELECT IdOrden, Folio, TipoFalla, DescripcionFalla, EstadoOrden, Prioridad,
               ClasificacionPrioridad, Tecnico, Apertura, Cierre, HorasResolucion
        FROM vHistorialEquipos
        WHERE IdEquipo = @IdEquipo
        ORDER BY Apertura DESC;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_HistorialEquipo';
    END CATCH
END
GO

CREATE PROCEDURE sp_Tablero
    @IdUsuario INT
AS
BEGIN
    BEGIN TRY
        DECLARE @Rol VARCHAR(20), @IdTecnico INT;
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor', 'Tecnico';
        SELECT @Rol = Rol, @IdTecnico = IdTecnico FROM Usuarios WHERE IdUsuario = @IdUsuario;

        SELECT SUM(CASE WHEN Estado = 'Abierta'  THEN 1 ELSE 0 END) AS Abiertas,
               SUM(CASE WHEN Estado = 'Asignada' THEN 1 ELSE 0 END) AS Asignadas,
               SUM(CASE WHEN Estado = 'Cerrada' AND Cierre >= CAST(GETDATE() AS DATE) THEN 1 ELSE 0 END) AS CerradasHoy,
               SUM(CASE WHEN Estado <> 'Cerrada' AND Prioridad = 1 THEN 1 ELSE 0 END) AS UrgentesPendientes
        FROM Ordenes
        WHERE (Estado IN ('Abierta', 'Asignada') OR Cierre >= CAST(GETDATE() AS DATE))
          AND (@Rol <> 'Tecnico' OR IdTecnico = @IdTecnico);

        SELECT IdOrden, Folio, CodigoEquipo AS Equipo, Area, EstadoOrden AS Estado, Prioridad,
               ClasificacionPrioridad, Tecnico, Apertura,
               DATEDIFF(HOUR, Apertura, GETDATE()) AS HorasAbierta
        FROM vHistorialEquipos
        WHERE EstadoOrden IN ('Abierta', 'Asignada')
          AND (@Rol <> 'Tecnico' OR IdTecnico = @IdTecnico)
        ORDER BY Prioridad, Apertura;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Tablero';
    END CATCH
END
GO

-- Reportes (Supervisor y Administrador)

CREATE PROCEDURE sp_ReporteFallasPorArea
    @IdUsuario INT,
    @Desde     DATE = NULL,
    @Hasta     DATE = NULL
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor';
        SET @Hasta = ISNULL(@Hasta, CAST(GETDATE() AS DATE));
        SET @Desde = ISNULL(@Desde, DATEADD(MONTH, -12, @Hasta));

        SELECT a.Nombre AS Area,
               COUNT(o.IdOrden) AS TotalFallas,
               SUM(CASE WHEN o.Estado IN ('Abierta', 'Asignada') THEN 1 ELSE 0 END) AS Pendientes,
               SUM(CASE WHEN o.Estado = 'Cerrada' THEN 1 ELSE 0 END) AS Cerradas,
               AVG(CASE WHEN o.Estado = 'Cerrada' THEN DATEDIFF(HOUR, o.Apertura, o.Cierre) END) AS PromedioHorasReparacion,
               DENSE_RANK() OVER (ORDER BY COUNT(o.IdOrden) DESC) AS Ranking
        FROM Areas a
        LEFT JOIN Equipos e ON e.IdArea = a.IdArea
        LEFT JOIN Ordenes o ON o.IdEquipo = e.IdEquipo
                           AND o.Apertura >= @Desde
                           AND o.Apertura < DATEADD(DAY, 1, @Hasta)
        GROUP BY a.Nombre
        ORDER BY TotalFallas DESC;

        SELECT a.Nombre AS Area, tf.Nombre AS TipoFalla, COUNT(*) AS Total
        FROM Ordenes o
        INNER JOIN Equipos e     ON e.IdEquipo = o.IdEquipo
        INNER JOIN Areas a       ON a.IdArea = e.IdArea
        INNER JOIN TiposFalla tf ON tf.IdTipoFalla = o.IdTipoFalla
        WHERE o.Apertura >= @Desde AND o.Apertura < DATEADD(DAY, 1, @Hasta)
        GROUP BY a.Nombre, tf.Nombre
        ORDER BY a.Nombre, Total DESC;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_ReporteFallasPorArea';
    END CATCH
END
GO

CREATE PROCEDURE sp_ReporteCierresPorAreaMes
    @IdUsuario INT,
    @Anio      INT = NULL
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor';
        SET @Anio = ISNULL(@Anio, YEAR(GETDATE()));

        SELECT Area,
               [1] AS Enero, [2] AS Febrero, [3] AS Marzo, [4] AS Abril, [5] AS Mayo, [6] AS Junio,
               [7] AS Julio, [8] AS Agosto, [9] AS Septiembre, [10] AS Octubre, [11] AS Noviembre, [12] AS Diciembre,
               [1] + [2] + [3] + [4] + [5] + [6] + [7] + [8] + [9] + [10] + [11] + [12] AS Total
        FROM (
                SELECT a.Nombre AS Area, MONTH(o.Cierre) AS Mes, o.IdOrden
                FROM Ordenes o
                INNER JOIN Equipos e ON e.IdEquipo = o.IdEquipo
                INNER JOIN Areas a   ON a.IdArea = e.IdArea
                WHERE o.Estado = 'Cerrada'
                  AND YEAR(o.Cierre) = @Anio
             ) AS Cierres
        PIVOT (
                COUNT(IdOrden)
                FOR Mes IN ([1], [2], [3], [4], [5], [6], [7], [8], [9], [10], [11], [12])
             ) AS PorMes
        ORDER BY Area;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_ReporteCierresPorAreaMes';
    END CATCH
END
GO

CREATE PROCEDURE sp_RankingEquiposFallas
    @IdUsuario INT,
    @Desde     DATE = NULL,
    @Hasta     DATE = NULL,
    @Top       INT = 10
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor';
        SET @Hasta = ISNULL(@Hasta, CAST(GETDATE() AS DATE));
        SET @Desde = ISNULL(@Desde, DATEADD(MONTH, -12, @Hasta));

        SELECT Codigo, Equipo, Area, Estado, TotalFallas, Ranking
        FROM (
                SELECT e.Codigo, e.Nombre AS Equipo, a.Nombre AS Area, e.Estado,
                       COUNT(o.IdOrden) AS TotalFallas,
                       DENSE_RANK() OVER (ORDER BY COUNT(o.IdOrden) DESC) AS Ranking
                FROM Equipos e
                INNER JOIN Areas a  ON a.IdArea = e.IdArea
                LEFT JOIN Ordenes o ON o.IdEquipo = e.IdEquipo
                                   AND o.Apertura >= @Desde
                                   AND o.Apertura < DATEADD(DAY, 1, @Hasta)
                GROUP BY e.Codigo, e.Nombre, a.Nombre, e.Estado
             ) AS Ranking
        WHERE Ranking <= @Top
        ORDER BY Ranking, Codigo;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_RankingEquiposFallas';
    END CATCH
END
GO

CREATE PROCEDURE sp_FallasRecurrentes
    @IdUsuario       INT,
    @Dias            INT = 90,
    @MinRepeticiones INT = 3
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador', 'Supervisor';

        SELECT e.Codigo, e.Nombre AS Equipo, a.Nombre AS Area, tf.Nombre AS TipoFalla,
               COUNT(*) AS Repeticiones,
               MIN(o.Apertura) AS PrimeraVez,
               MAX(o.Apertura) AS UltimaVez,
               DENSE_RANK() OVER (ORDER BY COUNT(*) DESC) AS Ranking
        FROM Ordenes o
        INNER JOIN Equipos e     ON e.IdEquipo = o.IdEquipo
        INNER JOIN Areas a       ON a.IdArea = e.IdArea
        INNER JOIN TiposFalla tf ON tf.IdTipoFalla = o.IdTipoFalla
        WHERE o.Apertura >= DATEADD(DAY, -@Dias, GETDATE())
        GROUP BY e.Codigo, e.Nombre, a.Nombre, tf.Nombre
        HAVING COUNT(*) >= @MinRepeticiones
        ORDER BY Repeticiones DESC;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_FallasRecurrentes';
    END CATCH
END
GO

CREATE PROCEDURE sp_Auditoria_Consultar
    @IdUsuario INT,
    @Entidad   VARCHAR(20)
AS
BEGIN
    BEGIN TRY
        EXEC sp_ValidarRol @IdUsuario, 'Administrador';

        IF @Entidad = 'Ordenes'
            SELECT TOP 20 Fecha, Operacion,
                   N'Orden ' + CAST(Folio AS NVARCHAR(20)) AS Registro,
                   CASE
                       WHEN Operacion = 'INSERT' THEN N'Se abrió'
                       WHEN Operacion = 'DELETE' THEN N'Se borró'
                       WHEN EstadoAnterior <> EstadoNuevo THEN EstadoAnterior + N' → ' + EstadoNuevo
                       WHEN PrioridadAnterior <> PrioridadNueva
                           THEN N'Prioridad ' + CAST(PrioridadAnterior AS NVARCHAR(2)) + N' → ' + CAST(PrioridadNueva AS NVARCHAR(2))
                       WHEN ISNULL(IdTecnicoAnterior, 0) <> ISNULL(IdTecnicoNuevo, 0) THEN N'Se cambió el técnico'
                       ELSE N'Se guardó sin cambios visibles'
                   END AS Cambio,
                   ISNULL(UsuarioApp, Usuario) AS Usuario
            FROM AuditoriaOrdenes
            ORDER BY IdAuditoria DESC;
        ELSE IF @Entidad = 'Intervenciones'
            SELECT TOP 20 a.Fecha, a.Operacion,
                   N'Reparación ' + CAST(a.IdIntervencion AS NVARCHAR(20)) AS Registro,
                   CASE a.Operacion
                       WHEN 'INSERT' THEN N'Se registró en la orden ' + CAST(o.Folio AS NVARCHAR(20))
                       WHEN 'DELETE' THEN N'Se borró'
                       ELSE N'Se modificó'
                   END AS Cambio,
                   ISNULL(a.UsuarioApp, a.Usuario) AS Usuario
            FROM AuditoriaIntervenciones a
            LEFT JOIN Ordenes o ON o.IdOrden = a.IdOrdenNuevo
            ORDER BY a.IdAuditoria DESC;
        ELSE IF @Entidad = 'Repuestos'
            SELECT TOP 20 Fecha, Operacion,
                   CAST(SKU AS NVARCHAR(30)) AS Registro,
                   CASE Operacion
                       WHEN 'INSERT' THEN N'Nuevo, con ' + CAST(ExistenciaNueva AS NVARCHAR(20)) + N' piezas'
                       WHEN 'DELETE' THEN N'Se borró'
                       ELSE N'Había ' + CAST(ExistenciaAnterior AS NVARCHAR(20)) + N', ahora hay ' + CAST(ExistenciaNueva AS NVARCHAR(20))
                   END AS Cambio,
                   ISNULL(UsuarioApp, Usuario) AS Usuario
            FROM AuditoriaRepuestos
            ORDER BY IdAuditoria DESC;
        ELSE IF @Entidad = 'Errores'
            SELECT TOP 20 Fecha, 'ERROR' AS Operacion,
                   ISNULL(Procedimiento, N'(sin procedimiento)') AS Registro,
                   Mensaje AS Cambio,
                   ISNULL(UsuarioApp, Usuario) AS Usuario
            FROM ErroresLog
            ORDER BY IdError DESC;
        ELSE
            RAISERROR('Esa auditoría no existe.', 16, 1);
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Auditoria_Consultar';
    END CATCH
END
GO

-- Entrar a la cuenta de un empleado (Administrador)

CREATE PROCEDURE sp_Acceso_Iniciar
    @IdUsuario         INT,
    @IdUsuarioObjetivo INT
AS
BEGIN
    BEGIN TRY
        DECLARE @RolObjetivo VARCHAR(20), @ActivoObjetivo BIT, @IdAcceso INT;
        EXEC sp_ValidarRol @IdUsuario, 'Administrador';

        SELECT @RolObjetivo = Rol, @ActivoObjetivo = Activo FROM Usuarios WHERE IdUsuario = @IdUsuarioObjetivo;
        IF @RolObjetivo IS NULL
            RAISERROR('La cuenta indicada no existe.', 16, 1);
        IF @RolObjetivo = 'Administrador'
            RAISERROR('Regla: no se puede entrar a la cuenta de un Administrador.', 16, 1);
        IF @ActivoObjetivo = 0
            RAISERROR('Regla: la cuenta está desactivada; actívala antes de entrar.', 16, 1);

        BEGIN TRANSACTION;

            UPDATE AccesosCuentas SET Fin = GETDATE() WHERE IdAdministrador = @IdUsuario AND Fin IS NULL;

            INSERT INTO AccesosCuentas (IdAdministrador, IdUsuarioObjetivo) VALUES (@IdUsuario, @IdUsuarioObjetivo);
            SET @IdAcceso = SCOPE_IDENTITY();
        COMMIT TRANSACTION;

        SELECT @IdAcceso AS IdAcceso, u.IdUsuario, u.NombreUsuario, u.Rol, u.IdTecnico, t.Nombre AS NombreTecnico
        FROM Usuarios u
        LEFT JOIN Tecnicos t ON t.IdTecnico = u.IdTecnico
        WHERE u.IdUsuario = @IdUsuarioObjetivo;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_RegistrarError @IdUsuario, 'sp_Acceso_Iniciar';
    END CATCH
END
GO

CREATE PROCEDURE sp_Acceso_Terminar
    @IdUsuario INT,
    @IdAcceso  INT
AS
BEGIN
    UPDATE AccesosCuentas
    SET Fin = GETDATE()
    WHERE IdAcceso = @IdAcceso AND IdAdministrador = @IdUsuario AND Fin IS NULL;

    SELECT IdAcceso, Inicio, Fin, DATEDIFF(MINUTE, Inicio, Fin) AS Minutos
    FROM AccesosCuentas
    WHERE IdAcceso = @IdAcceso AND IdAdministrador = @IdUsuario;
END
GO

-- ==================== 8. ÍNDICES Y PLAN DE EJECUCIÓN (Req. 7) ====================
-- Antes de los índices
SET STATISTICS IO ON;
SELECT IdOrden, Estado, Apertura FROM Ordenes WHERE Estado = 'Abierta' ORDER BY Apertura;
SELECT IdOrden, Estado FROM Ordenes WHERE IdTecnico = 1 AND Estado = 'Asignada';
SELECT IdTecnico, Correo FROM Tecnicos WHERE Correo = 'ana.torres@planta.mx';
SET STATISTICS IO OFF;
GO

CREATE UNIQUE INDEX IX_Tecnicos_Correo    ON Tecnicos(Correo);
CREATE INDEX IX_Ordenes_Estado_Apertura   ON Ordenes(Estado, Apertura);
CREATE INDEX IX_Ordenes_Estado_Cierre     ON Ordenes(Estado, Cierre);
CREATE INDEX IX_Ordenes_Tecnico_Estado    ON Ordenes(IdTecnico, Estado);
CREATE INDEX IX_Ordenes_Equipo            ON Ordenes(IdEquipo);
CREATE INDEX IX_Intervenciones_Orden      ON Intervenciones(IdOrden);
GO

-- Después de los índices
SET STATISTICS IO ON;
SELECT IdOrden, Estado, Apertura FROM Ordenes WHERE Estado = 'Abierta' ORDER BY Apertura;
SELECT IdOrden, Estado FROM Ordenes WHERE IdTecnico = 1 AND Estado = 'Asignada';
SELECT IdTecnico, Correo FROM Tecnicos WHERE Correo = 'ana.torres@planta.mx';
SET STATISTICS IO OFF;
GO

-- ==================== 9. CUENTAS, ROLES Y PERMISOS (Req. 9) ====================
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'app_web')
    CREATE LOGIN app_web WITH PASSWORD = 'AppWeb#Mtto2025_Cambiar!', DEFAULT_DATABASE = MantenimientoIndustrial;
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'app_consulta')
    CREATE LOGIN app_consulta WITH PASSWORD = 'Lectura#Mtto2025', DEFAULT_DATABASE = MantenimientoIndustrial;
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'profesor')
    CREATE LOGIN profesor WITH PASSWORD = 'EvalBD#Mtto2025', DEFAULT_DATABASE = MantenimientoIndustrial;
GO

CREATE ROLE rol_app;
CREATE ROLE rol_consulta;
CREATE ROLE rol_administrador;
CREATE ROLE rol_supervisor;
CREATE ROLE rol_tecnico;
GO

CREATE USER app_web      FOR LOGIN app_web;
CREATE USER app_consulta FOR LOGIN app_consulta;
CREATE USER profesor     FOR LOGIN profesor;
CREATE USER usr_admin      WITHOUT LOGIN;
CREATE USER usr_supervisor WITHOUT LOGIN;
CREATE USER usr_tecnico    WITHOUT LOGIN;

ALTER ROLE rol_app           ADD MEMBER app_web;
ALTER ROLE rol_app           ADD MEMBER profesor;
ALTER ROLE rol_consulta      ADD MEMBER app_consulta;
ALTER ROLE rol_administrador ADD MEMBER usr_admin;
ALTER ROLE rol_supervisor    ADD MEMBER usr_supervisor;
ALTER ROLE rol_tecnico       ADD MEMBER usr_tecnico;
GO

GRANT EXECUTE TO rol_app;

DENY EXECUTE ON OBJECT::dbo.sp_RegistrarError TO rol_app;
DENY EXECUTE ON OBJECT::dbo.sp_ValidarRol     TO rol_app;

GRANT VIEW DEFINITION ON SYMMETRIC KEY::ClaveNotas      TO rol_app;
GRANT CONTROL         ON CERTIFICATE::CertMantenimiento TO rol_app;
DENY  ALTER           ON CERTIFICATE::CertMantenimiento TO rol_app;

DENY EXECUTE ON OBJECT::dbo.sp_Usuario_Guardar TO profesor;
GRANT VIEW DEFINITION TO profesor;
GRANT SHOWPLAN TO profesor;

GRANT SELECT ON SCHEMA::dbo TO rol_consulta;
DENY SELECT ON OBJECT::dbo.Usuarios (PasswordHash) TO rol_consulta;
DENY EXECUTE TO rol_consulta;
DENY VIEW DEFINITION ON SYMMETRIC KEY::ClaveNotas      TO rol_consulta;
DENY CONTROL         ON CERTIFICATE::CertMantenimiento TO rol_consulta;

GRANT SELECT ON vIntervencionesCompleta TO rol_administrador, rol_supervisor, rol_tecnico;
GRANT VIEW DEFINITION ON SYMMETRIC KEY::ClaveNotas      TO rol_supervisor, rol_tecnico;
GRANT CONTROL         ON CERTIFICATE::CertMantenimiento TO rol_supervisor, rol_tecnico;
GO

-- ==================== 10. PRUEBAS ====================
DECLARE @Admin INT, @Sup INT, @Ana INT, @Bruno INT, @Orden INT, @Antes INT;
DECLARE @Equipo INT = (SELECT IdEquipo FROM Equipos WHERE Codigo = 'EMP-001');
DECLARE @Banda  INT = (SELECT IdRepuesto FROM Repuestos WHERE SKU = 'BND-A42');

SELECT @Admin = IdUsuario FROM Usuarios WHERE NombreUsuario = 'admin';
SELECT @Sup   = IdUsuario FROM Usuarios WHERE NombreUsuario = 'supervisor';
SELECT @Ana   = IdUsuario FROM Usuarios WHERE NombreUsuario = '1001';
SELECT @Bruno = IdUsuario FROM Usuarios WHERE NombreUsuario = '1002';

PRINT '--- Prueba 1 (Req. 3 y 2): operación completa: abrir, asignar, documentar y cerrar';
EXEC sp_AbrirOrden @IdUsuario = @Sup, @IdEquipo = @Equipo, @IdTipoFalla = 2,
                   @DescripcionFalla = N'La envolvedora no corta la película', @Prioridad = 2;
SET @Orden = (SELECT MAX(IdOrden) FROM Ordenes);
EXEC sp_AsignarTecnico @IdUsuario = @Sup, @IdOrden = @Orden, @IdTecnico = 1;
SET @Antes = (SELECT Existencia FROM Repuestos WHERE IdRepuesto = @Banda);
EXEC sp_RegistrarIntervencion @IdUsuario = @Ana, @IdOrden = @Orden,
                              @Diagnostico = N'Banda gastada; se cambió por una nueva',
                              @NotaTecnica = N'Revisar la tensión en un mes',
                              @IdRepuesto1 = @Banda, @Cantidad1 = 1, @Cerrar = 1;
IF (SELECT Estado FROM Ordenes WHERE IdOrden = @Orden) = 'Cerrada'
   AND (SELECT Existencia FROM Repuestos WHERE IdRepuesto = @Banda) = @Antes - 1
    PRINT 'OK: la orden quedó cerrada y se descontó 1 banda';
ELSE
    PRINT 'MAL: revisa la prueba 1';
IF (SELECT Estado FROM Equipos WHERE IdEquipo = @Equipo) = 'Cerrado'
    PRINT 'OK (Req. 1): al cerrar la orden el trigger regresó el equipo a Cerrado';
ELSE
    PRINT 'MAL: el equipo no cambió de estado';

PRINT '--- Prueba 2 (aceptación): una cuenta sin permiso no puede asignar (un técnico)';
BEGIN TRY
    EXEC sp_AsignarTecnico @IdUsuario = @Bruno, @IdOrden = @Orden, @IdTecnico = 2;
    PRINT 'MAL: se permitió';
END TRY
BEGIN CATCH
    PRINT 'OK: ' + ERROR_MESSAGE();
END CATCH

PRINT '--- Prueba 3 (regla): asignar a un técnico inactivo';
SET @Orden = (SELECT MIN(IdOrden) FROM Ordenes WHERE Estado = 'Abierta');
BEGIN TRY
    EXEC sp_AsignarTecnico @IdUsuario = @Sup, @IdOrden = @Orden, @IdTecnico = 5;
    PRINT 'MAL: se permitió';
END TRY
BEGIN CATCH
    PRINT 'OK: ' + ERROR_MESSAGE();
END CATCH

PRINT '--- Prueba 4 (regla): cerrar una orden sin reparación registrada';
SET @Orden = (SELECT IdOrden FROM Ordenes WHERE DescripcionFalla = N'Revisar tierras físicas del tablero');
BEGIN TRY
    EXEC sp_CerrarOrden @IdUsuario = @Ana, @IdOrden = @Orden;
    PRINT 'MAL: se permitió';
END TRY
BEGIN CATCH
    PRINT 'OK: ' + ERROR_MESSAGE();
END CATCH

PRINT '--- Prueba 5 (trigger): lo mismo, pero con un UPDATE directo, sin procedimiento';
BEGIN TRY
    UPDATE Ordenes SET Estado = 'Cerrada', Cierre = GETDATE() WHERE IdOrden = @Orden;
    PRINT 'MAL: se permitió';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    PRINT 'OK: ' + ERROR_MESSAGE();
END CATCH

PRINT '--- Prueba 6 (Req. 2): pedir más piezas de las que hay; se debe revertir TODO';
SET @Antes = (SELECT COUNT(*) FROM Intervenciones);
BEGIN TRY
    EXEC sp_RegistrarIntervencion @IdUsuario = @Ana, @IdOrden = @Orden, @Diagnostico = N'Prueba',
                                  @IdRepuesto1 = @Banda, @Cantidad1 = 999, @Cerrar = 1;
    PRINT 'MAL: se permitió';
END TRY
BEGIN CATCH
    PRINT 'OK: ' + ERROR_MESSAGE();
END CATCH
IF (SELECT COUNT(*) FROM Intervenciones) = @Antes
   AND (SELECT Estado FROM Ordenes WHERE IdOrden = @Orden) = 'Asignada'
    PRINT 'OK: no quedó la intervención a medias y la orden sigue Asignada';
ELSE
    PRINT 'MAL: quedó algo a medias';

PRINT '--- Prueba 7 (regla): cantidad negativa';
BEGIN TRY
    EXEC sp_RegistrarIntervencion @IdUsuario = @Ana, @IdOrden = @Orden, @Diagnostico = N'Prueba',
                                  @IdRepuesto1 = @Banda, @Cantidad1 = -5;
    PRINT 'MAL: se permitió';
END TRY
BEGIN CATCH
    PRINT 'OK: ' + ERROR_MESSAGE();
END CATCH

PRINT '--- Prueba 8 (regla): un técnico documenta una orden que no es suya';
BEGIN TRY
    EXEC sp_RegistrarIntervencion @IdUsuario = @Bruno, @IdOrden = @Orden, @Diagnostico = N'No es mía';
    PRINT 'MAL: se permitió';
END TRY
BEGIN CATCH
    PRINT 'OK: ' + ERROR_MESSAGE();
END CATCH

PRINT '--- Prueba 9 (Req. 9): solo Supervisor y Técnico pueden leer las notas cifradas';
SELECT TOP 2 IdIntervencion, Diagnostico AS [Así se guarda (cifrado)] FROM NotasIntervencion;

EXECUTE AS USER = 'usr_supervisor';
    OPEN SYMMETRIC KEY ClaveNotas DECRYPTION BY CERTIFICATE CertMantenimiento;
    SELECT TOP 2 'Supervisor' AS QuienLee, IdIntervencion, Diagnostico FROM vIntervencionesCompleta;
    CLOSE SYMMETRIC KEY ClaveNotas;
REVERT;

EXECUTE AS USER = 'usr_admin';
    BEGIN TRY
        OPEN SYMMETRIC KEY ClaveNotas DECRYPTION BY CERTIFICATE CertMantenimiento;
        PRINT 'MAL: el administrador pudo abrir la llave';
    END TRY
    BEGIN CATCH
        PRINT 'OK: el administrador no puede abrir la llave';
    END CATCH
    SELECT TOP 2 'Administrador' AS QuienLee, IdIntervencion, Diagnostico FROM vIntervencionesCompleta;
REVERT;

PRINT '--- Prueba 10 (Req. 9): la cuenta de la página no puede leer tablas ni usar los procedimientos de apoyo';
EXECUTE AS USER = 'app_web';
    BEGIN TRY
        SELECT TOP 1 NombreUsuario, PasswordHash FROM Usuarios;
        PRINT 'MAL: app_web pudo leer la tabla';
    END TRY
    BEGIN CATCH
        PRINT 'OK: ' + ERROR_MESSAGE();
    END CATCH
    BEGIN TRY
        EXEC sp_ValidarRol 1, 'Administrador';
        PRINT 'MAL: app_web pudo usar un procedimiento de apoyo';
    END TRY
    BEGIN CATCH
        PRINT 'OK: ' + ERROR_MESSAGE();
    END CATCH
REVERT;

PRINT '--- Prueba 11: alguien se registra solo y queda como Técnico (se deshace al final)';

BEGIN TRANSACTION;
    EXEC sp_Usuario_Registrar @Nombre = N'Prueba Registro', @Correo = 'prueba.registro@planta.mx',
                              @PasswordHash = 'scrypt:32768:8:1$prueba$0000';
    IF (SELECT u.Rol FROM Usuarios u
        INNER JOIN Tecnicos t ON t.IdTecnico = u.IdTecnico
        WHERE t.Correo = 'prueba.registro@planta.mx') = 'Tecnico'
        PRINT 'OK: la cuenta nueva quedó como Técnico';
    ELSE
        PRINT 'MAL: revisa el registro';
ROLLBACK TRANSACTION;

PRINT '--- Prueba 12 (Req. 1, 4 y 8): lo que guardaron los triggers y los errores';
SELECT TOP 5 * FROM AuditoriaOrdenes        ORDER BY IdAuditoria DESC;
SELECT TOP 5 * FROM AuditoriaIntervenciones ORDER BY IdAuditoria DESC;
SELECT TOP 5 * FROM AuditoriaRepuestos      ORDER BY IdAuditoria DESC;
SELECT TOP 8 Fecha, UsuarioApp, Procedimiento, Mensaje FROM ErroresLog ORDER BY IdError DESC;

PRINT '--- Registros por tabla (todas con menos de 50)';
SELECT 'Areas' AS Tabla, COUNT(*) AS Registros FROM Areas
UNION ALL SELECT 'TiposFalla', COUNT(*) FROM TiposFalla
UNION ALL SELECT 'Equipos', COUNT(*) FROM Equipos
UNION ALL SELECT 'Tecnicos', COUNT(*) FROM Tecnicos
UNION ALL SELECT 'Repuestos', COUNT(*) FROM Repuestos
UNION ALL SELECT 'Usuarios', COUNT(*) FROM Usuarios
UNION ALL SELECT 'Ordenes', COUNT(*) FROM Ordenes
UNION ALL SELECT 'Intervenciones', COUNT(*) FROM Intervenciones
UNION ALL SELECT 'NotasIntervencion', COUNT(*) FROM NotasIntervencion
UNION ALL SELECT 'Consumos', COUNT(*) FROM Consumos;
GO

PRINT 'Listo: la base MantenimientoIndustrial quedó creada.';
GO

-- ==================== 11. CASO DE ACEPTACIÓN: CONCURRENCIA ====================
/*
-- PESTAÑA 1 (Ana)
USE MantenimientoIndustrial;
DECLARE @Ana   INT = (SELECT IdUsuario FROM Usuarios WHERE NombreUsuario = '1001');
DECLARE @Orden INT = (SELECT IdOrden FROM Ordenes WHERE DescripcionFalla = N'Cambio de rodamientos en la banda');
DECLARE @Rod   INT = (SELECT IdRepuesto FROM Repuestos WHERE SKU = 'ROD-6204');
BEGIN TRANSACTION;
    EXEC sp_RegistrarIntervencion @IdUsuario = @Ana, @IdOrden = @Orden,
         @Diagnostico = N'Rodamientos dañados', @IdRepuesto1 = @Rod, @Cantidad1 = 2, @Cerrar = 1;
    WAITFOR DELAY '00:00:15';
COMMIT TRANSACTION;

-- PESTAÑA 2 (Bruno)
USE MantenimientoIndustrial;
DECLARE @Bruno INT = (SELECT IdUsuario FROM Usuarios WHERE NombreUsuario = '1002');
DECLARE @Orden INT = (SELECT IdOrden FROM Ordenes WHERE DescripcionFalla = N'Cambio de rodamientos en la atornilladora');
DECLARE @Rod   INT = (SELECT IdRepuesto FROM Repuestos WHERE SKU = 'ROD-6204');
EXEC sp_RegistrarIntervencion @IdUsuario = @Bruno, @IdOrden = @Orden,
     @Diagnostico = N'Rodamientos dañados', @IdRepuesto1 = @Rod, @Cantidad1 = 2, @Cerrar = 1;

-- REVISAR
SELECT SKU, Existencia FROM Repuestos WHERE SKU = 'ROD-6204';
SELECT Folio, DescripcionFalla, Estado FROM Ordenes WHERE DescripcionFalla LIKE N'Cambio de rodamientos%';
SELECT TOP 1 Fecha, UsuarioApp, Mensaje FROM ErroresLog ORDER BY IdError DESC;
*/

-- ==================== 12. REVISAR LA AUDITORÍA (Req. 1 y 4) ====================
/*
USE MantenimientoIndustrial;

SELECT IdAuditoria, Fecha, Operacion, Folio, EstadoAnterior, EstadoNuevo, IdTecnicoAnterior, IdTecnicoNuevo,
       PrioridadAnterior, PrioridadNueva, CierreNuevo, Usuario AS CuentaSQL, UsuarioApp AS UsuarioPagina
FROM AuditoriaOrdenes
ORDER BY IdAuditoria DESC;

SELECT a.IdAuditoria, a.Fecha, a.Operacion, a.IdIntervencion, o.Folio, a.IdTecnicoNuevo,
       a.Usuario AS CuentaSQL, a.UsuarioApp AS UsuarioPagina
FROM AuditoriaIntervenciones a
LEFT JOIN Ordenes o ON o.IdOrden = a.IdOrdenNuevo
ORDER BY a.IdAuditoria DESC;

SELECT IdAuditoria, Fecha, Operacion, SKU, ExistenciaAnterior, ExistenciaNueva,
       Usuario AS CuentaSQL, UsuarioApp AS UsuarioPagina
FROM AuditoriaRepuestos
ORDER BY IdAuditoria DESC;

SELECT IdError, Fecha, UsuarioApp AS UsuarioPagina, Procedimiento, Mensaje
FROM ErroresLog
ORDER BY IdError DESC;

UPDATE Repuestos SET Existencia = Existencia + 1 WHERE SKU = 'FIL-AIRE';
SELECT TOP 1 Fecha, Operacion, SKU, ExistenciaAnterior, ExistenciaNueva, Usuario AS CuentaSQL, UsuarioApp
FROM AuditoriaRepuestos ORDER BY IdAuditoria DESC;
*/
