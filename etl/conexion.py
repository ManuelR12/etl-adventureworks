# conexion.py : lee la configuracion y crea las conexiones a las bases
# Libreria para leer archivos YAML
import yaml
# Path arma rutas de archivos que funcionan en Windows, Linux y Mac
from pathlib import Path
# create_engine crea la conexion; URL arma la direccion por partes
from sqlalchemy import create_engine, URL

# Carpeta del proyecto (la que contiene a la carpeta etl)
CARPETA_PROYECTO = Path(__file__).resolve().parent.parent


def leer_configuracion():
    # Ruta completa de configuracion.yml, sin importar desde donde se ejecute
    ruta_archivo = CARPETA_PROYECTO / "configuracion.yml"
    # El archivo tiene contrasenas, por eso no esta en el repositorio: se copia del ejemplo
    if not ruta_archivo.exists():
        raise SystemExit("Falta configuracion.yml: copie configuracion.ejemplo.yml con ese "
                         "nombre y escriba sus datos de conexion.")
    # Abre el archivo y lo convierte en un diccionario de Python
    with open(ruta_archivo, "r", encoding="utf-8") as archivo:
        configuracion = yaml.safe_load(archivo)
    # Devuelve el diccionario
    return configuracion


def crear_conexion(datos):
    # El origen esta en SQL Server: se usa el conector pyodbc
    if datos["motor"] == "sqlserver":
        direccion = URL.create(
            # Idioma de SQL Server con el conector pyodbc
            drivername="mssql+pyodbc",
            # Usuario de SQL Server
            username=datos["usuario"],
            # Contrasena (como texto)
            password=str(datos["contrasena"]),
            # Servidor e instancia (localhost\SQLEXPRESS)
            host=datos["servidor"],
            # Base de datos
            database=datos["base_datos"],
            # Driver ODBC instalado en Windows
            query={"driver": datos["driver"], "TrustServerCertificate": "yes"},
        )
    # La bodega esta en PostgreSQL: se usa el conector psycopg2
    else:
        direccion = URL.create(
            # Idioma de PostgreSQL con el conector psycopg2
            drivername="postgresql+psycopg2",
            # Usuario de PostgreSQL
            username=datos["usuario"],
            # Contrasena (como texto)
            password=str(datos["contrasena"]),
            # Servidor
            host=datos["servidor"],
            # Puerto
            port=datos["puerto"],
            # Base de datos
            database=datos["base_datos"],
        )
    # Devuelve el engine que pandas usa para leer y escribir
    return create_engine(direccion)
