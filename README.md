# ETL y visualización – Adventure Works

Proyecto del curso Introducción a la Ciencia de Datos (Universidad del Valle, 2026).

Un ETL en Python lee la base operacional **AdventureWorks2025** (SQL Server) y construye una bodega de datos en **PostgreSQL** con dos data marts:

- **Ventas por Internet** (`hecho_ventas_internet`)
- **Ventas a revendedores** (`hecho_ventas_revendedor`)

Los resultados se ven en un reporte de **Power BI**, que es el módulo de visualización de la entrega, y también en un tablero de **Streamlit**.

## Qué se necesita

- Python 3.12 o más reciente
- SQL Server con la base `AdventureWorks2025` restaurada
- PostgreSQL con una base vacía llamada `bodega_adventure` (el ETL crea las tablas)
- ODBC Driver 17 (o 18) for SQL Server
- Power BI Desktop, solo para abrir el reporte

## Cómo se corre

1. Instale las librerías:
   ```
   pip install -r requisitos.txt
   ```
2. Copie `configuracion.ejemplo.yml` con el nombre `configuracion.yml` y escriba sus servidores, usuarios y contraseñas. Ese archivo no se sube al repositorio.
3. Corra el ETL:
   ```
   python principal.py              # carga solo si hay pedidos nuevos en el origen
   python principal.py --forzar     # vacía la bodega y carga todo de nuevo
   ```
   Al final, el ETL compara la bodega con el origen: líneas, monto de venta, impuesto y llaves vacías. Todo debe salir `OK`.
4. Para comparar con la bodega de Microsoft (opcional, necesita `AdventureWorksDW2025`):
   ```
   python validar_contra_dw.py
   ```
5. Para ver los datos:
   - **Power BI:** abra `powerbi/AdventureWorks_Ventas.pbix` en Power BI Desktop y pulse *Actualizar*. La primera vez pide el usuario y la contraseña de PostgreSQL.
   - **Streamlit:** ejecute `streamlit run visualizacion/app.py` y abra http://localhost:8501, o haga doble clic en `Abrir tablero de ventas.vbs`.

## Estructura

```
├── configuracion.ejemplo.yml   plantilla de las conexiones
├── requisitos.txt              librerías
├── crear_tablas.sql            tablas de la bodega (8 dimensiones, trans_venta y 2 hechos)
├── principal.py                ejecuta el ETL en orden
├── validar_contra_dw.py        compara con AdventureWorksDW2025
├── etl/
│   ├── conexion.py             lee la configuración y conecta a las bases
│   ├── extraer.py              E: lee las tablas del origen
│   ├── transformar.py          T: dimensiones, trans_venta y los dos hechos
│   ├── cargar.py               L: crea, vacía y llena la bodega
│   └── utilidades.py           verificación y detección de datos nuevos
├── visualizacion/app.py        tablero de Streamlit
└── powerbi/                    reporte de Power BI (.pbix y proyecto .pbip)
```

## Modelo de la bodega

**Grano:** una fila de cada hecho es una línea de un pedido de venta.

| Tabla | Filas | Una fila es… |
|---|---|---|
| `hecho_ventas_internet` | 60.398 | una línea de un pedido por Internet |
| `hecho_ventas_revendedor` | 60.919 | una línea de un pedido de un revendedor |
| `trans_venta` (auxiliar) | 121.317 | una línea de pedido de cualquiera de los dos canales, con los códigos del origen; los hechos se arman a partir de ella |
| `dim_fecha` | 1.139 | un día (rol: pedido, vencimiento y envío) |
| `dim_producto` | 504 | un producto, con subcategoría y categoría |
| `dim_cliente` | 18.484 | una persona que compra por Internet |
| `dim_revendedor` | 701 | una tienda |
| `dim_empleado` | 290 | un empleado (17 son vendedores) |
| `dim_territorio` | 10 | un territorio de ventas |
| `dim_promocion` | 16 | una oferta especial |
| `dim_moneda` | 105 | una moneda |

**Medidas** (en los dos hechos): `cantidad`, `precio_unitario`, `monto_extendido`, `porcentaje_descuento`, `monto_descuento`, `costo_estandar_producto`, `costo_total_producto`, `monto_venta`, `impuesto` y `flete`.
