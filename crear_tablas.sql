-- ============================================================
-- crear_tablas.sql : crea las tablas vacias de la bodega
-- Data marts: ventas por Internet y ventas a revendedores
-- Primero las dimensiones y al final los hechos (que dependen de ellas)
-- ============================================================

-- Dimension fecha: un registro por cada dia del calendario
CREATE TABLE IF NOT EXISTS dim_fecha (
    -- Llave subrogada de la fecha
    key_dim_fecha      SERIAL PRIMARY KEY,
    -- El dia que representa la fila
    fecha              DATE UNIQUE,
    -- Anio, mes, dia y trimestre calendario
    anio               INTEGER,
    mes                INTEGER,
    dia                INTEGER,
    trimestre          INTEGER,
    semestre           INTEGER,
    -- Dia de la semana (0 = lunes ... 6 = domingo)
    dia_semana         INTEGER,
    -- Nombres en espanol
    nombre_mes         VARCHAR(20),
    nombre_dia         VARCHAR(20),
    -- Texto dd/mm/aaaa y anio-mes (aaaa-mm) para los reportes
    fecha_texto        VARCHAR(10),
    anio_mes           VARCHAR(7),
    -- Anio y trimestre fiscal (el anio fiscal de Adventure Works empieza el 1 de julio)
    anio_fiscal        INTEGER,
    trimestre_fiscal   INTEGER,
    -- Fin de semana y festivos de Estados Unidos (sede de la empresa)
    es_fin_semana      BOOLEAN,
    es_festivo         BOOLEAN,
    nombre_festivo     VARCHAR(100),
    -- Columna de control: fecha en que se cargo
    fecha_carga        DATE
);

-- Dimension producto (con subcategoria y categoria, en estrella)
CREATE TABLE IF NOT EXISTS dim_producto (
    key_dim_producto     SERIAL PRIMARY KEY,
    -- Llave natural: ProductID de la base origen
    id_producto          INTEGER UNIQUE,
    numero_producto      VARCHAR(25),
    nombre               VARCHAR(50),
    color                VARCHAR(15),
    talla                VARCHAR(10),
    linea                VARCHAR(20),
    clase                VARCHAR(15),
    estilo               VARCHAR(15),
    modelo               VARCHAR(50),
    subcategoria         VARCHAR(50),
    categoria            VARCHAR(50),
    costo_estandar       NUMERIC(19,4),
    precio_lista         NUMERIC(19,4),
    peso                 NUMERIC(8,2),
    unidad_peso          VARCHAR(10),
    dias_fabricacion     INTEGER,
    se_fabrica           BOOLEAN,
    fecha_inicio_venta   DATE,
    fecha_fin_venta      DATE,
    -- Actual o Descontinuado
    estado               VARCHAR(15),
    fecha_carga          DATE
);

-- Dimension cliente: personas que compran por Internet (con su geografia y demografia)
CREATE TABLE IF NOT EXISTS dim_cliente (
    key_dim_cliente       SERIAL PRIMARY KEY,
    -- Llave natural: CustomerID de la base origen
    id_cliente            INTEGER UNIQUE,
    numero_cuenta         VARCHAR(15),
    titulo                VARCHAR(10),
    nombre                VARCHAR(50),
    segundo_nombre        VARCHAR(50),
    apellido              VARCHAR(50),
    nombre_completo       VARCHAR(160),
    correo                VARCHAR(50),
    telefono              VARCHAR(25),
    fecha_nacimiento      DATE,
    estado_civil          VARCHAR(10),
    genero                VARCHAR(10),
    ingreso_anual         VARCHAR(20),
    total_hijos           INTEGER,
    hijos_en_casa         INTEGER,
    educacion             VARCHAR(40),
    ocupacion             VARCHAR(40),
    propietario_vivienda  BOOLEAN,
    carros                INTEGER,
    distancia_trabajo     VARCHAR(15),
    fecha_primera_compra  DATE,
    direccion             VARCHAR(120),
    ciudad                VARCHAR(30),
    codigo_postal         VARCHAR(15),
    estado_provincia      VARCHAR(50),
    pais                  VARCHAR(50),
    fecha_carga           DATE
);

-- Dimension revendedor: tiendas que compran a Adventure Works
CREATE TABLE IF NOT EXISTS dim_revendedor (
    key_dim_revendedor   SERIAL PRIMARY KEY,
    -- Llave natural: BusinessEntityID de la tienda (Sales.Store)
    id_revendedor        INTEGER UNIQUE,
    nombre               VARCHAR(50),
    tipo_negocio         VARCHAR(30),
    especialidad         VARCHAR(20),
    anio_apertura        INTEGER,
    ventas_anuales       NUMERIC(19,4),
    ingresos_anuales     NUMERIC(19,4),
    banco                VARCHAR(50),
    pies_cuadrados       INTEGER,
    numero_empleados     INTEGER,
    marcas               VARCHAR(10),
    internet             VARCHAR(10),
    direccion            VARCHAR(120),
    ciudad               VARCHAR(30),
    codigo_postal        VARCHAR(15),
    estado_provincia     VARCHAR(50),
    pais                 VARCHAR(50),
    fecha_carga          DATE
);

-- Dimension empleado: vendedores que atienden a los revendedores
CREATE TABLE IF NOT EXISTS dim_empleado (
    key_dim_empleado     SERIAL PRIMARY KEY,
    -- Llave natural: BusinessEntityID del empleado
    id_empleado          INTEGER UNIQUE,
    numero_identificacion VARCHAR(15),
    nombre               VARCHAR(50),
    apellido             VARCHAR(50),
    nombre_completo      VARCHAR(110),
    cargo                VARCHAR(50),
    fecha_nacimiento     DATE,
    estado_civil         VARCHAR(10),
    genero               VARCHAR(10),
    fecha_contratacion   DATE,
    es_vendedor          BOOLEAN,
    territorio_vendedor  VARCHAR(50),
    cuota_ventas         NUMERIC(19,4),
    porcentaje_comision  NUMERIC(10,4),
    fecha_carga          DATE
);

-- Dimension territorio de ventas
CREATE TABLE IF NOT EXISTS dim_territorio (
    key_dim_territorio   SERIAL PRIMARY KEY,
    -- Llave natural: TerritoryID
    id_territorio        INTEGER UNIQUE,
    region               VARCHAR(50),
    pais                 VARCHAR(50),
    grupo                VARCHAR(50),
    fecha_carga          DATE
);

-- Dimension promocion (ofertas especiales)
CREATE TABLE IF NOT EXISTS dim_promocion (
    key_dim_promocion    SERIAL PRIMARY KEY,
    -- Llave natural: SpecialOfferID
    id_promocion         INTEGER UNIQUE,
    descripcion          VARCHAR(255),
    porcentaje_descuento NUMERIC(10,4),
    tipo                 VARCHAR(50),
    categoria            VARCHAR(50),
    fecha_inicio         DATE,
    fecha_fin            DATE,
    cantidad_minima      INTEGER,
    cantidad_maxima      INTEGER,
    fecha_carga          DATE
);

-- Dimension moneda
CREATE TABLE IF NOT EXISTS dim_moneda (
    key_dim_moneda       SERIAL PRIMARY KEY,
    -- Llave natural: codigo ISO de la moneda (USD, EUR, ...)
    codigo_moneda        VARCHAR(3) UNIQUE,
    nombre               VARCHAR(50),
    fecha_carga          DATE
);

-- Tabla auxiliar: todas las lineas de pedido (Internet y revendedores) juntas.
-- Es el paso previo al hecho, como trans_servicio en la guia de clase
CREATE TABLE IF NOT EXISTS trans_venta (
    -- Llave subrogada de cada linea de pedido
    key_trans_venta      SERIAL PRIMARY KEY,
    -- Numero del pedido (SalesOrderNumber)
    numero_pedido        VARCHAR(25),
    -- Numero de la linea dentro del pedido (1, 2, 3...)
    numero_linea         INTEGER,
    -- internet o revendedor (sale de OnlineOrderFlag)
    canal                VARCHAR(20),
    -- Numero de revision del pedido
    numero_revision      INTEGER,
    -- Numero de guia del envio
    numero_guia          VARCHAR(25),
    -- Numero de la orden de compra del cliente
    numero_orden_compra  VARCHAR(25),
    -- Dia en que se hizo el pedido
    fecha_pedido         DATE,
    -- Dia en que vence el pedido
    fecha_vencimiento    DATE,
    -- Dia en que se envio el pedido
    fecha_envio          DATE,
    -- Codigo natural del producto (ProductID)
    id_producto          INTEGER,
    -- Codigo natural del cliente (CustomerID)
    id_cliente           INTEGER,
    -- Codigo natural de la tienda (StoreID; vacio en Internet)
    id_revendedor        INTEGER,
    -- Codigo natural del vendedor (SalesPersonID; vacio en Internet)
    id_empleado          INTEGER,
    -- Codigo natural de la promocion (SpecialOfferID)
    id_promocion         INTEGER,
    -- Codigo natural del territorio (TerritoryID)
    id_territorio        INTEGER,
    -- Moneda del pedido (USD si no tiene tasa de cambio)
    codigo_moneda        VARCHAR(3),
    -- Cantidad de unidades (OrderQty)
    cantidad             INTEGER,
    -- Precio unitario (UnitPrice)
    precio_unitario      NUMERIC(19,4),
    -- Porcentaje de descuento (UnitPriceDiscount)
    porcentaje_descuento NUMERIC(10,4),
    -- Valor de la linea despues del descuento (LineTotal)
    monto_linea          NUMERIC(38,6),
    -- Costo estandar vigente en la fecha del pedido
    costo_estandar       NUMERIC(19,4),
    -- Subtotal, impuesto y flete de todo el pedido
    subtotal_pedido      NUMERIC(19,4),
    -- Impuesto de todo el pedido (TaxAmt)
    impuesto_pedido      NUMERIC(19,4),
    -- Flete de todo el pedido (Freight)
    flete_pedido         NUMERIC(19,4),
    -- Columna de control
    fecha_carga          DATE,
    -- Una misma linea de pedido no puede repetirse
    UNIQUE (numero_pedido, numero_linea)
);

-- Hecho ventas por Internet: una fila por linea de pedido
CREATE TABLE IF NOT EXISTS hecho_ventas_internet (
    key_hecho_ventas_internet SERIAL PRIMARY KEY,
    -- Linea de trans_venta de la que viene esta fila
    key_trans_venta        INTEGER REFERENCES trans_venta(key_trans_venta),
    key_dim_producto       INTEGER REFERENCES dim_producto(key_dim_producto),
    -- Dimension de rol: la fecha se usa tres veces
    key_fecha_pedido       INTEGER REFERENCES dim_fecha(key_dim_fecha),
    key_fecha_vencimiento  INTEGER REFERENCES dim_fecha(key_dim_fecha),
    key_fecha_envio        INTEGER REFERENCES dim_fecha(key_dim_fecha),
    key_dim_cliente        INTEGER REFERENCES dim_cliente(key_dim_cliente),
    key_dim_promocion      INTEGER REFERENCES dim_promocion(key_dim_promocion),
    key_dim_moneda         INTEGER REFERENCES dim_moneda(key_dim_moneda),
    key_dim_territorio     INTEGER REFERENCES dim_territorio(key_dim_territorio),
    -- Dimensiones degeneradas: numeros de documento sin dimension propia
    numero_pedido          VARCHAR(25),
    numero_linea           INTEGER,
    numero_revision        INTEGER,
    numero_guia            VARCHAR(25),
    numero_orden_compra    VARCHAR(25),
    -- Medidas
    cantidad               INTEGER,
    precio_unitario        NUMERIC(19,4),
    monto_extendido        NUMERIC(19,4),
    porcentaje_descuento   NUMERIC(10,4),
    monto_descuento        NUMERIC(19,4),
    costo_estandar_producto NUMERIC(19,4),
    costo_total_producto   NUMERIC(19,4),
    monto_venta            NUMERIC(19,4),
    impuesto               NUMERIC(19,4),
    flete                  NUMERIC(19,4),
    fecha_carga            DATE,
    UNIQUE (numero_pedido, numero_linea)
);

-- Hecho ventas a revendedores: una fila por linea de pedido
CREATE TABLE IF NOT EXISTS hecho_ventas_revendedor (
    key_hecho_ventas_revendedor SERIAL PRIMARY KEY,
    -- Linea de trans_venta de la que viene esta fila
    key_trans_venta        INTEGER REFERENCES trans_venta(key_trans_venta),
    key_dim_producto       INTEGER REFERENCES dim_producto(key_dim_producto),
    key_fecha_pedido       INTEGER REFERENCES dim_fecha(key_dim_fecha),
    key_fecha_vencimiento  INTEGER REFERENCES dim_fecha(key_dim_fecha),
    key_fecha_envio        INTEGER REFERENCES dim_fecha(key_dim_fecha),
    key_dim_revendedor     INTEGER REFERENCES dim_revendedor(key_dim_revendedor),
    key_dim_empleado       INTEGER REFERENCES dim_empleado(key_dim_empleado),
    key_dim_promocion      INTEGER REFERENCES dim_promocion(key_dim_promocion),
    key_dim_moneda         INTEGER REFERENCES dim_moneda(key_dim_moneda),
    key_dim_territorio     INTEGER REFERENCES dim_territorio(key_dim_territorio),
    numero_pedido          VARCHAR(25),
    numero_linea           INTEGER,
    numero_revision        INTEGER,
    numero_guia            VARCHAR(25),
    numero_orden_compra    VARCHAR(25),
    cantidad               INTEGER,
    precio_unitario        NUMERIC(19,4),
    monto_extendido        NUMERIC(19,4),
    porcentaje_descuento   NUMERIC(10,4),
    monto_descuento        NUMERIC(19,4),
    costo_estandar_producto NUMERIC(19,4),
    costo_total_producto   NUMERIC(19,4),
    monto_venta            NUMERIC(19,4),
    impuesto               NUMERIC(19,4),
    flete                  NUMERIC(19,4),
    fecha_carga            DATE,
    UNIQUE (numero_pedido, numero_linea)
);

-- Indices para que los reportes filtren rapido
CREATE INDEX IF NOT EXISTS idx_internet_fecha    ON hecho_ventas_internet (key_fecha_pedido);
CREATE INDEX IF NOT EXISTS idx_internet_producto ON hecho_ventas_internet (key_dim_producto);
CREATE INDEX IF NOT EXISTS idx_internet_cliente  ON hecho_ventas_internet (key_dim_cliente);
CREATE INDEX IF NOT EXISTS idx_revendedor_fecha    ON hecho_ventas_revendedor (key_fecha_pedido);
CREATE INDEX IF NOT EXISTS idx_revendedor_producto ON hecho_ventas_revendedor (key_dim_producto);
CREATE INDEX IF NOT EXISTS idx_revendedor_tienda   ON hecho_ventas_revendedor (key_dim_revendedor);
