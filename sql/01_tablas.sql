-- Capa raw: el dato como llegó de la API (solo aplanado y limpio).
CREATE TABLE IF NOT EXISTS raw_cotizaciones (
    fecha            DATE NOT NULL,
    codigo_moneda    VARCHAR(10) NOT NULL,
    descripcion      VARCHAR(200),
    tipo_pase        DECIMAL(28, 8),
    tipo_cotizacion  DECIMAL(28, 8),
    cargado_en       TIMESTAMP DEFAULT GETDATE()
);

CREATE TABLE IF NOT EXISTS raw_variables (
    fecha        DATE NOT NULL,
    id_variable  INTEGER NOT NULL,
    valor        DECIMAL(28, 8),
    cargado_en   TIMESTAMP DEFAULT GETDATE()
);

CREATE TABLE IF NOT EXISTS raw_catalogo_variables (
    id_variable   INTEGER NOT NULL,
    descripcion   VARCHAR(500),
    categoria     VARCHAR(200),
    tipo_serie    VARCHAR(100),
    periodicidad  VARCHAR(10),
    unidad        VARCHAR(200),
    moneda        VARCHAR(20),
    cargado_en    TIMESTAMP DEFAULT GETDATE()
);

-- Capa modelo: esquema estrella.
-- dim_variable es SCD tipo 2: cada cambio en el catálogo abre una versión nueva.
CREATE TABLE IF NOT EXISTS dim_variable (
    variable_sk   BIGINT IDENTITY(1, 1),
    id_variable   INTEGER NOT NULL,
    descripcion   VARCHAR(500),
    categoria     VARCHAR(200),
    tipo_serie    VARCHAR(100),
    periodicidad  VARCHAR(10),
    unidad        VARCHAR(200),
    moneda        VARCHAR(20),
    valido_desde  DATE NOT NULL,
    valido_hasta  DATE NOT NULL,
    es_actual     BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_moneda (
    codigo_moneda  VARCHAR(10) NOT NULL,
    descripcion    VARCHAR(200)
);

CREATE TABLE IF NOT EXISTS dim_fecha (
    fecha             DATE NOT NULL,
    anio              INTEGER,
    mes               INTEGER,
    dia               INTEGER,
    dia_semana        INTEGER
);

-- Granularidad: una fila por moneda y por día.
CREATE TABLE IF NOT EXISTS fact_cotizacion (
    fecha            DATE NOT NULL,
    codigo_moneda    VARCHAR(10) NOT NULL,
    tipo_pase        DECIMAL(28, 8),
    tipo_cotizacion  DECIMAL(28, 8)
);

-- Granularidad: una fila por variable monetaria y por día.
CREATE TABLE IF NOT EXISTS fact_variable (
    fecha        DATE NOT NULL,
    variable_sk  BIGINT NOT NULL,
    valor        DECIMAL(28, 8)
);
