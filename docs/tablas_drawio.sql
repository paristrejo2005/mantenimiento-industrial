-- Tablas de MantenimientoIndustrial para importar en draw.io

CREATE TABLE Areas (
    IdArea INT NOT NULL,
    Nombre NVARCHAR(80) NOT NULL,
    PRIMARY KEY (IdArea)
);

CREATE TABLE TiposFalla (
    IdTipoFalla INT NOT NULL,
    Nombre NVARCHAR(80) NOT NULL,
    PRIMARY KEY (IdTipoFalla)
);

CREATE TABLE Tecnicos (
    IdTecnico INT NOT NULL,
    Nombre NVARCHAR(100) NOT NULL,
    Correo VARCHAR(150) NOT NULL,
    Activo BIT NOT NULL,
    PRIMARY KEY (IdTecnico)
);

CREATE TABLE Repuestos (
    IdRepuesto INT NOT NULL,
    SKU VARCHAR(30) NOT NULL,
    Descripcion NVARCHAR(120) NOT NULL,
    Existencia INT NOT NULL,
    UltimoUsuario NVARCHAR(50),
    PRIMARY KEY (IdRepuesto)
);

CREATE TABLE Equipos (
    IdEquipo INT NOT NULL,
    IdArea INT NOT NULL,
    Codigo VARCHAR(20) NOT NULL,
    Nombre NVARCHAR(100) NOT NULL,
    Estado VARCHAR(20) NOT NULL,
    PRIMARY KEY (IdEquipo),
    FOREIGN KEY (IdArea) REFERENCES Areas(IdArea)
);

CREATE TABLE Usuarios (
    IdUsuario INT NOT NULL,
    NombreUsuario VARCHAR(50) NOT NULL,
    PasswordHash VARCHAR(255) NOT NULL,
    Rol VARCHAR(20) NOT NULL,
    IdTecnico INT,
    Activo BIT NOT NULL,
    FechaAlta DATETIME NOT NULL,
    PRIMARY KEY (IdUsuario),
    FOREIGN KEY (IdTecnico) REFERENCES Tecnicos(IdTecnico)
);

CREATE TABLE Ordenes (
    IdOrden INT NOT NULL,
    Folio BIGINT NOT NULL,
    IdEquipo INT NOT NULL,
    IdTecnico INT,
    IdTipoFalla INT NOT NULL,
    DescripcionFalla NVARCHAR(500) NOT NULL,
    Apertura DATETIME2 NOT NULL,
    FechaAsignacion DATETIME2,
    Cierre DATETIME2,
    Estado VARCHAR(20) NOT NULL,
    Prioridad TINYINT NOT NULL,
    UltimoUsuario NVARCHAR(50),
    PRIMARY KEY (IdOrden),
    FOREIGN KEY (IdEquipo) REFERENCES Equipos(IdEquipo),
    FOREIGN KEY (IdTecnico) REFERENCES Tecnicos(IdTecnico),
    FOREIGN KEY (IdTipoFalla) REFERENCES TiposFalla(IdTipoFalla)
);

CREATE TABLE Intervenciones (
    IdIntervencion INT NOT NULL,
    IdOrden INT NOT NULL,
    IdTecnico INT NOT NULL,
    Fecha DATETIME2 NOT NULL,
    UltimoUsuario NVARCHAR(50),
    PRIMARY KEY (IdIntervencion),
    FOREIGN KEY (IdOrden) REFERENCES Ordenes(IdOrden),
    FOREIGN KEY (IdTecnico) REFERENCES Tecnicos(IdTecnico)
);

CREATE TABLE NotasIntervencion (
    IdIntervencion INT NOT NULL,
    Diagnostico VARBINARY(8000) NOT NULL,
    NotaTecnica VARBINARY(8000),
    PRIMARY KEY (IdIntervencion),
    FOREIGN KEY (IdIntervencion) REFERENCES Intervenciones(IdIntervencion)
);

CREATE TABLE Consumos (
    IdConsumo INT NOT NULL,
    IdIntervencion INT NOT NULL,
    IdRepuesto INT NOT NULL,
    Cantidad INT NOT NULL,
    PRIMARY KEY (IdConsumo),
    FOREIGN KEY (IdIntervencion) REFERENCES Intervenciones(IdIntervencion),
    FOREIGN KEY (IdRepuesto) REFERENCES Repuestos(IdRepuesto)
);

CREATE TABLE AuditoriaOrdenes (
    IdAuditoria INT NOT NULL,
    Operacion VARCHAR(10) NOT NULL,
    Fecha DATETIME NOT NULL,
    Usuario NVARCHAR(100) NOT NULL,
    UsuarioApp NVARCHAR(50),
    IdOrden INT,
    Folio BIGINT,
    EstadoAnterior VARCHAR(20),
    EstadoNuevo VARCHAR(20),
    IdTecnicoAnterior INT,
    IdTecnicoNuevo INT,
    PrioridadAnterior TINYINT,
    PrioridadNueva TINYINT,
    CierreAnterior DATETIME2,
    CierreNuevo DATETIME2,
    PRIMARY KEY (IdAuditoria)
);

CREATE TABLE AuditoriaIntervenciones (
    IdAuditoria INT NOT NULL,
    Operacion VARCHAR(10) NOT NULL,
    Fecha DATETIME NOT NULL,
    Usuario NVARCHAR(100) NOT NULL,
    UsuarioApp NVARCHAR(50),
    IdIntervencion INT,
    IdOrdenAnterior INT,
    IdOrdenNuevo INT,
    IdTecnicoAnterior INT,
    IdTecnicoNuevo INT,
    FechaAnterior DATETIME2,
    FechaNueva DATETIME2,
    PRIMARY KEY (IdAuditoria)
);

CREATE TABLE AuditoriaRepuestos (
    IdAuditoria INT NOT NULL,
    Operacion VARCHAR(10) NOT NULL,
    Fecha DATETIME NOT NULL,
    Usuario NVARCHAR(100) NOT NULL,
    UsuarioApp NVARCHAR(50),
    IdRepuesto INT,
    SKU VARCHAR(30),
    DescripcionAnterior NVARCHAR(120),
    DescripcionNueva NVARCHAR(120),
    ExistenciaAnterior INT,
    ExistenciaNueva INT,
    PRIMARY KEY (IdAuditoria)
);

CREATE TABLE ErroresLog (
    IdError INT NOT NULL,
    Fecha DATETIME NOT NULL,
    Usuario NVARCHAR(100) NOT NULL,
    UsuarioApp NVARCHAR(50),
    Procedimiento NVARCHAR(128),
    Numero INT,
    Severidad INT,
    Estado INT,
    Linea INT,
    Mensaje NVARCHAR(4000),
    PRIMARY KEY (IdError)
);

CREATE TABLE AccesosCuentas (
    IdAcceso INT NOT NULL,
    IdAdministrador INT NOT NULL,
    IdUsuarioObjetivo INT NOT NULL,
    Inicio DATETIME NOT NULL,
    Fin DATETIME,
    PRIMARY KEY (IdAcceso),
    FOREIGN KEY (IdAdministrador) REFERENCES Usuarios(IdUsuario),
    FOREIGN KEY (IdUsuarioObjetivo) REFERENCES Usuarios(IdUsuario)
);
