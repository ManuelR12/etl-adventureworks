# extraer.py : E del ETL. Lee las tablas de la base origen sin cambiarlas
# pandas lee tablas de SQL y las convierte en DataFrames
import pandas as pd

# Columnas que se leen de cada tabla del origen (esquema.tabla: columnas).
# Se nombran a mano porque algunas columnas de AdventureWorks (SpatialLocation,
# OrganizationNode, rowguid) son de tipos que pandas no necesita ni entiende.
# Las columnas XML (Demographics) se convierten a texto con CAST.
COLUMNAS_ORIGEN = {
    "Production.Product": "ProductID, Name, ProductNumber, MakeFlag, Color, StandardCost, "
                          "ListPrice, Size, WeightUnitMeasureCode, Weight, DaysToManufacture, "
                          "ProductLine, Class, Style, ProductSubcategoryID, ProductModelID, "
                          "SellStartDate, SellEndDate, DiscontinuedDate",
    "Production.ProductSubcategory": "ProductSubcategoryID, ProductCategoryID, Name",
    "Production.ProductCategory": "ProductCategoryID, Name",
    "Production.ProductModel": "ProductModelID, Name",
    "Production.ProductCostHistory": "ProductID, StartDate, EndDate, StandardCost",
    "Sales.Customer": "CustomerID, PersonID, StoreID, TerritoryID, AccountNumber",
    "Person.Person": "BusinessEntityID, PersonType, Title, FirstName, MiddleName, LastName, "
                     "CAST(Demographics AS NVARCHAR(MAX)) AS Demographics",
    "Person.EmailAddress": "BusinessEntityID, EmailAddress",
    "Person.PersonPhone": "BusinessEntityID, PhoneNumber",
    "Person.BusinessEntityAddress": "BusinessEntityID, AddressID, AddressTypeID",
    "Person.Address": "AddressID, AddressLine1, AddressLine2, City, StateProvinceID, PostalCode",
    "Person.StateProvince": "StateProvinceID, StateProvinceCode, CountryRegionCode, Name",
    "Person.CountryRegion": "CountryRegionCode, Name",
    "Sales.Store": "BusinessEntityID, Name, SalesPersonID, "
                   "CAST(Demographics AS NVARCHAR(MAX)) AS Demographics",
    "HumanResources.Employee": "BusinessEntityID, NationalIDNumber, JobTitle, BirthDate, "
                               "MaritalStatus, Gender, HireDate",
    "Sales.SalesPerson": "BusinessEntityID, TerritoryID, SalesQuota, CommissionPct",
    "Sales.SalesTerritory": "TerritoryID, Name, CountryRegionCode, [Group]",
    "Sales.SpecialOffer": "SpecialOfferID, Description, DiscountPct, Type, Category, "
                          "StartDate, EndDate, MinQty, MaxQty",
    "Sales.Currency": "CurrencyCode, Name",
    "Sales.CurrencyRate": "CurrencyRateID, ToCurrencyCode",
    "Sales.SalesOrderHeader": "SalesOrderID, RevisionNumber, OrderDate, DueDate, ShipDate, "
                              "OnlineOrderFlag, SalesOrderNumber, PurchaseOrderNumber, "
                              "CustomerID, SalesPersonID, TerritoryID, CurrencyRateID, "
                              "SubTotal, TaxAmt, Freight",
    "Sales.SalesOrderDetail": "SalesOrderID, SalesOrderDetailID, CarrierTrackingNumber, "
                              "OrderQty, ProductID, SpecialOfferID, UnitPrice, "
                              "UnitPriceDiscount, LineTotal",
}


def extraer_tabla(nombre_tabla, conexion):
    # Arma la consulta con las columnas definidas arriba
    consulta = f"SELECT {COLUMNAS_ORIGEN[nombre_tabla]} FROM {nombre_tabla}"
    # read_sql_query recibe una consulta SQL y devuelve un DataFrame
    tabla = pd.read_sql_query(consulta, conexion)
    # Muestra cuantas filas se trajeron
    print(f"   Extraida {nombre_tabla}: {len(tabla)} filas")
    return tabla


def extraer_tablas(lista_tablas, conexion):
    # Diccionario {nombre: tabla}, para pedir cada tabla por su nombre
    tablas = {}
    for nombre in lista_tablas:
        tablas[nombre] = extraer_tabla(nombre, conexion)
    return tablas


def extraer_productos(conexion_origen):
    # Producto con su subcategoria, categoria y modelo
    return extraer_tablas(["Production.Product", "Production.ProductSubcategory",
                           "Production.ProductCategory", "Production.ProductModel"],
                          conexion_origen)


def extraer_geografia(conexion_origen):
    # Direcciones con su estado y pais (las usan clientes y revendedores)
    return extraer_tablas(["Person.BusinessEntityAddress", "Person.Address",
                           "Person.StateProvince", "Person.CountryRegion"],
                          conexion_origen)


def extraer_clientes(conexion_origen):
    # Cliente, la persona, su correo y su telefono
    return extraer_tablas(["Sales.Customer", "Person.Person", "Person.EmailAddress",
                           "Person.PersonPhone"], conexion_origen)


def extraer_revendedores(conexion_origen):
    # Las tiendas
    return extraer_tablas(["Sales.Store"], conexion_origen)


def extraer_empleados(conexion_origen):
    # Empleado, su nombre (Person) y, si es vendedor, su cuota y territorio
    return extraer_tablas(["HumanResources.Employee", "Person.Person",
                           "Sales.SalesPerson", "Sales.SalesTerritory"], conexion_origen)


def extraer_territorios(conexion_origen):
    return extraer_tablas(["Sales.SalesTerritory", "Person.CountryRegion"], conexion_origen)


def extraer_promociones(conexion_origen):
    return extraer_tabla("Sales.SpecialOffer", conexion_origen)


def extraer_monedas(conexion_origen):
    return extraer_tabla("Sales.Currency", conexion_origen)


def extraer_ventas(conexion_origen):
    # Encabezado y detalle de los pedidos, mas lo que se necesita para
    # traducir codigos: tasa de cambio (moneda), cliente (tienda) y costo historico
    return extraer_tablas(["Sales.SalesOrderHeader", "Sales.SalesOrderDetail",
                           "Sales.CurrencyRate", "Sales.Customer",
                           "Production.ProductCostHistory", "Production.Product"],
                          conexion_origen)


def extraer_para_hechos(conexion_bodega):
    # Los hechos necesitan las llaves subrogadas que puso PostgreSQL,
    # por eso trans_venta y las dimensiones se leen de la BODEGA y no del origen
    nombres = ["trans_venta", "dim_fecha", "dim_producto", "dim_cliente", "dim_revendedor",
               "dim_empleado", "dim_territorio", "dim_promocion", "dim_moneda"]
    tablas = {}
    for nombre in nombres:
        tablas[nombre] = pd.read_sql_table(nombre, conexion_bodega)
        print(f"   Leida de la bodega {nombre}: {len(tablas[nombre])} filas")
    return tablas
