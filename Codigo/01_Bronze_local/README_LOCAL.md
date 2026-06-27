# Capa Bronze — Versión LOCAL (sin Databricks)

Versión adaptada de `01_Bronze/` para correr en tu PC Windows con el motor local
(JDK 17 + winutils + PySpark) que ya instalaste. Reemplaza Databricks por:
Spark local + Delta Lake + un shim de `dbutils` + carpetas locales.

## Contenido

| Archivo | Qué es |
|---|---|
| `local_setup.py` | Motor local: SparkSession + Delta, shim de `dbutils`, rutas y catálogo locales. **Se importa al inicio de cada notebook.** |
| `NB00_bronze_ingesta_apis_LOCAL.ipynb` | Ingesta (APIs + archivos del Volume local) → tablas Delta Bronze |
| `NB01_bronze_consolidation_LOCAL.ipynb` | Consolida shapefiles SINPAD 2010–2023 |
| `NB02_bronze_quality_checks_LOCAL.ipynb` | Control de calidad + auditoría de ingesta |

---

## 1. Requisitos (una sola vez)

Variables de entorno ya configuradas: `JAVA_HOME`, `HADOOP_HOME` (winutils).

Instala las dependencias de Python en tu entorno:

```powershell
pip install pyspark==3.5.1 delta-spark==3.2.0 pandas openpyxl requests h5py rasterio geopandas fiona pyproj shapely
```

> La **primera** ejecución descarga los JAR de Delta Lake desde Maven → necesita internet esa vez.

## 2. Estructura de carpetas esperada

`local_setup.py` busca los datos crudos en `LOCAL_ROOT\data_bronze_upload\`. Por defecto:

```
C:\Users\marks\Documents\Piero\BigData\
├── data_bronze_upload\
│   ├── dem\        (dem_chosica_*.tif, waterways_chosica.geojson)   ✅ presente
│   ├── sinpad\     (XLSX + carpetas 2010..2023 con shapefiles)      ✅ presente
│   ├── gpm\        (HDF5 de NASA GPM)        ⚠️ FALTA en local
│   └── modis\      (GeoTIFF NDVI)            ⚠️ FALTA en local
└── spark_warehouse\   (se crea solo: aquí viven las tablas Delta)
```

Si mueves el proyecto, ajusta `LOCAL_ROOT` arriba de `local_setup.py` o exporta
la variable de entorno `BIGDATA_LOCAL_ROOT`.

## 3. Cómo ejecutar

Abre Jupyter / VS Code **desde la carpeta `01_Bronze_local`** (para que los notebooks
encuentren `local_setup.py`) y ejecuta en orden:

```
NB00_bronze_ingesta_apis_LOCAL.ipynb   →   NB01...LOCAL   →   NB02...LOCAL
```

La primera celda de cada notebook (BOOTSTRAP LOCAL) hace `from local_setup import ...`
y deja listos `spark`, `dbutils` y las rutas. Las tablas Delta quedan en
`spark_warehouse\proyectobigdata\` y se consultan como
`spark_catalog.proyectobigdata.bronze_*`.

---

## 4. Qué se adaptó respecto a la versión Databricks

1. **`dbutils` → shim local** (`dbutils.fs.ls/rm`, `dbutils.library.restartPython` no-op).
2. **Unity Catalog `workspace.*` → `spark_catalog.proyectobigdata.*`** (catálogo local de Delta).
3. **Rutas `/Volumes/...` → `data_bronze_upload\`** (variable `BRONZE_BASE`).
4. **`%pip install` comentado** (las dependencias se instalan una vez, ver punto 1).
5. Se conservan **todos los fixes previos** de Bronze: columnas de linaje (`_ingest_ts`,
   `_source_system`, `_run_id`), tabla de auditoría `bronze_ingestion_log`, sesión HTTP
   con reintentos y Arrow.

## 5. Bugs reales encontrados y corregidos (validados con los datos locales)

Estos se hallaron al probar la ingesta contra el XLSX real de INDECI y **afectan el target del modelo**:

1. **Encabezado desplazado del XLSX.** La hoja `BD 2003-2020` trae 2 filas de título; el
   header real está en la fila 3. Leerlo con `header=0` dejaba todas las columnas como
   `Unnamed` y rompía los filtros. → Ahora se **detecta la fila de encabezado** automáticamente
   (resultado correcto: 96 528 filas, 49 columnas).
2. **Columna de tipo mal detectada.** El tipo de evento está en la columna `emergencia`
   (no "tipo"/"evento"). Además el código previo matcheaba por error la columna de código.
   → Detección corregida excluyendo columnas de código.
3. **Departamento no detectado.** `dpto.` no contiene la subcadena "dep" → el filtro Lima se
   saltaba. → Corregido.
4. **Palabra clave equivocada.** El dato dice **"HUAYCO"** (con Y), pero se buscaba "huaico".
   → Añadida "huayco".

**Efecto:** sin estos fixes, `bronze_indeci_lima_huaicos` salía con TODAS las emergencias del
país etiquetadas como Lima Este. Con los fixes, el filtro a nivel departamento Lima da
**1 047 eventos** (HUAYCO 590, DESLIZAMIENTO 304, DERRUMBE DE CERRO 153); el recorte fino a
los distritos de Lima Este / bbox se hace después en Silver.

## 6. Limitaciones conocidas en local

- **Faltan `gpm/` y `modis/`** localmente. NB00 detecta la ausencia y usa su *fallback*
  (precipitación diaria de Open-Meteo). Si quieres GPM/MODIS reales, copia esos archivos a
  `data_bronze_upload\gpm\` y `\modis\`.
- **NB00 llama APIs** (Open-Meteo, INGEMMET, IGP) → necesita internet. Ya usan reintentos.
- `spark-warehouse` puede crecer; para empezar de cero, borra esa carpeta.

## 7. Respaldo

Los notebooks Databricks originales siguen intactos en `01_Bronze/` y su respaldo en
`01_Bronze/_backup_pre_fix/`. Esta carpeta `01_Bronze_local/` es independiente.
