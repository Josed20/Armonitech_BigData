"""
local_setup.py — Motor local para correr la capa Bronze SIN Databricks.

Reemplaza las piezas exclusivas de Databricks por equivalentes locales:
  - SparkSession local con Delta Lake (catálogo spark_catalog).
  - Shim de `dbutils` (solo dbutils.fs.ls/rm y dbutils.library.restartPython).
  - Rutas locales en vez de Volúmenes de Unity Catalog (/Volumes/...).
  - Base de datos local `proyectobigdata` (tablas Delta gestionadas).

Uso en un notebook/script local:
    from local_setup import spark, dbutils, CATALOG_NAME, SCHEMA_NAME, BRONZE_BASE

Requisitos (instalar una vez en tu entorno Python):
    pip install pyspark==3.5.1 delta-spark==3.2.0 pandas openpyxl requests \
                h5py rasterio geopandas fiona pyproj shapely
Variables de entorno necesarias (ya las configuraste): JAVA_HOME, HADOOP_HOME.
La primera ejecución descarga los JAR de Delta desde Maven (requiere internet).
"""

import os
import shutil
from collections import namedtuple

from pyspark.sql import SparkSession
from delta import configure_spark_with_delta_pip

# =============================================================================
# CONFIGURACIÓN LOCAL  — edita LOCAL_ROOT si mueves el proyecto
# =============================================================================
# Carpeta raíz del proyecto en tu máquina. Puede sobreescribirse con la
# variable de entorno BIGDATA_LOCAL_ROOT.
LOCAL_ROOT = os.environ.get(
    "BIGDATA_LOCAL_ROOT",
    r"C:\Users\marks\Documents\Piero\BigData",
)

# Carpeta con los datos crudos (equivale al Volume /bronze/ de Databricks).
# Debe contener subcarpetas: dem/, sinpad/, y opcionalmente gpm/, modis/.
BRONZE_BASE = os.environ.get(
    "BIGDATA_BRONZE_BASE",
    os.path.join(LOCAL_ROOT, "data_bronze_upload"),
)
# Las celdas de los notebooks construyen rutas como f"{BASE_PATH}dem/",
# por eso BASE_PATH debe terminar en separador.
if not BRONZE_BASE.endswith(("/", "\\")):
    BRONZE_BASE = BRONZE_BASE + os.sep

# Almacén de tablas Delta gestionadas (metastore local de Spark).
WAREHOUSE_DIR = os.environ.get(
    "BIGDATA_WAREHOUSE",
    os.path.join(LOCAL_ROOT, "spark_warehouse"),
)

# Catálogo/Esquema. En local usamos el catálogo incorporado spark_catalog,
# que SÍ admite nombres de 3 niveles: spark_catalog.proyectobigdata.tabla.
CATALOG_NAME = "spark_catalog"
SCHEMA_NAME = "proyectobigdata"


# =============================================================================
# SPARK SESSION LOCAL + DELTA
# =============================================================================
def crear_spark_local():
    builder = (
        SparkSession.builder
        .master("local[*]")
        .appName("ProyectoBigData-Bronze-Local")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
        .config("spark.sql.warehouse.dir", WAREHOUSE_DIR)
        .config("spark.driver.memory", "4g")
        .config("spark.sql.shuffle.partitions", "8")
        # Arrow acelera pandas<->Spark (cae a modo normal si falta pyarrow)
        .config("spark.sql.execution.arrow.pyspark.enabled", "true")
        .config("spark.sql.execution.arrow.pyspark.fallback.enabled", "true")
    )
    # Si los JAR de Delta ya están en el classpath de PySpark (pyspark/jars/),
    # arrancamos sin resolución por red (Maven/Ivy). Útil en máquinas donde la
    # descarga automática falla por SSL/proxy. Si no están, caemos al método
    # estándar que los baja desde Maven la primera vez.
    import glob as _glob
    import pyspark as _pyspark
    _pyspark_jars = os.path.join(os.path.dirname(_pyspark.__file__), "jars")
    _delta_local = _glob.glob(os.path.join(_pyspark_jars, "delta-spark_*.jar"))
    if _delta_local:
        spark = builder.getOrCreate()
    else:
        spark = configure_spark_with_delta_pip(builder).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    spark.sql(f"CREATE DATABASE IF NOT EXISTS {SCHEMA_NAME}")
    _registrar_tablas_delta_existentes(spark)
    return spark


def _registrar_tablas_delta_existentes(spark):
    """Redescubre y registra las tablas Delta ya escritas en el warehouse.

    En local usamos un catálogo en memoria: los DATOS Delta sí persisten en
    disco (`spark_warehouse/<schema>.db/<tabla>/`), pero el REGISTRO de tablas
    se pierde al cerrar la sesión. Sin esto, una sesión nueva (p.ej. NB02 o
    abrir el notebook otro día) vería 0 tablas y habría que re-ingestar/
    re-descargar. Aquí, en cada arranque, volvemos a registrar como
    `<schema>.<tabla>` cada carpeta Delta existente (sin tocar los datos),
    de modo que la data quede disponible sin re-descargar.
    """
    db_dir = os.path.join(WAREHOUSE_DIR, f"{SCHEMA_NAME}.db")
    if not os.path.isdir(db_dir):
        return
    registradas = 0
    for nombre in sorted(os.listdir(db_dir)):
        tdir = os.path.join(db_dir, nombre)
        if os.path.isdir(os.path.join(tdir, "_delta_log")):
            loc = tdir.replace("\\", "/")
            try:
                spark.sql(
                    f"CREATE TABLE IF NOT EXISTS {SCHEMA_NAME}.`{nombre}` "
                    f"USING DELTA LOCATION '{loc}'"
                )
                registradas += 1
            except Exception as e:
                print(f"⚠️ No se pudo registrar {nombre}: {e}")
    if registradas:
        print(f"♻️ Tablas Delta redescubiertas del warehouse: {registradas}")


spark = crear_spark_local()


# =============================================================================
# SHIM DE dbutils  (solo lo que usa la capa Bronze)
# =============================================================================
class _FileInfo:
    """Imita databricks.FileInfo: .path, .name, .size, .isDir()."""

    def __init__(self, path, name, size, isdir):
        self.path = path
        self.name = name
        self.size = size
        self._isdir = isdir

    def isDir(self):
        return self._isdir

    def __repr__(self):
        return f"FileInfo(path={self.path!r}, name={self.name!r}, size={self.size}, isDir={self._isdir})"


class _FS:
    def ls(self, path):
        # Acepta rutas con prefijo dbfs:/ (lo ignora) o rutas locales.
        p = path.replace("dbfs:", "")
        if not os.path.exists(p):
            raise FileNotFoundError(f"No existe la ruta local: {p}")
        items = []
        for name in sorted(os.listdir(p)):
            full = os.path.join(p, name)
            isdir = os.path.isdir(full)
            size = 0 if isdir else os.path.getsize(full)
            # Databricks usa '/' y agrega '/' al final de los directorios.
            norm = full.replace("\\", "/") + ("/" if isdir else "")
            disp = name + ("/" if isdir else "")
            items.append(_FileInfo(norm, disp, size, isdir))
        return items

    def rm(self, path, recurse=False):
        p = path.replace("dbfs:", "")
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        elif os.path.exists(p):
            os.remove(p)
        return True

    def mkdirs(self, path):
        os.makedirs(path.replace("dbfs:", ""), exist_ok=True)
        return True


class _Library:
    def restartPython(self):
        # En local no hay que reiniciar el kernel; no-op.
        print("ℹ️ dbutils.library.restartPython() ignorado en entorno local.")


class _DBUtils:
    def __init__(self):
        self.fs = _FS()
        self.library = _Library()


dbutils = _DBUtils()


# =============================================================================
# HELPERS DE ESCRITURA BRONZE  (portados de NB00 para NB00C/NB00D standalone)
#   - HTTP: sesión requests con reintentos/backoff (APIs intermitentes).
#   - guardar_tabla_delta: escribe un DataFrame pandas como tabla Delta Bronze
#     añadiendo columnas de linaje y registrando la corrida en bronze_ingestion_log.
# =============================================================================
import time as _time
import uuid as _uuid
import requests as _requests
from datetime import datetime as _datetime
from requests.adapters import HTTPAdapter as _HTTPAdapter
try:
    from urllib3.util.retry import Retry as _Retry
except ImportError:  # pragma: no cover
    from requests.packages.urllib3.util.retry import Retry as _Retry

RUN_ID = _datetime.now().strftime("%Y%m%dT%H%M%S") + "_" + _uuid.uuid4().hex[:8]
LOG_TABLE = f"{CATALOG_NAME}.{SCHEMA_NAME}.bronze_ingestion_log"


def crear_sesion_http(reintentos=4, backoff=1.5):
    s = _requests.Session()
    retry = _Retry(
        total=reintentos, backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = _HTTPAdapter(max_retries=retry)
    s.mount("http://", adapter)
    s.mount("https://", adapter)
    return s


HTTP = crear_sesion_http()   # usar HTTP.get(...) en lugar de requests.get(...)


def registrar_ingestion_log(tabla, fuente, filas, estado, segundos, detalle=""):
    """Append-only: registra cada ingesta en bronze_ingestion_log (observabilidad)."""
    try:
        fila = [(RUN_ID, tabla, fuente, int(filas), estado,
                 float(round(segundos, 2)), str(detalle)[:500], _datetime.now())]
        cols = ["run_id", "tabla", "fuente", "filas", "estado",
                "segundos", "detalle", "ts_registro"]
        (spark.createDataFrame(fila, cols)
            .write.format("delta").mode("append")
            .option("mergeSchema", "true")
            .saveAsTable(LOG_TABLE))
    except Exception as e:
        print(f"  ⚠️ No se pudo registrar en ingestion_log: {e}")


def guardar_tabla_delta(df_pandas, nombre_tabla, descripcion="",
                        fuente=None, archivo_origen=None):
    """Escribe un DataFrame pandas como tabla Delta Bronze (crudo + linaje)."""
    t0 = _time.time()
    fqn = f"{CATALOG_NAME}.{SCHEMA_NAME}.{nombre_tabla}"
    fuente = fuente or nombre_tabla.replace("bronze_", "")
    try:
        df = df_pandas.copy()
        df["_ingest_ts"]     = _datetime.now()
        df["_source_system"] = fuente
        df["_source_file"]   = archivo_origen if archivo_origen is not None else fuente
        df["_run_id"]        = RUN_ID
        try:
            df_spark = spark.createDataFrame(df)
        except Exception:
            df_spark = spark.createDataFrame(df.astype(str))
        (df_spark.write.format("delta").mode("overwrite")
            .option("overwriteSchema", "true")
            .saveAsTable(fqn))
        n = spark.table(fqn).count()
        registrar_ingestion_log(nombre_tabla, fuente, n, "OK", _time.time() - t0, descripcion)
        print(f"  ✅ Tabla '{fqn}' creada: {n:,} filas" +
              (f" — {descripcion}" if descripcion else ""))
        return n
    except Exception as e:
        registrar_ingestion_log(nombre_tabla, fuente, 0, "ERROR", _time.time() - t0, str(e))
        print(f"  ❌ Error creando '{fqn}': {e}")
        raise


print("✅ Entorno LOCAL listo")
print(f"   Spark      : {spark.version}")
print(f"   Catálogo   : {CATALOG_NAME}.{SCHEMA_NAME}")
print(f"   Datos crudo: {BRONZE_BASE}")
print(f"   Warehouse  : {WAREHOUSE_DIR}")
