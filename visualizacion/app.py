# app.py : modulo de visualizacion de los data marts de ventas
# (ventas por Internet y ventas a revendedores), leidos de la bodega en PostgreSQL.
# Uso (desde la carpeta del proyecto): streamlit run visualizacion/app.py
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from sqlalchemy import text

# Permite importar el paquete etl (esta en la carpeta de arriba)
sys.path.append(str(Path(__file__).resolve().parent.parent))
from etl import conexion  # noqa: E402

st.set_page_config(page_title="Ventas Adventure Works", layout="wide")

# Colores fijos por canal (cada canal conserva su color en todas las graficas)
COLOR_CANAL = {"Internet": "#257de0", "Revendedores": "#f47230"}
COLOR_UNICO = "#257de0"

# ------------------------------------------------------------
# Modelo de consulta: tablas, dimensiones y medidas de cada data mart
# ------------------------------------------------------------
JOINS_COMUNES = """
    JOIN dim_fecha f      ON f.key_dim_fecha = h.key_fecha_pedido
    JOIN dim_producto p   ON p.key_dim_producto = h.key_dim_producto
    JOIN dim_territorio t ON t.key_dim_territorio = h.key_dim_territorio
    JOIN dim_promocion pr ON pr.key_dim_promocion = h.key_dim_promocion
    JOIN dim_moneda m     ON m.key_dim_moneda = h.key_dim_moneda"""
DESDE = {
    "Internet": "FROM hecho_ventas_internet h" + JOINS_COMUNES +
                "\n    JOIN dim_cliente c ON c.key_dim_cliente = h.key_dim_cliente",
    "Revendedores": "FROM hecho_ventas_revendedor h" + JOINS_COMUNES +
                    "\n    JOIN dim_revendedor r ON r.key_dim_revendedor = h.key_dim_revendedor"
                    "\n    JOIN dim_empleado e ON e.key_dim_empleado = h.key_dim_empleado",
}
DIMENSIONES_COMUNES = {
    "Año": "f.anio", "Año fiscal": "f.anio_fiscal", "Trimestre": "f.trimestre",
    "Mes (aaaa-mm)": "f.anio_mes", "Nombre del mes": "f.nombre_mes",
    "Día de la semana": "f.nombre_dia", "Fin de semana": "f.es_fin_semana",
    "Categoría": "p.categoria", "Subcategoría": "p.subcategoria", "Producto": "p.nombre",
    "Modelo": "p.modelo", "Color": "p.color", "Línea de producto": "p.linea",
    "Grupo de territorio": "t.grupo", "País del territorio": "t.pais",
    "Región": "t.region", "Promoción": "pr.descripcion", "Tipo de promoción": "pr.tipo",
    "Moneda": "m.nombre",
}
DIMENSIONES = {
    "Internet": {**DIMENSIONES_COMUNES,
                 "Cliente": "c.nombre_completo", "País del cliente": "c.pais",
                 "Ciudad del cliente": "c.ciudad", "Genero": "c.genero",
                 "Estado civil": "c.estado_civil", "Educación": "c.educacion",
                 "Ocupación": "c.ocupacion", "Ingreso anual": "c.ingreso_anual",
                 "Hijos": "c.total_hijos", "Carros": "c.carros",
                 "Propietario de vivienda": "c.propietario_vivienda"},
    "Revendedores": {**DIMENSIONES_COMUNES,
                     "Revendedor": "r.nombre", "Tipo de negocio": "r.tipo_negocio",
                     "Especialidad": "r.especialidad", "País del revendedor": "r.pais",
                     "Ciudad del revendedor": "r.ciudad", "Vendedor": "e.nombre_completo",
                     "Cargo del vendedor": "e.cargo"},
}
MEDIDAS = {
    "Ventas": "SUM(h.monto_venta)",
    "Costo": "SUM(h.costo_total_producto)",
    "Margen bruto": "SUM(h.monto_venta - h.costo_total_producto)",
    "Unidades": "SUM(h.cantidad)",
    "Pedidos": "COUNT(DISTINCT h.numero_pedido)",
    "Líneas de pedido": "COUNT(*)",
    "Descuento": "SUM(h.monto_descuento)",
    "Impuesto": "SUM(h.impuesto)",
    "Flete": "SUM(h.flete)",
    "Venta promedio por pedido": "SUM(h.monto_venta) / NULLIF(COUNT(DISTINCT h.numero_pedido), 0)",
}


@st.cache_resource
def bodega():
    # Conexion a la bodega, una sola vez
    return conexion.crear_conexion(conexion.leer_configuracion()["bodega"])


@st.cache_data(ttl=600)
def leer(sql, parametros=None):
    with bodega().connect() as con:
        return pd.read_sql_query(text(sql), con, params=parametros or {})


def consultar(canal, dimensiones, medidas, filtros, orden=None, limite=None):
    # Arma una consulta de estrella: SELECT dimensiones, medidas FROM hecho JOIN dims
    columnas = [f'{DIMENSIONES[canal][d]} AS "{d}"' for d in dimensiones]
    columnas += [f'{MEDIDAS[m]} AS "{m}"' for m in medidas]
    sql = f"SELECT {', '.join(columnas)}\n{DESDE[canal]}\nWHERE {filtros['where']}"
    if dimensiones:
        sql += "\nGROUP BY " + ", ".join(str(i + 1) for i in range(len(dimensiones)))
    sql += f"\nORDER BY {orden or ', '.join(f'{i + 1}' for i in range(len(dimensiones))) or 1}"
    if limite:
        sql += f"\nLIMIT {limite}"
    datos = leer(sql, filtros["parametros"])
    for m in medidas:
        datos[m] = pd.to_numeric(datos[m])
    return datos


def dinero(valor):
    # $29.358.677 (separador de miles en punto, como en Colombia)
    return "$" + f"{valor:,.0f}".replace(",", ".")


def numero(valor):
    return f"{valor:,.0f}".replace(",", ".")


# ------------------------------------------------------------
# Graficas (Altair): barras delgadas con punta redondeada, lineas de 2 px, tooltip
# ------------------------------------------------------------

def barras(datos, categoria, medida, horizontal=True, color=COLOR_UNICO, formato="$,.0f"):
    eje_cat = alt.Y if horizontal else alt.X
    eje_val = alt.X if horizontal else alt.Y
    grafica = alt.Chart(datos).mark_bar(
        color=color, cornerRadiusEnd=4
    ).encode(
        eje_cat(f"{categoria}:N", sort="-x" if horizontal else None, title=None,
                axis=alt.Axis(labelLimit=260), scale=alt.Scale(paddingInner=0.35)),
        eje_val(f"{medida}:Q", title=medida, axis=alt.Axis(format="$~s" if "$" in formato else "~s")),
        tooltip=[alt.Tooltip(f"{categoria}:N"), alt.Tooltip(f"{medida}:Q", format=formato)],
    )
    if horizontal:
        return grafica.properties(height=alt.Step(30))
    return grafica.properties(height=300, width=alt.Step(60))


def barras_por_canal(datos, categoria, medida, formato="$,.0f"):
    # Barras agrupadas: una barra por canal dentro de cada categoria
    return alt.Chart(datos).mark_bar(cornerRadiusEnd=4).encode(
        alt.Y(f"{categoria}:N", title=None, sort=alt.SortField(medida, order="descending"),
              axis=alt.Axis(labelLimit=260), scale=alt.Scale(paddingInner=0.3)),
        alt.X(f"{medida}:Q", title=medida, axis=alt.Axis(format="$~s")),
        alt.YOffset("Canal:N"),
        alt.Color("Canal:N", scale=alt.Scale(domain=list(COLOR_CANAL),
                                             range=list(COLOR_CANAL.values())),
                  legend=alt.Legend(orient="top", title=None)),
        tooltip=["Canal:N", f"{categoria}:N", alt.Tooltip(f"{medida}:Q", format=formato)],
    ).properties(height=alt.Step(18))


def lineas_por_canal(datos, x, medida):
    base = alt.Chart(datos).encode(
        alt.X(f"{x}:T", title=None, axis=alt.Axis(format="%Y-%m")),
        alt.Y(f"{medida}:Q", title=medida, axis=alt.Axis(format="$~s")),
        alt.Color("Canal:N", scale=alt.Scale(domain=list(COLOR_CANAL),
                                             range=list(COLOR_CANAL.values())),
                  legend=alt.Legend(orient="top", title=None)),
    )
    linea = base.mark_line(strokeWidth=2)
    # Capa de puntos invisibles para el tooltip al pasar el mouse
    puntos = base.mark_point(size=80, opacity=0).encode(
        tooltip=["Canal:N", alt.Tooltip(f"{x}:T", format="%Y-%m", title="Mes"),
                 alt.Tooltip(f"{medida}:Q", format="$,.0f")])
    return (linea + puntos).properties(height=320)


def linea_simple(datos, x, medida, color=COLOR_UNICO):
    base = alt.Chart(datos).encode(
        alt.X(f"{x}:T", title=None, axis=alt.Axis(format="%Y-%m")),
        alt.Y(f"{medida}:Q", title=medida, axis=alt.Axis(format="$~s")))
    return (base.mark_line(strokeWidth=2, color=color)
            + base.mark_point(size=80, opacity=0).encode(
                tooltip=[alt.Tooltip(f"{x}:T", format="%Y-%m", title="Mes"),
                         alt.Tooltip(f"{medida}:Q", format="$,.0f")])).properties(height=300)


def mostrar(grafica, datos):
    # Grafica + tabla con los mismos datos (para leer los valores exactos)
    st.altair_chart(grafica, width="stretch")
    with st.expander("Ver datos"):
        st.dataframe(datos, hide_index=True, width="stretch")


def indicadores(canal, filtros):
    fila = consultar(canal, [], ["Ventas", "Margen bruto", "Pedidos", "Unidades",
                                 "Venta promedio por pedido"], filtros).iloc[0].fillna(0)
    margen = fila["Margen bruto"] / fila["Ventas"] * 100 if fila["Ventas"] else 0
    c = st.columns(5)
    c[0].metric("Ventas", dinero(fila["Ventas"]))
    c[1].metric("Margen bruto", dinero(fila["Margen bruto"]), f"{margen:.1f} % de las ventas",
                delta_color="off", delta_arrow="off")
    c[2].metric("Pedidos", numero(fila["Pedidos"]))
    c[3].metric("Unidades", numero(fila["Unidades"]))
    c[4].metric("Venta promedio por pedido", dinero(fila["Venta promedio por pedido"]))


# ------------------------------------------------------------
# Pagina
# ------------------------------------------------------------
st.title("Ventas de Adventure Works")
st.caption("Data marts de ventas por Internet y ventas a revendedores, leídos de la bodega "
           "bodega_adventure en PostgreSQL que carga el ETL. El reporte principal está en Power BI.")

# Filtros en una fila, arriba de todas las graficas
opciones = leer("""SELECT MIN(anio) AS desde, MAX(anio) AS hasta FROM dim_fecha""").iloc[0]
grupos = leer("SELECT DISTINCT grupo FROM dim_territorio ORDER BY 1")["grupo"].tolist()
categorias = leer("SELECT DISTINCT categoria FROM dim_producto WHERE categoria <> 'No aplica' "
                  "ORDER BY 1")["categoria"].tolist()
f1, f2, f3 = st.columns([2, 2, 2])
anios = f1.slider("Año del pedido", int(opciones["desde"]), int(opciones["hasta"]),
                  (int(opciones["desde"]), int(opciones["hasta"])))
grupo_sel = f2.multiselect("Grupo de territorio", grupos, default=grupos)
categoria_sel = f3.multiselect("Categoría de producto", categorias, default=categorias)
filtros = {
    "where": "f.anio BETWEEN :desde AND :hasta AND t.grupo = ANY(:grupos) "
             "AND p.categoria = ANY(:categorias)",
    "parametros": {"desde": anios[0], "hasta": anios[1], "grupos": grupo_sel or grupos,
                   "categorias": categoria_sel or categorias},
}

resumen, internet, revendedores, reportes = st.tabs(
    ["Resumen", "Ventas por Internet", "Ventas a revendedores", "Generador de reportes"])

# ---------------- Resumen: los dos canales juntos ----------------
with resumen:
    total = []
    for canal in COLOR_CANAL:
        fila = consultar(canal, [], ["Ventas", "Margen bruto", "Pedidos"], filtros)
        fila.insert(0, "Canal", canal)
        total.append(fila)
    total = pd.concat(total).fillna(0)
    c = st.columns(4)
    c[0].metric("Ventas totales", dinero(total["Ventas"].sum()))
    for i, canal in enumerate(COLOR_CANAL):
        v = total.loc[total["Canal"] == canal, "Ventas"].iloc[0]
        c[i + 1].metric(f"Ventas {'por Internet' if canal == 'Internet' else 'a revendedores'}", dinero(v),
                        f"{v / total['Ventas'].sum() * 100:.1f} % del total".replace(".", ",") if v else None,
                        delta_color="off", delta_arrow="off")
    c[3].metric("Margen bruto total", dinero(total["Margen bruto"].sum()))

    mensual = []
    por_categoria = []
    por_pais = []
    for canal in COLOR_CANAL:
        d = consultar(canal, ["Mes (aaaa-mm)"], ["Ventas"], filtros)
        d.insert(0, "Canal", canal)
        mensual.append(d)
        d = consultar(canal, ["Categoría"], ["Ventas"], filtros)
        d.insert(0, "Canal", canal)
        por_categoria.append(d)
        d = consultar(canal, ["País del territorio"], ["Ventas"], filtros)
        d.insert(0, "Canal", canal)
        por_pais.append(d)
    mensual = pd.concat(mensual)
    mensual["Mes (aaaa-mm)"] = pd.to_datetime(mensual["Mes (aaaa-mm)"])
    st.subheader("Ventas por mes y canal")
    st.caption("El primer mes (mayo de 2022) y el último de cada canal tienen pocos días de datos.")
    mostrar(lineas_por_canal(mensual, "Mes (aaaa-mm)", "Ventas"), mensual)
    a, b = st.columns(2)
    with a:
        st.subheader("Ventas por categoría")
        d = pd.concat(por_categoria)
        mostrar(barras_por_canal(d, "Categoría", "Ventas"), d)
    with b:
        st.subheader("Ventas por país del territorio")
        d = pd.concat(por_pais)
        mostrar(barras_por_canal(d, "País del territorio", "Ventas"), d)

# ---------------- Ventas por Internet ----------------
with internet:
    canal = "Internet"
    indicadores(canal, filtros)
    d = consultar(canal, ["Mes (aaaa-mm)"], ["Ventas"], filtros)
    d["Mes (aaaa-mm)"] = pd.to_datetime(d["Mes (aaaa-mm)"])
    st.subheader("Ventas por mes")
    mostrar(linea_simple(d, "Mes (aaaa-mm)", "Ventas"), d)
    a, b = st.columns(2)
    with a:
        st.subheader("Top 10 subcategorías")
        d = consultar(canal, ["Subcategoría"], ["Ventas", "Unidades"], filtros,
                      orden='"Ventas" DESC', limite=10)
        mostrar(barras(d, "Subcategoría", "Ventas"), d)
        st.subheader("Ventas por nivel de educación del cliente")
        d = consultar(canal, ["Educación"], ["Ventas", "Pedidos"], filtros)
        mostrar(barras(d, "Educación", "Ventas"), d)
        st.subheader("Ventas por día de la semana")
        d = consultar(canal, ["Día de la semana"], ["Ventas", "Pedidos"], filtros)
        orden_dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
        mostrar(barras(d, "Día de la semana", "Ventas", horizontal=False)
                .encode(alt.X("Día de la semana:N", sort=orden_dias, title=None)), d)
    with b:
        st.subheader("Top 10 productos")
        d = consultar(canal, ["Producto"], ["Ventas", "Unidades"], filtros,
                      orden='"Ventas" DESC', limite=10)
        mostrar(barras(d, "Producto", "Ventas"), d)
        st.subheader("Ventas por ingreso anual del cliente")
        d = consultar(canal, ["Ingreso anual"], ["Ventas", "Pedidos"], filtros)
        mostrar(barras(d, "Ingreso anual", "Ventas"), d)
        st.subheader("Ventas por país del cliente")
        d = consultar(canal, ["País del cliente"], ["Ventas", "Pedidos"], filtros)
        mostrar(barras(d, "País del cliente", "Ventas"), d)
    st.subheader("Top 20 clientes")
    st.dataframe(consultar(canal, ["Cliente", "País del cliente"],
                           ["Ventas", "Pedidos", "Unidades"], filtros,
                           orden='"Ventas" DESC', limite=20),
                 hide_index=True, width="stretch",
                 column_config={"Ventas": st.column_config.NumberColumn(format="$%.2f")})

# ---------------- Ventas a revendedores ----------------
with revendedores:
    canal = "Revendedores"
    color = COLOR_CANAL[canal]
    indicadores(canal, filtros)
    d = consultar(canal, ["Mes (aaaa-mm)"], ["Ventas"], filtros)
    d["Mes (aaaa-mm)"] = pd.to_datetime(d["Mes (aaaa-mm)"])
    st.subheader("Ventas por mes")
    mostrar(linea_simple(d, "Mes (aaaa-mm)", "Ventas", color), d)
    a, b = st.columns(2)
    with a:
        st.subheader("Top 10 revendedores")
        d = consultar(canal, ["Revendedor"], ["Ventas", "Pedidos"], filtros,
                      orden='"Ventas" DESC', limite=10)
        mostrar(barras(d, "Revendedor", "Ventas", color=color), d)
        st.subheader("Ventas por tipo de negocio")
        d = consultar(canal, ["Tipo de negocio"], ["Ventas", "Pedidos", "Margen bruto"], filtros)
        mostrar(barras(d, "Tipo de negocio", "Ventas", color=color), d)
        st.subheader("Ventas por promoción")
        d = consultar(canal, ["Promoción"], ["Ventas", "Descuento"], filtros)
        mostrar(barras(d, "Promoción", "Ventas", color=color), d)
    with b:
        st.subheader("Ventas por vendedor")
        d = consultar(canal, ["Vendedor"], ["Ventas", "Pedidos"], filtros, orden='"Ventas" DESC')
        mostrar(barras(d, "Vendedor", "Ventas", color=color), d)
        st.subheader("Ventas por región")
        d = consultar(canal, ["Región"], ["Ventas", "Pedidos"], filtros)
        mostrar(barras(d, "Región", "Ventas", color=color), d)
        st.subheader("Margen bruto por subcategoría")
        d = consultar(canal, ["Subcategoría"], ["Margen bruto", "Ventas"], filtros,
                      orden='"Margen bruto" DESC')
        mostrar(barras(d, "Subcategoría", "Margen bruto", color=color), d)

# ---------------- Generador de reportes ----------------
with reportes:
    st.write("Arme un reporte escogiendo el data mart, las dimensiones (filas) y las medidas. "
             "Los filtros de arriba también se aplican.")
    r1, r2, r3 = st.columns([1, 2, 2])
    canal = r1.radio("Data mart", list(COLOR_CANAL), format_func=lambda c: (
        "Ventas por Internet" if c == "Internet" else "Ventas a revendedores"))
    dims = r2.multiselect("Dimensiones", list(DIMENSIONES[canal]), default=["Año", "Categoría"])
    meds = r3.multiselect("Medidas", list(MEDIDAS), default=["Ventas", "Unidades", "Pedidos"])
    if meds:
        reporte = consultar(canal, dims, meds, filtros).round(2)
        st.dataframe(reporte, hide_index=True, width="stretch")
        st.caption(f"{len(reporte)} filas")
        st.download_button("Descargar reporte (CSV)", reporte.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"reporte_{canal.lower()}.csv", mime="text/csv")
    else:
        st.info("Escoja al menos una medida.")
