-- Consultas sobre la base operacional AdventureWorks2025 (SQL Server), origen del ETL.
-- Cada consulta empieza con "-- @nombre"; el informe lee su resultado por ese nombre.

-- @oltp_ventas
SELECT CASE WHEN h.OnlineOrderFlag = 1 THEN 'internet' ELSE 'revendedor' END AS canal,
       COUNT(*) AS lineas,
       COUNT(DISTINCT h.SalesOrderID) AS pedidos,
       SUM(d.LineTotal) AS ventas,
       MIN(h.OrderDate) AS desde,
       MAX(h.OrderDate) AS hasta
FROM Sales.SalesOrderDetail d
JOIN Sales.SalesOrderHeader h ON h.SalesOrderID = d.SalesOrderID
GROUP BY h.OnlineOrderFlag
ORDER BY canal;

-- @oltp_encabezados
SELECT CASE WHEN OnlineOrderFlag = 1 THEN 'internet' ELSE 'revendedor' END AS canal,
       COUNT(*) AS pedidos,
       SUM(SubTotal) AS subtotal,
       SUM(TaxAmt) AS impuesto,
       SUM(Freight) AS flete
FROM Sales.SalesOrderHeader
GROUP BY OnlineOrderFlag
ORDER BY canal;

-- @oltp_filas_origen
SELECT 'Production.Product' AS tabla, COUNT(*) AS filas FROM Production.Product
UNION ALL SELECT 'Sales.Customer (personas sin tienda)', COUNT(*) FROM Sales.Customer
          WHERE PersonID IS NOT NULL AND StoreID IS NULL
UNION ALL SELECT 'Sales.Store', COUNT(*) FROM Sales.Store
UNION ALL SELECT 'HumanResources.Employee', COUNT(*) FROM HumanResources.Employee
UNION ALL SELECT 'Sales.SalesPerson', COUNT(*) FROM Sales.SalesPerson
UNION ALL SELECT 'Sales.SalesTerritory', COUNT(*) FROM Sales.SalesTerritory
UNION ALL SELECT 'Sales.SpecialOffer', COUNT(*) FROM Sales.SpecialOffer
UNION ALL SELECT 'Sales.Currency', COUNT(*) FROM Sales.Currency;

-- @oltp_lineas_sin_costo_historico
-- Líneas de pedido sin un costo en ProductCostHistory vigente en la fecha del pedido
SELECT COUNT(*) AS lineas
FROM Sales.SalesOrderDetail d
JOIN Sales.SalesOrderHeader h ON h.SalesOrderID = d.SalesOrderID
WHERE NOT EXISTS (
  SELECT 1 FROM Production.ProductCostHistory c
  WHERE c.ProductID = d.ProductID
    AND h.OrderDate >= c.StartDate
    AND (c.EndDate IS NULL OR h.OrderDate <= c.EndDate));

-- @oltp_pedidos_sin_tasa
-- Pedidos sin tasa de cambio (el ETL los deja en dólares, USD)
SELECT CASE WHEN OnlineOrderFlag = 1 THEN 'internet' ELSE 'revendedor' END AS canal,
       SUM(CASE WHEN CurrencyRateID IS NULL THEN 1 ELSE 0 END) AS sin_tasa,
       COUNT(*) AS pedidos
FROM Sales.SalesOrderHeader
GROUP BY OnlineOrderFlag
ORDER BY canal;

-- @oltp_revendedor_sin_vendedor
SELECT COUNT(*) AS pedidos
FROM Sales.SalesOrderHeader
WHERE OnlineOrderFlag = 0 AND SalesPersonID IS NULL;

-- @oltp_revendedor_no_dw
-- Pedidos de revendedores de la OLTP cuyo número no aparece en FactResellerSales de AdventureWorksDW2025
SELECT COUNT(DISTINCT h.SalesOrderID) AS pedidos,
       COUNT(*) AS lineas,
       SUM(d.LineTotal) AS ventas
FROM Sales.SalesOrderHeader h
JOIN Sales.SalesOrderDetail d ON d.SalesOrderID = h.SalesOrderID
WHERE h.OnlineOrderFlag = 0
  AND NOT EXISTS (SELECT 1 FROM AdventureWorksDW2025.dbo.FactResellerSales f
                  WHERE f.SalesOrderNumber = h.SalesOrderNumber);

-- @oltp_internet_no_dw
SELECT COUNT(DISTINCT h.SalesOrderID) AS pedidos, COUNT(*) AS lineas
FROM Sales.SalesOrderHeader h
JOIN Sales.SalesOrderDetail d ON d.SalesOrderID = h.SalesOrderID
WHERE h.OnlineOrderFlag = 1
  AND NOT EXISTS (SELECT 1 FROM AdventureWorksDW2025.dbo.FactInternetSales f
                  WHERE f.SalesOrderNumber = h.SalesOrderNumber);
