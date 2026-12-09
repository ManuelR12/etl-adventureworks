# utilidades.py : verificaciones y carga incremental
# text arma consultas SQL
from sqlalchemy import text


# Ejecuta una consulta que devuelve un solo valor
def consultar_valor(conexion, consulta):
    # Abre una conexion de solo lectura
    with conexion.connect() as con:
        # .scalar() devuelve directamente el valor (no la fila)
        return con.execute(text(consulta)).scalar()


# Compara un valor del origen con el de la bodega y avisa si no coinciden
def verificar(nombre, valor_origen, valor_bodega, tolerancia=0):
    # Son iguales si la diferencia no pasa la tolerancia
    iguales = abs(float(valor_origen) - float(valor_bodega)) <= tolerancia
    # OK si coinciden; ALERTA si no
    estado = "OK    " if iguales else "ALERTA"
    # Muestra los dos valores
    print(f"   {estado} {nombre}: origen={valor_origen:,.2f} bodega={valor_bodega:,.2f}")
    # Devuelve True si coinciden
    return iguales


# Cuenta las filas de una tabla de la bodega
def contar_filas(conexion, nombre_tabla):
    # COUNT(*) devuelve el numero de filas
    return consultar_valor(conexion, f"SELECT COUNT(*) FROM {nombre_tabla}")


# Filas de entrada contra filas de salida: no se debe perder ni duplicar nada
def verificar_conteo(filas_origen, conexion_bodega, nombre_tabla):
    # Compara las filas del origen con las de la tabla de la bodega
    return verificar(f"{nombre_tabla} filas", filas_origen,
                     # (continuacion) filas que quedaron en la bodega
                     contar_filas(conexion_bodega, nombre_tabla))


# Regla: no se puede perder ninguna venta ni ningun peso
def verificar_carga(conexion_origen, conexion_bodega):
    # Lista con el resultado de cada comprobacion
    resultados = []
    # Internet son los pedidos con OnlineOrderFlag = 1; revendedores, = 0
    for bandera, hecho in [(1, "hecho_ventas_internet"), (0, "hecho_ventas_revendedor")]:
        # Lineas de pedido del canal en el origen
        filtro = (f"FROM Sales.SalesOrderHeader h JOIN Sales.SalesOrderDetail d "
                  # (continuacion) union por pedido y filtro del canal
                  f"ON d.SalesOrderID = h.SalesOrderID WHERE h.OnlineOrderFlag = {bandera}")
        # Numero de lineas en el origen
        lineas_origen = consultar_valor(conexion_origen, f"SELECT COUNT(*) {filtro}")
        # Valor de las ventas en el origen
        monto_origen = consultar_valor(conexion_origen, f"SELECT SUM(d.LineTotal) {filtro}")
        # Impuesto de los pedidos en el origen
        impuesto_origen = consultar_valor(
            # (continuacion) suma de TaxAmt de los pedidos del canal
            conexion_origen, f"SELECT SUM(TaxAmt) FROM Sales.SalesOrderHeader "
                             # (continuacion de la consulta)
                             f"WHERE OnlineOrderFlag = {bandera}")
        # Numero de filas del hecho
        lineas_bodega = consultar_valor(conexion_bodega, f"SELECT COUNT(*) FROM {hecho}")
        # Valor de las ventas en el hecho
        monto_bodega = consultar_valor(conexion_bodega, f"SELECT SUM(monto_venta) FROM {hecho}")
        # Impuesto en el hecho
        impuesto_bodega = consultar_valor(conexion_bodega, f"SELECT SUM(impuesto) FROM {hecho}")
        # Las lineas deben ser exactamente iguales
        resultados.append(verificar(f"{hecho} lineas", lineas_origen, lineas_bodega))
        # El valor de las ventas puede diferir menos de un dolar por redondeo
        resultados.append(verificar(f"{hecho} monto_venta", monto_origen, monto_bodega, 1))
        # El impuesto puede diferir menos de un dolar por redondeo
        resultados.append(verificar(f"{hecho} impuesto", impuesto_origen, impuesto_bodega, 1))
        # Arma una suma que cuenta las llaves vacias de cada columna key_ del hecho
        columnas = consultar_valor(conexion_bodega, f"""
            SELECT string_agg('COUNT(*) FILTER (WHERE ' || column_name || ' IS NULL)', ' + ')
            FROM information_schema.columns
            WHERE table_name = '{hecho}' AND column_name LIKE 'key_%'
              AND column_name <> 'key_{hecho}'""")
        # Ninguna llave puede quedar vacia (toda venta encontro su pareja en cada dimension)
        vacias = consultar_valor(conexion_bodega, f"SELECT {columnas} FROM {hecho}")
        # Debe haber cero llaves vacias
        resultados.append(verificar(f"{hecho} llaves vacias", 0, vacias))
    # Devuelve True solo si todas las comprobaciones salieron bien
    return all(resultados)


# Revisa si en el origen hay pedidos mas nuevos que los de la bodega
def hay_datos_nuevos(conexion_origen, conexion_bodega):
    # Pedido mas reciente en el origen
    ultimo_origen = consultar_valor(
        # (continuacion) fecha maxima de pedido en SQL Server
        conexion_origen, "SELECT CAST(MAX(OrderDate) AS DATE) FROM Sales.SalesOrderHeader")
    # Pedido mas reciente ya cargado en la bodega (si la bodega esta vacia, None)
    ultimo_bodega = consultar_valor(conexion_bodega, """
        SELECT MAX(f.fecha) FROM (
            SELECT key_fecha_pedido FROM hecho_ventas_internet
            UNION ALL SELECT key_fecha_pedido FROM hecho_ventas_revendedor) h
        JOIN dim_fecha f ON f.key_dim_fecha = h.key_fecha_pedido""")
    # Muestra las dos fechas para que se entienda la decision
    print(f"   Ultimo pedido en el origen: {ultimo_origen} | en la bodega: {ultimo_bodega}")
    # Hay datos nuevos si la bodega esta vacia o el origen tiene un pedido posterior
    return ultimo_bodega is None or ultimo_origen > ultimo_bodega
