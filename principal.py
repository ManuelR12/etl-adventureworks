# principal.py : ejecuta el ETL completo, en orden
# Uso: python principal.py            (carga solo si hay pedidos nuevos)
#      python principal.py --forzar   (vacia la bodega y carga todo de nuevo)
import sys
from etl import conexion, extraer, transformar, cargar, utilidades


def ejecutar_etl():
    print("=== INICIO DEL ETL ===")
    # 1. Configuracion, conexiones y tablas
    config = conexion.leer_configuracion()
    origen = conexion.crear_conexion(config["origen"])
    bodega = conexion.crear_conexion(config["bodega"])
    cargar.crear_tablas_si_no_existen(bodega)

    # 2. Solo se carga si hay pedidos nuevos (o si se fuerza la carga)
    forzar = config["forzar_carga"] or "--forzar" in sys.argv
    if not forzar and not utilidades.hay_datos_nuevos(origen, bodega):
        print("No hay datos nuevos desde la ultima carga. Fin.")
        return
    cargar.vaciar_bodega(bodega)

    # 3. Dimensiones que salen de la base origen
    print("-- Dimensiones --")
    geografia = extraer.extraer_geografia(origen)
    dim_producto = transformar.transformar_productos(extraer.extraer_productos(origen))
    cargar.cargar_tabla(dim_producto, "dim_producto", bodega)
    dim_cliente = transformar.transformar_clientes(extraer.extraer_clientes(origen), geografia)
    cargar.cargar_tabla(dim_cliente, "dim_cliente", bodega)
    dim_revendedor = transformar.transformar_revendedores(
        extraer.extraer_revendedores(origen), geografia)
    cargar.cargar_tabla(dim_revendedor, "dim_revendedor", bodega)
    dim_empleado = transformar.transformar_empleados(extraer.extraer_empleados(origen))
    cargar.cargar_tabla(dim_empleado, "dim_empleado", bodega)
    dim_territorio = transformar.transformar_territorios(extraer.extraer_territorios(origen))
    cargar.cargar_tabla(dim_territorio, "dim_territorio", bodega)
    dim_promocion = transformar.transformar_promociones(extraer.extraer_promociones(origen))
    cargar.cargar_tabla(dim_promocion, "dim_promocion", bodega)
    dim_moneda = transformar.transformar_monedas(extraer.extraer_monedas(origen))
    cargar.cargar_tabla(dim_moneda, "dim_moneda", bodega)

    # 4. Tabla auxiliar: todas las lineas de pedido juntas en trans_venta
    print("-- Lineas de pedido (trans_venta) --")
    ventas = extraer.extraer_ventas(origen)
    total_origen = len(ventas["Sales.SalesOrderDetail"])
    trans_venta = transformar.transformar_trans_venta(ventas)
    cargar.cargar_tabla(trans_venta, "trans_venta", bodega)

    # 5. Dimension fecha con el rango exacto de las ventas
    inicio, fin = transformar.rango_de_fechas(trans_venta)
    dim_fecha = transformar.crear_dim_fecha(inicio, fin)
    cargar.cargar_tabla(dim_fecha, "dim_fecha", bodega)

    # 6. Hechos: las llaves subrogadas se leen de la bodega
    print("-- Hechos --")
    tablas_bodega = extraer.extraer_para_hechos(bodega)
    hecho_internet = transformar.transformar_hecho_internet(tablas_bodega)
    cargar.cargar_tabla(hecho_internet, "hecho_ventas_internet", bodega)
    hecho_revendedor = transformar.transformar_hecho_revendedor(tablas_bodega)
    cargar.cargar_tabla(hecho_revendedor, "hecho_ventas_revendedor", bodega)

    # 7. Verificacion: no se debe perder ninguna venta
    print("-- Verificacion contra el origen --")
    conteo_ok = utilidades.verificar_conteo(total_origen, bodega, "trans_venta")
    if utilidades.verificar_carga(origen, bodega) and conteo_ok:
        print("=== ETL TERMINADO: todas las tablas cargadas y verificadas ===")
    else:
        print("=== ETL TERMINADO CON ALERTAS: revisar los mensajes de arriba ===")


if __name__ == "__main__":
    ejecutar_etl()
