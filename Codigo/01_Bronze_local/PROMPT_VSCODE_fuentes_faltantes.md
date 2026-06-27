# Prompt para el agente de VS Code — Completar las fuentes faltantes del Bronze

Pega este bloque en tu agente. Corre INGEMMET + GPM + MODIS y deja el Bronze completo.

---

```
CONTEXTO
Proyecto de predicción de huaicos, capa Bronze 100% LOCAL (PySpark + Delta, sin Databricks).
Carpeta de trabajo: C:\Users\marks\Documents\Piero\BigData\Codigo\01_Bronze_local
Kernel obligatorio: "Python 3.11 (BigData Bronze)" (bigdata311). NO uses el Python del sistema.
Las tablas Delta viven en proyectobigdata.<tabla>. local_setup.py re-registra las tablas
existentes al arrancar, así que NO se re-descarga lo ya ingestado.

OBJETIVO
Ejecutar 3 notebooks nuevos que traen las fuentes que faltaban (INGEMMET, GPM, MODIS) y
dejar el Bronze completo. Ejecuta EN ORDEN y no sigas si el anterior falla. NO cambies la
lógica de negocio; si algo falla, muéstrame el error textual.

REGLA GENERAL DE EJECUCIÓN
- Trabaja siempre en 01_Bronze_local y usa el kernel bigdata311.
- No corras dos notebooks Spark a la vez (el metastore local admite una sola sesión).
- Si una descarga falla por SSL/antivirus (Norton), permite java.exe/python.exe/curl y reintenta.

PASO 1 — INGEMMET (geología + fallas)
  Ejecuta NB00B_bronze_ingemmet_LOCAL.ipynb (Run All).
  Necesita internet (geocatmin.ingemmet.gob.pe). Guarda el GeoJSON crudo en
  data_bronze_upload/ingemmet/ (cache para futuras corridas).
  Al terminar, reporta count() y printSchema() de:
    proyectobigdata.bronze_ingemmet_geologia   (esperado ~809 polígonos)
    proyectobigdata.bronze_ingemmet_fallas     (esperado ~369 fallas)

PASO 2 — GPM IMERG (precipitación satelital)
  Ejecuta NB00C_bronze_gpm_LOCAL.ipynb (Run All).
  IMPORTANTE: usa cuenta NASA Earthdata (ya está en la celda de config). Requiere que la app
  "NASA GESDISC DATA ARCHIVE" esté autorizada en esa cuenta:
    https://urs.earthdata.nasa.gov/approve_app?client_id=e2WVk8Pw6weeLUKZYOxvTQ
  Usa curl (ya viene en Windows). Descarga los HDF5 a data_bronze_upload/gpm/.
  Si los archivos bajan con peso ~0 MB: la app NO está autorizada -> avísame, no continúes.
  Al terminar, reporta count() y printSchema() de proyectobigdata.bronze_gpm_precipitation
  y confirma que la columna fuente diga NASA_GPM_IMERG (no el fallback de Open-Meteo).

PASO 3 — MODIS NDVI (vegetación)
  Ejecuta NB00D_bronze_modis_LOCAL.ipynb (Run All).
  Usa la API AppEEARS (login Earthdata). La tarea es ASÍNCRONA: el notebook espera hasta 60 min
  chequeando cada 30 s. Déjalo correr; si se agota el tiempo, guarda el task_id que imprime y
  reintenta solo la parte de descarga. Descarga los .tif a data_bronze_upload/modis/.
  Al terminar, reporta count() y printSchema() de proyectobigdata.bronze_modis_ndvi.

PASO 4 — Verificación final del Bronze
  Ejecuta NB02_bronze_quality_checks_LOCAL.ipynb (Run All) y pégame:
    - La lista de tablas: 
        python -c "import local_setup as s; s.spark.sql('SHOW TABLES IN proyectobigdata').show(50, truncate=False)"
    - La auditoría:
        python -c "import local_setup as s; s.spark.table('proyectobigdata.bronze_ingestion_log').select('tabla','fuente','filas','estado','segundos').orderBy('tabla').show(50, truncate=False)"

QUÉ REPORTARME AL FINAL
  1. Para cada paso: OK o error (con traceback completo si falló).
  2. count() y printSchema() de: bronze_ingemmet_geologia, bronze_ingemmet_fallas,
     bronze_gpm_precipitation, bronze_modis_ndvi.
  3. La lista final de tablas bronze_* y la tabla bronze_ingestion_log.
  4. Si GPM o MODIS quedaron en fallback (no reales), dímelo explícitamente.

NOTAS
  - GPM trae solo 3 archivos de muestra (DIAS=2, MAX_ARCHIVOS=3). Si quieres más histórico,
    avísame y subimos esos valores en la celda de config antes de correr.
  - CENEPRED queda fuera por ahora (faltan los ZIP de origen); no es bloqueante.
  - No inventes datos ni hardcodees resultados; si una fuente externa no responde, repórtalo.
```

---

### Nota para Piero
Cuando el agente te devuelva los `printSchema()` de las 4 tablas nuevas, pásamelos y con eso
arrancamos **Silver** (contrato de nombres canónico + terreno desde el DEM + joins espaciales).
