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

# Quita espacios sobrantes y cambia los textos vacios o nulos por un texto fijo
def limpiar_textos(tabla, texto_vacio):
    # Copia para no modificar la tabla original
    tabla = tabla.copy()
    # Columnas de texto de la tabla
    columnas_texto = tabla.select_dtypes(include=["object", "string"]).columns
    # Recorre cada columna de texto
    for columna in columnas_texto:
        # Solo se limpian las columnas que de verdad tienen texto (no fechas ni numeros)
        if not tabla[columna].map(lambda v: isinstance(v, str) or pd.isna(v)).all():
            # Si la columna tiene otra cosa, pasa a la siguiente
            continue
        # Quita espacios a los extremos ("R " -> "R")
        tabla[columna] = tabla[columna].str.strip()
        # Cambia el texto vacio por el texto fijo
        tabla[columna] = tabla[columna].replace("", texto_vacio)
        # Cambia los nulos por el mismo texto fijo
        tabla[columna] = tabla[columna].fillna(texto_vacio)
    # Devuelve la tabla limpia
    return tabla


# Agrega la columna de control con la fecha de hoy
def agregar_fecha_carga(tabla):
    # Columna de control: el dia en que se carga el registro
    tabla["fecha_carga"] = date.today()
    # Devuelve la tabla con la columna nueva
    return tabla


# Convierte <Etiqueta>valor</Etiqueta> en un diccionario {Etiqueta: valor}
def leer_xml(texto):
    # Si no hay texto (nulo), no hay datos
    if not isinstance(texto, str):
        # Devuelve un diccionario vacio
        return {}
    # Busca cada etiqueta con su valor y arma el diccionario
    return {m.group(1): m.group(2) for m in re.finditer(r"<(\w+)>([^<]*)</\1>", texto)}


# Convierte una columna XML en columnas normales (una por etiqueta)
def expandir_xml(tabla, columna):
    # Una fila de datos por cada texto XML, con el mismo indice de la tabla
    datos = pd.DataFrame([leer_xml(t) for t in tabla[columna]], index=tabla.index)
    # Quita la columna XML y pega las columnas nuevas a la derecha
    return pd.concat([tabla.drop(columns=[columna]), datos], axis=1)


# Convierte a fecha (sin hora) y deja vacio lo que no sea fecha
def a_fecha(columna):
    # Las fechas del XML vienen como "1961-02-23Z": se quita la Z final
    columna = columna.map(lambda v: v.rstrip("Z") if isinstance(v, str) else v)
    # Convierte a fecha de pandas y se queda solo con el dia
    return pd.to_datetime(columna, errors="coerce", format="ISO8601").dt.date


# Convierte a entero que admite vacios (Int64)
def a_entero(columna):
    # to_numeric pasa el texto a numero; lo que no es numero queda vacio
    return pd.to_numeric(columna, errors="coerce").astype("Int64")


# ------------------------------------------------------------
# Geografia (se usa dentro de cliente y revendedor)
# ------------------------------------------------------------

# Devuelve una fila por persona o tienda con su direccion, ciudad, estado y pais
def armar_direcciones(tablas, tipo_direccion):
    # Relacion entre persona/tienda y direccion
    relacion = tablas["Person.BusinessEntityAddress"]
    # Solo el tipo pedido (2 = casa, para clientes; 3 = oficina principal, para tiendas)
    relacion = relacion[relacion["AddressTypeID"] == tipo_direccion]
    # Una sola direccion por persona o tienda
    relacion = relacion.drop_duplicates(subset="BusinessEntityID")
    # Cada relacion recibe los datos de su direccion
    direcciones = relacion.merge(tablas["Person.Address"], on="AddressID", how="left",
                                 # (continuacion) cada direccion aparece una vez
                                 validate="many_to_one")
    # Estados, con su nombre renombrado
    estados = tablas["Person.StateProvince"].rename(columns={"Name": "estado_provincia"})
    # Cada direccion recibe su estado
    direcciones = direcciones.merge(estados, on="StateProvinceID", how="left",
                                    # (continuacion) cada estado aparece una vez
                                    validate="many_to_one")
    # Paises, con su nombre renombrado
    paises = tablas["Person.CountryRegion"].rename(columns={"Name": "pais"})
    # Cada direccion recibe su pais
    direcciones = direcciones.merge(paises, on="CountryRegionCode", how="left",
                                    # (continuacion) cada pais aparece una vez
                                    validate="many_to_one")
    # La segunda linea de la direccion, vacia si no hay
    linea2 = direcciones["AddressLine2"].fillna("")
    # Junta las dos lineas de la direccion en una sola
    direcciones["direccion"] = (direcciones["AddressLine1"] + " " + linea2).str.strip()
    # Nombres en espanol
    direcciones = direcciones.rename(columns={"City": "ciudad", "PostalCode": "codigo_postal"})
    # Devuelve solo las columnas que usan las dimensiones
    return direcciones[["BusinessEntityID", "direccion", "ciudad", "codigo_postal",
                        # (continuacion de la lista de columnas)
                        "estado_provincia", "pais"]]


# ------------------------------------------------------------
# Dimensiones
# ------------------------------------------------------------

# dim_producto: producto con subcategoria, categoria y modelo en una sola tabla
def transformar_productos(tablas):
    # Copia de la tabla de productos
    productos = tablas["Production.Product"].copy()
    # Subcategorias, con su nombre renombrado
    subcategorias = tablas["Production.ProductSubcategory"].rename(
        # (continuacion) nombre de la subcategoria
        columns={"Name": "subcategoria"})
    # Categorias, con su nombre renombrado
    categorias = tablas["Production.ProductCategory"].rename(columns={"Name": "categoria"})
    # Modelos, con su nombre renombrado
    modelos = tablas["Production.ProductModel"].rename(columns={"Name": "modelo"})
    # Cada producto recibe su subcategoria
    productos = productos.merge(subcategorias, on="ProductSubcategoryID", how="left",
                                # (continuacion) cada subcategoria aparece una vez
                                validate="many_to_one")
    # Cada producto recibe su categoria
    productos = productos.merge(categorias, on="ProductCategoryID", how="left",
                                # (continuacion) cada categoria aparece una vez
                                validate="many_to_one")
    # Cada producto recibe su modelo
    productos = productos.merge(modelos, on="ProductModelID", how="left",
                                # (continuacion) cada modelo aparece una vez
                                validate="many_to_one")
    # Traduccion de la linea del producto (codigo de una letra)
    lineas = {"R": "Ruta", "M": "Montaña", "T": "Turismo", "S": "Estándar"}
    # Traduccion de la clase
    clases = {"H": "Alta", "M": "Media", "L": "Baja"}
    # Traduccion del estilo
    estilos = {"W": "Mujer", "M": "Hombre", "U": "Unisex"}
    # Linea en texto que se entienda en los reportes
    productos["linea"] = productos["ProductLine"].str.strip().map(lineas)
    # Clase en texto
    productos["clase"] = productos["Class"].str.strip().map(clases)
    # Estilo en texto
    productos["estilo"] = productos["Style"].str.strip().map(estilos)
    # Estado: si ya tiene fecha de fin de venta, esta descontinuado
    productos["estado"] = productos["SellEndDate"].isna().map(
        # (continuacion) sin fecha de fin es Actual
        {True: "Actual", False: "Descontinuado"})
    # Nombres en espanol
    productos = productos.rename(columns={
        # Codigos y nombre
        "ProductID": "id_producto", "ProductNumber": "numero_producto", "Name": "nombre",
        # Color, talla, costo y precio
        "Color": "color", "Size": "talla", "StandardCost": "costo_estandar",
        # Precio de lista, peso y unidad de peso
        "ListPrice": "precio_lista", "Weight": "peso", "WeightUnitMeasureCode": "unidad_peso",
        # Dias de fabricacion y si se fabrica en la empresa
        "DaysToManufacture": "dias_fabricacion", "MakeFlag": "se_fabrica",
    # Cierra el diccionario de nombres
    })
    # Fecha en que se empezo a vender
    productos["fecha_inicio_venta"] = a_fecha(productos["SellStartDate"])
    # Fecha en que se dejo de vender
    productos["fecha_fin_venta"] = a_fecha(productos["SellEndDate"])
    # Columnas de la dimension, en el orden de crear_tablas.sql
    columnas = ["id_producto", "numero_producto", "nombre", "color", "talla", "linea",
                # (continuacion de la lista de columnas)
                "clase", "estilo", "modelo", "subcategoria", "categoria", "costo_estandar",
                # (continuacion de la lista de columnas)
                "precio_lista", "peso", "unidad_peso", "dias_fabricacion", "se_fabrica",
                # (continuacion de la lista de columnas)
                "fecha_inicio_venta", "fecha_fin_venta", "estado"]
    # Los textos vacios quedan como "No aplica" (por ejemplo, productos sin subcategoria)
    dim_producto = limpiar_textos(productos[columnas], "No aplica")
    # Agrega la columna de control y devuelve la dimension
    return agregar_fecha_carga(dim_producto)


# dim_cliente: personas que compran por Internet
def transformar_clientes(tablas, tablas_geografia):
    # Copia de la tabla de clientes
    clientes = tablas["Sales.Customer"].copy()
    # Los clientes de Internet son personas: tienen PersonID y no tienen tienda
    clientes = clientes[clientes["PersonID"].notna() & clientes["StoreID"].isna()]
    # Personas, con su codigo renombrado para unir
    personas = tablas["Person.Person"].rename(columns={"BusinessEntityID": "PersonID"})
    # Cada cliente recibe los datos de su persona
    clientes = clientes.merge(personas, on="PersonID", how="left", validate="one_to_one")
    # Un correo por persona
    correos = tablas["Person.EmailAddress"].drop_duplicates(subset="BusinessEntityID")
    # Nombres para unir con el cliente
    correos = correos.rename(columns={"BusinessEntityID": "PersonID", "EmailAddress": "correo"})
    # Un telefono por persona
    telefonos = tablas["Person.PersonPhone"].drop_duplicates(subset="BusinessEntityID")
    # Nombres para unir con el cliente
    telefonos = telefonos.rename(columns={"BusinessEntityID": "PersonID",
                                          # (continuacion) el telefono
                                          "PhoneNumber": "telefono"})
    # Cada cliente recibe su correo
    clientes = clientes.merge(correos, on="PersonID", how="left", validate="one_to_one")
    # Cada cliente recibe su telefono
    clientes = clientes.merge(telefonos, on="PersonID", how="left", validate="one_to_one")
    # Direccion de la casa (tipo 2)
    direcciones = armar_direcciones(tablas_geografia, 2).rename(
        # (continuacion) codigo renombrado para unir
        columns={"BusinessEntityID": "PersonID"})
    # Cada cliente recibe su direccion
    clientes = clientes.merge(direcciones, on="PersonID", how="left", validate="one_to_one")
    # La demografia viene en XML: se convierte en columnas
    clientes = expandir_xml(clientes, "Demographics")
    # Estado civil en texto
    clientes["estado_civil"] = clientes["MaritalStatus"].map({"M": "Casado", "S": "Soltero"})
    # Genero en texto
    clientes["genero"] = clientes["Gender"].map({"M": "Masculino", "F": "Femenino"})
    # Traduccion del nivel de educacion
    educacion = {"Bachelors": "Pregrado", "Graduate Degree": "Posgrado",
                 # (continuacion de las traducciones)
                 "Partial College": "Universidad incompleta", "High School": "Bachillerato",
                 # (continuacion de las traducciones)
                 "Partial High School": "Bachillerato incompleto"}
    # Educacion en espanol
    clientes["educacion"] = clientes["Education"].str.strip().map(educacion)
    # Traduccion de la ocupacion
    ocupacion = {"Professional": "Profesional", "Skilled Manual": "Técnico",
                 # (continuacion de las traducciones)
                 "Management": "Directivo", "Clerical": "Administrativo",
                 # (continuacion de las traducciones)
                 "Manual": "Operario"}
    # Ocupacion en espanol
    clientes["ocupacion"] = clientes["Occupation"].str.strip().map(ocupacion)
    # Ingreso anual (el rango mas alto se traduce)
    clientes["ingreso_anual"] = clientes["YearlyIncome"].replace(
        # (continuacion) traduccion del rango mas alto
        {"greater than 100000": "Más de 100000"})
    # Distancia al trabajo en millas
    clientes["distancia_trabajo"] = clientes["CommuteDistance"].str.replace("Miles", "millas")
    # Si tiene vivienda propia (verdadero o falso)
    clientes["propietario_vivienda"] = clientes["HomeOwnerFlag"].map({"1": True, "0": False})
    # Total de hijos como entero
    clientes["total_hijos"] = a_entero(clientes["TotalChildren"])
    # Hijos que viven en la casa como entero
    clientes["hijos_en_casa"] = a_entero(clientes["NumberChildrenAtHome"])
    # Carros como entero
    clientes["carros"] = a_entero(clientes["NumberCarsOwned"])
    # Fecha de nacimiento como fecha
    clientes["fecha_nacimiento"] = a_fecha(clientes["BirthDate"])
    # Fecha de la primera compra como fecha
    clientes["fecha_primera_compra"] = a_fecha(clientes["DateFirstPurchase"])
    # Nombre y apellido juntos
    clientes["nombre_completo"] = clientes["FirstName"] + " " + clientes["LastName"]
    # Nombres en espanol
    clientes = clientes.rename(columns={
        # Codigos y titulo
        "CustomerID": "id_cliente", "AccountNumber": "numero_cuenta", "Title": "titulo",
        # Nombres y apellido
        "FirstName": "nombre", "MiddleName": "segundo_nombre", "LastName": "apellido"})
    # Columnas de la dimension, en el orden de crear_tablas.sql
    columnas = ["id_cliente", "numero_cuenta", "titulo", "nombre", "segundo_nombre",
                # (continuacion de la lista de columnas)
                "apellido", "nombre_completo", "correo", "telefono", "fecha_nacimiento",
                # (continuacion de la lista de columnas)
                "estado_civil", "genero", "ingreso_anual", "total_hijos", "hijos_en_casa",
                # (continuacion de la lista de columnas)
                "educacion", "ocupacion", "propietario_vivienda", "carros",
                # (continuacion de la lista de columnas)
                "distancia_trabajo", "fecha_primera_compra", "direccion", "ciudad",
                # (continuacion de la lista de columnas)
                "codigo_postal", "estado_provincia", "pais"]
    # Los textos vacios quedan como "Sin dato"
    dim_cliente = limpiar_textos(clientes[columnas], "Sin dato")
    # Agrega la columna de control y devuelve la dimension
    return agregar_fecha_carga(dim_cliente)


# dim_revendedor: tiendas que compran a Adventure Works
def transformar_revendedores(tablas, tablas_geografia):
    # Copia de la tabla de tiendas
    tiendas = tablas["Sales.Store"].copy()
    # Direccion de la oficina principal (tipo 3)
    direcciones = armar_direcciones(tablas_geografia, 3)
    # Cada tienda recibe su direccion
    tiendas = tiendas.merge(direcciones, on="BusinessEntityID", how="left",
                            # (continuacion) una direccion por tienda
                            validate="one_to_one")
    # La encuesta de la tienda viene en XML: se convierte en columnas
    tiendas = expandir_xml(tiendas, "Demographics")
    # Traduccion del tipo de negocio
    tipos = {"BM": "Revendedor de valor agregado", "BS": "Tienda especializada",
             # (continuacion de las traducciones)
             "OS": "Bodega mayorista"}
    # Traduccion de la especialidad
    especialidades = {"Road": "Ruta", "Mountain": "Montaña", "Touring": "Turismo"}
    # Tipo de negocio en espanol
    tiendas["tipo_negocio"] = tiendas["BusinessType"].map(tipos)
    # Especialidad en espanol
    tiendas["especialidad"] = tiendas["Specialty"].map(especialidades)
    # Anio de apertura como entero
    tiendas["anio_apertura"] = a_entero(tiendas["YearOpened"])
    # Ventas anuales como numero
    tiendas["ventas_anuales"] = pd.to_numeric(tiendas["AnnualSales"], errors="coerce")
    # Ingresos anuales como numero
    tiendas["ingresos_anuales"] = pd.to_numeric(tiendas["AnnualRevenue"], errors="coerce")
    # Pies cuadrados como entero
    tiendas["pies_cuadrados"] = a_entero(tiendas["SquareFeet"])
    # Numero de empleados como entero
    tiendas["numero_empleados"] = a_entero(tiendas["NumberEmployees"])
    # Nombres en espanol
    tiendas = tiendas.rename(columns={"BusinessEntityID": "id_revendedor", "Name": "nombre",
                                      # (continuacion) banco y marcas
                                      "BankName": "banco", "Brands": "marcas",
                                      # (continuacion) si vende por Internet
                                      "Internet": "internet"})
    # Columnas de la dimension, en el orden de crear_tablas.sql
    columnas = ["id_revendedor", "nombre", "tipo_negocio", "especialidad", "anio_apertura",
                # (continuacion de la lista de columnas)
                "ventas_anuales", "ingresos_anuales", "banco", "pies_cuadrados",
                # (continuacion de la lista de columnas)
                "numero_empleados", "marcas", "internet", "direccion", "ciudad",
                # (continuacion de la lista de columnas)
                "codigo_postal", "estado_provincia", "pais"]
    # Los textos vacios quedan como "Sin dato"
    dim_revendedor = limpiar_textos(tiendas[columnas], "Sin dato")
    # Agrega la columna de control y devuelve la dimension
    return agregar_fecha_carga(dim_revendedor)


# dim_empleado: empleados, y si son vendedores, su territorio, cuota y comision
def transformar_empleados(tablas):
    # Copia de la tabla de empleados
    empleados = tablas["HumanResources.Employee"].copy()
    # Nombre y apellido de cada persona
    personas = tablas["Person.Person"][["BusinessEntityID", "FirstName", "LastName"]]
    # Cada empleado recibe su nombre
    empleados = empleados.merge(personas, on="BusinessEntityID", how="left",
                                # (continuacion) una persona por empleado
                                validate="one_to_one")
    # Vendedores
    vendedores = tablas["Sales.SalesPerson"]
    # Territorios, con su nombre renombrado
    territorios = tablas["Sales.SalesTerritory"][["TerritoryID", "Name"]].rename(
        # (continuacion) nombre del territorio del vendedor
        columns={"Name": "territorio_vendedor"})
    # Cada vendedor recibe el nombre de su territorio
    vendedores = vendedores.merge(territorios, on="TerritoryID", how="left",
                                  # (continuacion) cada territorio aparece una vez
                                  validate="many_to_one")
    # Cada empleado recibe sus datos de vendedor (si lo es)
    empleados = empleados.merge(vendedores, on="BusinessEntityID", how="left",
                                # (continuacion) indicator dice si encontro pareja
                                validate="one_to_one", indicator=True)
    # Es vendedor si aparecio en la tabla de vendedores
    empleados["es_vendedor"] = empleados["_merge"] == "both"
    # Estado civil en texto
    empleados["estado_civil"] = empleados["MaritalStatus"].map({"M": "Casado", "S": "Soltero"})
    # Genero en texto
    empleados["genero"] = empleados["Gender"].map({"M": "Masculino", "F": "Femenino"})
    # Nombre y apellido juntos
    empleados["nombre_completo"] = empleados["FirstName"] + " " + empleados["LastName"]
    # Fecha de nacimiento como fecha
    empleados["fecha_nacimiento"] = a_fecha(empleados["BirthDate"])
    # Fecha de contratacion como fecha
    empleados["fecha_contratacion"] = a_fecha(empleados["HireDate"])
    # Nombres en espanol
    empleados = empleados.rename(columns={
        # Codigos
        "BusinessEntityID": "id_empleado", "NationalIDNumber": "numero_identificacion",
        # Nombre, apellido y cargo
        "FirstName": "nombre", "LastName": "apellido", "JobTitle": "cargo",
        # Cuota y comision del vendedor
        "SalesQuota": "cuota_ventas", "CommissionPct": "porcentaje_comision"})
    # Columnas de la dimension, en el orden de crear_tablas.sql
    columnas = ["id_empleado", "numero_identificacion", "nombre", "apellido",
                # (continuacion de la lista de columnas)
                "nombre_completo", "cargo", "fecha_nacimiento", "estado_civil", "genero",
                # (continuacion de la lista de columnas)
                "fecha_contratacion", "es_vendedor", "territorio_vendedor", "cuota_ventas",
                # (continuacion de la lista de columnas)
                "porcentaje_comision"]
    # El territorio queda "No aplica" si no es vendedor o no tiene territorio
    dim_empleado = limpiar_textos(empleados[columnas], "No aplica")
    # Agrega la columna de control y devuelve la dimension
    return agregar_fecha_carga(dim_empleado)


# dim_territorio: territorios de venta con su pais y grupo
def transformar_territorios(tablas):
    # Copia de la tabla de territorios
    territorios = tablas["Sales.SalesTerritory"].copy()
    # Paises, con su nombre renombrado
    paises = tablas["Person.CountryRegion"].rename(columns={"Name": "pais"})
    # Cada territorio recibe su pais
    territorios = territorios.merge(paises, on="CountryRegionCode", how="left",
                                    # (continuacion) cada pais aparece una vez
                                    validate="many_to_one")
    # Traduccion del grupo
    grupos = {"North America": "Norteamérica", "Europe": "Europa", "Pacific": "Pacífico"}
    # Grupo en espanol
    territorios["grupo"] = territorios["Group"].map(grupos)
    # Nombres en espanol
    territorios = territorios.rename(columns={"TerritoryID": "id_territorio",
                                              # (continuacion) nombre de la region
                                              "Name": "region"})
    # Columnas de la dimension; los textos vacios quedan como "Sin dato"
    dim_territorio = limpiar_textos(
        # (continuacion) columnas de la dimension
        territorios[["id_territorio", "region", "pais", "grupo"]], "Sin dato")
    # Agrega la columna de control y devuelve la dimension
    return agregar_fecha_carga(dim_territorio)


# dim_promocion: ofertas especiales
def transformar_promociones(promociones):
    # Nombres en espanol
    promociones = promociones.rename(columns={
        # Codigo, descripcion y descuento
        "SpecialOfferID": "id_promocion", "Description": "descripcion",
        # Descuento, tipo y categoria
        "DiscountPct": "porcentaje_descuento", "Type": "tipo", "Category": "categoria",
        # Cantidades minima y maxima
        "MinQty": "cantidad_minima", "MaxQty": "cantidad_maxima"})
    # Fecha de inicio como fecha
    promociones["fecha_inicio"] = a_fecha(promociones["StartDate"])
    # Fecha de fin como fecha
    promociones["fecha_fin"] = a_fecha(promociones["EndDate"])
    # Cantidad maxima como entero (puede venir vacia)
    promociones["cantidad_maxima"] = a_entero(promociones["cantidad_maxima"])
    # Columnas de la dimension, en el orden de crear_tablas.sql
    columnas = ["id_promocion", "descripcion", "porcentaje_descuento", "tipo", "categoria",
                # (continuacion de la lista de columnas)
                "fecha_inicio", "fecha_fin", "cantidad_minima", "cantidad_maxima"]
    # Los textos vacios quedan como "Sin dato"
    dim_promocion = limpiar_textos(promociones[columnas], "Sin dato")
    # Agrega la columna de control y devuelve la dimension
    return agregar_fecha_carga(dim_promocion)


# dim_moneda: codigo y nombre de cada moneda
def transformar_monedas(monedas):
    # Nombres en espanol
    monedas = monedas.rename(columns={"CurrencyCode": "codigo_moneda", "Name": "nombre"})
    # Los textos vacios quedan como "Sin dato"
    dim_moneda = limpiar_textos(monedas[["codigo_moneda", "nombre"]], "Sin dato")
    # Agrega la columna de control y devuelve la dimension
    return agregar_fecha_carga(dim_moneda)


# dim_fecha: un registro por cada dia entre dos fechas (no se lee de la base)
def crear_dim_fecha(fecha_inicio, fecha_fin):
    # Todos los dias entre la primera y la ultima fecha de las ventas
    dias = pd.date_range(start=fecha_inicio, end=fecha_fin, freq="D")
    # Una tabla con una fila por dia
    dim_fecha = pd.DataFrame({"fecha": dias})
    # Anio
    dim_fecha["anio"] = dim_fecha["fecha"].dt.year
    # Mes (1 a 12)
    dim_fecha["mes"] = dim_fecha["fecha"].dt.month
    # Dia del mes
    dim_fecha["dia"] = dim_fecha["fecha"].dt.day
    # Trimestre (1 a 4)
    dim_fecha["trimestre"] = dim_fecha["fecha"].dt.quarter
    # Semestre (1 o 2)
    dim_fecha["semestre"] = (dim_fecha["mes"] > 6).astype(int) + 1
    # Dia de la semana (0 = lunes ... 6 = domingo)
    dim_fecha["dia_semana"] = dim_fecha["fecha"].dt.weekday
    # Nombres de los meses en espanol
    meses = {1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
             # (continuacion de los meses)
             7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre",
             # (continuacion de los meses)
             12: "Diciembre"}
    # Nombres de los dias en espanol
    dias_semana = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves", 4: "Viernes",
                   # (continuacion de los dias)
                   5: "Sábado", 6: "Domingo"}
    # Nombre del mes
    dim_fecha["nombre_mes"] = dim_fecha["mes"].map(meses)
    # Nombre del dia
    dim_fecha["nombre_dia"] = dim_fecha["dia_semana"].map(dias_semana)
    # La fecha como texto dd/mm/aaaa
    dim_fecha["fecha_texto"] = dim_fecha["fecha"].dt.strftime("%d/%m/%Y")
    # Anio y mes como texto aaaa-mm
    dim_fecha["anio_mes"] = dim_fecha["fecha"].dt.strftime("%Y-%m")
    # Anio fiscal de Adventure Works: va de julio a junio y lleva el anio en que termina
    dim_fecha["anio_fiscal"] = dim_fecha["anio"] + (dim_fecha["mes"] >= 7).astype(int)
    # Trimestre fiscal (julio a septiembre es el 1)
    dim_fecha["trimestre_fiscal"] = ((dim_fecha["mes"] - 7) % 12) // 3 + 1
    # Sabado o domingo
    dim_fecha["es_fin_semana"] = dim_fecha["dia_semana"] >= 5
    # Festivos de Estados Unidos, donde queda la sede de Adventure Works
    festivos = holidays.US(years=range(fecha_inicio.year, fecha_fin.year + 1))
    # Si el dia es festivo
    dim_fecha["es_festivo"] = dim_fecha["fecha"].dt.date.map(lambda d: d in festivos)
    # Nombre del festivo ("No aplica" si no lo es)
    dim_fecha["nombre_festivo"] = dim_fecha["fecha"].dt.date.map(
        # (continuacion) busca el nombre del festivo
        lambda d: festivos.get(d, "No aplica"))
    # La fecha queda solo con el dia
    dim_fecha["fecha"] = dim_fecha["fecha"].dt.date
    # Agrega la columna de control y devuelve la dimension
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
