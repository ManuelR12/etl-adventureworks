-- Consultas sobre la bodega bodega_adventure (PostgreSQL), cargada por el ETL.
-- Cada consulta empieza con "-- @nombre"; el informe lee su resultado por ese nombre.

-- @filas_tablas
SELECT 'hecho_ventas_internet' AS tabla, COUNT(*) AS filas FROM hecho_ventas_internet
UNION ALL SELECT 'hecho_ventas_revendedor', COUNT(*) FROM hecho_ventas_revendedor
UNION ALL SELECT 'dim_fecha', COUNT(*) FROM dim_fecha
UNION ALL SELECT 'dim_producto', COUNT(*) FROM dim_producto
UNION ALL SELECT 'dim_cliente', COUNT(*) FROM dim_cliente
UNION ALL SELECT 'dim_revendedor', COUNT(*) FROM dim_revendedor
UNION ALL SELECT 'dim_empleado', COUNT(*) FROM dim_empleado
UNION ALL SELECT 'dim_territorio', COUNT(*) FROM dim_territorio
UNION ALL SELECT 'dim_promocion', COUNT(*) FROM dim_promocion
UNION ALL SELECT 'dim_moneda', COUNT(*) FROM dim_moneda;

-- @internet
SELECT COUNT(*) AS lineas,
       COUNT(DISTINCT numero_pedido) AS pedidos,
       COUNT(DISTINCT key_dim_cliente) AS clientes,
       COUNT(DISTINCT key_dim_producto) AS productos,
       COUNT(DISTINCT key_dim_moneda) AS monedas,
       COUNT(DISTINCT key_dim_territorio) AS territorios,
       COUNT(DISTINCT key_dim_promocion) AS promociones,
       SUM(cantidad) AS unidades,
       SUM(monto_venta) AS ventas,
       SUM(costo_total_producto) AS costo,
       SUM(impuesto) AS impuesto,
       SUM(flete) AS flete,
       SUM(monto_descuento) AS descuento
FROM hecho_ventas_internet;

-- @revendedor
SELECT COUNT(*) AS lineas,
       COUNT(DISTINCT numero_pedido) AS pedidos,
       COUNT(DISTINCT key_dim_revendedor) AS revendedores,
       COUNT(DISTINCT key_dim_empleado) AS vendedores,
       COUNT(DISTINCT key_dim_producto) AS productos,
       COUNT(DISTINCT key_dim_moneda) AS monedas,
       COUNT(DISTINCT key_dim_territorio) AS territorios,
       COUNT(DISTINCT key_dim_promocion) AS promociones,
       SUM(cantidad) AS unidades,
       SUM(monto_venta) AS ventas,
       SUM(costo_total_producto) AS costo,
       SUM(impuesto) AS impuesto,
       SUM(flete) AS flete,
       SUM(monto_descuento) AS descuento
FROM hecho_ventas_revendedor;

-- @rango_pedidos
SELECT 'internet' AS canal, MIN(f.fecha) AS desde, MAX(f.fecha) AS hasta
FROM hecho_ventas_internet h JOIN dim_fecha f ON f.key_dim_fecha = h.key_fecha_pedido
UNION ALL
SELECT 'revendedor', MIN(f.fecha), MAX(f.fecha)
FROM hecho_ventas_revendedor h JOIN dim_fecha f ON f.key_dim_fecha = h.key_fecha_pedido;

-- @llaves_vacias
SELECT 'internet' AS canal,
       SUM(CASE WHEN key_dim_producto IS NULL OR key_fecha_pedido IS NULL OR key_fecha_vencimiento IS NULL
                  OR key_fecha_envio IS NULL OR key_dim_cliente IS NULL OR key_dim_promocion IS NULL
                  OR key_dim_moneda IS NULL OR key_dim_territorio IS NULL THEN 1 ELSE 0 END) AS lineas_con_llave_vacia
FROM hecho_ventas_internet
UNION ALL
SELECT 'revendedor',
       SUM(CASE WHEN key_dim_producto IS NULL OR key_fecha_pedido IS NULL OR key_fecha_vencimiento IS NULL
                  OR key_fecha_envio IS NULL OR key_dim_revendedor IS NULL OR key_dim_empleado IS NULL
                  OR key_dim_promocion IS NULL OR key_dim_moneda IS NULL OR key_dim_territorio IS NULL
                THEN 1 ELSE 0 END)
FROM hecho_ventas_revendedor;

-- @lineas_repetidas
SELECT 'internet' AS canal, COUNT(*) AS repetidas FROM (
  SELECT numero_pedido, numero_linea FROM hecho_ventas_internet
  GROUP BY numero_pedido, numero_linea HAVING COUNT(*) > 1) x
UNION ALL
SELECT 'revendedor', COUNT(*) FROM (
  SELECT numero_pedido, numero_linea FROM hecho_ventas_revendedor
  GROUP BY numero_pedido, numero_linea HAVING COUNT(*) > 1) x;

-- @calendario
SELECT COUNT(*) AS dias, MIN(fecha) AS desde, MAX(fecha) AS hasta,
       SUM(CASE WHEN es_festivo THEN 1 ELSE 0 END) AS festivos,
       SUM(CASE WHEN es_fin_semana THEN 1 ELSE 0 END) AS fines_de_semana
FROM dim_fecha;

-- @fecha_carga
SELECT MIN(fecha_carga) AS desde, MAX(fecha_carga) AS hasta FROM (
  SELECT fecha_carga FROM hecho_ventas_internet UNION ALL
  SELECT fecha_carga FROM hecho_ventas_revendedor UNION ALL
  SELECT fecha_carga FROM dim_fecha UNION ALL SELECT fecha_carga FROM dim_producto UNION ALL
  SELECT fecha_carga FROM dim_cliente UNION ALL SELECT fecha_carga FROM dim_revendedor UNION ALL
  SELECT fecha_carga FROM dim_empleado UNION ALL SELECT fecha_carga FROM dim_territorio UNION ALL
  SELECT fecha_carga FROM dim_promocion UNION ALL SELECT fecha_carga FROM dim_moneda) x;

-- @empleados
SELECT COUNT(*) AS empleados,
       SUM(CASE WHEN es_vendedor THEN 1 ELSE 0 END) AS vendedores
FROM dim_empleado;

-- @categorias
SELECT categoria, COUNT(*) AS productos FROM dim_producto GROUP BY categoria ORDER BY categoria;

-- @grupos_territorio
SELECT grupo, COUNT(*) AS territorios FROM dim_territorio GROUP BY grupo ORDER BY grupo;

-- @monedas_usadas
SELECT 'internet' AS canal, m.codigo_moneda, COUNT(*) AS lineas
FROM hecho_ventas_internet h JOIN dim_moneda m ON m.key_dim_moneda = h.key_dim_moneda
GROUP BY m.codigo_moneda
UNION ALL
SELECT 'revendedor', m.codigo_moneda, COUNT(*)
FROM hecho_ventas_revendedor h JOIN dim_moneda m ON m.key_dim_moneda = h.key_dim_moneda
GROUP BY m.codigo_moneda
ORDER BY 1, 2;

-- @ventas_por_anio
SELECT f.anio AS "Año",
       SUM(CASE WHEN x.canal = 'I' THEN x.monto_venta ELSE 0 END) AS internet,
       SUM(CASE WHEN x.canal = 'R' THEN x.monto_venta ELSE 0 END) AS revendedores
FROM (SELECT 'I' AS canal, key_fecha_pedido, monto_venta FROM hecho_ventas_internet
      UNION ALL
      SELECT 'R', key_fecha_pedido, monto_venta FROM hecho_ventas_revendedor) x
JOIN dim_fecha f ON f.key_dim_fecha = x.key_fecha_pedido
GROUP BY f.anio
ORDER BY f.anio;

-- @ventas_por_categoria
SELECT p.categoria,
       SUM(CASE WHEN x.canal = 'I' THEN x.monto_venta ELSE 0 END) AS internet,
       SUM(CASE WHEN x.canal = 'R' THEN x.monto_venta ELSE 0 END) AS revendedores
FROM (SELECT 'I' AS canal, key_dim_producto, monto_venta FROM hecho_ventas_internet
      UNION ALL
      SELECT 'R', key_dim_producto, monto_venta FROM hecho_ventas_revendedor) x
JOIN dim_producto p ON p.key_dim_producto = x.key_dim_producto
GROUP BY p.categoria
ORDER BY revendedores DESC;
