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
# Ventas: de pedido (encabezado + detalle) a una fila por linea
# ------------------------------------------------------------

def preparar_ventas(tablas):
    encabezado = tablas["Sales.SalesOrderHeader"].copy()
    detalle = tablas["Sales.SalesOrderDetail"].copy()
    # Numero de linea dentro de cada pedido (1, 2, 3...), en el orden del detalle
    detalle = detalle.sort_values(["SalesOrderID", "SalesOrderDetailID"])
    detalle["numero_linea"] = detalle.groupby("SalesOrderID").cumcount() + 1
    # Cada linea recibe los datos de su pedido
    ventas = detalle.merge(encabezado, on="SalesOrderID", how="left", validate="many_to_one")
    # Moneda: sale de la tasa de cambio del pedido; sin tasa, el pedido es en dolares
    tasas = tablas["Sales.CurrencyRate"]
    ventas = ventas.merge(tasas, on="CurrencyRateID", how="left", validate="many_to_one")
    ventas["codigo_moneda"] = ventas["ToCurrencyCode"].str.strip().fillna("USD")
    # Revendedor: el cliente del pedido apunta a una tienda (StoreID)
    clientes = tablas["Sales.Customer"][["CustomerID", "StoreID"]]
    ventas = ventas.merge(clientes, on="CustomerID", how="left", validate="many_to_one")
    # Costo estandar del producto vigente en la fecha del pedido (historico de costos)
    historico = tablas["Production.ProductCostHistory"]
    con_costo = ventas[["SalesOrderDetailID", "ProductID", "OrderDate"]].merge(
        historico, on="ProductID", how="inner")
    vigente = (con_costo["OrderDate"] >= con_costo["StartDate"]) & (
        con_costo["EndDate"].isna() | (con_costo["OrderDate"] <= con_costo["EndDate"]))
    con_costo = con_costo[vigente].drop_duplicates(subset="SalesOrderDetailID")
    ventas = ventas.merge(con_costo[["SalesOrderDetailID", "StandardCost"]],
                          on="SalesOrderDetailID", how="left", validate="one_to_one")
    # Si no hay costo historico para esa fecha, se usa el costo actual del producto
    costo_actual = tablas["Production.Product"][["ProductID", "StandardCost"]].rename(
        columns={"StandardCost": "costo_actual"})
    ventas = ventas.merge(costo_actual, on="ProductID", how="left", validate="many_to_one")
    ventas["costo_estandar_producto"] = ventas["StandardCost"].fillna(ventas["costo_actual"])
    # Medidas
    ventas["cantidad"] = ventas["OrderQty"]
    ventas["precio_unitario"] = ventas["UnitPrice"]
    ventas["monto_extendido"] = (ventas["OrderQty"] * ventas["UnitPrice"]).round(4)
    ventas["porcentaje_descuento"] = ventas["UnitPriceDiscount"]
    ventas["monto_descuento"] = (ventas["monto_extendido"] * ventas["UnitPriceDiscount"]).round(4)
    ventas["costo_total_producto"] = (ventas["costo_estandar_producto"]
                                      * ventas["OrderQty"]).round(4)
    ventas["monto_venta"] = ventas["LineTotal"].round(4)
    # El impuesto y el flete vienen por pedido: se reparten entre las lineas
    # segun el peso de cada linea en el subtotal del pedido
    peso_linea = ventas["LineTotal"] / ventas["SubTotal"]
    ventas["impuesto"] = (ventas["TaxAmt"] * peso_linea).round(4)
    ventas["flete"] = (ventas["Freight"] * peso_linea).round(4)
    ventas = ventas.rename(columns={
        "SalesOrderNumber": "numero_pedido", "RevisionNumber": "numero_revision",
        "CarrierTrackingNumber": "numero_guia", "PurchaseOrderNumber": "numero_orden_compra"})
    ventas["numero_guia"] = ventas["numero_guia"].fillna("Sin dato")
    ventas["numero_orden_compra"] = ventas["numero_orden_compra"].fillna("Sin dato")
    # Pedidos por Internet (OnlineOrderFlag = 1) y a revendedores (= 0)
    internet = ventas[ventas["OnlineOrderFlag"] == True].copy()
    revendedor = ventas[ventas["OnlineOrderFlag"] == False].copy()
    return internet, revendedor


def rango_de_fechas(internet, revendedor):
    # Primera y ultima fecha entre pedido, vencimiento y envio
    columnas = ["OrderDate", "DueDate", "ShipDate"]
    todas = pd.concat([internet[columnas], revendedor[columnas]])
    return todas.min().min().date(), todas.max().max().date()


MEDIDAS = ["cantidad", "precio_unitario", "monto_extendido", "porcentaje_descuento",
           "monto_descuento", "costo_estandar_producto", "costo_total_producto",
           "monto_venta", "impuesto", "flete"]
DEGENERADAS = ["numero_pedido", "numero_linea", "numero_revision", "numero_guia",
               "numero_orden_compra"]


def traer_llave(hecho, dimension, columna_hecho, columna_dimension, llave, nombre_llave=None):
    # Cambia el codigo natural del hecho por la llave subrogada de la dimension.
    # how="left": ninguna venta se pierde; validate: la dimension no puede tener repetidos
    pareja = dimension[[llave, columna_dimension]].rename(
        columns={llave: nombre_llave or llave, columna_dimension: columna_hecho})
    return hecho.merge(pareja, on=columna_hecho, how="left", validate="many_to_one")


def poner_llaves_comunes(ventas, dims):
    hecho = ventas.copy()
    # Fecha: dimension de rol, se usa tres veces
    fechas = dims["dim_fecha"][["key_dim_fecha", "fecha"]].copy()
    fechas["fecha"] = pd.to_datetime(fechas["fecha"])
    for columna, nombre in [("OrderDate", "key_fecha_pedido"),
                            ("DueDate", "key_fecha_vencimiento"),
                            ("ShipDate", "key_fecha_envio")]:
        hecho[columna] = pd.to_datetime(hecho[columna]).dt.normalize()
        hecho = traer_llave(hecho, fechas, columna, "fecha", "key_dim_fecha", nombre)
    hecho = traer_llave(hecho, dims["dim_producto"], "ProductID", "id_producto",
                        "key_dim_producto")
    hecho = traer_llave(hecho, dims["dim_promocion"], "SpecialOfferID", "id_promocion",
                        "key_dim_promocion")
    hecho = traer_llave(hecho, dims["dim_moneda"], "codigo_moneda", "codigo_moneda",
                        "key_dim_moneda")
    hecho = traer_llave(hecho, dims["dim_territorio"], "TerritoryID", "id_territorio",
                        "key_dim_territorio")
    return hecho


def terminar_hecho(hecho, llaves):
    # Deja solo llaves, dimensiones degeneradas y medidas
    hecho = hecho[llaves + DEGENERADAS + MEDIDAS].copy()
    for columna in llaves:
        hecho[columna] = hecho[columna].astype("Int64")
    hecho = hecho.sort_values(["numero_pedido", "numero_linea"]).reset_index(drop=True)
    return agregar_fecha_carga(hecho)


def transformar_hecho_internet(internet, dims):
    hecho = poner_llaves_comunes(internet, dims)
    hecho = traer_llave(hecho, dims["dim_cliente"], "CustomerID", "id_cliente",
                        "key_dim_cliente")
    llaves = ["key_dim_producto", "key_fecha_pedido", "key_fecha_vencimiento",
              "key_fecha_envio", "key_dim_cliente", "key_dim_promocion", "key_dim_moneda",
              "key_dim_territorio"]
    return terminar_hecho(hecho, llaves)


def transformar_hecho_revendedor(revendedor, dims):
    hecho = poner_llaves_comunes(revendedor, dims)
    hecho = traer_llave(hecho, dims["dim_revendedor"], "StoreID", "id_revendedor",
                        "key_dim_revendedor")
    hecho = traer_llave(hecho, dims["dim_empleado"], "SalesPersonID", "id_empleado",
                        "key_dim_empleado")
    llaves = ["key_dim_producto", "key_fecha_pedido", "key_fecha_vencimiento",
              "key_fecha_envio", "key_dim_revendedor", "key_dim_empleado",
              "key_dim_promocion", "key_dim_moneda", "key_dim_territorio"]
    return terminar_hecho(hecho, llaves)
