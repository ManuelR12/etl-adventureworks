# Informe de la Entrega 3 – ETL y visualización

Informe para la sustentación del 9 de diciembre de 2026 (puntos 4 y 5 del enunciado). 15 páginas con portada.

| Archivo | Qué es |
|---|---|
| `informe_entrega3.typ` / `.pdf` | Informe |
| `datos/consultas_bodega.sql` | Consultas a `bodega_adventure` (PostgreSQL) |
| `datos/consultas_oltp.sql` | Consultas a `AdventureWorks2025` (SQL Server), incluidas dos que cruzan con la DW |
| `datos/consultas_dw.sql` | Consultas a `AdventureWorksDW2025`, solo para comparar |
| `datos/ejecutar_consultas.py` | Ejecuta las tres y además compara pedido por pedido la bodega con la OLTP → `datos/resultados.json` |
| `diagrama/generar_diagramas.py` | Estrellas al estilo de las diapositivas; falla si a una caja le falta o le sobra una columna, o si una relación deja filas sin pareja |
| `images/` | Logo, las dos estrellas y las capturas de las 4 páginas de Power BI |

Todas las cifras del informe salen de `resultados.json`. Si alguna comprobación (`#assert`) no se cumple, el `.typ` no compila.

## Pasos para actualizar todo (SQL Server y PostgreSQL encendidos)

```
python informe/datos/ejecutar_consultas.py
python informe/diagrama/generar_diagramas.py
cd informe && typst compile informe_entrega3.typ
```

Las capturas de Power BI (`images/powerbi_*.png`) se tomaron el 7 dic 2026 de la ventana de Power BI Desktop con el `.pbix` ya corregido (filtros completos). Si cambia el reporte hay que volver a tomarlas.
