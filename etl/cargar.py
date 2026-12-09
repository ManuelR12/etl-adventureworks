# cargar.py : L del ETL. Guarda las tablas en la bodega
# inspect lista las tablas que existen; text arma ordenes SQL
from sqlalchemy import inspect, text
# Carpeta del proyecto, para encontrar crear_tablas.sql
from etl.conexion import CARPETA_PROYECTO

# Tablas de la bodega: primero los hechos, porque dependen de las dimensiones
TABLAS_BODEGA = ["hecho_ventas_internet", "hecho_ventas_revendedor", "trans_venta", "dim_fecha",
                 "dim_producto", "dim_cliente", "dim_revendedor", "dim_empleado",
                 "dim_territorio", "dim_promocion", "dim_moneda"]


def crear_tablas_si_no_existen(conexion_bodega):
    # Si ya estan los dos hechos, no hay nada que crear
    tablas_existentes = inspect(conexion_bodega).get_table_names()
    if "hecho_ventas_internet" in tablas_existentes and \
            "hecho_ventas_revendedor" in tablas_existentes:
        print("   Las tablas de la bodega ya existen.")
        return
    # Lee el script y lo ejecuta dentro de una transaccion
    instrucciones = (CARPETA_PROYECTO / "crear_tablas.sql").read_text(encoding="utf-8")
    with conexion_bodega.begin() as transaccion:
        transaccion.exec_driver_sql(instrucciones)
    print("   Tablas de la bodega creadas.")


def vaciar_bodega(conexion_bodega):
    # Borra los datos de todas las tablas y reinicia las llaves en 1
    orden = f"TRUNCATE TABLE {', '.join(TABLAS_BODEGA)} RESTART IDENTITY CASCADE"
    with conexion_bodega.begin() as transaccion:
        transaccion.execute(text(orden))
    print("   Bodega vaciada (lista para una carga completa).")


def cargar_tabla(tabla, nombre_tabla, conexion_bodega):
    # Inserta el DataFrame; las llaves subrogadas las pone PostgreSQL (SERIAL)
    tabla.to_sql(nombre_tabla, conexion_bodega, if_exists="append", index=False,
                 chunksize=5000)
    print(f"   Cargada {nombre_tabla}: {len(tabla)} filas")
