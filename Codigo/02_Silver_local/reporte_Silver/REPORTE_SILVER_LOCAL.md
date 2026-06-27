# Reporte — Capa SILVER en LOCAL

**Proyecto:** Predicción de huaicos (Big Data, ESAN) · medallion Bronze → **Silver** → Gold → Modelos
**Fecha:** 25 jun 2026 · **Motor:** PySpark 3.5.1 + Delta Lake 3.2.0 · **Kernel:** Python 3.11 (BigData Bronze)
**Carpeta:** `Codigo/02_Silver_local/` (notebooks `*_LOCAL.ipynb`) · Tablas en `proyectobigdata.silver_*`

> Resultado: **9 tablas `silver_*`** construidas desde el Bronze real, con **contrato de nombres canónico** (latitude/longitude, etc.), **selecciones explícitas + assert** (cero silent-drop) y **0 nulos** en columnas clave.

---

## 1. Qué se hizo

1. **Fase A (diagnóstico, sin escribir):** se revisaron NB03–NB06 originales (Databricks) y se mapeó qué lee/escribe cada uno, sus dependencias Databricks y los choques de nombres contra el Bronze real.
2. **Fase B (corregir + ejecutar):** se crearon versiones locales en `02_Silver_local/`, leyendo del Bronze real y escribiendo `silver_*` con el contrato. Ejecutadas en orden NB03→NB04→NB05→NB06, cada una con `count()`, `printSchema()` y `assert` del contrato.

---

## 2. Contrato de nombres canónico (cumplido por todas)

| Tabla silver | Columnas |
|---|---|
| `silver_dem_terrain` | latitude, longitude, elevacion_m, pendiente_grados, aspecto_grados, curvatura_plan, curvatura_perfil, tri, twi |
| `silver_sinpad_events` | latitude, longitude, fecha, anio, dpto, prov, dist, emergencia, is_huaico, zona |
| `silver_weather_hourly` | latitude, longitude, datetime_hora, precipitation, temperature_2m, relative_humidity_2m, wind_speed_10m, estacion, anio |
| `silver_gpm_precipitation` | latitude, longitude, fecha, precipitacion_mm |
| `silver_ndvi` | latitude, longitude, ndvi_promedio, ndvi_min, ndvi_max, ndvi_std |
| `silver_geologia` | latitude, longitude (centroide), litologia, geometry_wkt |
| `silver_fallas_geologicas` | latitude, longitude (centroide), geometry_wkt |
| `silver_waterways` | latitude, longitude, geometry_wkt, tipo |

> **Regla de oro:** todas las coordenadas en **EPSG:4326** como `latitude`/`longitude`. Si el origen trae `latitud`/`lat`/`*_centro`/`*_centroide`, se renombra **explícito**. Al final de cada notebook: `assert` de que las columnas canónicas existen y sin nulos en las clave.

---

## 3. Tablas Silver producidas (count)

| Tabla | Filas | Origen |
|---|---:|---|
| `silver_dem_terrain` | **1,759,872** | DEM `dem_chosica_nasadem_30m.tif` (reproyectado a EPSG:32718) |
| `silver_weather_hourly` | **552,240** | `bronze_openmeteo_horario` |
| `silver_sinpad_events` | **1,047** | `bronze_indeci_lima_huaicos` + centroide de `bronze_sinpad_georef` |
| `silver_sinpad_events_quarantine` | **0** | eventos sin centroide (¡ninguno!) |
| `silver_waterways` | **376** | `waterways_chosica.geojson` |
| `silver_geologia` | **155** | `bronze_ingemmet_geologia` |
| `silver_gpm_precipitation` | **60** | `bronze_gpm_precipitation` |
| `silver_fallas_geologicas` | **33** | `bronze_ingemmet_fallas` |
| `silver_ndvi` | **1** | `bronze_modis_ndvi` (filtrado NDVI, agregado por celda) |

**% nulos en columnas clave = 0%** en todas (latitude/longitude, fecha, is_huaico, litologia, ndvi_promedio, geometry_wkt, datetime_hora).
**Joins:** el de eventos→centroide casó el **100%** vía ubigeo → quarantine = 0.

---

## 4. Diagnóstico (Fase A) — qué estaba mal en los NB03–NB06 originales

| Notebook | Lee | Escribe | Problemas detectados |
|---|---|---|---|
| NB03 | DEM `.tif` | silver_dem_terrain | salía `lat`/`lon`; usaba **factor plano 111320** (no reproyectaba); **faltaba aspecto** |
| NB04 | indeci_full + sinpad | silver_sinpad_events | **SILENT-DROP** `[c for c… if c in cols]`; usaba `indeci_full` (no `lima_huaicos`); join por nombre de distrito (riesgo nulos) |
| NB05 | openmeteo + **GPM/MODIS crudo** | weather/gpm/ndvi | **re-procesaba HDF5/TIF crudos** (duplicaba Bronze); `extraer_fecha_ndvi` con bug `AYYYYDDD`; sin filtrar VI_Quality |
| NB06 | ingemmet fallas/geología + geojson | geologia/fallas/waterways | OK base; **no calcula `dist_*`** (van a Gold) |

**Transversal (los 4):** catálogo `workspace.*`, rutas `/Volumes/…`, `dbutils`, `%pip`, `restartPython` → todo Databricks.

---

## 5. Qué se adaptó/arregló por notebook (Fase B)

**Todos:** `from local_setup import spark, SCHEMA_NAME, BRONZE_BASE` · `workspace.proyectobigdata`→`proyectobigdata` · `/Volumes`→`BRONZE_BASE` · sin `dbutils`/`%pip`/`restartPython` · **select explícito + assert del contrato**.

- **NB03 (`silver_dem_terrain`):** reproyección a **EPSG:32718** (metros) con `rasterio.warp` → pendiente/aspecto/curvaturas/TWI/TRI en metros (sin 111320) · curvaturas **Zevenbergen-Thorne** · **`aspecto_grados` agregado** · coords de salida transformadas de vuelta a 4326 → `latitude/longitude`.
- **NB04 (`silver_sinpad_events`):** fuente = **`bronze_indeci_lima_huaicos`** (fecha día-a-día) · **centroide por distrito** desde `bronze_sinpad_georef` (promedio lat/lon agrupado por **ubigeo** `cod._distrito`↔`cod_ubigeo`, fallback por nombre) · `is_huaico` desde `emergencia` (HUAYCO/DESLIZAMIENTO/DERRUMBE) · **eliminado el silent-drop** · eventos sin centroide → `*_quarantine` (0).
- **NB05 (clima):** **lee del Bronze** (no re-procesa crudo) → `silver_weather_hourly` (cast a numérico + rename), `silver_gpm_precipitation` (`precipitacion_mm_hr`→`precipitacion_mm`), `silver_ndvi` (**filtra `archivo_origen LIKE '%NDVI%'`** → 138 escenas; agrega por celda: `ndvi_promedio/min/max/std`).
- **NB06 (vectores):** centroides → `latitude/longitude` (4326) · `litologia` desde `DESCRIP` (coalesce `UNIDAD`) · `tipo` desde `waterway` (stream/drain/river/…).

---

## 6. ⚠️ A tener en cuenta para GOLD

1. **`silver_ndvi` = 1 fila:** el Bronze MODIS agrega NDVI sobre **todo el bbox** por escena (un solo centro) → el resumen temporal da 1 celda. Es un valor de vegetación **grueso** para toda el área. Si Gold necesita NDVI por píxel/celda, hay que reprocesar el Bronze MODIS a nivel de píxel.
2. **`dist_falla_m` / `dist_drenaje_m`:** **NO** están en Silver (por decisión). Se calculan en **Gold** con join espacial en **UTM 18S (EPSG:32718)** usando `silver_fallas_geologicas` / `silver_waterways` (+ `geometry_wkt`).
3. **`silver_dem_terrain`** son 1.76M celdas a 30m → en Gold unir terreno↔eventos por **vecino más cercano** (no igualdad de float).
4. **Negativos del target:** `is_huaico=1` para todos los eventos en Silver; los **negativos** (no-evento) se definen en **Gold**, no aquí.

---

## 7. Cómo re-ejecutar

VS Code: abrir cada `02_Silver_local/NB0*_LOCAL.ipynb`, kernel **"Python 3.11 (BigData Bronze)"**, *Run All*, en orden **NB03 → NB04 → NB05 → NB06**.
PowerShell (con el venv y `bigdata311`):
```powershell
$venv="C:\Users\marks\BigDataEnv\venv311\Scripts\python.exe"
$env:JAVA_HOME="C:\Users\marks\BigDataEnv\jdk-17.0.12"; $env:HADOOP_HOME="C:\Users\marks\BigDataEnv\hadoop-3.3.6"
$env:PYSPARK_PYTHON=$venv; $env:PYSPARK_DRIVER_PYTHON=$venv; $env:PYTHONUTF8="1"
& $venv -m jupyter nbconvert --to notebook --execute --inplace `
  --ExecutePreprocessor.kernel_name=bigdata311 --ExecutePreprocessor.timeout=2400 `
  NB03_silver_dem_terrain_LOCAL.ipynb   # luego NB04, NB05, NB06
```
> No correr dos notebooks Spark a la vez (metastore Derby = una sola sesión). `local_setup` re-registra las tablas existentes al arrancar.
