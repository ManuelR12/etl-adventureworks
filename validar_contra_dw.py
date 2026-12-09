# validar_contra_dw.py : compara la bodega construida por el ETL (PostgreSQL)
# con la bodega de Microsoft AdventureWorksDW2025 (SQL Server).
# Uso: python validar_contra_dw.py
import pandas as pd
from etl import conexion

config = conexion.leer_configuracion()
bodega = conexion.crear_conexion(config["bodega"])
dw = conexion.crear_conexion(config["validacion"])

# Para cada hecho: consulta en nuestra bodega y en la de Microsoft, con los mismos nombres
CONSULTAS = {
    "Ventas por Internet": (
        """SELECT h.numero_pedido, h.numero_linea, p.categoria, t.region,
                  c.numero_cuenta AS cliente, h.cantidad, h.monto_venta, h.impuesto, h.flete,
                  h.costo_total_producto, h.monto_descuento
           FROM hecho_ventas_internet h
           JOIN dim_producto p ON p.key_dim_producto = h.key_dim_producto
           JOIN dim_territorio t ON t.key_dim_territorio = h.key_dim_territorio
           JOIN dim_cliente c ON c.key_dim_cliente = h.key_dim_cliente""",
        """SELECT f.SalesOrderNumber AS numero_pedido, f.SalesOrderLineNumber AS numero_linea,
                  pc.EnglishProductCategoryName AS categoria, t.SalesTerritoryRegion AS region,
                  c.CustomerAlternateKey AS cliente, f.OrderQuantity AS cantidad,
                  f.SalesAmount AS monto_venta, f.TaxAmt AS impuesto, f.Freight AS flete,
                  f.TotalProductCost AS costo_total_producto,
                  f.DiscountAmount AS monto_descuento
           FROM FactInternetSales f
           JOIN DimProduct p ON p.ProductKey = f.ProductKey
           JOIN DimProductSubcategory ps ON ps.ProductSubcategoryKey = p.ProductSubcategoryKey
           JOIN DimProductCategory pc ON pc.ProductCategoryKey = ps.ProductCategoryKey
           JOIN DimSalesTerritory t ON t.SalesTerritoryKey = f.SalesTerritoryKey
           JOIN DimCustomer c ON c.CustomerKey = f.CustomerKey"""),
    "Ventas a revendedores": (
        """SELECT h.numero_pedido, h.numero_linea, p.categoria, t.region,
                  r.nombre AS cliente, h.cantidad, h.monto_venta, h.impuesto, h.flete,
                  h.costo_total_producto, h.monto_descuento
           FROM hecho_ventas_revendedor h
           JOIN dim_producto p ON p.key_dim_producto = h.key_dim_producto
           JOIN dim_territorio t ON t.key_dim_territorio = h.key_dim_territorio
           JOIN dim_revendedor r ON r.key_dim_revendedor = h.key_dim_revendedor""",
        """SELECT f.SalesOrderNumber AS numero_pedido, f.SalesOrderLineNumber AS numero_linea,
                  pc.EnglishProductCategoryName AS categoria, t.SalesTerritoryRegion AS region,
                  r.ResellerName AS cliente, f.OrderQuantity AS cantidad,
                  f.SalesAmount AS monto_venta, f.TaxAmt AS impuesto, f.Freight AS flete,
                  f.TotalProductCost AS costo_total_producto,
                  f.DiscountAmount AS monto_descuento
           FROM FactResellerSales f
           JOIN DimProduct p ON p.ProductKey = f.ProductKey
           JOIN DimProductSubcategory ps ON ps.ProductSubcategoryKey = p.ProductSubcategoryKey
           JOIN DimProductCategory pc ON pc.ProductCategoryKey = ps.ProductCategoryKey
           JOIN DimSalesTerritory t ON t.SalesTerritoryKey = f.SalesTerritoryKey
           JOIN DimReseller r ON r.ResellerKey = f.ResellerKey"""),
}
MEDIDAS = ["cantidad", "monto_venta", "impuesto", "flete", "costo_total_producto",
           "monto_descuento"]


def comparar(titulo, nuestra, microsoft):
    print(f"\n===== {titulo} =====")
    # 1. Totales generales
    resumen = pd.DataFrame({
        "Nuestra bodega": [len(nuestra), nuestra["numero_pedido"].nunique()]
                          + [nuestra[m].sum() for m in MEDIDAS],
        "AdventureWorksDW": [len(microsoft), microsoft["numero_pedido"].nunique()]
                            + [microsoft[m].sum() for m in MEDIDAS],
    }, index=["lineas", "pedidos"] + MEDIDAS)
    resumen["Diferencia"] = resumen["Nuestra bodega"] - resumen["AdventureWorksDW"]
    print(resumen.round(2).to_string())

    # 2. Linea por linea: se unen por numero de pedido y numero de linea
    llave = ["numero_pedido", "numero_linea"]
    unidas = nuestra.merge(microsoft, on=llave, how="outer", suffixes=("", "_dw"),
                           indicator=True)
    solo_nuestra = unidas[unidas["_merge"] == "left_only"]
    solo_dw = unidas[unidas["_merge"] == "right_only"]
    ambas = unidas[unidas["_merge"] == "both"]
    print(f"\nLineas en las dos bodegas: {len(ambas)}")
    print(f"Lineas solo en nuestra bodega: {len(solo_nuestra)} "
          f"(de {solo_nuestra['numero_pedido'].nunique()} pedidos, "
          f"monto {solo_nuestra['monto_venta'].sum():,.2f})")
    print(f"Lineas solo en AdventureWorksDW: {len(solo_dw)}")
    # En las lineas comunes, cuantas tienen algun valor distinto
    for columna in ["categoria", "region", "cliente"]:
        distintas = (ambas[columna] != ambas[columna + "_dw"]).sum()
        print(f"   {columna}: {distintas} lineas con valor distinto")
    for medida in MEDIDAS:
        distintas = ((ambas[medida] - ambas[medida + "_dw"]).abs() > 0.01).sum()
        print(f"   {medida}: {distintas} lineas con diferencia mayor a 0,01")
    return solo_nuestra


for titulo, (sql_nuestra, sql_dw) in CONSULTAS.items():
    nuestra = pd.read_sql_query(sql_nuestra, bodega)
    microsoft = pd.read_sql_query(sql_dw, dw)
    sobrantes = comparar(titulo, nuestra, microsoft)
    if len(sobrantes):
        print("   Pedidos que AdventureWorksDW no tiene completos:",
              ", ".join(sorted(sobrantes["numero_pedido"].unique())))
