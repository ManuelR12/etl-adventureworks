-- Consultas sobre AdventureWorksDW2025 (SQL Server), la bodega de Microsoft descrita en la Entrega 2.
-- Solo se usa para comparar con la bodega que carga el ETL.

-- @dw_ventas
SELECT 'internet' AS canal, COUNT(*) AS lineas, COUNT(DISTINCT SalesOrderNumber) AS pedidos,
       SUM(SalesAmount) AS ventas, SUM(TaxAmt) AS impuesto, SUM(Freight) AS flete,
       MIN(OrderDate) AS desde, MAX(OrderDate) AS hasta
FROM FactInternetSales
UNION ALL
SELECT 'revendedor', COUNT(*), COUNT(DISTINCT SalesOrderNumber),
       SUM(SalesAmount), SUM(TaxAmt), SUM(Freight), MIN(OrderDate), MAX(OrderDate)
FROM FactResellerSales;

-- @dw_impuesto_flete
-- Proporción del impuesto y del flete sobre el valor de la venta, por línea
SELECT 'internet' AS canal,
       MIN(TaxAmt / SalesAmount) AS impuesto_min, MAX(TaxAmt / SalesAmount) AS impuesto_max,
       MIN(Freight / SalesAmount) AS flete_min, MAX(Freight / SalesAmount) AS flete_max
FROM FactInternetSales WHERE SalesAmount > 0
UNION ALL
SELECT 'revendedor', MIN(TaxAmt / SalesAmount), MAX(TaxAmt / SalesAmount),
       MIN(Freight / SalesAmount), MAX(Freight / SalesAmount)
FROM FactResellerSales WHERE SalesAmount > 0;
