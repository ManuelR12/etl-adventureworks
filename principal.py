# principal.py : ejecuta el ETL completo, en orden
# Uso: python principal.py            (carga solo si hay pedidos nuevos)
#      python principal.py --forzar   (vacia la bodega y carga todo de nuevo)
# sys permite leer lo que se escribe despues de "python principal.py"
import sys
# Nuestras propias piezas del paquete etl
from etl import conexion, extraer, transformar, cargar, utilidades


# Funcion principal que hace todo el proceso
def ejecutar_etl():
    # Mensaje de inicio
    print("=== INICIO DEL ETL ===")
    # ---------- 1. Configuracion, conexiones y tablas ----------
    # Leemos el archivo configuracion.yml
    config = conexion.leer_configuracion()
    # Conexion a la base origen (AdventureWorks2025 en SQL Server)
    origen = conexion.crear_conexion(config["origen"])
    # Conexion a la bodega (bodega_adventure en PostgreSQL)
    bodega = conexion.crear_conexion(config["bodega"])
    # Si la bodega esta vacia, creamos sus tablas con crear_tablas.sql
    cargar.crear_tablas_si_no_existen(bodega)

    # ---------- 2. Solo se carga si hay pedidos nuevos (o si se fuerza) ----------
    # Se fuerza la carga desde la configuracion o con --forzar
    forzar = config["forzar_carga"] or "--forzar" in sys.argv
    # Si no se fuerza y no hay pedidos nuevos, terminamos
    if not forzar and not utilidades.hay_datos_nuevos(origen, bodega):
        # Avisamos que no hay nada nuevo
        print("No hay datos nuevos desde la ultima carga. Fin.")
        # Salimos sin hacer nada mas
        return
    # Vaciamos la bodega para hacer una carga completa y limpia
    cargar.vaciar_bodega(bodega)

    # ---------- 3. Dimensiones que salen de la base origen ----------
    # Mensaje de la etapa
    print("-- Dimensiones --")
    # Direcciones, estados y paises (los usan cliente y revendedor)
    geografia = extraer.extraer_geografia(origen)
    # Producto: extraer y transformar
    dim_producto = transformar.transformar_productos(extraer.extraer_productos(origen))
    # Guardamos dim_producto en la bodega
    cargar.cargar_tabla(dim_producto, "dim_producto", bodega)
    # Cliente: extraer y transformar
    dim_cliente = transformar.transformar_clientes(extraer.extraer_clientes(origen), geografia)
    # Guardamos dim_cliente en la bodega
    cargar.cargar_tabla(dim_cliente, "dim_cliente", bodega)
    # Revendedor: extraer y transformar
    dim_revendedor = transformar.transformar_revendedores(
        # (continuacion) tiendas del origen y su geografia
        extraer.extraer_revendedores(origen), geografia)
    # Guardamos dim_revendedor en la bodega
    cargar.cargar_tabla(dim_revendedor, "dim_revendedor", bodega)
    # Empleado: extraer y transformar
    dim_empleado = transformar.transformar_empleados(extraer.extraer_empleados(origen))
    # Guardamos dim_empleado en la bodega
    cargar.cargar_tabla(dim_empleado, "dim_empleado", bodega)
    # Territorio: extraer y transformar
    dim_territorio = transformar.transformar_territorios(extraer.extraer_territorios(origen))
    # Guardamos dim_territorio en la bodega
    cargar.cargar_tabla(dim_territorio, "dim_territorio", bodega)
    # Promocion: extraer y transformar
    dim_promocion = transformar.transformar_promociones(extraer.extraer_promociones(origen))
    # Guardamos dim_promocion en la bodega
    cargar.cargar_tabla(dim_promocion, "dim_promocion", bodega)
    # Moneda: extraer y transformar
    dim_moneda = transformar.transformar_monedas(extraer.extraer_monedas(origen))
    # Guardamos dim_moneda en la bodega
    cargar.cargar_tabla(dim_moneda, "dim_moneda", bodega)

    # ---------- 4. Tabla auxiliar: todas las lineas de pedido en trans_venta ----------
    # Mensaje de la etapa
    print("-- Lineas de pedido (trans_venta) --")
    # Extraemos encabezado, detalle y las tablas que traducen codigos
    ventas = extraer.extraer_ventas(origen)
    # Contamos cuantas lineas de pedido hay en el origen
    total_origen = len(ventas["Sales.SalesOrderDetail"])
    # Unimos encabezado y detalle en una sola tabla
    trans_venta = transformar.transformar_trans_venta(ventas)
    # Guardamos trans_venta en la bodega
    cargar.cargar_tabla(trans_venta, "trans_venta", bodega)

    # ---------- 5. Dimension fecha con el rango exacto de las ventas ----------
    # Calculamos desde que dia hasta que dia hay ventas
    inicio, fin = transformar.rango_de_fechas(trans_venta)
    # Creamos un registro por cada dia de ese rango
    dim_fecha = transformar.crear_dim_fecha(inicio, fin)
    # Guardamos dim_fecha en la bodega
    cargar.cargar_tabla(dim_fecha, "dim_fecha", bodega)

    # ---------- 6. Hechos: las llaves subrogadas se leen de la bodega ----------
    # Mensaje de la etapa
    print("-- Hechos --")
    # Leemos DE LA BODEGA trans_venta y las dimensiones (con sus llaves)
    tablas_bodega = extraer.extraer_para_hechos(bodega)
    # Construimos el hecho de ventas por Internet
    hecho_internet = transformar.transformar_hecho_internet(tablas_bodega)
    # Guardamos el hecho de Internet en la bodega
    cargar.cargar_tabla(hecho_internet, "hecho_ventas_internet", bodega)
    # Construimos el hecho de ventas a revendedores
    hecho_revendedor = transformar.transformar_hecho_revendedor(tablas_bodega)
    # Guardamos el hecho de revendedores en la bodega
    cargar.cargar_tabla(hecho_revendedor, "hecho_ventas_revendedor", bodega)

    # ---------- 7. Verificacion: no se debe perder ninguna venta ----------
    # Mensaje de la etapa
    print("-- Verificacion contra el origen --")
    # Lineas del origen contra filas de trans_venta
    conteo_ok = utilidades.verificar_conteo(total_origen, bodega, "trans_venta")
    # Lineas, dinero, impuesto y llaves de cada hecho contra el origen
    if utilidades.verificar_carga(origen, bodega) and conteo_ok:
        # Mensaje final si todo cuadra
        print("=== ETL TERMINADO: todas las tablas cargadas y verificadas ===")
    # Si algo no cuadra, se avisa
    else:
        # Mensaje final con alertas
        print("=== ETL TERMINADO CON ALERTAS: revisar los mensajes de arriba ===")


# Esta linea hace que el ETL corra solo cuando ejecutamos: python principal.py
if __name__ == "__main__":
    # Llamamos a la funcion principal
    ejecutar_etl()
