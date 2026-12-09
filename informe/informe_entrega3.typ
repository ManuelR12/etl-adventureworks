// ============================================================================
//  Entrega 3 — Herramienta ETL y módulo de visualización de los data marts de ventas
//  Adventure Works, Introducción a la Ciencia de Datos, Univalle 2026
//  Compilar:  typst compile informe_entrega3.typ
//
//  Las cifras salen de datos/resultados.json, que se genera ejecutando las consultas de
//  datos/consultas_bodega.sql (PostgreSQL), datos/consultas_oltp.sql y datos/consultas_dw.sql
//  (SQL Server) con:  python datos/ejecutar_consultas.py
// ============================================================================

// ---------- Enlace al reporte publicado en Power BI (si queda vacío no se muestra) ----------
#let enlace-powerbi = "https://app.powerbi.com/groups/me/reports/0c5a0c3e-28ff-4ed7-b7b3-7ef5248ea96f"

// ---------- Resultados de las consultas ----------
#let R = json("datos/resultados.json")
#let SQL-BODEGA = read("datos/consultas_bodega.sql")
#let por(lista, campo, valor) = lista.find(r => r.at(campo) == valor)
#let filas(t) = por(R.filas_tablas, "tabla", t).filas
#let I = R.internet.first()
#let RV = R.revendedor.first()
#let OI = por(R.oltp_ventas, "canal", "internet")
#let OR = por(R.oltp_ventas, "canal", "revendedor")
#let EI = por(R.oltp_encabezados, "canal", "internet")
#let ER = por(R.oltp_encabezados, "canal", "revendedor")
#let DI = por(R.dw_ventas, "canal", "internet")
#let DR = por(R.dw_ventas, "canal", "revendedor")
#let CP = R.comparacion_pedidos.first()
#let CAL = R.calendario.first()
#let origen(t) = por(R.oltp_filas_origen, "tabla", t).filas

// Comprobaciones: si alguna falla, el informe no compila
#assert(I.lineas == OI.lineas and RV.lineas == OR.lineas)
#assert(I.pedidos == OI.pedidos and RV.pedidos == OR.pedidos)
#assert(R.llaves_vacias.all(r => r.lineas_con_llave_vacia == 0))
#assert(R.lineas_repetidas.all(r => r.repetidas == 0))
#assert(CP.pedidos_comunes == CP.pedidos_oltp and CP.pedidos_comunes == CP.pedidos_bodega)
#assert(R.oltp_revendedor_sin_vendedor.first().pedidos == 0)
#assert(R.internet.first().clientes == R.filas_tablas.find(r => r.tabla == "dim_cliente").filas)
#assert(R.oltp_internet_no_dw.first().pedidos == 0)

// ---------- Estilo (el mismo de la Entrega 2) ----------
#let rojo   = rgb("#C8102E")
#let rojo-c = rgb("#F8E5E7")
#let gris   = rgb("#5A5A5A")
#let azul   = rgb("#1F4E79")

#set document(
  title: "Entrega 3 — Herramienta ETL y módulo de visualización",
  author: ("Juan José Majín Montilla", "Juan Manuel Rodríguez", "Santiago Valencia Aguiño", "Andrés Fernando Perea Castillo"),
)
#set text(lang: "es", region: "co", font: "Libertinus Serif", size: 11pt)
#set par(justify: true, leading: 0.68em, spacing: 1.1em, first-line-indent: 0em)
#set page(paper: "a4", margin: (x: 2.4cm, top: 2.8cm, bottom: 2.4cm))

#show raw: set text(font: "DejaVu Sans Mono", size: 0.86em)
#show link: it => text(fill: azul, underline(it))

#set heading(numbering: "1.1.")
#show heading: set text(font: "Libertinus Serif")
#show heading.where(level: 1): it => {
  v(0.6cm)
  block(width: 100%, below: 1em)[
    #set text(size: 20pt, weight: "bold")
    #if it.numbering != none {
      text(fill: rojo)[#counter(heading).display(it.numbering)]
      h(0.4em)
    }
    #it.body
    #v(-0.45em)
    #line(length: 100%, stroke: 1.2pt + rojo)
  ]
}
#show heading.where(level: 2): set text(size: 14pt, fill: rgb("#222222"))

#set table(
  stroke: (x, y) => if y == 0 { (bottom: 0.9pt + rojo) } else { (bottom: 0.3pt + luma(205)) },
  fill: (x, y) => if y == 0 { rojo-c },
  inset: (x: 5pt, y: 4.5pt),
)
#show table: set text(size: 9.5pt)
#show table: set par(justify: false)
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.caption: set text(size: 9.5pt, fill: gris)
#set figure(gap: 0.8em)

// ---------- Utilidades ----------
#let miles(n) = {
  let s = str(int(calc.abs(n)))
  let k = s.len()
  let out = ""
  for (i, ch) in s.clusters().enumerate() {
    if i > 0 and calc.rem(k - i, 3) == 0 { out += "." }
    out += ch
  }
  if n < 0 { "-" + out } else { out }
}
#let entero(n) = miles(calc.round(n))
// Dinero con dos decimales: $29.358.677,22
#let dinero(x) = {
  let centavos = int(calc.round(x * 100))
  let pesos = int(centavos / 100)
  let resto = calc.rem(centavos, 100)
  "$" + miles(pesos) + "," + (if resto < 10 { "0" } else { "" }) + str(resto)
}
#let millones(x) = str(calc.round(x / 1000000, digits: 1)).replace(".", ",") + " millones"
#let pct(x) = str(calc.round(x * 100, digits: 1)).replace(".", ",") + " %"
#let nombres-mes = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
  "septiembre", "octubre", "noviembre", "diciembre")
#let fecha-larga(s) = { let p = s.split("-"); str(int(p.at(2))) + " de " + nombres-mes.at(int(p.at(1)) - 1) + " de " + p.at(0) }
#let mes-anio(s) = { let p = s.split("-"); nombres-mes.at(int(p.at(1)) - 1) + " de " + p.at(0) }
#let y(arr) = if arr.len() == 1 { arr.at(0) } else { arr.slice(0, -1).join(", ") + " y " + arr.last() }
#let t(x) = raw(x)
#let si = text(fill: rojo, weight: "bold")[✓]

// Texto de una consulta de consultas_bodega.sql (desde su línea "-- @nombre" hasta la siguiente)
#let consulta-sql(nombre) = {
  let resto = SQL-BODEGA.split("-- @" + nombre + "\n").at(1)
  resto.split("\n-- @").at(0).trim()
}
#let num(v) = if type(v) == float { dinero(v) } else { str(v) }
// Consulta y su resultado, como se ven en el editor de PostgreSQL
#let ventana-consulta(nombre, columnas) = block(stroke: 0.6pt + luma(170), radius: 3pt, width: 100%, clip: true, breakable: false)[
  #block(fill: luma(242), inset: (x: 8pt, y: 5pt), width: 100%, below: 0pt)[
    #text(size: 8.5pt, fill: gris)[PostgreSQL · bodega_adventure · consulta]
  ]
  #block(inset: (x: 8pt, y: 6pt), width: 100%, above: 0pt, below: 0pt)[
    #set text(size: 8pt)
    #set align(left)
    #raw(consulta-sql(nombre), lang: "sql", block: true)
  ]
  #block(fill: luma(242), inset: (x: 8pt, y: 5pt), width: 100%, above: 0pt, below: 0pt)[
    #text(size: 8.5pt, fill: gris)[Resultados (#R.at(nombre).len() filas)]
  ]
  #block(inset: (x: 8pt, y: 6pt), width: 100%, above: 0pt)[
    #table(
      columns: columnas.len(),
      align: (left,) + (right,) * (columnas.len() - 1),
      table.header(..columnas.map(c => raw(c))),
      ..R.at(nombre).map(fila => columnas.map(c => [#num(fila.at(c))])).flatten(),
    )
  ]
]

// ============================================================================
//  PORTADA
// ============================================================================
#page(margin: (x: 2.5cm, y: 2.5cm), header: none, footer: none)[
  #set par(justify: false)
  #set align(center)
  #image("images/logo_univalle.png", height: 3.4cm)
  #v(1.8cm)
  #text(size: 13pt)[Entrega 3 del proyecto]
  #v(0.4cm)
  #text(size: 22pt, weight: "bold")[Herramienta ETL y módulo de visualización de los data marts de ventas por Internet y ventas a revendedores]
  #v(2.2cm)
  #text(weight: "bold")[Integrantes] \
  Juan José Majín Montilla — 202040177 \
  Juan Manuel Rodríguez — 202341245 \
  Santiago Valencia Aguiño — 202343334 \
  Andrés Fernando Perea Castillo — 202342442
  #v(1cm)
  #text(weight: "bold")[Profesor] \
  Oswaldo Solarte Pabón
  #v(1fr)
  Introducción a la Ciencia de Datos \
  Universidad del Valle \
  Facultad de Ingeniería \
  Escuela de Ingeniería de Sistemas y Computación \
  Cali, 9 de diciembre de 2026
]

#set page(
  header: context {
    set text(size: 8.5pt, fill: gris)
    grid(columns: (1fr, 1fr), align: (left, right),
      [Introducción a la Ciencia de Datos], [Entrega 3, ETL y visualización])
    v(-6pt)
    line(length: 100%, stroke: 0.4pt + luma(190))
  },
  footer: context {
    set text(size: 9pt, fill: gris)
    align(center)[#counter(page).display("1")]
  },
)
#counter(page).update(1)

#outline(title: [Contenido], depth: 2, indent: auto)
#pagebreak()

// ============================================================================
= Introducción
// ============================================================================

En la entrega anterior se describió la bodega de datos `AdventureWorksDW2025` que distribuye Microsoft. En esta entrega se construyen, a partir de la base operacional `AdventureWorks2025` (OLTP), los dos data marts de ventas de esa bodega: *ventas por Internet* (_Internet Sales_) y *ventas a revendedores* (_Reseller Sales_). Para eso se programó una herramienta *ETL* en Python y un módulo de visualización en Power BI.

El ETL lee las tablas de la OLTP en SQL Server (*extraer*), las limpia, las une y calcula las medidas con la librería pandas (*transformar*), y guarda el resultado en una bodega nueva, `bodega_adventure`, en PostgreSQL (*cargar*). El código sigue la estructura del taller de ETL de Colombia Saludable (Botina, 2026). El módulo de visualización se conecta a esa bodega y permite sacar reportes de los dos data marts.

El informe responde las preguntas del enunciado: qué dimensiones participan, cuál es el nivel de granularidad de los datos y cuáles son las medidas de cada tabla de hechos. Después describe el ETL, la verificación de la carga y el módulo de visualización. Todas las cifras salen de consultas hechas directamente sobre la bodega cargada y sobre la OLTP. La bodega se cargó el #fecha-larga(R.fecha_carga.first().hasta).

// ============================================================================
= Data marts construidos
// ============================================================================

La bodega `bodega_adventure` tiene dos tablas de hechos, una por data mart, y ocho dimensiones (@tab-tablas). Cada tabla de hechos con sus dimensiones forma un modelo en *estrella*.

#figure(
  table(
    columns: (auto, auto, 1fr, auto),
    align: (left, left, left, right),
    table.header([*Tabla*], [*Tipo*], [*Una fila es…*], [*Filas*]),
    t("hecho_ventas_internet"), [Hecho transaccional], [Una línea de un pedido hecho por Internet], entero(filas("hecho_ventas_internet")),
    t("hecho_ventas_revendedor"), [Hecho transaccional], [Una línea de un pedido de un revendedor], entero(filas("hecho_ventas_revendedor")),
    t("dim_fecha"), [Dimensión], [Un día del calendario], entero(filas("dim_fecha")),
    t("dim_producto"), [Dimensión], [Un producto], entero(filas("dim_producto")),
    t("dim_cliente"), [Dimensión], [Una persona que compra por Internet], entero(filas("dim_cliente")),
    t("dim_revendedor"), [Dimensión], [Una tienda que compra a Adventure Works], entero(filas("dim_revendedor")),
    t("dim_empleado"), [Dimensión], [Un empleado], entero(filas("dim_empleado")),
    t("dim_territorio"), [Dimensión], [Un territorio de ventas], entero(filas("dim_territorio")),
    t("dim_promocion"), [Dimensión], [Una oferta especial], entero(filas("dim_promocion")),
    t("dim_moneda"), [Dimensión], [Una moneda], entero(filas("dim_moneda")),
  ),
  caption: [Tablas de la bodega `bodega_adventure`.],
) <tab-tablas>

== Los cuatro pasos del diseño

La @tab-pasos resume los dos data marts con los cuatro pasos del diseño del modelo dimensional: escoger el proceso de negocio, definir el grano, escoger las dimensiones y escoger los hechos.

#figure(
  table(
    columns: (auto, 1fr, 1fr),
    align: (left, left, left),
    table.header([*Paso*], [*Ventas por Internet*], [*Ventas a revendedores*]),
    [1. Proceso de negocio], [Ventas de la tienda en línea a personas (pedidos con `OnlineOrderFlag = 1`)], [Ventas a tiendas, siempre atendidas por un vendedor (pedidos con `OnlineOrderFlag = 0`)],
    [2. Grano], [Una línea de un pedido: un producto dentro de un pedido], [Una línea de un pedido],
    [3. Dimensiones], [Fecha (de pedido, de vencimiento y de envío), producto, cliente, promoción, moneda y territorio], [Fecha (de pedido, de vencimiento y de envío), producto, revendedor, empleado, promoción, moneda y territorio],
    [4. Hechos], [Cantidad, precio, descuento, costo, valor de la venta, impuesto y flete], [Los mismos que en Internet],
  ),
  caption: [Los cuatro pasos del diseño en los dos data marts.],
) <tab-pasos>

== Nivel de granularidad

En los dos data marts el grano es *una línea de un pedido*: cada fila del hecho corresponde a una fila de `Sales.SalesOrderDetail` de la OLTP, es decir, a un producto dentro de un pedido. Es el nivel más detallado que guarda la OLTP, así que desde la bodega se puede sumar a cualquier nivel superior (pedido, día, mes, producto, categoría, cliente o territorio).

La pareja número de pedido y número de línea identifica cada fila: ninguna se repite en ninguno de los dos hechos. Las ventas por Internet tienen #entero(I.lineas) líneas en #entero(I.pedidos) pedidos de #entero(I.clientes) clientes, y las ventas a revendedores tienen #entero(RV.lineas) líneas en #entero(RV.pedidos) pedidos de #entero(RV.revendedores) revendedores, atendidos por #RV.vendedores vendedores. Los pedidos por Internet van del #fecha-larga(por(R.rango_pedidos, "canal", "internet").desde) al #fecha-larga(por(R.rango_pedidos, "canal", "internet").hasta), y los de revendedores, del #fecha-larga(por(R.rango_pedidos, "canal", "revendedor").desde) al #fecha-larga(por(R.rango_pedidos, "canal", "revendedor").hasta).

== Dimensiones que participan

La @tab-dimensiones muestra cada dimensión, las tablas de la OLTP de las que sale y en qué data mart participa. La @tab-bus es la matriz de bus de los dos procesos de negocio.

#let cats = R.categorias.filter(c => c.categoria != "No aplica").map(c => c.categoria)
#let sin-cat = por(R.categorias, "categoria", "No aplica").productos
#let grupos = R.grupos_territorio.map(g => g.grupo)
#let EMP = R.empleados.first()
#figure(
  table(
    columns: (auto, 1.25fr, 1fr, auto),
    align: (left, left, left, right),
    table.header([*Dimensión*], [*Qué describe*], [*Tablas de la OLTP*], [*Filas*]),
    t("dim_fecha"), [Cada día del #fecha-larga(CAL.desde) al #fecha-larga(CAL.hasta): año, semestre, trimestre, mes, día, año y trimestre fiscal (de julio a junio), fin de semana y festivos de Estados Unidos (#CAL.festivos días festivos).], [Se genera en el ETL con el rango de fechas de los pedidos], entero(filas("dim_fecha")),
    t("dim_producto"), [Producto con su modelo, subcategoría y categoría (#y(cats)\; #sin-cat productos no tienen subcategoría), color, talla, línea, costo y precio de lista.], text(size: 8.5pt)[`Production.Product`, `ProductSubcategory`, `ProductCategory`, `ProductModel`], entero(filas("dim_producto")),
    t("dim_cliente"), [Persona que compra por Internet: nombre, correo, teléfono, datos demográficos (ingresos, educación, ocupación, hijos, carros) y dirección de la casa.], text(size: 8.5pt)[`Sales.Customer`, `Person.Person` (con su XML de demografía), `EmailAddress`, `PersonPhone`, `Address`, `StateProvince`, `CountryRegion`], entero(filas("dim_cliente")),
    t("dim_revendedor"), [Tienda: nombre, tipo de negocio, especialidad, año de apertura, ventas anuales, empleados y dirección de la oficina principal.], text(size: 8.5pt)[`Sales.Store` (con su XML de encuesta), `Address`, `StateProvince`, `CountryRegion`], entero(filas("dim_revendedor")),
    t("dim_empleado"), [Empleado: cargo, fecha de contratación y, si es vendedor (#EMP.vendedores de #EMP.empleados), su territorio, cuota y comisión.], text(size: 8.5pt)[`HumanResources.Employee`, `Person.Person`, `Sales.SalesPerson`, `SalesTerritory`], entero(filas("dim_empleado")),
    t("dim_territorio"), [Región de ventas, país y grupo (#y(grupos)).], text(size: 8.5pt)[`Sales.SalesTerritory`, `Person.CountryRegion`], entero(filas("dim_territorio")),
    t("dim_promocion"), [Oferta especial: descripción, porcentaje de descuento, tipo, categoría, vigencia y cantidades mínima y máxima.], text(size: 8.5pt)[`Sales.SpecialOffer`], entero(filas("dim_promocion")),
    t("dim_moneda"), [Moneda en la que se hizo el pedido.], text(size: 8.5pt)[`Sales.Currency`], entero(filas("dim_moneda")),
  ),
  caption: [Dimensiones de la bodega y tablas de la OLTP de las que salen.],
) <tab-dimensiones>

#let cols-bus = ("Fecha", "Producto", "Cliente", "Revendedor", "Empleado", "Promoción", "Moneda", "Territorio")
#figure(
  table(
    columns: (auto,) + (1fr,) * 8,
    align: (left,) + (center,) * 8,
    table.header([*Proceso*], ..cols-bus.map(d => text(size: 8.5pt)[*#d*])),
    [Ventas por Internet], si, si, si, [], [], si, si, si,
    [Ventas a revendedores], si, si, [], si, si, si, si, si,
  ),
  caption: [Matriz de bus de los dos data marts.],
) <tab-bus>

#let mon(c) = R.monedas_usadas.filter(m => m.canal == c).map(m => m.codigo_moneda)
#let ST = R.oltp_pedidos_sin_tasa
En las ventas por Internet aparecen #I.productos de los #filas("dim_producto") productos, las #I.monedas monedas #y(mon("internet")), #I.promociones promociones y los #I.territorios territorios. En las ventas a revendedores aparecen #RV.productos productos, las #RV.monedas monedas #y(mon("revendedor")), #RV.promociones promociones y los #RV.territorios territorios. De las #filas("dim_revendedor") tiendas, #RV.revendedores tienen compras, y todos los #entero(filas("dim_cliente")) clientes tienen al menos una compra por Internet.

== Medidas de cada tabla de hechos

Las dos tablas de hechos tienen las mismas diez medidas (@tab-medidas). La mayoría son *aditivas*: se pueden sumar por cualquier dimensión. El precio unitario, el costo estándar unitario y el porcentaje de descuento son *no aditivos*: sumarlos no tiene sentido, así que en los reportes se promedian o se calculan a partir de las medidas aditivas.

#figure(
  table(
    columns: (auto, 1fr, auto),
    align: (left, left, left),
    table.header([*Medida*], [*Cómo se obtiene de la OLTP*], [*Tipo*]),
    t("cantidad"), [`OrderQty` de la línea], [Aditiva],
    t("precio_unitario"), [`UnitPrice` de la línea], [No aditiva],
    t("monto_extendido"), [Cantidad × precio unitario], [Aditiva],
    t("porcentaje_descuento"), [`UnitPriceDiscount` de la línea], [No aditiva],
    t("monto_descuento"), [Monto extendido × porcentaje de descuento], [Aditiva],
    t("costo_estandar_producto"), [Costo estándar del producto vigente en la fecha del pedido (`ProductCostHistory`)], [No aditiva],
    t("costo_total_producto"), [Costo estándar × cantidad], [Aditiva],
    t("monto_venta"), [`LineTotal` de la línea: valor de la venta después del descuento], [Aditiva],
    t("impuesto"), [`TaxAmt` del pedido, repartido entre sus líneas según el peso de cada línea en el subtotal], [Aditiva],
    t("flete"), [`Freight` del pedido, repartido de la misma forma], [Aditiva],
  ),
  caption: [Medidas de `hecho_ventas_internet` y `hecho_ventas_revendedor`.],
) <tab-medidas>

Con estas medidas se calcula la *utilidad* (valor de la venta menos costo de la venta): #dinero(I.ventas - I.costo) en Internet y #dinero(RV.ventas - RV.costo) en revendedores. El porcentaje de utilidad (margen bruto) no es aditivo: se calcula dividiendo la utilidad por el valor de la venta (#pct((I.ventas - I.costo) / I.ventas) en Internet y #pct((RV.ventas - RV.costo) / RV.ventas) en revendedores). En Internet el monto de descuento suma #dinero(I.descuento)\; en revendedores suma #dinero(RV.descuento).

== Elementos del modelo dimensional

- *Llaves subrogadas:* cada dimensión tiene una llave numérica propia de la bodega (`key_dim_producto`, `key_dim_cliente`…), que PostgreSQL numera sola (`SERIAL`). La llave natural de la OLTP se guarda como atributo (`id_producto`, `id_cliente`…). Los hechos se unen con las dimensiones solo por las llaves subrogadas.
- *Dimensión de rol:* la dimensión fecha se usa tres veces en cada hecho, como fecha del pedido, de vencimiento y de envío (`key_fecha_pedido`, `key_fecha_vencimiento`, `key_fecha_envio`).
- *Dimensiones degeneradas:* el número de pedido, el número de línea, el número de revisión, el número de guía del envío y el número de orden de compra se guardan en el hecho sin una dimensión propia. En los diagramas van con las llaves (`<key>`).
- *Dimensiones conformadas:* la fecha, el producto, la promoción, la moneda y el territorio son las mismas tablas en los dos data marts, así que las ventas de los dos canales se pueden comparar con los mismos atributos (por ejemplo, las ventas por año o por categoría de la @fig-consulta).
- *Estrella en lugar de copo de nieve:* en `AdventureWorksDW2025` el producto se une con su subcategoría y esta con su categoría, y el cliente y el revendedor se unen con su ubicación (copo de nieve). En esta bodega la subcategoría y la categoría quedan como atributos de `dim_producto`, y la ciudad, el estado y el país como atributos de `dim_cliente` y `dim_revendedor`, así que cada dimensión es una sola tabla unida directamente al hecho.
- *Dimensiones que cambian lentamente:* cada carga completa vacía la bodega y la vuelve a llenar, así que los cambios de las dimensiones se manejan *sobrescribiendo* el valor anterior.
- *Columna de control:* todas las tablas tienen `fecha_carga`, el día en que se cargó cada fila.

== Diagramas en estrella

Los diagramas tienen el formato de la entrega anterior (`{Fact}`, `{Dimension}`, `<key>`, `<attribute>`, `<hierarchy>`, `<measure>`) y muestran *todas* las columnas de cada tabla. La línea a `dim_fecha` representa las tres llaves de fecha. Antes de dibujar se comprobó con consultas a la bodega que cada caja tiene exactamente las columnas de su tabla y que todas las filas de los hechos encuentran su fila en cada dimensión.

#let pagina-estrella(archivo, titulo) = page(margin: (x: 1.5cm, top: 2.2cm, bottom: 1.8cm))[
  #figure(image("images/" + archivo + ".png", width: 100%, height: 92%, fit: "contain"), caption: titulo)
]
#pagina-estrella("estrella_hecho_ventas_internet", [Diagrama en estrella de las ventas por Internet.])
#pagina-estrella("estrella_hecho_ventas_revendedor", [Diagrama en estrella de las ventas a revendedores.])

// ============================================================================
= Herramienta ETL
// ============================================================================

El ETL está escrito en Python con las librerías pandas (tablas en memoria) y SQLAlchemy (conexión a SQL Server y a PostgreSQL). Se ejecuta con `python principal.py`. La @tab-archivos muestra cómo está organizado el código, con la misma estructura del taller de Colombia Saludable.

#figure(
  table(
    columns: (auto, 1fr),
    align: (left, left),
    table.header([*Archivo*], [*Qué hace*]),
    t("configuracion.yml"), [Datos de conexión de la OLTP (origen) y de la bodega (destino), y la opción `forzar_carga`],
    t("crear_tablas.sql"), [Crea las ocho dimensiones y los dos hechos, con sus llaves subrogadas, llaves foráneas e índices],
    t("etl/conexion.py"), [Lee la configuración y abre las conexiones a SQL Server y a PostgreSQL],
    t("etl/extraer.py"), [*E:* lee de la OLTP las columnas que necesita cada dimensión y las ventas],
    t("etl/transformar.py"), [*T:* limpia, une, traduce y calcula las medidas; arma cada dimensión y los dos hechos],
    t("etl/cargar.py"), [*L:* crea las tablas si no existen, vacía la bodega y guarda cada tabla],
    t("etl/utilidades.py"), [Verificación de la carga contra la OLTP y comprobación de datos nuevos (carga incremental)],
    t("principal.py"), [Ejecuta todo en orden: dimensiones, ventas, dimensión fecha, hechos y verificación],
  ),
  caption: [Archivos del ETL (carpeta `Entrega3_ETL`).],
) <tab-archivos>

== Extracción

El ETL lee con `pandas.read_sql_query` las tablas de la OLTP que aparecen en la @tab-dimensiones, más el encabezado y el detalle de los pedidos (`Sales.SalesOrderHeader` y `Sales.SalesOrderDetail`), las tasas de cambio (`Sales.CurrencyRate`) y el histórico de costos (`Production.ProductCostHistory`). De cada tabla se leen solo las columnas que se usan. Las columnas XML de demografía de `Person.Person` y de `Sales.Store` se leen como texto.

== Transformación

Cada dimensión se arma uniendo sus tablas de origen con `merge` de pandas, con `how="left"` para no perder filas y con `validate` para que el programa se detenga si una unión duplica filas. La @tab-transformaciones muestra las transformaciones principales.

#let LSC = R.oltp_lineas_sin_costo_historico.first().lineas
#figure(
  table(
    columns: (auto, 1fr),
    align: (left, left),
    table.header([*Transformación*], [*Detalle*]),
    [Limpieza de textos], [Se quitan los espacios sobrantes y los textos vacíos o nulos quedan como "Sin dato" o "No aplica".],
    [Traducción de códigos], [Los códigos de una letra y los valores en inglés pasan a texto en español: línea del producto (`R` → Ruta, `M` → Montaña…), estado civil, género, educación, ocupación, tipo de negocio de la tienda (`BS` → Tienda especializada…) y grupo del territorio.],
    [Datos XML], [La demografía del cliente (ingresos, educación, hijos, carros…) y la encuesta de la tienda (ventas anuales, empleados, especialidad…) vienen en una columna XML y se convierten en columnas normales.],
    [Direcciones], [Al cliente se le asigna la dirección de su casa y a la tienda la de su oficina principal, con su ciudad, estado y país.],
    [Dimensión fecha], [Se genera un día por fila entre la primera y la última fecha de pedido, vencimiento o envío, con sus atributos de calendario, el año fiscal y los festivos de Estados Unidos.],
    [Separación de canales], [Las líneas de los pedidos con `OnlineOrderFlag = 1` van al hecho de Internet y las demás al de revendedores.],
    [Número de línea], [Cada línea recibe su número dentro del pedido (1, 2, 3…), en el orden de `SalesOrderDetailID`.],
    [Moneda], [Sale de la tasa de cambio del pedido; los pedidos sin tasa de cambio quedan en dólares (USD): #entero(por(ST, "canal", "internet").sin_tasa) de los #entero(por(ST, "canal", "internet").pedidos) pedidos por Internet y #entero(por(ST, "canal", "revendedor").sin_tasa) de los #entero(por(ST, "canal", "revendedor").pedidos) de revendedores.],
    [Costo histórico], [El costo estándar es el vigente en `ProductCostHistory` en la fecha del pedido. Para las #LSC líneas que no tienen un costo vigente en esa fecha se usa el costo actual del producto.],
    [Impuesto y flete], [Vienen por pedido y se reparten entre las líneas según el peso de cada línea en el subtotal del pedido.],
    [Llaves subrogadas], [Los hechos cambian los códigos de la OLTP (`ProductID`, `CustomerID`, la fecha…) por las llaves subrogadas que PostgreSQL asignó en cada dimensión. Por eso las dimensiones se cargan primero y el ETL las vuelve a leer de la bodega antes de armar los hechos.],
  ),
  caption: [Transformaciones principales del ETL.],
) <tab-transformaciones>

== Carga y carga incremental

La carga usa `to_sql` de pandas, en bloques de 5.000 filas. Antes de una carga completa se vacían todas las tablas con `TRUNCATE … RESTART IDENTITY CASCADE`, para que las llaves subrogadas vuelvan a empezar en 1. El orden es: dimensiones, dimensión fecha y, al final, los dos hechos, que dependen de ellas.

La carga es *incremental* en este sentido: al empezar, el ETL compara la fecha del último pedido de la OLTP con la del último pedido de la bodega. Si no hay pedidos nuevos, termina sin cargar nada. Si los hay, o si se ejecuta con `python principal.py --forzar`, vuelve a cargar la bodega completa. Al terminar, el ETL compara la bodega con la OLTP (@sec-verificacion) y avisa si algo no cuadra.

// ============================================================================
= Verificación de la carga <sec-verificacion>
// ============================================================================

Para comprobar que el ETL no perdió ni duplicó ventas, se compararon los totales de la bodega con los de la OLTP (@tab-verificacion). Las líneas y los pedidos son los mismos. Las cifras de dinero de la bodega se calculan línea por línea con cuatro decimales, y por eso pueden diferir en fracciones de centavo de las de la OLTP.

#figure(
  table(
    columns: (auto, 1fr, 1fr, 1fr, 1fr),
    align: (left, right, right, right, right),
    table.header([*Dato*], [*Internet: OLTP*], [*Internet: bodega*], [*Revendedores: OLTP*], [*Revendedores: bodega*]),
    [Líneas], entero(OI.lineas), entero(I.lineas), entero(OR.lineas), entero(RV.lineas),
    [Pedidos], entero(OI.pedidos), entero(I.pedidos), entero(OR.pedidos), entero(RV.pedidos),
    [Valor de la venta], dinero(OI.ventas), dinero(I.ventas), dinero(OR.ventas), dinero(RV.ventas),
    [Impuesto], dinero(EI.impuesto), dinero(I.impuesto), dinero(ER.impuesto), dinero(RV.impuesto),
    [Flete], dinero(EI.flete), dinero(I.flete), dinero(ER.flete), dinero(RV.flete),
  ),
  caption: [Totales de la OLTP (`AdventureWorks2025`) y de la bodega (`bodega_adventure`).],
) <tab-verificacion>

Además:

- *Pedido por pedido:* los #entero(CP.pedidos_oltp) pedidos de la OLTP están en la bodega. En cada uno, la suma de las líneas de la bodega difiere del encabezado del pedido en la OLTP en menos de un centavo: como máximo #str(CP.max_dif_venta).replace(".", ",") dólares en el valor de la venta, #str(CP.max_dif_impuesto).replace(".", ",") en el impuesto y #str(CP.max_dif_flete).replace(".", ",") en el flete. Las diferencias del flete total de la @tab-verificacion son la suma de esas fracciones de centavo en miles de pedidos.
- *Llaves:* ninguna fila de los hechos tiene una llave vacía, y todas encuentran su fila en cada dimensión.
- *Grano:* ninguna pareja de número de pedido y número de línea se repite.
- *Vendedor:* ningún pedido de revendedores de la OLTP está sin vendedor, así que todas las líneas de `hecho_ventas_revendedor` tienen empleado.

#let RND = R.oltp_revendedor_no_dw.first()
#let IFR = por(R.dw_impuesto_flete, "canal", "revendedor")
== Comparación con AdventureWorksDW2025

Los dos data marts también se compararon con las tablas equivalentes de la bodega de Microsoft descrita en la entrega anterior (@tab-dw).

#figure(
  table(
    columns: (auto, 1fr, 1fr, 1fr, 1fr),
    align: (left, right, right, right, right),
    table.header([*Dato*], [*Internet: DW*], [*Internet: bodega*], [*Revendedores: DW*], [*Revendedores: bodega*]),
    [Líneas], entero(DI.lineas), entero(I.lineas), entero(DR.lineas), entero(RV.lineas),
    [Pedidos], entero(DI.pedidos), entero(I.pedidos), entero(DR.pedidos), entero(RV.pedidos),
    [Valor de la venta], dinero(DI.ventas), dinero(I.ventas), dinero(DR.ventas), dinero(RV.ventas),
    [Impuesto], dinero(DI.impuesto), dinero(I.impuesto), dinero(DR.impuesto), dinero(RV.impuesto),
    [Flete], dinero(DI.flete), dinero(I.flete), dinero(DR.flete), dinero(RV.flete),
    [Fechas de pedido], [#DI.desde.split("-").at(0)–#DI.hasta.split("-").at(0)], [#OI.desde.split("-").at(0)–#OI.hasta.split("-").at(0)], [#DR.desde.split("-").at(0)–#DR.hasta.split("-").at(0)], [#OR.desde.split("-").at(0)–#OR.hasta.split("-").at(0)],
  ),
  caption: [`FactInternetSales` y `FactResellerSales` de `AdventureWorksDW2025` frente a la bodega del ETL.],
) <tab-dw>

- Las *ventas por Internet* tienen las mismas líneas, pedidos, valor de la venta e impuesto; todos los pedidos por Internet de la OLTP aparecen en `FactInternetSales`.
- En *ventas a revendedores*, la OLTP tiene #(RV.lineas - DR.lineas) líneas y #(RV.pedidos - DR.pedidos) pedidos más que `FactResellerSales`; esos #RND.pedidos pedidos (#RND.lineas líneas, #dinero(RND.ventas)) no aparecen en la bodega de Microsoft. En la bodega de Microsoft el impuesto es el #pct(IFR.impuesto_max) y el flete el #pct(IFR.flete_max) del valor de cada línea, mientras que el ETL reparte el impuesto y el flete reales de cada pedido; por eso sus totales coinciden con la OLTP.
- Las fechas son distintas porque las dos bases de Microsoft tienen años distintos; por eso la comparación se hace por número de pedido y no por fecha.

Como ejemplo de cómo se consulta la bodega, la @fig-consulta une los dos hechos con la dimensión fecha para obtener las ventas de cada año por canal.

#figure(
  kind: image,
  ventana-consulta("ventas_por_anio", ("Año", "internet", "revendedores")),
  caption: [Consulta en PostgreSQL: ventas por año y canal (en dólares).],
) <fig-consulta>

#let rp = por(R.rango_pedidos, "canal", "revendedor").hasta
#let ip = por(R.rango_pedidos, "canal", "internet").hasta
#let r0 = por(R.rango_pedidos, "canal", "internet").desde
El año #r0.split("-").at(0) empieza en #mes-anio(r0), y 2025 llega hasta #mes-anio(ip) en Internet y hasta #mes-anio(rp) en revendedores; por eso esos dos años tienen valores más bajos.

// ============================================================================
= Módulo de visualización
// ============================================================================

El módulo de visualización está hecho en *Power BI* y se conecta directamente a la bodega `bodega_adventure` en PostgreSQL. Después de ejecutar el ETL, el botón _Actualizar_ de Power BI vuelve a leer las tablas.

== Modelo de datos en Power BI

El modelo tiene las diez tablas de la bodega, con nombres de columna legibles en español (por ejemplo, `monto_venta` aparece como _Monto venta_). Las llaves y la columna de control quedan ocultas. Las relaciones son las mismas de los diagramas en estrella (17 en total). Como la fecha es una dimensión de rol, la relación por fecha del pedido es la activa y las de vencimiento y envío están inactivas; se usan con la función `USERELATIONSHIP` cuando un reporte necesita otra fecha. Sobre el modelo se definieron medidas en DAX (@tab-dax), una por cada canal.

#figure(
  table(
    columns: (auto, 1fr),
    align: (left, left),
    table.header([*Medida DAX*], [*Cálculo*]),
    [Ventas], [Suma de `monto_venta`],
    [Costo], [Suma de `costo_total_producto`],
    [Margen (utilidad)], [Ventas − costo],
    [Margen %], [Margen ÷ ventas],
    [Pedidos], [Pedidos distintos (`numero_pedido`)],
    [Unidades], [Suma de `cantidad`],
    [Venta promedio por pedido], [Ventas ÷ pedidos],
    [Descuento, impuesto, flete], [Suma de `monto_descuento`, `impuesto` y `flete`],
    [Ventas por fecha de envío], [Ventas usando la relación inactiva con la fecha de envío (`USERELATIONSHIP`)],
    [Ventas año anterior y crecimiento %], [Ventas del mismo periodo del año anterior (`SAMEPERIODLASTYEAR`) y su variación],
    [Clientes Internet / Revendedores con compras], [Clientes o revendedores distintos en el hecho],
    [Ventas totales, margen total, pedidos totales, % ventas Internet], [Suma de los dos canales y participación de Internet en el total],
  ),
  caption: [Medidas DAX del modelo (cada una existe para Internet y para revendedores).],
) <tab-dax>

== Reportes

El reporte tiene cuatro páginas. Todas tienen arriba tres filtros desplegables: año, grupo de territorio y categoría de producto. Al escoger un valor, todas las cifras y gráficas de la página se recalculan. Las figuras siguientes muestran cada página sin filtros; sus cifras coinciden con las de las consultas a la bodega (@tab-verificacion y @fig-consulta).

#figure(image("images/powerbi_resumen.png", width: 100%),
  caption: [Página _Resumen_: ventas de los dos canales, utilidad, participación de Internet, ventas por mes, por categoría y por país.])

#figure(image("images/powerbi_internet.png", width: 100%),
  caption: [Página _Ventas por Internet_: ventas, margen, pedidos, clientes, ventas por mes, top 10 de subcategorías y ventas por educación, ingreso anual del cliente y día de la semana.])

#figure(image("images/powerbi_revendedores.png", width: 100%),
  caption: [Página _Ventas a revendedores_: ventas, margen, pedidos, revendedores con compras, ventas por mes, top 10 de revendedores y ventas por vendedor, tipo de negocio y región.])

#figure(image("images/powerbi_reporte.png", width: 100%),
  caption: [Página _Reporte detallado_: matriz por año que se abre por categoría y subcategoría, con las ventas y unidades de cada canal, las ventas totales y el margen total.])

En la página _Reporte detallado_ cada año se puede abrir para ver sus categorías y subcategorías, y la tabla se puede exportar desde Power BI (_Exportar datos_) para sacar el reporte en un archivo.

#if enlace-powerbi != "" [
  El reporte está publicado en el servicio Power BI y se puede abrir en el navegador: #link(enlace-powerbi)[ver el reporte publicado]. Para verlo hay que iniciar sesión con una cuenta que tenga acceso a él.
]

Además del reporte en Power BI, la carpeta `visualizacion` tiene un tablero hecho con Streamlit (`streamlit run visualizacion/app.py`) que lee la misma bodega. Tiene las mismas vistas por canal y un generador de reportes: se escogen el data mart, las dimensiones para agrupar (por ejemplo, año y categoría), las medidas y los filtros de año, grupo de territorio y categoría, y el resultado se descarga en un archivo CSV.

// ============================================================================
= Conclusiones
// ============================================================================

La herramienta ETL construye, a partir de la base operacional `AdventureWorks2025`, los data marts de ventas por Internet y de ventas a revendedores en una bodega en PostgreSQL. Los dos tienen el mismo grano, una línea de un pedido, y las mismas diez medidas. Comparten las dimensiones fecha, producto, promoción, moneda y territorio; Internet se analiza además por cliente, y revendedores por revendedor y vendedor.

La verificación muestra que la carga no pierde ni duplica ventas: la bodega tiene las mismas líneas y los mismos pedidos que la OLTP, y en cada pedido las sumas coinciden con el encabezado a menos de un centavo. Frente a la bodega de Microsoft, las ventas por Internet coinciden en líneas, valor e impuesto. El módulo de visualización en Power BI permite consultar los dos data marts por año, territorio y categoría, y sacar reportes de ellos.

// ============================================================================
#heading(numbering: none)[Referencias]

#set par(hanging-indent: 1.2em, justify: false)
Botina, J. F. (2026). _Taller de ETL en Python: bodega de datos de Colombia Saludable_ (repositorio CS_etl_py). Universidad del Valle.

Kimball, R. y Ross, M. (2013). _The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling_ (3.#super[a] ed.). Wiley.

Microsoft Corporation. (2025). _AdventureWorks sample databases_. Microsoft Learn. #link("https://learn.microsoft.com/en-us/sql/samples/adventureworks-install-configure")
