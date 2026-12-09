# utilidades.py : verificaciones y carga incremental
from sqlalchemy import text


def consultar_valor(conexion, consulta):
    # Ejecuta una consulta que devuelve un solo valor
    with conexion.connect() as con:
        return con.execute(text(consulta)).scalar()


def verificar(nombre, valor_origen, valor_bodega, tolerancia=0):
    # Compara un valor del origen con el de la bodega y avisa si no coinciden
    iguales = abs(float(valor_origen) - float(valor_bodega)) <= tolerancia
    estado = "OK    " if iguales else "ALERTA"
    print(f"   {estado} {nombre}: origen={valor_origen:,.2f} bodega={valor_bodega:,.2f}")
    return iguales


def contar_filas(conexion, nombre_tabla):
    # Cuenta las filas de una tabla de la bodega
    return consultar_valor(conexion, f"SELECT COUNT(*) FROM {nombre_tabla}")


def verificar_conteo(filas_origen, conexion_bodega, nombre_tabla):
    # Filas de entrada contra filas de salida: no se debe perder ni duplicar nada
    return verificar(f"{nombre_tabla} filas", filas_origen,
                     contar_filas(conexion_bodega, nombre_tabla))


def verificar_carga(conexion_origen, conexion_bodega):
    # Regla: no se puede perder ninguna venta ni ningun peso
    resultados = []
    for bandera, hecho in [(1, "hecho_ventas_internet"), (0, "hecho_ventas_revendedor")]:
        filtro = f"FROM Sales.SalesOrderHeader h JOIN Sales.SalesOrderDetail d " \
                 f"ON d.SalesOrderID = h.SalesOrderID WHERE h.OnlineOrderFlag = {bandera}"
        lineas_origen = consultar_valor(conexion_origen, f"SELECT COUNT(*) {filtro}")
        monto_origen = consultar_valor(conexion_origen, f"SELECT SUM(d.LineTotal) {filtro}")
        impuesto_origen = consultar_valor(
            conexion_origen, f"SELECT SUM(TaxAmt) FROM Sales.SalesOrderHeader "
                             f"WHERE OnlineOrderFlag = {bandera}")
        lineas_bodega = consultar_valor(conexion_bodega, f"SELECT COUNT(*) FROM {hecho}")
        monto_bodega = consultar_valor(conexion_bodega, f"SELECT SUM(monto_venta) FROM {hecho}")
        impuesto_bodega = consultar_valor(conexion_bodega, f"SELECT SUM(impuesto) FROM {hecho}")
        resultados.append(verificar(f"{hecho} lineas", lineas_origen, lineas_bodega))
        resultados.append(verificar(f"{hecho} monto_venta", monto_origen, monto_bodega, 1))
        resultados.append(verificar(f"{hecho} impuesto", impuesto_origen, impuesto_bodega, 1))
        # Ninguna llave puede quedar vacia (toda venta encontro su pareja en cada dimension)
        columnas = consultar_valor(conexion_bodega, f"""
            SELECT string_agg('COUNT(*) FILTER (WHERE ' || column_name || ' IS NULL)', ' + ')
            FROM information_schema.columns
            WHERE table_name = '{hecho}' AND column_name LIKE 'key_%'
              AND column_name <> 'key_{hecho}'""")
        vacias = consultar_valor(conexion_bodega, f"SELECT {columnas} FROM {hecho}")
        resultados.append(verificar(f"{hecho} llaves vacias", 0, vacias))
    return all(resultados)


def hay_datos_nuevos(conexion_origen, conexion_bodega):
    # Pedido mas reciente en el origen
    ultimo_origen = consultar_valor(
        conexion_origen, "SELECT CAST(MAX(OrderDate) AS DATE) FROM Sales.SalesOrderHeader")
    # Pedido mas reciente ya cargado en la bodega (si la bodega esta vacia, None)
    ultimo_bodega = consultar_valor(conexion_bodega, """
        SELECT MAX(f.fecha) FROM (
            SELECT key_fecha_pedido FROM hecho_ventas_internet
            UNION ALL SELECT key_fecha_pedido FROM hecho_ventas_revendedor) h
        JOIN dim_fecha f ON f.key_dim_fecha = h.key_fecha_pedido""")
    print(f"   Ultimo pedido en el origen: {ultimo_origen} | en la bodega: {ultimo_bodega}")
    return ultimo_bodega is None or ultimo_origen > ultimo_bodega
