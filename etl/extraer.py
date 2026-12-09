# extraer.py : E del ETL. Lee las tablas de la base origen sin cambiarlas
# pandas lee tablas de SQL y las convierte en DataFrames
import pandas as pd

# Columnas que se leen de cada tabla del origen (esquema.tabla: columnas).
# Se nombran a mano porque algunas columnas de AdventureWorks (SpatialLocation,
# OrganizationNode, rowguid) son de tipos que pandas no necesita ni entiende.
# Las columnas XML (Demographics) se convierten a texto con CAST.
COLUMNAS_ORIGEN = {
    # Producto: codigos, costo, precio, talla, peso y fechas de venta
    "Production.Product": "ProductID, Name, ProductNumber, MakeFlag, Color, StandardCost, "
                          # (continuacion de las columnas de producto)
                          "ListPrice, Size, WeightUnitMeasureCode, Weight, DaysToManufacture, "
                          # (continuacion de las columnas de producto)
                          "ProductLine, Class, Style, ProductSubcategoryID, ProductModelID, "
                          # (continuacion de las columnas de producto)
                          "SellStartDate, SellEndDate, DiscontinuedDate",
    # Subcategoria del producto y la categoria a la que pertenece
    "Production.ProductSubcategory": "ProductSubcategoryID, ProductCategoryID, Name",
    # Categoria del producto
    "Production.ProductCategory": "ProductCategoryID, Name",
    # Modelo del producto
    "Production.ProductModel": "ProductModelID, Name",
    # Historico de costos de cada producto
    "Production.ProductCostHistory": "ProductID, StartDate, EndDate, StandardCost",
    # Cliente: puede ser una persona (PersonID) o una tienda (StoreID)
    "Sales.Customer": "CustomerID, PersonID, StoreID, TerritoryID, AccountNumber",
    # Persona: nombre y demografia (XML convertido a texto)
    "Person.Person": "BusinessEntityID, PersonType, Title, FirstName, MiddleName, LastName, "
                     # (continuacion) la demografia como texto
                     "CAST(Demographics AS NVARCHAR(MAX)) AS Demographics",
    # Correo de cada persona
    "Person.EmailAddress": "BusinessEntityID, EmailAddress",
    # Telefono de cada persona
    "Person.PersonPhone": "BusinessEntityID, PhoneNumber",
    # Que direccion tiene cada persona o tienda, y de que tipo es
    "Person.BusinessEntityAddress": "BusinessEntityID, AddressID, AddressTypeID",
    # Direcciones
    "Person.Address": "AddressID, AddressLine1, AddressLine2, City, StateProvinceID, PostalCode",
    # Estados o provincias
    "Person.StateProvince": "StateProvinceID, StateProvinceCode, CountryRegionCode, Name",
    # Paises
    "Person.CountryRegion": "CountryRegionCode, Name",
    # Tiendas (revendedores) con su encuesta en XML
    "Sales.Store": "BusinessEntityID, Name, SalesPersonID, "
                   # (continuacion) la encuesta como texto
                   "CAST(Demographics AS NVARCHAR(MAX)) AS Demographics",
    # Empleados
    "HumanResources.Employee": "BusinessEntityID, NationalIDNumber, JobTitle, BirthDate, "
                               # (continuacion de las columnas de empleado)
                               "MaritalStatus, Gender, HireDate",
    # Vendedores: territorio, cuota y comision
    "Sales.SalesPerson": "BusinessEntityID, TerritoryID, SalesQuota, CommissionPct",
    # Territorios de ventas (Group va entre corchetes porque es palabra reservada)
    "Sales.SalesTerritory": "TerritoryID, Name, CountryRegionCode, [Group]",
    # Ofertas especiales (promociones)
    "Sales.SpecialOffer": "SpecialOfferID, Description, DiscountPct, Type, Category, "
                          # (continuacion de las columnas de promocion)
                          "StartDate, EndDate, MinQty, MaxQty",
    # Monedas
    "Sales.Currency": "CurrencyCode, Name",
    # Tasas de cambio: dicen a que moneda se convirtio cada pedido
    "Sales.CurrencyRate": "CurrencyRateID, ToCurrencyCode",
    # Encabezado de los pedidos: fechas, canal, cliente, vendedor y totales
    "Sales.SalesOrderHeader": "SalesOrderID, RevisionNumber, OrderDate, DueDate, ShipDate, "
                              # (continuacion de las columnas del encabezado)
                              "OnlineOrderFlag, SalesOrderNumber, PurchaseOrderNumber, "
                              # (continuacion de las columnas del encabezado)
                              "CustomerID, SalesPersonID, TerritoryID, CurrencyRateID, "
                              # (continuacion de las columnas del encabezado)
                              "SubTotal, TaxAmt, Freight",
    # Detalle de los pedidos: una fila por linea
    "Sales.SalesOrderDetail": "SalesOrderID, SalesOrderDetailID, CarrierTrackingNumber, "
                              # (continuacion de las columnas del detalle)
                              "OrderQty, ProductID, SpecialOfferID, UnitPrice, "
                              # (continuacion de las columnas del detalle)
                              "UnitPriceDiscount, LineTotal",
# Cierra el diccionario
}


# Lee UNA tabla del origen y muestra cuantas filas trajo
def extraer_tabla(nombre_tabla, conexion):
    # Arma la consulta con las columnas definidas arriba
    consulta = f"SELECT {COLUMNAS_ORIGEN[nombre_tabla]} FROM {nombre_tabla}"
    # read_sql_query recibe una consulta SQL y devuelve un DataFrame
    tabla = pd.read_sql_query(consulta, conexion)
    # Muestra cuantas filas se trajeron
    print(f"   Extraida {nombre_tabla}: {len(tabla)} filas")
    # Devuelve la tabla
    return tabla


# Lee VARIAS tablas y las guarda en un diccionario {nombre: tabla}
def extraer_tablas(lista_tablas, conexion):
    # Diccionario vacio, para pedir cada tabla por su nombre
    tablas = {}
    # Recorre la lista de tablas
    for nombre in lista_tablas:
        # Lee la tabla y la guarda con su nombre
        tablas[nombre] = extraer_tabla(nombre, conexion)
    # Devuelve el diccionario
    return tablas


# Tablas de la dimension producto
def extraer_productos(conexion_origen):
    # Producto con su subcategoria, categoria y modelo
    return extraer_tablas(["Production.Product", "Production.ProductSubcategory",
                           # (continuacion de la lista)
                           "Production.ProductCategory", "Production.ProductModel"],
                          # (continuacion) conexion al origen
                          conexion_origen)


# Tablas de direcciones (las usan clientes y revendedores)
def extraer_geografia(conexion_origen):
    # Direcciones con su estado y pais
    return extraer_tablas(["Person.BusinessEntityAddress", "Person.Address",
                           # (continuacion de la lista)
                           "Person.StateProvince", "Person.CountryRegion"],
                          # (continuacion) conexion al origen
                          conexion_origen)


# Tablas de la dimension cliente
def extraer_clientes(conexion_origen):
    # Cliente, la persona, su correo y su telefono
    return extraer_tablas(["Sales.Customer", "Person.Person", "Person.EmailAddress",
                           # (continuacion de la lista)
                           "Person.PersonPhone"], conexion_origen)


# Tablas de la dimension revendedor
def extraer_revendedores(conexion_origen):
    # Las tiendas
    return extraer_tablas(["Sales.Store"], conexion_origen)


# Tablas de la dimension empleado
def extraer_empleados(conexion_origen):
    # Empleado, su nombre (Person) y, si es vendedor, su cuota y territorio
    return extraer_tablas(["HumanResources.Employee", "Person.Person",
                           # (continuacion de la lista)
                           "Sales.SalesPerson", "Sales.SalesTerritory"], conexion_origen)


# Tablas de la dimension territorio
def extraer_territorios(conexion_origen):
    # Territorios y paises
    return extraer_tablas(["Sales.SalesTerritory", "Person.CountryRegion"], conexion_origen)


# Tabla de la dimension promocion
def extraer_promociones(conexion_origen):
    # Ofertas especiales
    return extraer_tabla("Sales.SpecialOffer", conexion_origen)


# Tabla de la dimension moneda
def extraer_monedas(conexion_origen):
    # Monedas
    return extraer_tabla("Sales.Currency", conexion_origen)


# Tablas de las ventas (para trans_venta)
def extraer_ventas(conexion_origen):
    # Encabezado y detalle de los pedidos, mas lo que se necesita para
    # traducir codigos: tasa de cambio (moneda), cliente (tienda) y costo historico
    return extraer_tablas(["Sales.SalesOrderHeader", "Sales.SalesOrderDetail",
                           # (continuacion de la lista)
                           "Sales.CurrencyRate", "Sales.Customer",
                           # (continuacion de la lista)
                           "Production.ProductCostHistory", "Production.Product"],
                          # (continuacion) conexion al origen
                          conexion_origen)


# Lee DE LA BODEGA lo que necesitan los hechos
def extraer_para_hechos(conexion_bodega):
    # Los hechos necesitan las llaves subrogadas que puso PostgreSQL,
    # por eso trans_venta y las dimensiones se leen de la BODEGA y no del origen
    nombres = ["trans_venta", "dim_fecha", "dim_producto", "dim_cliente", "dim_revendedor",
               # (continuacion de la lista)
               "dim_empleado", "dim_territorio", "dim_promocion", "dim_moneda"]
    # Diccionario vacio para guardar las tablas
    tablas = {}
    # Recorre la lista de tablas
    for nombre in nombres:
        # read_sql_table lee la tabla completa de la bodega
        tablas[nombre] = pd.read_sql_table(nombre, conexion_bodega)
        # Muestra cuantas filas se leyeron
        print(f"   Leida de la bodega {nombre}: {len(tablas[nombre])} filas")
    # Devuelve el diccionario
    return tablas
