# 🗂️ Estructura del Proyecto — Predicción de Huaicos (Big Data, ESAN)

**Arquitectura medallion:** Bronze → Silver → Gold → Modelos · **100% LOCAL** (PySpark 3.5.1 + Delta Lake 3.2.0, sin Databricks)
**Raíz del repo:** `C:\Users\marks\Documents\Piero\BigData\`

---

## 📁 Mapa rápido

```
BigData\
├── Codigo\                          ← TODO EL CÓDIGO (notebooks)
│   ├── 01_Bronze_local\             ← Bronze LOCAL (lo que se ejecuta) ✅
│   ├── 02_Silver_local\             ← Silver LOCAL ✅
│   ├── 03_Gold_local\               ← Gold LOCAL ✅
│   ├── 01_Bronze\ 02_Silver\ 03_Gold\   ← versiones ORIGINALES (Databricks, referencia)
│   ├── 04_Modelos\                  ← modelos (siguiente fase)
│   └── DATA-ANA\ DATA-JOSE\ DATA_LUCERO\ DATA_NILMAR\ DATA-PIERO\  ← scripts+data crudos por persona
│
├── data_bronze_upload\   🔒(gitignored)  ← DATOS CRUDOS de entrada (1.5 GB)
│   ├── dem\      (DEM .tif + waterways.geojson)
│   ├── sinpad\   (XLSX + shapefiles 2010–2023)
│   ├── gpm\      (3 HDF5 NASA GPM IMERG)
│   └── modis\    (278 GeoTIFF NASA MODIS)
│
├── spark_warehouse\   🔒(gitignored)  ← TABLAS DELTA (Bronze+Silver+Gold, 150 MB)
│   └── proyectobigdata.db\   bronze_* · silver_* · gold_*
│
├── Resultado\                       ← salidas EDA (CSV) y figuras
│   └── gold_eda_*.csv               (Kruskal, Chi², VIF, Spearman, bloques, split)
│
├── .gitignore                       ← ignora data/warehouse/binarios
└── ESTRUCTURA_PROYECTO.md           ← este archivo

C:\Users\marks\BigDataEnv\   (FUERA del repo)  ← motor local
   ├── jdk-17.0.12\  hadoop-3.3.6\  venv311\   (JDK, winutils, Python 3.11)
   └── backups\spark_warehouse_bronze_20260625\   (respaldo de tablas)
```

> **Kernel para ejecutar:** `Python 3.11 (BigData Bronze)` (`bigdata311`). El Python 3.13 del sistema **no** sirve para PySpark 3.5.1.

---

## 🥉 BRONZE — `Codigo/01_Bronze_local/` → tablas `proyectobigdata.bronze_*`

**Scripts:** `NB00` (APIs+archivos) · `NB00B` (INGEMMET) · `NB00C` (GPM) · `NB00D` (MODIS) · `NB01` (consolida SINPAD) · `NB02` (calidad) · `local_setup.py` (motor) · **`reporte_Bronze/`**

**Cómo quedó (10 tablas Delta, 100% REAL, sin fallback):**

| Tabla | Filas | Fuente |
|---|---:|---|
| bronze_openmeteo_horario | 552,240 | Open-Meteo (clima 2003–2023) |
| bronze_indeci_full | 96,528 | INDECI emergencias |
| bronze_sinpad_georef | 93,791 | SINPAD shapefiles |
| bronze_indeci_lima_huaicos | 1,047 | filtro Lima (HUAYCO/DESLIZ/DERRUMBE) |
| bronze_modis_ndvi | 277 | NASA MODIS (2018–2023) |
| bronze_ingemmet_geologia | 155 | INGEMMET geología |
| bronze_gpm_precipitation | 60 | NASA GPM IMERG (muestra real) |
| bronze_ingemmet_fallas | 33 | INGEMMET fallas |
| bronze_igp_estaciones | 6 | IGP estaciones |
| bronze_ingestion_log | 15 | auditoría |

📄 Detalle: [`01_Bronze_local/reporte_Bronze/`](Codigo/01_Bronze_local/reporte_Bronze/)

---

## 🥈 SILVER — `Codigo/02_Silver_local/` → tablas `proyectobigdata.silver_*`

**Scripts:** `NB03` (terreno DEM) · `NB04` (eventos) · `NB05` (clima/gpm/ndvi) · `NB06` (vectores) · **`reporte_Silver/`**

**Cómo quedó (9 tablas, contrato canónico latitude/longitude, 0 nulos en claves):**

| Tabla | Filas | Qué es |
|---|---:|---|
| silver_dem_terrain | 1,759,872 | terreno 30m (reproyectado UTM 32718): elevación, pendiente, aspecto, curvaturas, TWI, TRI |
| silver_weather_hourly | 552,240 | clima horario 2003–2023 |
| silver_ndvi | 2,419 | NDVI por píxel (1km) — reprocesado en Gold |
| silver_sinpad_events | 1,047 | eventos con coords + fecha + is_huaico |
| silver_waterways | 376 | red de drenaje (geometry_wkt) |
| silver_geologia | 155 | litología (polígonos) |
| silver_gpm_precipitation | 60 | precipitación satelital |
| silver_fallas_geologicas | 33 | fallas (geometry_wkt) |
| silver_sinpad_events_quarantine | 0 | eventos sin centroide (ninguno) |

📄 Detalle: [`02_Silver_local/reporte_Silver/`](Codigo/02_Silver_local/reporte_Silver/)

---

## 🥇 GOLD — `Codigo/03_Gold_local/` → tablas `proyectobigdata.gold_*`

**Scripts:** `NB07` (feature engineering) · `NB08` (EDA estadística) · **`reporte_Gold/`**

**Cómo quedó (2 tablas listas para modelar, sin leakage):**

| Tabla | Filas | Qué es | Clases |
|---|---:|---|---|
| gold_features_susceptibility | 18,352 | celdas 300m: terreno + dist_drenaje_m/dist_falla_m (UTM) + litología + NDVI + is_huaico | 538.8 : 1 (34 pos) |
| gold_features_temporal | 3,681 | (evento, fecha) + features + lags precip 3h/24h/72h + label | 3.00 : 1 (921 pos) |

**EDA (CSV reales en `Resultado/`):** `gold_eda_kruskal.csv`, `gold_eda_chi2.csv`, `gold_eda_vif.csv`, `gold_eda_spearman.csv`, `gold_eda_bloques_espaciales.csv`, `gold_eda_split_temporal.csv`

📄 Detalle: [`03_Gold_local/reporte_Gold/`](Codigo/03_Gold_local/reporte_Gold/)

---

## ▶️ Cómo ejecutar (orden de la pipeline)

1. **Bronze:** `01_Bronze_local/` → NB00 → NB00B → NB00C → NB00D → NB01 → NB02
2. **Silver:** `02_Silver_local/` → NB03 → NB04 → NB05 → NB06
3. **Gold:** `03_Gold_local/` → NB07 → NB08

En VS Code: abrir el `.ipynb`, kernel **Python 3.11 (BigData Bronze)**, *Run All*. **No correr dos notebooks Spark a la vez** (metastore Derby = 1 sesión). `local_setup.py` re-registra las tablas existentes al arrancar → no se re-descarga lo ya hecho.

Consultar cualquier tabla:
```python
import local_setup as s
s.spark.sql("SHOW TABLES IN proyectobigdata").show(50, truncate=False)
s.spark.table("proyectobigdata.gold_features_susceptibility").show()
```

---

## 🔒 Qué NO se versiona (ver `.gitignore`)
`data_bronze_upload/` (datos crudos) · `spark_warehouse/` (tablas Delta) · `.venv/` · `*.zip` (JDK/winutils) · `metastore_db/`, `derby.log`, `__pycache__/`, `.ipynb_checkpoints/`.
> La data se **reconstruye** ejecutando los notebooks; por eso no va a git. El motor (`BigDataEnv`) y el respaldo viven **fuera** del repo.
