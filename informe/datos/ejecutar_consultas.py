"""Ejecuta las consultas de los tres archivos .sql y guarda los resultados en resultados.json.

- consultas_bodega.sql -> bodega_adventure (PostgreSQL), la bodega que carga el ETL
- consultas_oltp.sql   -> AdventureWorks2025 (SQL Server), el origen del ETL
- consultas_dw.sql     -> AdventureWorksDW2025 (SQL Server), solo para comparar

Cada consulta empieza con una línea "-- @nombre"; el informe lee el resultado por ese nombre.
Uso:  python informe/datos/ejecutar_consultas.py      (SQL Server y PostgreSQL encendidos)
"""
import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import psycopg2
import pyodbc

AQUI = Path(__file__).parent
# Los datos de conexion salen del mismo configuracion.yml del ETL
sys.path.insert(0, str(AQUI.parent.parent))
from etl.conexion import leer_configuracion  # noqa: E402

CONFIG = leer_configuracion()


def cadena_sqlserver(datos):
    return (f"DRIVER={{{datos['driver']}}};SERVER={datos['servidor']};"
            f"DATABASE={datos['base_datos']};UID={datos['usuario']};"
            f"PWD={datos['contrasena']};TrustServerCertificate=yes")


def valor(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()[:10]
    return v


def conectar(archivo):
    if archivo == "consultas_bodega.sql":
        b = CONFIG["bodega"]
        return psycopg2.connect(host=b["servidor"], port=b["puerto"], dbname=b["base_datos"],
                                user=b["usuario"], password=str(b["contrasena"]))
    datos = CONFIG["origen"] if archivo == "consultas_oltp.sql" else CONFIG["validacion"]
    return pyodbc.connect(cadena_sqlserver(datos))


resultados = {}
for archivo in ("consultas_bodega.sql", "consultas_oltp.sql", "consultas_dw.sql"):
    texto = (AQUI / archivo).read_text(encoding="utf-8")
    bloques = re.split(r"^-- @(\w+)\s*$", texto, flags=re.M)[1:]   # [nombre, sql, nombre, sql, ...]
    cn = conectar(archivo)
    for nombre, sql in zip(bloques[::2], bloques[1::2]):
        cur = cn.cursor()
        cur.execute(sql)
        columnas = [c[0] for c in cur.description]
        resultados[nombre] = [dict(zip(columnas, map(valor, fila))) for fila in cur.fetchall()]
        print(f"{archivo} · {nombre}: {len(resultados[nombre])} filas")
    cn.close()

# Comparación pedido por pedido: venta, impuesto y flete de la bodega (suma de sus líneas)
# contra el encabezado del pedido en la OLTP. Son dos SELECT directos, uno en cada base.
pg = conectar("consultas_bodega.sql")
cur = pg.cursor()
cur.execute("""SELECT numero_pedido, SUM(monto_venta), SUM(impuesto), SUM(flete) FROM hecho_ventas_internet
               GROUP BY numero_pedido
               UNION ALL
               SELECT numero_pedido, SUM(monto_venta), SUM(impuesto), SUM(flete) FROM hecho_ventas_revendedor
               GROUP BY numero_pedido""")
bodega = {f[0]: [float(x) for x in f[1:]] for f in cur.fetchall()}
ss = conectar("consultas_oltp.sql")
origen = {f[0]: [float(x) for x in f[1:]] for f in ss.cursor().execute(
    "SELECT SalesOrderNumber, SubTotal, TaxAmt, Freight FROM Sales.SalesOrderHeader").fetchall()}
comunes = bodega.keys() & origen.keys()
dif = [[abs(bodega[p][i] - origen[p][i]) for p in comunes] for i in range(3)]
resultados["comparacion_pedidos"] = [{
    "pedidos_oltp": len(origen), "pedidos_bodega": len(bodega), "pedidos_comunes": len(comunes),
    **{f"max_dif_{m}": round(max(d), 6) for m, d in zip(("venta", "impuesto", "flete"), dif)},
    **{f"pedidos_dif_mayor_1_centavo_{m}": sum(x >= 0.01 for x in d)
       for m, d in zip(("venta", "impuesto", "flete"), dif)}}]
print("comparacion_pedidos:", resultados["comparacion_pedidos"])

(AQUI / "resultados.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
