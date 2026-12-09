# transformar.py : T del ETL. Limpia, une y calcula
# pandas para trabajar las tablas
import pandas as pd
# Expresiones regulares, para leer los datos XML de demografia
import re
# Festivos por pais
import holidays
# Fecha de hoy, para la columna de control
from datetime import date


# ------------------------------------------------------------
# Funciones de ayuda
# ------------------------------------------------------------

def limpiar_textos(tabla, texto_vacio):
    # Copia para no modificar la tabla original
    tabla = tabla.copy()
    # Columnas de texto de la tabla
    columnas_texto = tabla.select_dtypes(include=["object", "string"]).columns
    for columna in columnas_texto:
        # Solo se limpian las columnas que de verdad tienen texto (no fechas ni numeros)
        if not tabla[columna].map(lambda v: isinstance(v, str) or pd.isna(v)).all():
            continue
        # Quita espacios a los extremos ("R " -> "R")
        tabla[columna] = tabla[columna].str.strip()
        # Cambia el texto vacio por el texto fijo
        tabla[columna] = tabla[columna].replace("", texto_vacio)
        # Cambia los nulos por el mismo texto fijo
        tabla[columna] = tabla[columna].fillna(texto_vacio)
    return tabla


def agregar_fecha_carga(tabla):
    # Columna de control: el dia en que se carga el registro
    tabla["fecha_carga"] = date.today()
    return tabla


def leer_xml(texto):
    # Convierte <Etiqueta>valor</Etiqueta> en un diccionario {Etiqueta: valor}
    if not isinstance(texto, str):
        return {}
    return {m.group(1): m.group(2) for m in re.finditer(r"<(\w+)>([^<]*)</\1>", texto)}


def expandir_xml(tabla, columna):
    # Convierte la columna XML en columnas normales (una por etiqueta)
    datos = pd.DataFrame([leer_xml(t) for t in tabla[columna]], index=tabla.index)
    return pd.concat([tabla.drop(columns=[columna]), datos], axis=1)


def a_fecha(columna):
    # Convierte a fecha (sin hora) y deja vacio lo que no sea fecha.
    # Las fechas del XML vienen como "1961-02-23Z": se quita la Z final
    columna = columna.map(lambda v: v.rstrip("Z") if isinstance(v, str) else v)
    return pd.to_datetime(columna, errors="coerce", format="ISO8601").dt.date


def a_entero(columna):
    # Convierte a entero que admite vacios (Int64)
    return pd.to_numeric(columna, errors="coerce").astype("Int64")


# ------------------------------------------------------------
# Geografia (se usa dentro de cliente y revendedor)
# ------------------------------------------------------------

def armar_direcciones(tablas, tipo_direccion):
    # Relacion entre persona/tienda y direccion, solo del tipo pedido
    # (2 = casa, para clientes; 3 = oficina principal, para tiendas)
    relacion = tablas["Person.BusinessEntityAddress"]
    relacion = relacion[relacion["AddressTypeID"] == tipo_direccion]
    # Una sola direccion por persona o tienda
    relacion = relacion.drop_duplicates(subset="BusinessEntityID")
    # Direccion -> estado -> pais
    direcciones = relacion.merge(tablas["Person.Address"], on="AddressID", how="left",
                                 validate="many_to_one")
    estados = tablas["Person.StateProvince"].rename(columns={"Name": "estado_provincia"})
    direcciones = direcciones.merge(estados, on="StateProvinceID", how="left",
                                    validate="many_to_one")
    paises = tablas["Person.CountryRegion"].rename(columns={"Name": "pais"})
    direcciones = direcciones.merge(paises, on="CountryRegionCode", how="left",
                                    validate="many_to_one")
    # Junta las dos lineas de la direccion en una sola
    linea2 = direcciones["AddressLine2"].fillna("")
    direcciones["direccion"] = (direcciones["AddressLine1"] + " " + linea2).str.strip()
    direcciones = direcciones.rename(columns={"City": "ciudad", "PostalCode": "codigo_postal"})
    return direcciones[["BusinessEntityID", "direccion", "ciudad", "codigo_postal",
                        "estado_provincia", "pais"]]


# ------------------------------------------------------------
# Dimensiones
# ------------------------------------------------------------

def transformar_productos(tablas):
    productos = tablas["Production.Product"].copy()
    # Subcategoria -> categoria -> modelo
    subcategorias = tablas["Production.ProductSubcategory"].rename(
        columns={"Name": "subcategoria"})
    categorias = tablas["Production.ProductCategory"].rename(columns={"Name": "categoria"})
    modelos = tablas["Production.ProductModel"].rename(columns={"Name": "modelo"})
    productos = productos.merge(subcategorias, on="ProductSubcategoryID", how="left",
                                validate="many_to_one")
    productos = productos.merge(categorias, on="ProductCategoryID", how="left",
                                validate="many_to_one")
    productos = productos.merge(modelos, on="ProductModelID", how="left",
                                validate="many_to_one")
    # Los codigos de una letra se traducen a texto que se entienda en los reportes
    lineas = {"R": "Ruta", "M": "Montaña", "T": "Turismo", "S": "Estándar"}
    clases = {"H": "Alta", "M": "Media", "L": "Baja"}
    estilos = {"W": "Mujer", "M": "Hombre", "U": "Unisex"}
    productos["linea"] = productos["ProductLine"].str.strip().map(lineas)
    productos["clase"] = productos["Class"].str.strip().map(clases)
    productos["estilo"] = productos["Style"].str.strip().map(estilos)
    # Estado: si ya tiene fecha de fin de venta, esta descontinuado
    productos["estado"] = productos["SellEndDate"].isna().map(
        {True: "Actual", False: "Descontinuado"})
    productos = productos.rename(columns={
        "ProductID": "id_producto", "ProductNumber": "numero_producto", "Name": "nombre",
        "Color": "color", "Size": "talla", "StandardCost": "costo_estandar",
        "ListPrice": "precio_lista", "Weight": "peso", "WeightUnitMeasureCode": "unidad_peso",
        "DaysToManufacture": "dias_fabricacion", "MakeFlag": "se_fabrica",
    })
    productos["fecha_inicio_venta"] = a_fecha(productos["SellStartDate"])
    productos["fecha_fin_venta"] = a_fecha(productos["SellEndDate"])
    columnas = ["id_producto", "numero_producto", "nombre", "color", "talla", "linea",
                "clase", "estilo", "modelo", "subcategoria", "categoria", "costo_estandar",
                "precio_lista", "peso", "unidad_peso", "dias_fabricacion", "se_fabrica",
                "fecha_inicio_venta", "fecha_fin_venta", "estado"]
    dim_producto = limpiar_textos(productos[columnas], "No aplica")
    return agregar_fecha_carga(dim_producto)


def transformar_clientes(tablas, tablas_geografia):
    clientes = tablas["Sales.Customer"].copy()
    # Los clientes de Internet son personas: tienen PersonID y no tienen tienda
    clientes = clientes[clientes["PersonID"].notna() & clientes["StoreID"].isna()]
    personas = tablas["Person.Person"].rename(columns={"BusinessEntityID": "PersonID"})
    clientes = clientes.merge(personas, on="PersonID", how="left", validate="one_to_one")
    # Correo y telefono (uno por persona)
    correos = tablas["Person.EmailAddress"].drop_duplicates(subset="BusinessEntityID")
    correos = correos.rename(columns={"BusinessEntityID": "PersonID", "EmailAddress": "correo"})
    telefonos = tablas["Person.PersonPhone"].drop_duplicates(subset="BusinessEntityID")
    telefonos = telefonos.rename(columns={"BusinessEntityID": "PersonID",
                                          "PhoneNumber": "telefono"})
    clientes = clientes.merge(correos, on="PersonID", how="left", validate="one_to_one")
    clientes = clientes.merge(telefonos, on="PersonID", how="left", validate="one_to_one")
    # Direccion de la casa (tipo 2)
    direcciones = armar_direcciones(tablas_geografia, 2).rename(
        columns={"BusinessEntityID": "PersonID"})
    clientes = clientes.merge(direcciones, on="PersonID", how="left", validate="one_to_one")
    # La demografia viene en XML: se convierte en columnas
    clientes = expandir_xml(clientes, "Demographics")
    # Traducciones de los codigos y categorias
    clientes["estado_civil"] = clientes["MaritalStatus"].map({"M": "Casado", "S": "Soltero"})
    clientes["genero"] = clientes["Gender"].map({"M": "Masculino", "F": "Femenino"})
    educacion = {"Bachelors": "Pregrado", "Graduate Degree": "Posgrado",
                 "Partial College": "Universidad incompleta", "High School": "Bachillerato",
                 "Partial High School": "Bachillerato incompleto"}
    clientes["educacion"] = clientes["Education"].str.strip().map(educacion)
    ocupacion = {"Professional": "Profesional", "Skilled Manual": "Técnico",
                 "Management": "Directivo", "Clerical": "Administrativo",
                 "Manual": "Operario"}
    clientes["ocupacion"] = clientes["Occupation"].str.strip().map(ocupacion)
    clientes["ingreso_anual"] = clientes["YearlyIncome"].replace(
        {"greater than 100000": "Más de 100000"})
    clientes["distancia_trabajo"] = clientes["CommuteDistance"].str.replace("Miles", "millas")
    clientes["propietario_vivienda"] = clientes["HomeOwnerFlag"].map({"1": True, "0": False})
    clientes["total_hijos"] = a_entero(clientes["TotalChildren"])
    clientes["hijos_en_casa"] = a_entero(clientes["NumberChildrenAtHome"])
    clientes["carros"] = a_entero(clientes["NumberCarsOwned"])
    clientes["fecha_nacimiento"] = a_fecha(clientes["BirthDate"])
    clientes["fecha_primera_compra"] = a_fecha(clientes["DateFirstPurchase"])
    clientes["nombre_completo"] = clientes["FirstName"] + " " + clientes["LastName"]
    clientes = clientes.rename(columns={
        "CustomerID": "id_cliente", "AccountNumber": "numero_cuenta", "Title": "titulo",
        "FirstName": "nombre", "MiddleName": "segundo_nombre", "LastName": "apellido"})
    columnas = ["id_cliente", "numero_cuenta", "titulo", "nombre", "segundo_nombre",
                "apellido", "nombre_completo", "correo", "telefono", "fecha_nacimiento",
                "estado_civil", "genero", "ingreso_anual", "total_hijos", "hijos_en_casa",
                "educacion", "ocupacion", "propietario_vivienda", "carros",
                "distancia_trabajo", "fecha_primera_compra", "direccion", "ciudad",
                "codigo_postal", "estado_provincia", "pais"]
    dim_cliente = limpiar_textos(clientes[columnas], "Sin dato")
    return agregar_fecha_carga(dim_cliente)


def transformar_revendedores(tablas, tablas_geografia):
    tiendas = tablas["Sales.Store"].copy()
    # Direccion de la oficina principal (tipo 3)
    direcciones = armar_direcciones(tablas_geografia, 3)
    tiendas = tiendas.merge(direcciones, on="BusinessEntityID", how="left",
                            validate="one_to_one")
    # La encuesta de la tienda viene en XML
    tiendas = expandir_xml(tiendas, "Demographics")
    tipos = {"BM": "Revendedor de valor agregado", "BS": "Tienda especializada",
             "OS": "Bodega mayorista"}
    especialidades = {"Road": "Ruta", "Mountain": "Montaña", "Touring": "Turismo"}
    tiendas["tipo_negocio"] = tiendas["BusinessType"].map(tipos)
    tiendas["especialidad"] = tiendas["Specialty"].map(especialidades)
    tiendas["anio_apertura"] = a_entero(tiendas["YearOpened"])
    tiendas["ventas_anuales"] = pd.to_numeric(tiendas["AnnualSales"], errors="coerce")
    tiendas["ingresos_anuales"] = pd.to_numeric(tiendas["AnnualRevenue"], errors="coerce")
    tiendas["pies_cuadrados"] = a_entero(tiendas["SquareFeet"])
    tiendas["numero_empleados"] = a_entero(tiendas["NumberEmployees"])
    tiendas = tiendas.rename(columns={"BusinessEntityID": "id_revendedor", "Name": "nombre",
                                      "BankName": "banco", "Brands": "marcas",
                                      "Internet": "internet"})
    columnas = ["id_revendedor", "nombre", "tipo_negocio", "especialidad", "anio_apertura",
                "ventas_anuales", "ingresos_anuales", "banco", "pies_cuadrados",
                "numero_empleados", "marcas", "internet", "direccion", "ciudad",
                "codigo_postal", "estado_provincia", "pais"]
    dim_revendedor = limpiar_textos(tiendas[columnas], "Sin dato")
    return agregar_fecha_carga(dim_revendedor)


def transformar_empleados(tablas):
    empleados = tablas["HumanResources.Employee"].copy()
    personas = tablas["Person.Person"][["BusinessEntityID", "FirstName", "LastName"]]
    empleados = empleados.merge(personas, on="BusinessEntityID", how="left",
                                validate="one_to_one")
    # Si el empleado es vendedor, trae su territorio, cuota y comision
    vendedores = tablas["Sales.SalesPerson"]
    territorios = tablas["Sales.SalesTerritory"][["TerritoryID", "Name"]].rename(
        columns={"Name": "territorio_vendedor"})
    vendedores = vendedores.merge(territorios, on="TerritoryID", how="left",
                                  validate="many_to_one")
    empleados = empleados.merge(vendedores, on="BusinessEntityID", how="left",
                                validate="one_to_one", indicator=True)
    empleados["es_vendedor"] = empleados["_merge"] == "both"
    empleados["estado_civil"] = empleados["MaritalStatus"].map({"M": "Casado", "S": "Soltero"})
    empleados["genero"] = empleados["Gender"].map({"M": "Masculino", "F": "Femenino"})
    empleados["nombre_completo"] = empleados["FirstName"] + " " + empleados["LastName"]
    empleados["fecha_nacimiento"] = a_fecha(empleados["BirthDate"])
    empleados["fecha_contratacion"] = a_fecha(empleados["HireDate"])
    empleados = empleados.rename(columns={
        "BusinessEntityID": "id_empleado", "NationalIDNumber": "numero_identificacion",
        "FirstName": "nombre", "LastName": "apellido", "JobTitle": "cargo",
        "SalesQuota": "cuota_ventas", "CommissionPct": "porcentaje_comision"})
    # El territorio del vendedor queda "No aplica" si no es vendedor o no tiene territorio
    columnas = ["id_empleado", "numero_identificacion", "nombre", "apellido",
                "nombre_completo", "cargo", "fecha_nacimiento", "estado_civil", "genero",
                "fecha_contratacion", "es_vendedor", "territorio_vendedor", "cuota_ventas",
                "porcentaje_comision"]
    dim_empleado = limpiar_textos(empleados[columnas], "No aplica")
    return agregar_fecha_carga(dim_empleado)


def transformar_territorios(tablas):
    territorios = tablas["Sales.SalesTerritory"].copy()
    paises = tablas["Person.CountryRegion"].rename(columns={"Name": "pais"})
    territorios = territorios.merge(paises, on="CountryRegionCode", how="left",
                                    validate="many_to_one")
    grupos = {"North America": "Norteamérica", "Europe": "Europa", "Pacific": "Pacífico"}
    territorios["grupo"] = territorios["Group"].map(grupos)
    territorios = territorios.rename(columns={"TerritoryID": "id_territorio",
                                              "Name": "region"})
    dim_territorio = limpiar_textos(
        territorios[["id_territorio", "region", "pais", "grupo"]], "Sin dato")
    return agregar_fecha_carga(dim_territorio)


def transformar_promociones(promociones):
    promociones = promociones.rename(columns={
        "SpecialOfferID": "id_promocion", "Description": "descripcion",
        "DiscountPct": "porcentaje_descuento", "Type": "tipo", "Category": "categoria",
        "MinQty": "cantidad_minima", "MaxQty": "cantidad_maxima"})
    promociones["fecha_inicio"] = a_fecha(promociones["StartDate"])
    promociones["fecha_fin"] = a_fecha(promociones["EndDate"])
    promociones["cantidad_maxima"] = a_entero(promociones["cantidad_maxima"])
    columnas = ["id_promocion", "descripcion", "porcentaje_descuento", "tipo", "categoria",
                "fecha_inicio", "fecha_fin", "cantidad_minima", "cantidad_maxima"]
    dim_promocion = limpiar_textos(promociones[columnas], "Sin dato")
    return agregar_fecha_carga(dim_promocion)


def transformar_monedas(monedas):
    monedas = monedas.rename(columns={"CurrencyCode": "codigo_moneda", "Name": "nombre"})
    dim_moneda = limpiar_textos(monedas[["codigo_moneda", "nombre"]], "Sin dato")
    return agregar_fecha_carga(dim_moneda)


def crear_dim_fecha(fecha_inicio, fecha_fin):
    # Todos los dias entre la primera y la ultima fecha de las ventas
    dias = pd.date_range(start=fecha_inicio, end=fecha_fin, freq="D")
    dim_fecha = pd.DataFrame({"fecha": dias})
    dim_fecha["anio"] = dim_fecha["fecha"].dt.year
    dim_fecha["mes"] = dim_fecha["fecha"].dt.month
    dim_fecha["dia"] = dim_fecha["fecha"].dt.day
    dim_fecha["trimestre"] = dim_fecha["fecha"].dt.quarter
    dim_fecha["semestre"] = (dim_fecha["mes"] > 6).astype(int) + 1
    dim_fecha["dia_semana"] = dim_fecha["fecha"].dt.weekday
    meses = {1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
             7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre",
             12: "Diciembre"}
    dias_semana = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves", 4: "Viernes",
                   5: "Sábado", 6: "Domingo"}
    dim_fecha["nombre_mes"] = dim_fecha["mes"].map(meses)
    dim_fecha["nombre_dia"] = dim_fecha["dia_semana"].map(dias_semana)
    dim_fecha["fecha_texto"] = dim_fecha["fecha"].dt.strftime("%d/%m/%Y")
    dim_fecha["anio_mes"] = dim_fecha["fecha"].dt.strftime("%Y-%m")
    # Anio fiscal de Adventure Works: va de julio a junio y lleva el anio en que termina
    dim_fecha["anio_fiscal"] = dim_fecha["anio"] + (dim_fecha["mes"] >= 7).astype(int)
    dim_fecha["trimestre_fiscal"] = ((dim_fecha["mes"] - 7) % 12) // 3 + 1
    dim_fecha["es_fin_semana"] = dim_fecha["dia_semana"] >= 5
    # Festivos de Estados Unidos, donde queda la sede de Adventure Works
    festivos = holidays.US(years=range(fecha_inicio.year, fecha_fin.year + 1))
    dim_fecha["es_festivo"] = dim_fecha["fecha"].dt.date.map(lambda d: d in festivos)
    dim_fecha["nombre_festivo"] = dim_fecha["fecha"].dt.date.map(
        lambda d: festivos.get(d, "No aplica"))
    dim_fecha["fecha"] = dim_fecha["fecha"].dt.date
    return agregar_fecha_carga(dim_fecha)


# ------------------------------------------------------------
# Tabla auxiliar trans_venta: todas las lineas de pedido juntas
# ------------------------------------------------------------

# Columnas de trans_venta, en el orden de crear_tablas.sql
COLUMNAS_TRANS_VENTA = ["numero_pedido", "numero_linea", "canal", "numero_revision",
                        # (continuacion de la lista de columnas)
                        "numero_guia", "numero_orden_compra", "fecha_pedido",
                        # (continuacion de la lista de columnas)
                        "fecha_vencimiento", "fecha_envio", "id_producto", "id_cliente",
                        # (continuacion de la lista de columnas)
                        "id_revendedor", "id_empleado", "id_promocion", "id_territorio",
                        # (continuacion de la lista de columnas)
                        "codigo_moneda", "cantidad", "precio_unitario",
                        # (continuacion de la lista de columnas)
                        "porcentaje_descuento", "monto_linea", "costo_estandar",
                        # (continuacion de la lista de columnas)
                        "subtotal_pedido", "impuesto_pedido", "flete_pedido"]


# Une encabezado y detalle de los pedidos: una fila por cada linea de pedido
def transformar_trans_venta(tablas):
    # Encabezado de los pedidos (un registro por pedido)
    encabezado = tablas["Sales.SalesOrderHeader"].copy()
    # Detalle de los pedidos (un registro por linea)
    detalle = tablas["Sales.SalesOrderDetail"].copy()
    # Ordenamos las lineas de cada pedido en el orden en que se registraron
    detalle = detalle.sort_values(["SalesOrderID", "SalesOrderDetailID"])
    # Numero de linea dentro de cada pedido: 1, 2, 3...
    detalle["numero_linea"] = detalle.groupby("SalesOrderID").cumcount() + 1
    # Cada linea recibe los datos de su pedido (left: no se pierde ninguna linea)
    ventas = detalle.merge(encabezado, on="SalesOrderID", how="left", validate="many_to_one")
    # Tasas de cambio: de ahi sale la moneda del pedido
    tasas = tablas["Sales.CurrencyRate"]
    # Cada linea recibe la tasa de cambio de su pedido
    ventas = ventas.merge(tasas, on="CurrencyRateID", how="left", validate="many_to_one")
    # Moneda del pedido; si el pedido no tiene tasa de cambio, es en dolares
    ventas["codigo_moneda"] = ventas["ToCurrencyCode"].str.strip().fillna("USD")
    # Clientes: el de un revendedor apunta a una tienda (StoreID)
    clientes = tablas["Sales.Customer"][["CustomerID", "StoreID"]]
    # Cada linea recibe la tienda de su cliente (vacia si es una persona)
    ventas = ventas.merge(clientes, on="CustomerID", how="left", validate="many_to_one")
    # Historico de costos de los productos
    historico = tablas["Production.ProductCostHistory"]
    # Juntamos cada linea con todos los costos que ha tenido su producto
    con_costo = ventas[["SalesOrderDetailID", "ProductID", "OrderDate"]].merge(
        # (continuacion) inner: solo las parejas linea-costo que existen
        historico, on="ProductID", how="inner")
    # El costo vigente es el que empezo antes del pedido y no habia terminado
    vigente = (con_costo["OrderDate"] >= con_costo["StartDate"]) & (
        # (continuacion) sin fecha de fin, o con fin despues del pedido
        con_costo["EndDate"].isna() | (con_costo["OrderDate"] <= con_costo["EndDate"]))
    # Dejamos un solo costo vigente por linea
    con_costo = con_costo[vigente].drop_duplicates(subset="SalesOrderDetailID")
    # Cada linea recibe su costo vigente (left: la linea se queda aunque no tenga)
    ventas = ventas.merge(con_costo[["SalesOrderDetailID", "StandardCost"]],
                          # (continuacion) una linea tiene un solo costo vigente
                          on="SalesOrderDetailID", how="left", validate="one_to_one")
    # Costo actual de cada producto, para las lineas sin costo vigente
    costo_actual = tablas["Production.Product"][["ProductID", "StandardCost"]].rename(
        # (continuacion) se renombra para no chocar con el costo historico
        columns={"StandardCost": "costo_actual"})
    # Cada linea recibe el costo actual de su producto
    ventas = ventas.merge(costo_actual, on="ProductID", how="left", validate="many_to_one")
    # Costo de la linea: el historico, o el actual si no hay historico
    ventas["costo_estandar"] = ventas["StandardCost"].fillna(ventas["costo_actual"])
    # Canal: OnlineOrderFlag verdadero es Internet; falso, revendedor
    ventas["canal"] = ventas["OnlineOrderFlag"].map({True: "internet", False: "revendedor"})
    # Pasamos los nombres del origen a los nombres de la bodega
    ventas = ventas.rename(columns={
        # Numeros del documento (seran dimensiones degeneradas)
        "SalesOrderNumber": "numero_pedido", "RevisionNumber": "numero_revision",
        # Numero de guia y orden de compra del cliente
        "CarrierTrackingNumber": "numero_guia", "PurchaseOrderNumber": "numero_orden_compra",
        # Las tres fechas del pedido
        "OrderDate": "fecha_pedido", "DueDate": "fecha_vencimiento", "ShipDate": "fecha_envio",
        # Codigos naturales de producto, cliente y tienda
        "ProductID": "id_producto", "CustomerID": "id_cliente", "StoreID": "id_revendedor",
        # Codigos naturales de vendedor, promocion y territorio
        "SalesPersonID": "id_empleado", "SpecialOfferID": "id_promocion",
        # (continuacion de los codigos)
        "TerritoryID": "id_territorio",
        # Datos de la linea
        "OrderQty": "cantidad", "UnitPrice": "precio_unitario",
        # Descuento y valor de la linea
        "UnitPriceDiscount": "porcentaje_descuento", "LineTotal": "monto_linea",
        # Totales del pedido (se reparten entre sus lineas en el hecho)
        "SubTotal": "subtotal_pedido", "TaxAmt": "impuesto_pedido", "Freight": "flete_pedido"})
    # Los pedidos sin numero de guia quedan con un texto claro
    ventas["numero_guia"] = ventas["numero_guia"].fillna("Sin dato")
    # Los pedidos sin orden de compra quedan con un texto claro
    ventas["numero_orden_compra"] = ventas["numero_orden_compra"].fillna("Sin dato")
    # Las tres fechas quedan solo con el dia (sin hora)
    for columna in ["fecha_pedido", "fecha_vencimiento", "fecha_envio"]:
        # Convertimos cada fecha a dia
        ventas[columna] = a_fecha(ventas[columna])
    # Los codigos que pueden venir vacios quedan como enteros que admiten vacios
    for columna in ["id_cliente", "id_revendedor", "id_empleado"]:
        # Convertimos cada codigo a entero
        ventas[columna] = a_entero(ventas[columna])
    # Dejamos solo las columnas de trans_venta y reiniciamos el indice
    trans_venta = ventas[COLUMNAS_TRANS_VENTA].reset_index(drop=True)
    # Agregamos la columna de control y devolvemos la tabla
    return agregar_fecha_carga(trans_venta)


# Rango de dias que debe cubrir dim_fecha segun las ventas
def rango_de_fechas(trans_venta):
    # Las tres fechas de cada linea
    columnas = ["fecha_pedido", "fecha_vencimiento", "fecha_envio"]
    # Pasamos las tres columnas a tipo fecha de pandas
    fechas = trans_venta[columnas].apply(pd.to_datetime)
    # Devolvemos la primera y la ultima fecha de las tres columnas
    return fechas.min().min().date(), fechas.max().max().date()


# ------------------------------------------------------------
# Tablas de hechos: trans_venta conectada a sus dimensiones
# ------------------------------------------------------------

# Medidas de los dos hechos
MEDIDAS = ["cantidad", "precio_unitario", "monto_extendido", "porcentaje_descuento",
           # (continuacion de la lista de medidas)
           "monto_descuento", "costo_estandar_producto", "costo_total_producto",
           # (continuacion de la lista de medidas)
           "monto_venta", "impuesto", "flete"]
# Dimensiones degeneradas: numeros del documento que se guardan en el hecho
DEGENERADAS = ["numero_pedido", "numero_linea", "numero_revision", "numero_guia",
               # (continuacion de la lista)
               "numero_orden_compra"]


# Cambia el codigo natural del hecho por la llave subrogada de la dimension
def traer_llave(hecho, dimension, columna_hecho, columna_dimension, llave, nombre_llave=None):
    # De la dimension solo se necesitan la llave subrogada y el codigo natural
    pareja = dimension[[llave, columna_dimension]].rename(
        # (continuacion) se renombran para que coincidan con el hecho
        columns={llave: nombre_llave or llave, columna_dimension: columna_hecho})
    # left: ninguna venta se pierde; validate: la dimension no puede tener repetidos
    return hecho.merge(pareja, on=columna_hecho, how="left", validate="many_to_one")


# Calcula las medidas de cada linea a partir de los datos de trans_venta
def calcular_medidas(hecho):
    # Columnas numericas de trans_venta que se usan en las cuentas
    numericas = ["precio_unitario", "porcentaje_descuento", "monto_linea", "costo_estandar",
                 # (continuacion de la lista)
                 "subtotal_pedido", "impuesto_pedido", "flete_pedido"]
    # Cada columna se convierte a numero decimal
    for columna in numericas:
        # pd.to_numeric deja el valor como numero
        hecho[columna] = pd.to_numeric(hecho[columna])
    # Valor antes del descuento: cantidad por precio unitario
    hecho["monto_extendido"] = (hecho["cantidad"] * hecho["precio_unitario"]).round(4)
    # Valor del descuento: monto extendido por porcentaje de descuento
    hecho["monto_descuento"] = (hecho["monto_extendido"]
                                # (continuacion) por el porcentaje de la linea
                                * hecho["porcentaje_descuento"]).round(4)
    # Costo unitario del producto en la fecha del pedido
    hecho["costo_estandar_producto"] = hecho["costo_estandar"]
    # Costo de la linea: costo unitario por cantidad
    hecho["costo_total_producto"] = (hecho["costo_estandar"] * hecho["cantidad"]).round(4)
    # Valor de la venta: el total de la linea despues del descuento
    hecho["monto_venta"] = hecho["monto_linea"].round(4)
    # Peso de la linea dentro del subtotal del pedido
    peso_linea = hecho["monto_linea"] / hecho["subtotal_pedido"]
    # El impuesto del pedido se reparte entre sus lineas segun su peso
    hecho["impuesto"] = (hecho["impuesto_pedido"] * peso_linea).round(4)
    # El flete del pedido se reparte de la misma forma
    hecho["flete"] = (hecho["flete_pedido"] * peso_linea).round(4)
    # Devolvemos el hecho con sus medidas
    return hecho


# Trae las llaves de las dimensiones que comparten los dos hechos
def poner_llaves_comunes(ventas, tablas):
    # Copia para no modificar la tabla original
    hecho = ventas.copy()
    # Dimension fecha: solo la llave y el dia
    fechas = tablas["dim_fecha"][["key_dim_fecha", "fecha"]].copy()
    # El dia como fecha de pandas, para poder unir
    fechas["fecha"] = pd.to_datetime(fechas["fecha"])
    # La fecha es dimension de rol: se usa tres veces, cada una con su propia llave
    for columna, nombre in [("fecha_pedido", "key_fecha_pedido"),
                            # (continuacion) fecha de vencimiento
                            ("fecha_vencimiento", "key_fecha_vencimiento"),
                            # (continuacion) fecha de envio
                            ("fecha_envio", "key_fecha_envio")]:
        # La fecha de la venta como fecha de pandas, sin hora
        hecho[columna] = pd.to_datetime(hecho[columna]).dt.normalize()
        # Trae la llave de dim_fecha para esta fecha
        hecho = traer_llave(hecho, fechas, columna, "fecha", "key_dim_fecha", nombre)
    # Llave del producto
    hecho = traer_llave(hecho, tablas["dim_producto"], "id_producto", "id_producto",
                        # (continuacion) nombre de la llave
                        "key_dim_producto")
    # Llave de la promocion
    hecho = traer_llave(hecho, tablas["dim_promocion"], "id_promocion", "id_promocion",
                        # (continuacion) nombre de la llave
                        "key_dim_promocion")
    # Llave de la moneda
    hecho = traer_llave(hecho, tablas["dim_moneda"], "codigo_moneda", "codigo_moneda",
                        # (continuacion) nombre de la llave
                        "key_dim_moneda")
    # Llave del territorio
    hecho = traer_llave(hecho, tablas["dim_territorio"], "id_territorio", "id_territorio",
                        # (continuacion) nombre de la llave
                        "key_dim_territorio")
    # Devolvemos el hecho con las llaves comunes
    return hecho


# Deja solo llaves, dimensiones degeneradas y medidas
def terminar_hecho(hecho, llaves):
    # Seleccionamos las columnas del hecho
    hecho = hecho[llaves + DEGENERADAS + MEDIDAS].copy()
    # Las llaves quedan como enteros que admiten vacios
    for columna in llaves:
        # Convertimos cada llave a Int64
        hecho[columna] = hecho[columna].astype("Int64")
    # Ordenamos por pedido y linea, y reiniciamos el indice
    hecho = hecho.sort_values(["numero_pedido", "numero_linea"]).reset_index(drop=True)
    # Agregamos la columna de control y devolvemos el hecho
    return agregar_fecha_carga(hecho)


# Hecho ventas por Internet: las lineas de Internet de trans_venta, con sus llaves
def transformar_hecho_internet(tablas):
    # Lineas de trans_venta (ya con su llave key_trans_venta) del canal Internet
    trans_venta = tablas["trans_venta"]
    # Nos quedamos solo con las ventas por Internet
    hecho = trans_venta[trans_venta["canal"] == "internet"].copy()
    # El cliente como entero, igual que en la dimension
    hecho["id_cliente"] = a_entero(hecho["id_cliente"])
    # Medidas de cada linea
    hecho = calcular_medidas(hecho)
    # Llaves de fecha, producto, promocion, moneda y territorio
    hecho = poner_llaves_comunes(hecho, tablas)
    # Llave del cliente
    hecho = traer_llave(hecho, tablas["dim_cliente"], "id_cliente", "id_cliente",
                        # (continuacion) nombre de la llave
                        "key_dim_cliente")
    # Llaves del hecho, en el orden de crear_tablas.sql
    llaves = ["key_trans_venta", "key_dim_producto", "key_fecha_pedido",
              # (continuacion de la lista de llaves)
              "key_fecha_vencimiento", "key_fecha_envio", "key_dim_cliente",
              # (continuacion de la lista de llaves)
              "key_dim_promocion", "key_dim_moneda", "key_dim_territorio"]
    # Devolvemos el hecho listo
    return terminar_hecho(hecho, llaves)


# Hecho ventas a revendedores: las lineas de revendedores de trans_venta, con sus llaves
def transformar_hecho_revendedor(tablas):
    # Lineas de trans_venta (ya con su llave key_trans_venta)
    trans_venta = tablas["trans_venta"]
    # Nos quedamos solo con las ventas a revendedores
    hecho = trans_venta[trans_venta["canal"] == "revendedor"].copy()
    # La tienda y el vendedor como enteros, igual que en sus dimensiones
    for columna in ["id_revendedor", "id_empleado"]:
        # Convertimos cada codigo a entero
        hecho[columna] = a_entero(hecho[columna])
    # Medidas de cada linea
    hecho = calcular_medidas(hecho)
    # Llaves de fecha, producto, promocion, moneda y territorio
    hecho = poner_llaves_comunes(hecho, tablas)
    # Llave del revendedor (la tienda)
    hecho = traer_llave(hecho, tablas["dim_revendedor"], "id_revendedor", "id_revendedor",
                        # (continuacion) nombre de la llave
                        "key_dim_revendedor")
    # Llave del empleado (el vendedor)
    hecho = traer_llave(hecho, tablas["dim_empleado"], "id_empleado", "id_empleado",
                        # (continuacion) nombre de la llave
                        "key_dim_empleado")
    # Llaves del hecho, en el orden de crear_tablas.sql
    llaves = ["key_trans_venta", "key_dim_producto", "key_fecha_pedido",
              # (continuacion de la lista de llaves)
              "key_fecha_vencimiento", "key_fecha_envio", "key_dim_revendedor",
              # (continuacion de la lista de llaves)
              "key_dim_empleado", "key_dim_promocion", "key_dim_moneda",
              # (continuacion de la lista de llaves)
              "key_dim_territorio"]
    # Devolvemos el hecho listo
    return terminar_hecho(hecho, llaves)
