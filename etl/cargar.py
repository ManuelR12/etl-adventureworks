# cargar.py : L del ETL. Guarda las tablas en la bodega
# inspect lista las tablas que existen; text arma ordenes SQL
from sqlalchemy import inspect, text
# Carpeta del proyecto, para encontrar crear_tablas.sql
from etl.conexion import CARPETA_PROYECTO

# Tablas de la bodega: primero las que dependen de otras (los hechos y trans_venta)
TABLAS_BODEGA = ["hecho_ventas_internet", "hecho_ventas_revendedor", "trans_venta", "dim_fecha",
                 # (continuacion de la lista de tablas)
                 "dim_producto", "dim_cliente", "dim_revendedor", "dim_empleado",
                 # (continuacion de la lista de tablas)
                 "dim_territorio", "dim_promocion", "dim_moneda"]


# Crea las tablas de la bodega si todavia no existen
def crear_tablas_si_no_existen(conexion_bodega):
    # Lista de las tablas que ya existen en la bodega
    tablas_existentes = inspect(conexion_bodega).get_table_names()
    # Si ya estan los dos hechos, no hay nada que crear
    if ("hecho_ventas_internet" in tablas_existentes and
            # (continuacion) y tambien el hecho de revendedores
            "hecho_ventas_revendedor" in tablas_existentes):
        # Avisa que las tablas ya estaban
        print("   Las tablas de la bodega ya existen.")
        # Sale de la funcion sin hacer nada mas
        return
    # Lee el script con los CREATE TABLE
    instrucciones = (CARPETA_PROYECTO / "crear_tablas.sql").read_text(encoding="utf-8")
    # Abre una transaccion que guarda los cambios al terminar
    with conexion_bodega.begin() as transaccion:
        # Ejecuta todas las instrucciones del script
        transaccion.exec_driver_sql(instrucciones)
    # Avisa que se crearon las tablas
    print("   Tablas de la bodega creadas.")


# Vacia todas las tablas antes de una carga completa (para no duplicar datos)
def vaciar_bodega(conexion_bodega):
    # TRUNCATE borra los datos; RESTART IDENTITY reinicia las llaves en 1
    orden = f"TRUNCATE TABLE {', '.join(TABLAS_BODEGA)} RESTART IDENTITY CASCADE"
    # Abre una transaccion que guarda los cambios al terminar
    with conexion_bodega.begin() as transaccion:
        # Ejecuta la orden de vaciado
        transaccion.execute(text(orden))
    # Avisa que la bodega quedo vacia
    print("   Bodega vaciada (lista para una carga completa).")


# Guarda un DataFrame en una tabla de la bodega
def cargar_tabla(tabla, nombre_tabla, conexion_bodega):
    # append agrega las filas; las llaves subrogadas las pone PostgreSQL (SERIAL)
    tabla.to_sql(nombre_tabla, conexion_bodega, if_exists="append", index=False,
                 # (continuacion) se envian de a 5.000 filas
                 chunksize=5000)
    # Muestra cuantas filas se cargaron
    print(f"   Cargada {nombre_tabla}: {len(tabla)} filas")
