# generar_pbip.py : arma el proyecto de Power BI (.pbip) del modulo de visualizacion.
# El modelo se conecta a la bodega bodega_adventure (PostgreSQL) en modo Import,
# con las relaciones de la estrella y las medidas en DAX; el reporte trae 4 paginas.
# Uso: python powerbi/generar_pbip.py   (luego abrir powerbi/AdventureWorks_Ventas.pbip)
import json
import shutil
import sys
import uuid
from pathlib import Path

import psycopg2

CARPETA = Path(__file__).resolve().parent
NOMBRE = "AdventureWorks_Ventas"
MODELO = CARPETA / f"{NOMBRE}.SemanticModel"
REPORTE = CARPETA / f"{NOMBRE}.Report"
TEMA_BASE = Path(r"C:\Program Files\Microsoft Power BI Desktop\bin\WebView2Resources"
                 r"\minerva\sharedresources\BaseThemes\CY26SU11.json")
# Los datos de conexion salen del mismo configuracion.yml del ETL
sys.path.insert(0, str(CARPETA.parent))
from etl.conexion import leer_configuracion  # noqa: E402

BODEGA = leer_configuracion()["bodega"]
SERVIDOR, BASE = BODEGA["servidor"], BODEGA["base_datos"]


def guid():
    return str(uuid.uuid4())


# ------------------------------------------------------------
# Tablas del modelo: nombre en la bodega -> nombre en Power BI
# ------------------------------------------------------------
TABLAS = {
    "dim_fecha": "Fecha", "dim_producto": "Producto", "dim_cliente": "Cliente",
    "dim_revendedor": "Revendedor", "dim_empleado": "Empleado",
    "dim_territorio": "Territorio", "dim_promocion": "Promoción", "dim_moneda": "Moneda",
    "hecho_ventas_internet": "Hecho Ventas Internet",
    "hecho_ventas_revendedor": "Hecho Ventas Revendedor",
}
# Palabras que llevan tilde o ñ en los nombres que ve el usuario
TILDES = {"anio": "año", "dia": "día", "categoria": "categoría", "subcategoria": "subcategoría",
          "linea": "línea", "region": "región", "pais": "país", "promocion": "promoción",
          "educacion": "educación", "ocupacion": "ocupación", "numero": "número",
          "telefono": "teléfono", "codigo": "código", "direccion": "dirección",
          "descripcion": "descripción", "revision": "revisión", "fabricacion": "fabricación",
          "identificacion": "identificación", "contratacion": "contratación",
          "comision": "comisión", "minima": "mínima", "maxima": "máxima", "genero": "género",
          "guia": "guía", "apertura": "apertura"}
NOMBRES_ESPECIALES = {"anio_mes": "Año-mes", "dia_semana": "Número día semana",
                      "nombre_dia": "Día de la semana", "nombre_mes": "Nombre del mes",
                      "es_fin_semana": "Es fin de semana", "es_festivo": "Es festivo"}


def nombre_visible(columna):
    if columna in NOMBRES_ESPECIALES:
        return NOMBRES_ESPECIALES[columna]
    palabras = [TILDES.get(p, p) for p in columna.split("_")]
    texto = " ".join(palabras)
    return texto[0].upper() + texto[1:]


def tipo_tmdl(tipo_pg):
    return {"integer": "int64", "bigint": "int64", "numeric": "decimal", "date": "dateTime",
            "boolean": "boolean"}.get(tipo_pg, "string")


def citar(nombre):
    # En TMDL y DAX los nombres con espacios o tildes van entre comillas simples
    return f"'{nombre}'" if not nombre.isidentifier() or not nombre.isascii() else nombre


def leer_columnas():
    con = psycopg2.connect(host=SERVIDOR, port=BODEGA["puerto"], dbname=BASE,
                           user=BODEGA["usuario"], password=str(BODEGA["contrasena"]))
    cur = con.cursor()
    cur.execute("""SELECT table_name, column_name, data_type FROM information_schema.columns
                   WHERE table_schema = 'public' ORDER BY table_name, ordinal_position""")
    columnas = {}
    for tabla, columna, tipo in cur.fetchall():
        columnas.setdefault(tabla, []).append((columna, tipo))
    con.close()
    return columnas


# ------------------------------------------------------------
# Medidas DAX
# ------------------------------------------------------------
def medidas_de(canal, tabla):
    t = citar(tabla)
    n = f"Ventas {canal}"
    m = [
        (n, f"SUM({t}[Monto venta])", "\\$#,0", canal),
        (f"Costo {canal}", f"SUM({t}[Costo total producto])", "\\$#,0", canal),
        (f"Margen {canal}", f"[{n}] - [Costo {canal}]", "\\$#,0", canal),
        (f"Margen % {canal}", f"DIVIDE([Margen {canal}], [{n}])", "0.0%", canal),
        (f"Pedidos {canal}", f"DISTINCTCOUNT({t}[Número pedido])", "#,0", canal),
        (f"Unidades {canal}", f"SUM({t}[Cantidad])", "#,0", canal),
        (f"Venta promedio por pedido {canal}", f"DIVIDE([{n}], [Pedidos {canal}])", "\\$#,0", canal),
        (f"Descuento {canal}", f"SUM({t}[Monto descuento])", "\\$#,0", canal),
        (f"Impuesto {canal}", f"SUM({t}[Impuesto])", "\\$#,0", canal),
        (f"Flete {canal}", f"SUM({t}[Flete])", "\\$#,0", canal),
        (f"{n} por fecha de envío",
         f"CALCULATE([{n}], USERELATIONSHIP({t}[key_fecha_envio], Fecha[key_dim_fecha]))",
         "\\$#,0", canal),
        (f"{n} año anterior", f"CALCULATE([{n}], SAMEPERIODLASTYEAR(Fecha[Fecha]))",
         "\\$#,0", canal),
        (f"Crecimiento % {canal}",
         f"DIVIDE([{n}] - [{n} año anterior], [{n} año anterior])", "0.0%", canal),
    ]
    return m


MEDIDAS = {
    "Hecho Ventas Internet": medidas_de("Internet", "Hecho Ventas Internet") + [
        ("Clientes Internet", "DISTINCTCOUNT('Hecho Ventas Internet'[key_dim_cliente])", "#,0",
         "Internet"),
        ("Ventas totales", "[Ventas Internet] + [Ventas Revendedores]", "\\$#,0", "Totales"),
        ("Margen total", "[Margen Internet] + [Margen Revendedores]", "\\$#,0", "Totales"),
        ("Pedidos totales", "[Pedidos Internet] + [Pedidos Revendedores]", "#,0", "Totales"),
        ("% ventas Internet", "DIVIDE([Ventas Internet], [Ventas totales])", "0.0%", "Totales"),
    ],
    "Hecho Ventas Revendedor": medidas_de("Revendedores", "Hecho Ventas Revendedor") + [
        ("Revendedores con compras",
         "DISTINCTCOUNT('Hecho Ventas Revendedor'[key_dim_revendedor])", "#,0", "Revendedores"),
    ],
}
ORDENAR_POR = {("Fecha", "Nombre del mes"): "Mes", ("Fecha", "Día de la semana"): "Número día semana"}


def escribir_tabla(tabla_pg, columnas):
    nombre = TABLAS[tabla_pg]
    lineas = [f"table {citar(nombre)}", f"\tlineageTag: {guid()}"]
    if nombre == "Fecha":
        lineas.append("\tdataCategory: Time")
    lineas.append("")
    for medida, expresion, formato, carpeta in MEDIDAS.get(nombre, []):
        lineas += [f"\tmeasure {citar(medida)} = {expresion}", f"\t\tformatString: {formato}",
                   f"\t\tdisplayFolder: {carpeta}", f"\t\tlineageTag: {guid()}", ""]
    for columna, tipo in columnas:
        visible = nombre_visible(columna)
        es_llave = columna.startswith("key_")
        tipo_col = tipo_tmdl(tipo)
        lineas.append(f"\tcolumn {citar(columna if es_llave else visible)}")
        lineas.append(f"\t\tdataType: {tipo_col}")
        if tipo_col == "dateTime":
            lineas.append("\t\tformatString: dd/mm/yyyy")
        elif tipo_col == "decimal":
            lineas.append("\t\tformatString: #,0.00")
        elif tipo_col == "int64":
            lineas.append("\t\tformatString: 0")
        if es_llave or columna == "fecha_carga" or columna.startswith("id_"):
            lineas.append("\t\tisHidden")
        if nombre == "Fecha" and columna == "fecha":
            lineas.append("\t\tisKey")
        lineas.append(f"\t\tlineageTag: {guid()}")
        lineas.append("\t\tsummarizeBy: none")
        lineas.append(f"\t\tsourceColumn: {columna}")
        if (nombre, visible) in ORDENAR_POR:
            lineas.append(f"\t\tsortByColumn: {citar(ORDENAR_POR[(nombre, visible)])}")
        lineas += ["", "\t\tannotation SummarizationSetBy = Automatic", ""]
    lineas += [
        f"\tpartition {citar(nombre)} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        # sin columnas de relacion: las llaves foraneas de la bodega forman un ciclo al actualizar
        f'\t\t\t\t    Origen = PostgreSQL.Database("{SERVIDOR}", "{BASE}", [CreateNavigationProperties=false]),',
        f'\t\t\t\t    Tabla = Origen{{[Schema="public", Item="{tabla_pg}"]}}[Data]',
        "\t\t\t\tin",
        "\t\t\t\t    Tabla",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    (MODELO / "definition" / "tables" / f"{nombre}.tmdl").write_text("\n".join(lineas),
                                                                      encoding="utf-8")


def relaciones():
    lineas = []
    def rel(desde_tabla, desde_col, hacia_tabla, hacia_col, activa=True):
        lineas.append(f"relationship {guid()}")
        if not activa:
            lineas.append("\tisActive: false")
        lineas.append(f"\tfromColumn: {citar(desde_tabla)}.{desde_col}")
        lineas.append(f"\ttoColumn: {citar(hacia_tabla)}.{hacia_col}")
        lineas.append("")
    for hecho in ["Hecho Ventas Internet", "Hecho Ventas Revendedor"]:
        rel(hecho, "key_fecha_pedido", "Fecha", "key_dim_fecha")
        rel(hecho, "key_fecha_vencimiento", "Fecha", "key_dim_fecha", activa=False)
        rel(hecho, "key_fecha_envio", "Fecha", "key_dim_fecha", activa=False)
        for llave, dim in [("key_dim_producto", "Producto"), ("key_dim_promocion", "Promoción"),
                           ("key_dim_moneda", "Moneda"), ("key_dim_territorio", "Territorio")]:
            rel(hecho, llave, dim, llave)
    rel("Hecho Ventas Internet", "key_dim_cliente", "Cliente", "key_dim_cliente")
    rel("Hecho Ventas Revendedor", "key_dim_revendedor", "Revendedor", "key_dim_revendedor")
    rel("Hecho Ventas Revendedor", "key_dim_empleado", "Empleado", "key_dim_empleado")
    (MODELO / "definition" / "relationships.tmdl").write_text("\n".join(lineas), encoding="utf-8")


def escribir_modelo():
    (MODELO / "definition" / "tables").mkdir(parents=True)
    columnas = leer_columnas()
    for tabla_pg in TABLAS:
        escribir_tabla(tabla_pg, columnas[tabla_pg])
    relaciones()
    (MODELO / "definition" / "database.tmdl").write_text(
        "database\n\tcompatibilityLevel: 1600\n", encoding="utf-8")
    orden = json.dumps(list(TABLAS.values()), ensure_ascii=False)
    modelo = ["model Model", "\tculture: es-CO", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
              "\tsourceQueryCulture: es-CO", "\tdiscourageImplicitMeasures",
              "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
              f"annotation PBI_QueryOrder = {orden}", "",
              "annotation __PBI_TimeIntelligenceEnabled = 0", ""]
    modelo += [f"ref table {citar(n)}" for n in TABLAS.values()]
    (MODELO / "definition" / "model.tmdl").write_text("\n".join(modelo) + "\n", encoding="utf-8")
    (MODELO / "definition.pbism").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}}, indent=2), encoding="utf-8")
    (MODELO / ".platform").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": NOMBRE},
        "config": {"version": "2.0", "logicalId": guid()}}, indent=2), encoding="utf-8")


# ------------------------------------------------------------
# Reporte (formato PBIR)
# ------------------------------------------------------------
ESQ = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"


def literal(texto):
    return {"expr": {"Literal": {"Value": f"'{texto}'"}}}


def campo(tabla, nombre, medida=False):
    tipo = "Measure" if medida else "Column"
    return {"field": {tipo: {"Expression": {"SourceRef": {"Entity": tabla}}, "Property": nombre}},
            "queryRef": f"{tabla}.{nombre}", "nativeQueryRef": nombre}


def M(tabla, nombre):
    return campo(tabla, nombre, medida=True)


def C(tabla, nombre):
    return campo(tabla, nombre)


HI, HR = "Hecho Ventas Internet", "Hecho Ventas Revendedor"
import os
PAGINA_INICIAL = os.environ.get("PAGINA_INICIAL", "resumen")


class Pagina:
    def __init__(self, nombre, titulo):
        self.nombre, self.titulo, self.visuales = nombre, titulo, []

    def visual(self, tipo, x, y, ancho, alto, roles, titulo=None, objetos=None, orden=None,
               top=None):
        consulta = {"queryState": {rol: {"projections": campos} for rol, campos in roles.items()}}
        if orden:
            consulta["sortDefinition"] = {"sort": [{"field": orden["field"],
                                                    "direction": "Descending"}],
                                          "isDefaultSort": True}
        visual = {"visualType": tipo, "query": consulta, "drillFilterOtherVisuals": True}
        if objetos:
            visual["objects"] = objetos
        contenedor = {}
        if titulo:
            contenedor["title"] = [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}},
                                                   "text": literal(titulo)}}]
        if contenedor:
            visual["visualContainerObjects"] = contenedor
        datos = {"$schema": f"{ESQ}/visualContainer/1.8.0/schema.json",
                 "name": uuid.uuid4().hex[:20],
                 "position": {"x": x, "y": y, "z": len(self.visuales) * 1000,
                              "width": ancho, "height": alto, "tabOrder": len(self.visuales) * 1000},
                 "visual": visual}
        if top:
            datos["filterConfig"] = {"filters": [filtro_top(*top)]}
        self.visuales.append(datos)


def filtro_top(tabla, columna, tabla_medida, medida, n):
    # Filtro "Top N": deja las n filas con mayor valor de la medida
    return {
        "name": uuid.uuid4().hex[:20],
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": tabla}}, "Property": columna}},
        "type": "TopN",
        "filter": {
            "Version": 2,
            "From": [
                {"Name": "subquery", "Expression": {"Subquery": {"Query": {
                    "Version": 2,
                    "From": [{"Name": "d", "Entity": tabla, "Type": 0},
                             {"Name": "h", "Entity": tabla_medida, "Type": 0}],
                    "Select": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}},
                                           "Property": columna}, "Name": "field"}],
                    "OrderBy": [{"Direction": 2, "Expression": {"Measure": {
                        "Expression": {"SourceRef": {"Source": "h"}}, "Property": medida}}}],
                    "Top": n}}}, "Type": 2},
                {"Name": "d", "Entity": tabla, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}},
                                            "Property": columna}}],
                "Table": {"SourceRef": {"Source": "subquery"}}}}}]},
    }


NO = {"expr": {"Literal": {"Value": "false"}}}
# Sin titulos de eje: el titulo de la grafica ya dice que se muestra
SIN_TITULOS_EJE = {"categoryAxis": [{"properties": {
                       "showAxisTitle": NO,
                       # hasta 45 % del ancho para los nombres, para que no se corten
                       "maxMarginFactor": {"expr": {"Literal": {"Value": "45L"}}}}}],
                   "valueAxis": [{"properties": {"showAxisTitle": NO}}]}


def color(hex_, serie=None):
    # Color de las barras; en las lineas el color va amarrado a la serie (la medida)
    relleno = {"properties": {"fill": {"solid": {"color": literal(hex_)}}}}
    if serie:
        relleno["selector"] = {"metadata": serie}
    return {"dataPoint": [relleno], **SIN_TITULOS_EJE}


AZUL, NARANJA = color("#257de0"), color("#f47230")
LINEA_AZUL = color("#257de0", f"{'Hecho Ventas Internet'}.Ventas Internet")
DOS_CANALES = {"dataPoint": [
    {"properties": {"fill": {"solid": {"color": literal("#257de0")}}},
     "selector": {"metadata": "Hecho Ventas Internet.Ventas Internet"}},
    {"properties": {"fill": {"solid": {"color": literal("#f47230")}}},
     "selector": {"metadata": "Hecho Ventas Revendedor.Ventas Revendedores"}}], **SIN_TITULOS_EJE}
LINEA_NARANJA = color("#f47230", f"{'Hecho Ventas Revendedor'}.Ventas Revendedores")
DESPLEGABLE = {"data": [{"properties": {"mode": literal("Dropdown")}}],
               "header": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}]}
# Tarjetas: cifra completa (sin "mill.") y sin repetir el nombre de la medida debajo
TARJETA = {"labels": [{"properties": {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1D"}}},
                                      "fontSize": {"expr": {"Literal": {"Value": "22D"}}}}}],
           "categoryLabels": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}]}


def filtros_arriba(p):
    # Fila de segmentaciones arriba de todas las graficas
    p.visual("slicer", 20, 5, 300, 82, {"Values": [C("Fecha", "Año")]}, "Año", DESPLEGABLE)
    p.visual("slicer", 340, 5, 300, 82, {"Values": [C("Territorio", "Grupo")]},
             "Grupo de territorio", DESPLEGABLE)
    p.visual("slicer", 660, 5, 300, 82, {"Values": [C("Producto", "Categoría")]},
             "Categoría de producto", DESPLEGABLE)


def tarjetas(p, medidas, y=95):
    ancho = (1240 - 10 * (len(medidas) - 1)) // len(medidas)
    for i, (tabla, medida, titulo) in enumerate(medidas):
        p.visual("card", 20 + i * (ancho + 10), y, ancho, 88, {"Values": [M(tabla, medida)]},
                 titulo, TARJETA)


def paginas():
    lista = []
    # 1. Resumen
    p = Pagina("resumen", "Resumen")
    filtros_arriba(p)
    tarjetas(p, [(HI, "Ventas totales", "Ventas totales"), (HI, "Ventas Internet", "Ventas por Internet"),
                 (HR, "Ventas Revendedores", "Ventas a revendedores"),
                 (HI, "Margen total", "Margen bruto total"), (HI, "% ventas Internet", "% de las ventas por Internet")])
    p.visual("lineChart", 20, 190, 1240, 250,
             {"Category": [C("Fecha", "Año-mes")],
              "Y": [M(HI, "Ventas Internet"), M(HR, "Ventas Revendedores")]},
             "Ventas por mes y canal", DOS_CANALES)
    p.visual("clusteredBarChart", 20, 450, 615, 260,
             {"Category": [C("Producto", "Categoría")],
              "Y": [M(HI, "Ventas Internet"), M(HR, "Ventas Revendedores")]},
             "Ventas por categoría", DOS_CANALES, orden=M(HR, "Ventas Revendedores"))
    p.visual("clusteredBarChart", 645, 450, 615, 260,
             {"Category": [C("Territorio", "País")],
              "Y": [M(HI, "Ventas Internet"), M(HR, "Ventas Revendedores")]},
             "Ventas por país del territorio", DOS_CANALES, orden=M(HR, "Ventas Revendedores"))
    lista.append(p)

    # 2. Ventas por Internet
    p = Pagina("internet", "Ventas por Internet")
    filtros_arriba(p)
    tarjetas(p, [(HI, "Ventas Internet", "Ventas"), (HI, "Margen Internet", "Margen bruto"),
                 (HI, "Margen % Internet", "Margen %"), (HI, "Pedidos Internet", "Pedidos"),
                 (HI, "Clientes Internet", "Clientes"),
                 (HI, "Venta promedio por pedido Internet", "Venta promedio por pedido")])
    p.visual("lineChart", 20, 190, 1240, 190,
             {"Category": [C("Fecha", "Año-mes")], "Y": [M(HI, "Ventas Internet")]},
             "Ventas por mes", LINEA_AZUL)
    fila = [(20, "Producto", "Subcategoría", "Top 10 subcategorías", True),
            (332, "Cliente", "Educación", "Ventas por educación del cliente", False),
            (644, "Cliente", "Ingreso anual", "Ventas por ingreso anual del cliente", False)]
    for x, tabla, columna, titulo, top in fila:
        p.visual("clusteredBarChart", x, 390, 302, 320,
                 {"Category": [C(tabla, columna)], "Y": [M(HI, "Ventas Internet")]},
                 titulo, AZUL, orden=M(HI, "Ventas Internet"),
                 top=(tabla, columna, HI, "Ventas Internet", 10) if top else None)
    p.visual("clusteredColumnChart", 956, 390, 304, 320,
             {"Category": [C("Fecha", "Día de la semana")], "Y": [M(HI, "Ventas Internet")]},
             "Ventas por día de la semana", AZUL)
    lista.append(p)

    # 3. Ventas a revendedores
    p = Pagina("revendedores", "Ventas a revendedores")
    filtros_arriba(p)
    tarjetas(p, [(HR, "Ventas Revendedores", "Ventas"), (HR, "Margen Revendedores", "Margen bruto"),
                 (HR, "Margen % Revendedores", "Margen %"), (HR, "Pedidos Revendedores", "Pedidos"),
                 (HR, "Revendedores con compras", "Revendedores con compras"),
                 (HR, "Venta promedio por pedido Revendedores", "Venta promedio por pedido")])
    p.visual("lineChart", 20, 190, 1240, 190,
             {"Category": [C("Fecha", "Año-mes")], "Y": [M(HR, "Ventas Revendedores")]},
             "Ventas por mes", LINEA_NARANJA)
    fila = [(20, "Revendedor", "Nombre", "Top 10 revendedores", True),
            (332, "Empleado", "Nombre completo", "Ventas por vendedor", False),
            (644, "Revendedor", "Tipo negocio", "Ventas por tipo de negocio", False),
            (956, "Territorio", "Región", "Ventas por región", False)]
    for x, tabla, columna, titulo, top in fila:
        p.visual("clusteredBarChart", x, 390, 302 if x < 956 else 304, 320,
                 {"Category": [C(tabla, columna)], "Y": [M(HR, "Ventas Revendedores")]},
                 titulo, NARANJA, orden=M(HR, "Ventas Revendedores"),
                 top=(tabla, columna, HR, "Ventas Revendedores", 10) if top else None)
    lista.append(p)

    # 4. Reporte detallado (matriz)
    p = Pagina("reporte", "Reporte detallado")
    filtros_arriba(p)
    p.visual("pivotTable", 20, 95, 1240, 615,
             {"Rows": [C("Fecha", "Año"), C("Producto", "Categoría"), C("Producto", "Subcategoría")],
              "Values": [M(HI, "Ventas Internet"), M(HI, "Unidades Internet"),
                         M(HR, "Ventas Revendedores"), M(HR, "Unidades Revendedores"),
                         M(HI, "Ventas totales"), M(HI, "Margen total")]},
             "Ventas por año, categoría y subcategoría")
    lista.append(p)
    return lista


def escribir_reporte():
    definicion = REPORTE / "definition"
    (definicion / "pages").mkdir(parents=True)
    # Temas: el base de Power BI y uno propio con los colores de los dos canales
    base = REPORTE / "StaticResources" / "SharedResources" / "BaseThemes"
    base.mkdir(parents=True)
    shutil.copy(TEMA_BASE, base / "CY26SU11.json")
    propio = REPORTE / "StaticResources" / "RegisteredResources"
    propio.mkdir(parents=True)
    (propio / "AdventureWorks.json").write_text(json.dumps({
        "name": "AdventureWorks",
        "dataColors": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17",
                       "#6a4ce2", "#ec4647"]}, indent=2), encoding="utf-8")
    (definicion / "version.json").write_text(json.dumps({
        "$schema": f"{ESQ}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}, indent=2),
        encoding="utf-8")
    (definicion / "report.json").write_text(json.dumps({
        "$schema": f"{ESQ}/report/1.3.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "CY26SU11", "reportVersionAtImport": "5.79",
                          "type": "SharedResources"},
            "customTheme": {"name": "AdventureWorks.json", "reportVersionAtImport": "5.79",
                            "type": "RegisteredResources"}},
        "layoutOptimization": "None",
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY26SU11", "path": "BaseThemes/CY26SU11.json",
                        "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "AdventureWorks.json", "path": "AdventureWorks.json",
                        "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True,
                     "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True}},
        indent=2, ensure_ascii=False), encoding="utf-8")
    lista = paginas()
    (definicion / "pages" / "pages.json").write_text(json.dumps({
        "$schema": f"{ESQ}/pagesMetadata/1.1.0/schema.json",
        "pageOrder": [p.nombre for p in lista], "activePageName": PAGINA_INICIAL}, indent=2),
        encoding="utf-8")
    for p in lista:
        carpeta = definicion / "pages" / p.nombre
        (carpeta / "visuals").mkdir(parents=True)
        (carpeta / "page.json").write_text(json.dumps({
            "$schema": f"{ESQ}/page/1.5.0/schema.json", "name": p.nombre,
            "displayName": p.titulo, "displayOption": "FitToPage", "height": 720,
            "width": 1280}, indent=2, ensure_ascii=False), encoding="utf-8")
        for v in p.visuales:
            (carpeta / "visuals" / v["name"]).mkdir()
            (carpeta / "visuals" / v["name"] / "visual.json").write_text(
                json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")
    (REPORTE / "definition.pbir").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NOMBRE}.SemanticModel"}}}, indent=2),
        encoding="utf-8")
    (REPORTE / ".platform").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": NOMBRE},
        "config": {"version": "2.0", "logicalId": guid()}}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    import sys
    # --solo-reporte: rehace las paginas y deja quieto el modelo (y los datos ya cargados)
    solo_reporte = "--solo-reporte" in sys.argv
    for carpeta in ([REPORTE] if solo_reporte else [MODELO, REPORTE]):
        if carpeta.exists():
            shutil.rmtree(carpeta)
    if not solo_reporte:
        escribir_modelo()
    escribir_reporte()
    (CARPETA / f"{NOMBRE}.pbip").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NOMBRE}.Report"}}],
        "settings": {"enableAutoRecovery": True}}, indent=2), encoding="utf-8")
    print(f"Proyecto creado: {CARPETA / (NOMBRE + '.pbip')}")
