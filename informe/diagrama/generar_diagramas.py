"""Diagramas en estrella de la bodega bodega_adventure (la que carga el ETL), al estilo de las
diapositivas (dwh2 Modelo dimensional): cajas con el nombre de la tabla, {Fact} o {Dimension} y las
secciones <key>, <attribute>, <hierarchy> y <measure>.

Todas las cajas muestran TODAS las columnas de su tabla. Antes de dibujar se comprueba con consultas
directas a la bodega que las columnas de cada caja son exactamente las de la tabla (SELECT * ... LIMIT 0)
y que cada línea es una relación real (ninguna fila del hecho queda sin su fila en la dimensión).

Uso:  python informe/diagrama/generar_diagramas.py     (PostgreSQL encendido)
"""
import subprocess
import sys
from pathlib import Path

import psycopg2

AQUI = Path(__file__).parent
# Los datos de conexion salen del mismo configuracion.yml del ETL
sys.path.insert(0, str(AQUI.parent.parent))
from etl.conexion import leer_configuracion  # noqa: E402
IMAGENES = AQUI.parent / "images"
DOT = r"C:\sqlsetup\gv\Graphviz-12.2.1-win64\bin\dot.exe"
AZUL = "#1F3F8F"

DEGENERADAS = ["numero_pedido", "numero_linea", "numero_revision", "numero_guia", "numero_orden_compra"]
MEDIDAS = ["cantidad", "precio_unitario", "monto_extendido", "porcentaje_descuento", "monto_descuento",
           "costo_estandar_producto", "costo_total_producto", "monto_venta", "impuesto", "flete"]
FECHAS = ["key_fecha_pedido", "key_fecha_vencimiento", "key_fecha_envio"]

TABLAS = {
    "dim_fecha": dict(key=["key_dim_fecha"],
                      attr=["fecha", "anio", "mes", "dia", "trimestre", "semestre", "dia_semana", "nombre_mes",
                            "nombre_dia", "fecha_texto", "anio_mes", "anio_fiscal", "trimestre_fiscal",
                            "es_fin_semana", "es_festivo", "nombre_festivo", "fecha_carga"],
                      hier=["Día → Mes → Trimestre → Semestre → Año", "Día → Trimestre fiscal → Año fiscal"]),
    "dim_producto": dict(key=["key_dim_producto"],
                         attr=["id_producto", "numero_producto", "nombre", "color", "talla", "linea", "clase",
                               "estilo", "modelo", "subcategoria", "categoria", "costo_estandar", "precio_lista",
                               "peso", "unidad_peso", "dias_fabricacion", "se_fabrica", "fecha_inicio_venta",
                               "fecha_fin_venta", "estado", "fecha_carga"],
                         hier=["Producto → Subcategoría → Categoría"]),
    "dim_cliente": dict(key=["key_dim_cliente"],
                        attr=["id_cliente", "numero_cuenta", "titulo", "nombre", "segundo_nombre", "apellido",
                              "nombre_completo", "correo", "telefono", "fecha_nacimiento", "estado_civil",
                              "genero", "ingreso_anual", "total_hijos", "hijos_en_casa", "educacion", "ocupacion",
                              "propietario_vivienda", "carros", "distancia_trabajo", "fecha_primera_compra",
                              "direccion", "ciudad", "codigo_postal", "estado_provincia", "pais", "fecha_carga"],
                        hier=["Cliente → Ciudad → Estado → País"]),
    "dim_revendedor": dict(key=["key_dim_revendedor"],
                           attr=["id_revendedor", "nombre", "tipo_negocio", "especialidad", "anio_apertura",
                                 "ventas_anuales", "ingresos_anuales", "banco", "pies_cuadrados",
                                 "numero_empleados", "marcas", "internet", "direccion", "ciudad", "codigo_postal",
                                 "estado_provincia", "pais", "fecha_carga"],
                           hier=["Revendedor → Ciudad → Estado → País"]),
    "dim_empleado": dict(key=["key_dim_empleado"],
                         attr=["id_empleado", "numero_identificacion", "nombre", "apellido", "nombre_completo",
                               "cargo", "fecha_nacimiento", "estado_civil", "genero", "fecha_contratacion",
                               "es_vendedor", "territorio_vendedor", "cuota_ventas", "porcentaje_comision",
                               "fecha_carga"],
                         hier=[]),
    "dim_territorio": dict(key=["key_dim_territorio"],
                           attr=["id_territorio", "region", "pais", "grupo", "fecha_carga"],
                           hier=["Región → País → Grupo"]),
    "dim_promocion": dict(key=["key_dim_promocion"],
                          attr=["id_promocion", "descripcion", "porcentaje_descuento", "tipo", "categoria",
                                "fecha_inicio", "fecha_fin", "cantidad_minima", "cantidad_maxima", "fecha_carga"],
                          hier=[]),
    "dim_moneda": dict(key=["key_dim_moneda"], attr=["codigo_moneda", "nombre", "fecha_carga"], hier=[]),
    "hecho_ventas_internet": dict(
        key=["key_hecho_ventas_internet", "key_dim_producto"] + FECHAS +
            ["key_dim_cliente", "key_dim_promocion", "key_dim_moneda", "key_dim_territorio"] + DEGENERADAS,
        attr=["fecha_carga"], medidas=MEDIDAS),
    "hecho_ventas_revendedor": dict(
        key=["key_hecho_ventas_revendedor", "key_dim_producto"] + FECHAS +
            ["key_dim_revendedor", "key_dim_empleado", "key_dim_promocion", "key_dim_moneda",
             "key_dim_territorio"] + DEGENERADAS,
        attr=["fecha_carga"], medidas=MEDIDAS),
}

# Relaciones (hecho, columna, dimensión, llave). La línea a dim_fecha representa las tres llaves de fecha.
COMUNES = [("key_dim_producto", "dim_producto"), ("key_dim_promocion", "dim_promocion"),
           ("key_dim_moneda", "dim_moneda"), ("key_dim_territorio", "dim_territorio")]
RELACIONES = []
for h, propias in (("hecho_ventas_internet", [("key_dim_cliente", "dim_cliente")]),
                   ("hecho_ventas_revendedor", [("key_dim_revendedor", "dim_revendedor"),
                                                ("key_dim_empleado", "dim_empleado")])):
    RELACIONES += [(h, c, "dim_fecha", "key_dim_fecha") for c in FECHAS]
    RELACIONES += [(h, c, d, c) for c, d in COMUNES + propias]

# Tres columnas (izquierda, hecho, derecha) para que quepan en una hoja vertical
ESTRELLAS = {
    "hecho_ventas_internet": ("Ventas por Internet", [
        ["dim_fecha", "dim_territorio", "dim_moneda"],
        ["hecho_ventas_internet", "dim_promocion"],
        ["dim_cliente", "dim_producto"]]),
    "hecho_ventas_revendedor": ("Ventas a revendedores", [
        ["dim_fecha", "dim_territorio", "dim_moneda"],
        ["hecho_ventas_revendedor", "dim_promocion"],
        ["dim_revendedor", "dim_empleado", "dim_producto"]]),
}


def comprobar(cn):
    """Columnas exactas (SELECT * LIMIT 0) y relaciones sin huérfanos (LEFT JOIN ... IS NULL)."""
    cur = cn.cursor()
    for t, cfg in TABLAS.items():
        cur.execute(f"SELECT * FROM {t} LIMIT 0")
        existentes = [c[0] for c in cur.description]
        mostradas = cfg["key"] + cfg["attr"] + cfg.get("medidas", [])
        assert sorted(existentes) == sorted(mostradas), \
            f"{t}: faltan {set(existentes) - set(mostradas)} / sobran {set(mostradas) - set(existentes)}"
    for h, c, d, cd in RELACIONES:
        cur.execute(f"SELECT COUNT(*) FROM {h} x LEFT JOIN {d} y ON y.{cd} = x.{c} WHERE y.{cd} IS NULL")
        huerfanos = cur.fetchone()[0]
        assert huerfanos == 0, f"{h}.{c} -> {d}: {huerfanos} filas sin pareja"
    print(f"{len(TABLAS)} tablas con todas sus columnas y {len(RELACIONES)} relaciones comprobadas")


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def caja(t):
    cfg = TABLAS[t]
    hecho = t.startswith("hecho")
    tam = 15 if hecho else 13
    filas = [f'<TR><TD BORDER="1" SIDES="B" COLOR="{AZUL}" CELLPADDING="4"><FONT POINT-SIZE="{tam}" COLOR="{AZUL}">'
             f'<B>{t}</B></FONT><BR/><FONT POINT-SIZE="9" COLOR="{AZUL}">{"{Fact}" if hecho else "{Dimension}"}'
             f'</FONT></TD></TR>']
    secciones = [("key", cfg["key"]), ("attribute", cfg["attr"])]
    secciones.append(("measure", cfg["medidas"]) if hecho else ("hierarchy", cfg["hier"] or [" "]))
    for i, (nombre, items) in enumerate(secciones):
        borde = f'BORDER="1" SIDES="T" COLOR="{AZUL}"' if i else ""
        filas.append(f'<TR><TD {borde}><FONT POINT-SIZE="9" COLOR="#555555">{esc("<" + nombre + ">")}</FONT></TD></TR>')
        for it in items:
            txt = f"<B>{esc(it)}</B>" if nombre == "measure" else esc(it)
            filas.append(f'<TR><TD ALIGN="LEFT">{txt}</TD></TR>')
    return (f'  {t} [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3" COLOR="{AZUL}" '
            f'BGCOLOR="white">{"".join(filas)}</TABLE>>];')


def dibujar(nombre, titulo, columnas):
    tablas = [t for col in columnas for t in col]
    o = ['graph G {',
         f'  graph [rankdir=LR, splines=line, nodesep=0.5, ranksep=1.4, pad=0.3, newrank=true, '
         f'fontname="Helvetica", labelloc=t, fontsize=20, fontcolor="{AZUL}", label=<<B>{esc(titulo)}</B><BR/> >];',
         '  node [shape=plaintext, fontname="Helvetica", fontsize=11];',
         f'  edge [color="{AZUL}", penwidth=1];']
    o += [caja(t) for t in tablas]
    vistos = set()
    for h, _, d, _ in RELACIONES:
        if h in tablas and d in tablas and (h, d) not in vistos:
            vistos.add((h, d))
            o.append(f'  {h} -- {d};')
    o.append('}')
    archivo = AQUI / f"{nombre}.dot"
    archivo.write_text("\n".join(o), encoding="utf-8")
    fijar_posiciones(archivo, columnas)
    subprocess.run([DOT, "-Tpng", "-Gdpi=150", str(archivo), "-o",
                    str(IMAGENES / f"{nombre}.png")], check=True)


def fijar_posiciones(archivo, columnas, sep_x=70, sep_y=28):
    """Coloca cada caja en su columna, una debajo de otra (Graphviz mide primero cada caja con -Tplain)."""
    plano = subprocess.run([DOT, "-Tplain", str(archivo)], capture_output=True, text=True, check=True).stdout
    tam = {p[1]: (float(p[4]) * 72, float(p[5]) * 72) for p in (l.split() for l in plano.splitlines()) if p[0] == "node"}
    anchos = [max(tam[t][0] for t in col) for col in columnas]
    altos = [sum(tam[t][1] for t in col) + sep_y * (len(col) - 1) for col in columnas]
    alto_max = max(altos)
    lineas, x = [], 0
    for col, ancho, alto in zip(columnas, anchos, altos):
        y = alto_max / 2 + alto / 2
        for t in col:
            h = tam[t][1]
            lineas.append(f'  {t} [pos="{(x + ancho / 2) / 72:.3f},{(y - h / 2) / 72:.3f}!"];')
            y -= h + sep_y
        x += ancho + sep_x
    texto = archivo.read_text(encoding="utf-8").replace("graph [rankdir=LR, splines=line,",
                                                        "graph [layout=neato, rankdir=LR, splines=true,", 1)
    archivo.write_text(texto.rstrip("}\n") + "\n" + "\n".join(lineas) + "\n}\n", encoding="utf-8")


def main():
    b = leer_configuracion()["bodega"]
    cn = psycopg2.connect(host=b["servidor"], port=b["puerto"], dbname=b["base_datos"],
                          user=b["usuario"], password=str(b["contrasena"]))
    comprobar(cn)
    for hecho, (titulo, columnas) in ESTRELLAS.items():
        dibujar(f"estrella_{hecho}", f"{titulo} ({hecho})", columnas)
    print(f"{len(ESTRELLAS)} estrellas -> images/")


if __name__ == "__main__":
    main()
