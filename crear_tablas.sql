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
    -- Mes (1 a 12)
    mes                INTEGER,
    -- Dia del mes
    dia                INTEGER,
    -- Trimestre (1 a 4)
    trimestre          INTEGER,
    -- Semestre (1 o 2)
    semestre           INTEGER,
    -- Dia de la semana (0 = lunes ... 6 = domingo)
    dia_semana         INTEGER,
    -- Nombres en espanol
    nombre_mes         VARCHAR(20),
    -- Nombre del dia
    nombre_dia         VARCHAR(20),
    -- Texto dd/mm/aaaa y anio-mes (aaaa-mm) para los reportes
    fecha_texto        VARCHAR(10),
    -- Anio y mes como texto (aaaa-mm)
    anio_mes           VARCHAR(7),
    -- Anio y trimestre fiscal (el anio fiscal de Adventure Works empieza el 1 de julio)
    anio_fiscal        INTEGER,
    -- Trimestre fiscal
    trimestre_fiscal   INTEGER,
    -- Fin de semana y festivos de Estados Unidos (sede de la empresa)
    es_fin_semana      BOOLEAN,
    -- Si es festivo
    es_festivo         BOOLEAN,
    -- Nombre del festivo (No aplica si no lo es)
    nombre_festivo     VARCHAR(100),
    -- Columna de control: fecha en que se cargo
    fecha_carga        DATE
);

-- Dimension producto (con subcategoria y categoria, en estrella)
CREATE TABLE IF NOT EXISTS dim_producto (
    -- Llave subrogada: PostgreSQL la numera sola (SERIAL)
    key_dim_producto     SERIAL PRIMARY KEY,
    -- Llave natural: ProductID de la base origen
    id_producto          INTEGER UNIQUE,
    -- Codigo del producto
    numero_producto      VARCHAR(25),
    -- Nombre del producto
    nombre               VARCHAR(50),
    -- Color del producto
    color                VARCHAR(15),
    -- Talla del producto
    talla                VARCHAR(10),
    -- Linea del producto (Ruta, Montana, Turismo o Estandar)
    linea                VARCHAR(20),
    -- Clase (Alta, Media o Baja)
    clase                VARCHAR(15),
    -- Estilo (Mujer, Hombre o Unisex)
    estilo               VARCHAR(15),
    -- Modelo del producto
    modelo               VARCHAR(50),
    -- Subcategoria del producto
    subcategoria         VARCHAR(50),
    -- Categoria del producto
    categoria            VARCHAR(50),
    -- Costo estandar actual del producto
    costo_estandar       NUMERIC(19,4),
    -- Precio de lista
    precio_lista         NUMERIC(19,4),
    -- Peso del producto
    peso                 NUMERIC(8,2),
    -- Unidad del peso
    unidad_peso          VARCHAR(10),
    -- Dias que tarda en fabricarse
    dias_fabricacion     INTEGER,
    -- Si la empresa fabrica el producto
    se_fabrica           BOOLEAN,
    -- Dia en que se empezo a vender
    fecha_inicio_venta   DATE,
    -- Dia en que se dejo de vender
    fecha_fin_venta      DATE,
    -- Actual o Descontinuado
    estado               VARCHAR(15),
    -- Columna de control: fecha en que se cargo
    fecha_carga          DATE
);

-- Dimension cliente: personas que compran por Internet (con su geografia y demografia)
CREATE TABLE IF NOT EXISTS dim_cliente (
    -- Llave subrogada: PostgreSQL la numera sola (SERIAL)
    key_dim_cliente       SERIAL PRIMARY KEY,
    -- Llave natural: CustomerID de la base origen
    id_cliente            INTEGER UNIQUE,
    -- Numero de cuenta del cliente
    numero_cuenta         VARCHAR(15),
    -- Titulo (Sr., Sra., ...)
    titulo                VARCHAR(10),
    -- Nombre
    nombre                VARCHAR(50),
    -- Segundo nombre
    segundo_nombre        VARCHAR(50),
    -- Apellido
    apellido              VARCHAR(50),
    -- Nombre y apellido
    nombre_completo       VARCHAR(160),
    -- Correo electronico
    correo                VARCHAR(50),
    -- Telefono
    telefono              VARCHAR(25),
    -- Fecha de nacimiento
    fecha_nacimiento      DATE,
    -- Estado civil
    estado_civil          VARCHAR(10),
    -- Genero
    genero                VARCHAR(10),
    -- Rango de ingreso anual
    ingreso_anual         VARCHAR(20),
    -- Total de hijos
    total_hijos           INTEGER,
    -- Hijos que viven en la casa
    hijos_en_casa         INTEGER,
    -- Nivel de educacion
    educacion             VARCHAR(40),
    -- Ocupacion
    ocupacion             VARCHAR(40),
    -- Si tiene vivienda propia
    propietario_vivienda  BOOLEAN,
    -- Numero de carros que tiene
    carros                INTEGER,
    -- Distancia de la casa al trabajo
    distancia_trabajo     VARCHAR(15),
    -- Fecha de la primera compra
    fecha_primera_compra  DATE,
    -- Direccion
    direccion             VARCHAR(120),
    -- Ciudad
    ciudad                VARCHAR(30),
    -- Codigo postal
    codigo_postal         VARCHAR(15),
    -- Estado o provincia
    estado_provincia      VARCHAR(50),
    -- Pais
    pais                  VARCHAR(50),
    -- Columna de control: fecha en que se cargo
    fecha_carga           DATE
);

-- Dimension revendedor: tiendas que compran a Adventure Works
CREATE TABLE IF NOT EXISTS dim_revendedor (
    -- Llave subrogada: PostgreSQL la numera sola (SERIAL)
    key_dim_revendedor   SERIAL PRIMARY KEY,
    -- Llave natural: BusinessEntityID de la tienda (Sales.Store)
    id_revendedor        INTEGER UNIQUE,
    -- Nombre de la tienda
    nombre               VARCHAR(50),
    -- Tipo de negocio de la tienda
    tipo_negocio         VARCHAR(30),
    -- Especialidad de la tienda (Ruta, Montana o Turismo)
    especialidad         VARCHAR(20),
    -- Anio en que abrio la tienda
    anio_apertura        INTEGER,
    -- Ventas anuales de la tienda
    ventas_anuales       NUMERIC(19,4),
    -- Ingresos anuales de la tienda
    ingresos_anuales     NUMERIC(19,4),
    -- Banco con el que trabaja la tienda
    banco                VARCHAR(50),
    -- Tamano de la tienda en pies cuadrados
    pies_cuadrados       INTEGER,
    -- Numero de empleados de la tienda
    numero_empleados     INTEGER,
    -- Marcas que vende la tienda
    marcas               VARCHAR(10),
    -- Tipo de conexion a Internet de la tienda
    internet             VARCHAR(10),
    -- Direccion
    direccion            VARCHAR(120),
    -- Ciudad
    ciudad               VARCHAR(30),
    -- Codigo postal
    codigo_postal        VARCHAR(15),
    -- Estado o provincia
    estado_provincia     VARCHAR(50),
    -- Pais
    pais                 VARCHAR(50),
    -- Columna de control: fecha en que se cargo
    fecha_carga          DATE
);

-- Dimension empleado: vendedores que atienden a los revendedores
CREATE TABLE IF NOT EXISTS dim_empleado (
    -- Llave subrogada: PostgreSQL la numera sola (SERIAL)
    key_dim_empleado     SERIAL PRIMARY KEY,
    -- Llave natural: BusinessEntityID del empleado
    id_empleado          INTEGER UNIQUE,
    -- Numero de identificacion
    numero_identificacion VARCHAR(15),
    -- Nombre
    nombre               VARCHAR(50),
    -- Apellido
    apellido             VARCHAR(50),
    -- Nombre y apellido
    nombre_completo      VARCHAR(110),
    -- Cargo del empleado
    cargo                VARCHAR(50),
    -- Fecha de nacimiento
    fecha_nacimiento     DATE,
    -- Estado civil
    estado_civil         VARCHAR(10),
    -- Genero
    genero               VARCHAR(10),
    -- Fecha de contratacion
    fecha_contratacion   DATE,
    -- Si el empleado es vendedor
    es_vendedor          BOOLEAN,
    -- Territorio del vendedor (No aplica si no es vendedor)
    territorio_vendedor  VARCHAR(50),
    -- Cuota de ventas del vendedor
    cuota_ventas         NUMERIC(19,4),
    -- Porcentaje de comision del vendedor
    porcentaje_comision  NUMERIC(10,4),
    -- Columna de control: fecha en que se cargo
    fecha_carga          DATE
);

-- Dimension territorio de ventas
CREATE TABLE IF NOT EXISTS dim_territorio (
    -- Llave subrogada: PostgreSQL la numera sola (SERIAL)
    key_dim_territorio   SERIAL PRIMARY KEY,
    -- Llave natural: TerritoryID
    id_territorio        INTEGER UNIQUE,
    -- Region de ventas
    region               VARCHAR(50),
    -- Pais
    pais                 VARCHAR(50),
    -- Grupo (Norteamerica, Europa o Pacifico)
    grupo                VARCHAR(50),
    -- Columna de control: fecha en que se cargo
    fecha_carga          DATE
);

-- Dimension promocion (ofertas especiales)
CREATE TABLE IF NOT EXISTS dim_promocion (
    -- Llave subrogada: PostgreSQL la numera sola (SERIAL)
    key_dim_promocion    SERIAL PRIMARY KEY,
    -- Llave natural: SpecialOfferID
    id_promocion         INTEGER UNIQUE,
    -- Descripcion de la promocion
    descripcion          VARCHAR(255),
    -- Porcentaje de descuento de la promocion
    porcentaje_descuento NUMERIC(10,4),
    -- Tipo de promocion
    tipo                 VARCHAR(50),
    -- Categoria de la promocion
    categoria            VARCHAR(50),
    -- Primer dia de la promocion
    fecha_inicio         DATE,
    -- Ultimo dia de la promocion
    fecha_fin            DATE,
    -- Cantidad minima de unidades para aplicar la promocion
    cantidad_minima      INTEGER,
    -- Cantidad maxima de unidades para aplicar la promocion
    cantidad_maxima      INTEGER,
    -- Columna de control: fecha en que se cargo
    fecha_carga          DATE
);

-- Dimension moneda
CREATE TABLE IF NOT EXISTS dim_moneda (
    -- Llave subrogada: PostgreSQL la numera sola (SERIAL)
    key_dim_moneda       SERIAL PRIMARY KEY,
    -- Llave natural: codigo ISO de la moneda (USD, EUR, ...)
    codigo_moneda        VARCHAR(3) UNIQUE,
    -- Nombre de la moneda
    nombre               VARCHAR(50),
    -- Columna de control: fecha en que se cargo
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
    -- Llave propia del hecho
    key_hecho_ventas_internet SERIAL PRIMARY KEY,
    -- Linea de trans_venta de la que viene esta fila
    key_trans_venta        INTEGER REFERENCES trans_venta(key_trans_venta),
    -- Producto vendido
    key_dim_producto       INTEGER REFERENCES dim_producto(key_dim_producto),
    -- Dimension de rol: la fecha se usa tres veces
    key_fecha_pedido       INTEGER REFERENCES dim_fecha(key_dim_fecha),
    -- Dia de vencimiento (dim_fecha como fecha de vencimiento)
    key_fecha_vencimiento  INTEGER REFERENCES dim_fecha(key_dim_fecha),
    -- Dia del envio (dim_fecha como fecha de envio)
    key_fecha_envio        INTEGER REFERENCES dim_fecha(key_dim_fecha),
    -- Cliente que compro
    key_dim_cliente        INTEGER REFERENCES dim_cliente(key_dim_cliente),
    -- Promocion aplicada
    key_dim_promocion      INTEGER REFERENCES dim_promocion(key_dim_promocion),
    -- Moneda del pedido
    key_dim_moneda         INTEGER REFERENCES dim_moneda(key_dim_moneda),
    -- Territorio de la venta
    key_dim_territorio     INTEGER REFERENCES dim_territorio(key_dim_territorio),
    -- Dimensiones degeneradas: numeros de documento sin dimension propia
    numero_pedido          VARCHAR(25),
    -- Dimension degenerada: numero de linea dentro del pedido
    numero_linea           INTEGER,
    -- Dimension degenerada: numero de revision del pedido
    numero_revision        INTEGER,
    -- Dimension degenerada: numero de guia del envio
    numero_guia            VARCHAR(25),
    -- Dimension degenerada: orden de compra del cliente
    numero_orden_compra    VARCHAR(25),
    -- Medidas
    cantidad               INTEGER,
    -- Medida: precio unitario
    precio_unitario        NUMERIC(19,4),
    -- Medida: cantidad por precio unitario
    monto_extendido        NUMERIC(19,4),
    -- Medida: porcentaje de descuento de la linea
    porcentaje_descuento   NUMERIC(10,4),
    -- Medida: valor del descuento
    monto_descuento        NUMERIC(19,4),
    -- Medida: costo unitario vigente en la fecha del pedido
    costo_estandar_producto NUMERIC(19,4),
    -- Medida: costo unitario por cantidad
    costo_total_producto   NUMERIC(19,4),
    -- Medida: valor de la venta despues del descuento
    monto_venta            NUMERIC(19,4),
    -- Medida: impuesto del pedido repartido en la linea
    impuesto               NUMERIC(19,4),
    -- Medida: flete del pedido repartido en la linea
    flete                  NUMERIC(19,4),
    -- Columna de control: fecha en que se cargo
    fecha_carga            DATE,
    -- Una misma linea de pedido no puede repetirse
    UNIQUE (numero_pedido, numero_linea)
);

-- Hecho ventas a revendedores: una fila por linea de pedido
CREATE TABLE IF NOT EXISTS hecho_ventas_revendedor (
    -- Llave propia del hecho
    key_hecho_ventas_revendedor SERIAL PRIMARY KEY,
    -- Linea de trans_venta de la que viene esta fila
    key_trans_venta        INTEGER REFERENCES trans_venta(key_trans_venta),
    -- Producto vendido
    key_dim_producto       INTEGER REFERENCES dim_producto(key_dim_producto),
    -- Dia del pedido (dim_fecha como fecha de pedido)
    key_fecha_pedido       INTEGER REFERENCES dim_fecha(key_dim_fecha),
    -- Dia de vencimiento (dim_fecha como fecha de vencimiento)
    key_fecha_vencimiento  INTEGER REFERENCES dim_fecha(key_dim_fecha),
    -- Dia del envio (dim_fecha como fecha de envio)
    key_fecha_envio        INTEGER REFERENCES dim_fecha(key_dim_fecha),
    -- Tienda que compro
    key_dim_revendedor     INTEGER REFERENCES dim_revendedor(key_dim_revendedor),
    -- Vendedor que atendio
    key_dim_empleado       INTEGER REFERENCES dim_empleado(key_dim_empleado),
    -- Promocion aplicada
    key_dim_promocion      INTEGER REFERENCES dim_promocion(key_dim_promocion),
    -- Moneda del pedido
    key_dim_moneda         INTEGER REFERENCES dim_moneda(key_dim_moneda),
    -- Territorio de la venta
    key_dim_territorio     INTEGER REFERENCES dim_territorio(key_dim_territorio),
    -- Dimension degenerada: numero del pedido
    numero_pedido          VARCHAR(25),
    -- Dimension degenerada: numero de linea dentro del pedido
    numero_linea           INTEGER,
    -- Dimension degenerada: numero de revision del pedido
    numero_revision        INTEGER,
    -- Dimension degenerada: numero de guia del envio
    numero_guia            VARCHAR(25),
    -- Dimension degenerada: orden de compra del cliente
    numero_orden_compra    VARCHAR(25),
    -- Medida: unidades vendidas en la linea
    cantidad               INTEGER,
    -- Medida: precio unitario
    precio_unitario        NUMERIC(19,4),
    -- Medida: cantidad por precio unitario
    monto_extendido        NUMERIC(19,4),
    -- Medida: porcentaje de descuento de la linea
    porcentaje_descuento   NUMERIC(10,4),
    -- Medida: valor del descuento
    monto_descuento        NUMERIC(19,4),
    -- Medida: costo unitario vigente en la fecha del pedido
    costo_estandar_producto NUMERIC(19,4),
    -- Medida: costo unitario por cantidad
    costo_total_producto   NUMERIC(19,4),
    -- Medida: valor de la venta despues del descuento
    monto_venta            NUMERIC(19,4),
    -- Medida: impuesto del pedido repartido en la linea
    impuesto               NUMERIC(19,4),
    -- Medida: flete del pedido repartido en la linea
    flete                  NUMERIC(19,4),
    -- Columna de control: fecha en que se cargo
    fecha_carga            DATE,
    -- Una misma linea de pedido no puede repetirse
    UNIQUE (numero_pedido, numero_linea)
);

-- Indices para que los reportes filtren rapido
CREATE INDEX IF NOT EXISTS idx_internet_fecha    ON hecho_ventas_internet (key_fecha_pedido);
-- Indice para que los reportes filtren rapido
CREATE INDEX IF NOT EXISTS idx_internet_producto ON hecho_ventas_internet (key_dim_producto);
-- Indice para que los reportes filtren rapido
CREATE INDEX IF NOT EXISTS idx_internet_cliente  ON hecho_ventas_internet (key_dim_cliente);
-- Indice para que los reportes filtren rapido
CREATE INDEX IF NOT EXISTS idx_revendedor_fecha    ON hecho_ventas_revendedor (key_fecha_pedido);
-- Indice para que los reportes filtren rapido
CREATE INDEX IF NOT EXISTS idx_revendedor_producto ON hecho_ventas_revendedor (key_dim_producto);
-- Indice para que los reportes filtren rapido
CREATE INDEX IF NOT EXISTS idx_revendedor_tienda   ON hecho_ventas_revendedor (key_dim_revendedor);
