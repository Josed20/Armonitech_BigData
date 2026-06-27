# Prompt para el agente — Revisar y arreglar la capa SILVER (local)

Pega este bloque en tu agente. Adapta y corrige NB03–NB06 (Silver) para correr en local sobre el
Bronze real, dejando tablas `silver_*` limpias y con NOMBRES CANÓNICOS para Gold.

---

```
CONTEXTO
Proyecto huaicos, 100% LOCAL (PySpark + Delta, sin Databricks).
Carpeta: C:\Users\marks\Documents\Piero\BigData\Codigo  (Silver en 02_Silver\)
Motor local: importar desde 01_Bronze_local\local_setup.py  -> spark, dbutils, CATALOG_NAME, SCHEMA_NAME, BRONZE_BASE
Kernel: "Python 3.11 (BigData Bronze)" (bigdata311). Tablas en proyectobigdata.<tabla>.
El Bronze YA está completo y REAL (10 tablas). Objetivo: producir las tablas silver_* para Gold.

REGLA DE ORO (esto causó los bugs de Gold/modelos): contrato de nombres CANÓNICO + fallar fuerte.
NO uses filtros del tipo [c for c in cols if c in df.columns] que descartan columnas en silencio.
Si una columna esperada no existe, lanza AssertionError con un mensaje claro.

═══════════════════════════════════════════════════════════
FASE A — DIAGNÓSTICO (NO edites todavía; primero reporta)
═══════════════════════════════════════════════════════════
Para cada notebook de 02_Silver (NB03_silver_dem_terrain, NB04_silver_sinpad_events,
NB05_silver_climate_weather, NB06_silver_geospatial_vectors):
  1. Lista qué tablas/columnas Bronze LEE y qué tabla silver_* ESCRIBE.
  2. Detecta dependencias de Databricks a adaptar: dbutils, rutas /Volumes/..., catálogo
     "workspace.*", %pip, restartPython.
  3. Detecta choques de nombres de columnas contra el Bronze real (ver esquemas abajo).
Devuélveme una tabla: notebook -> lee -> escribe -> qué hay que adaptar/arreglar. NO ejecutes escrituras aún.

ESQUEMAS BRONZE REALES (úsalos para cablear bien):
  - bronze_openmeteo_horario : datetime_hora, precipitation, temperature_2m, relative_humidity_2m,
                               wind_speed_10m, wind_direction_10m, surface_pressure, estacion,
                               latitud, longitud, anio  (2003–2023 horario)
  - bronze_indeci_lima_huaicos: fecha__de_la_emer, año, mes, dpto., prov., dist., emergencia (HUAYCO/…),
                               + conteos de daños  (2003–2020, fechas día a día CONFIABLES)
  - bronze_sinpad_georef     : anio (2010–2023, confiable), latitud, longitud (100% válidas),
                               geometry_wkt, archivo_origen  (geometría de eventos)
  - bronze_ingemmet_geologia : geometry_wkt, lon_centroide, lat_centroide, + campos de litología
  - bronze_ingemmet_fallas   : geometry_wkt, lon_centroide, lat_centroide, + atributos de falla
  - bronze_modis_ndvi        : fecha, ndvi_media, ndvi_mediana, ndvi_std, ndvi_p10, ndvi_p90,
                               n_pixeles_validos, latitud_centro, longitud_centro, archivo_origen, fuente
                               ⚠️ MEZCLA 2 capas: filtrar archivo_origen LIKE '%NDVI%' (deja 138 NDVI, descarta 139 VI_Quality)
  - DEM (archivos): BRONZE_BASE + "dem/" (dem_chosica_nasadem_30m.tif, dem_chosica_srtmgl1_30m.tif)
  - Waterways (archivo): BRONZE_BASE + "dem/waterways_chosica.geojson"

═══════════════════════════════════════════════════════════
CONTRATO DE NOMBRES CANÓNICO (TODAS las silver_* deben cumplirlo)
═══════════════════════════════════════════════════════════
  Coordenadas (siempre EPSG:4326):        latitude, longitude
  Terreno (de NB03, desde el DEM):        elevacion_m, pendiente_grados, aspecto_grados,
                                          curvatura_plan, curvatura_perfil, tri, twi
  Distancias (en METROS, ver CRS abajo):  dist_drenaje_m, dist_falla_m
  Geología:                               litologia (string)
  Vegetación (de MODIS):                  ndvi_promedio, ndvi_min, ndvi_max, ndvi_std
                                          (mapear: ndvi_media->ndvi_promedio, ndvi_p10->ndvi_min aprox, etc.)
  Eventos:                                fecha (date), anio (int), is_huaico (int 0/1), zona
Regla: si el origen trae 'latitud'/'longitud'/'lat'/'lon' -> renómbralo EXPLÍCITO a latitude/longitude.
Al final de cada notebook: assert que las columnas canónicas existen (sin nulos en las clave).

═══════════════════════════════════════════════════════════
ADAPTACIÓN A LOCAL (igual que en Bronze)
═══════════════════════════════════════════════════════════
  - Primera celda: from local_setup import spark, dbutils, CATALOG_NAME, SCHEMA_NAME, BRONZE_BASE
    (ajusta sys.path para importar 01_Bronze_local/local_setup.py)
  - Reemplaza "workspace.proyectobigdata" -> usa SCHEMA_NAME ("proyectobigdata") y catálogo local.
  - Rutas /Volumes/... -> BRONZE_BASE. Comenta %pip y restartPython.
  - Lee Bronze con spark.table(f"{SCHEMA_NAME}.bronze_*"); escribe con saveAsTable(f"{SCHEMA_NAME}.silver_*").

═══════════════════════════════════════════════════════════
FIXES TÉCNICOS CONOCIDOS (aplícalos al corregir)
═══════════════════════════════════════════════════════════
  1. CRS/metros: para pendiente/curvaturas del DEM y para dist_drenaje_m/dist_falla_m, reproyecta a
     UTM 18S (EPSG:32718) y calcula en METROS. NO uses grados ni el factor plano 111320.
  2. Joins espaciales: NO unas por igualdad exacta de float (lat==lat). Usa join espacial (geometría/
     contención) o redondeo a la resolución del DEM (~3-4 decimales). Si no, quedan casi todo nulos.
  3. MODIS: filtrar archivo_origen LIKE '%NDVI%' antes de agregar (descarta la capa VI_Quality).
  4. Eventos (silver_sinpad_events): fecha día a día desde bronze_indeci_lima_huaicos (fecha__de_la_emer);
     usa bronze_sinpad_georef solo para lat/lon (geometría). Filtra a Lima Este (dpto Lima + bbox).
     is_huaico=1 para HUAYCO/DESLIZAMIENTO/DERRUMBE; define los negativos en Gold, no aquí.
  5. NDVI: agrega por celda con ndvi_promedio/min/max/std; conserva latitude/longitude del centro.
  6. Aspecto: si lo usas como feature luego, guárdalo en grados; (en Gold se descompone en sin/cos).
  7. Sin silent-drop: cada selección de columnas debe ser explícita y con assert.

═══════════════════════════════════════════════════════════
FASE B — CORREGIR Y EJECUTAR (tras mi OK al diagnóstico)
═══════════════════════════════════════════════════════════
Crea las versiones locales (sugerencia: carpeta 02_Silver_local con *_LOCAL.ipynb) y ejecútalas EN ORDEN:
  NB03 (terreno DEM) -> NB04 (eventos) -> NB05 (clima) -> NB06 (vectores: geología, fallas, drenaje, ndvi)
No corras dos a la vez. Tras cada uno: count(), printSchema() y el assert del contrato.

REPORTA AL FINAL
  1. Tabla del diagnóstico (Fase A).
  2. Por cada silver_*: count, printSchema, y confirmación de que cumple el contrato de nombres.
  3. % de nulos en columnas clave (latitude/longitude, dist_*, litologia, ndvi_promedio).
  4. Cualquier join que haya quedado con muchos nulos (posible problema de llaves espaciales).
  5. Qué se adaptó/arregló por notebook.
No inventes datos ni hardcodees resultados; ante un choque de nombres, renombra explícito y avísame.
```

---

### Nota para Piero
Pídele al agente que te mande **primero la Fase A (diagnóstico)** y me la pasas: con eso afino el
contrato y los fixes antes de que escriba nada. Así no repetimos los errores de cableado de la versión
original (nombres `latitud`/`latitude`, columnas que se caían solas, CV espacial roto).
CENEPRED sigue fuera (no bloquea Silver).
