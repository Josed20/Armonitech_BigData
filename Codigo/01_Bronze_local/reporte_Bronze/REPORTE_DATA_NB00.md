# Reporte de datos — Bronze (NB00 + NB00B/C/D)

**Notebooks:** `NB00_*` (APIs+archivos), `NB00B_*` (INGEMMET), `NB00C_*` (GPM real), `NB00D_*` (MODIS real)
**Motor:** PySpark 3.5.1 + Delta Lake 3.2.0 (local) · **Actualizado:** 25 jun 2026 (con datos reales GPM/MODIS/INGEMMET)

---

## 1. ¿Dónde está la data?

| Qué | Ruta |
|---|---|
| **Datos crudos de entrada** | `C:\Users\marks\Documents\Piero\BigData\data_bronze_upload\` |
| **Tablas Delta de salida (Bronze)** | `C:\Users\marks\Documents\Piero\BigData\spark_warehouse\proyectobigdata.db\` |
| **Respaldo de las tablas** | `C:\Users\marks\BigDataEnv\backups\spark_warehouse_bronze_20260625\` |

```
data_bronze_upload\
├── dem\      → dem_chosica_nasadem_30m.tif, *_srtmgl1_30m.tif, waterways_chosica.geojson
├── sinpad\   → BD-EMER-Y-DAÑOS-…xlsx + carpetas 2010..2023 (shapefiles)
├── gpm\      → 3 HDF5 IMERG reales (NB00C, NASA GESDISC)        ← AGREGADO
└── modis\    → 278 GeoTIFF MODIS (NB00D, AppEEARS 2018-2023)     ← AGREGADO
```

---

## 2. Tablas Bronze (10) — estado FINAL con datos reales

| # | Tabla | Filas | Fuente | Estado |
|---|---|---:|---|---|
| 1 | `bronze_openmeteo_horario` | **552,240** | API Open-Meteo (Nilmar) | ✅ real, 2003–2023 horario |
| 2 | `bronze_indeci_full` | **96,528** | XLSX INDECI (Lucero) | ✅ real, 2003–2020 |
| 3 | `bronze_sinpad_georef` | **93,791** | Shapefiles SINPAD (Lucero) | ✅ real, 2010–2023 (84 cols) |
| 4 | `bronze_indeci_lima_huaicos` | **1,047** | Filtro INDECI Lima | ✅ HUAYCO 590 / DESLIZAMIENTO 304 / DERRUMBE 153 |
| 5 | `bronze_modis_ndvi` | **277** | **NASA MODIS AppEEARS** (Ana) | ✅ **REAL** 2018–2023 ⚠️ mezcla 138 NDVI + 139 VI_Quality |
| 6 | `bronze_ingemmet_geologia` | **155** | **INGEMMET geocatmin** (Jose) | ✅ **REAL** (litología/polígonos) |
| 7 | `bronze_gpm_precipitation` | **60** | **NASA GPM IMERG** (Ana) | ✅ **REAL** (muestra reciente 2026-06-25, demo tiempo-real) |
| 8 | `bronze_ingemmet_fallas` | **33** | **INGEMMET geocatmin** (Jose) | ✅ **REAL** (fallas geológicas) |
| 9 | `bronze_igp_estaciones` | **6** | IGP grd.igp.gob.pe (Piero) | ✅ real (estaciones/lahares) |
| 10 | `bronze_ingestion_log` | **15** | (auditoría) | append-only por corrida |

> **Cambio vs versión inicial:** GPM (era fallback 7,670 sintético → ahora **60 reales** `NASA_GPM_IMERG`) · MODIS (era fallback 252 → **277 reales** `MODIS_MOD13Q1`, 2018–2023) · INGEMMET geología/fallas **agregadas**. **Ninguna fuente quedó en fallback.**

---

## 3. Mapa de fuentes por persona

| Persona | Fuente | Tabla(s) Bronze |
|---|---|---|
| **Nilmar** | Open-Meteo (clima) | `bronze_openmeteo_horario` |
| **Lucero** | INDECI / SINPAD | `bronze_indeci_full`, `bronze_indeci_lima_huaicos`, `bronze_sinpad_georef` |
| **Piero** | IGP (lahares/estaciones) | `bronze_igp_estaciones` |
| **Jose** | DEM + INGEMMET | DEM `.tif` + `bronze_ingemmet_geologia`/`_fallas` |
| **Ana** | NASA GPM + MODIS | `bronze_gpm_precipitation`, `bronze_modis_ndvi` |

---

## 4. Esquemas (tablas clave)

- **`bronze_openmeteo_horario`** (16): `datetime_hora, temperature_2m, relative_humidity_2m, precipitation, wind_speed_10m, wind_direction_10m, surface_pressure, et0_fao_evapotranspiration, estacion, latitud, longitud, anio` + linaje.
- **`bronze_indeci_lima_huaicos`** (55): `fecha__de_la_emer, año, mes, cod._distrito, dpto., prov., dist., emergencia, …` + linaje. Fechas día-a-día confiables 2003–2020.
- **`bronze_sinpad_georef`** (84): numéricas `double` + `latitud/longitud` (100% válidas), `geometry_wkt`, `anio` (2010–2023), `archivo_origen`.
- **`bronze_gpm_precipitation`** (real): `fecha, hora, latitud, longitud, precipitacion_mm_hr, archivo_origen, fuente='NASA_GPM_IMERG'` + linaje.
- **`bronze_modis_ndvi`** (real): `archivo_origen, fecha, ndvi_media, ndvi_mediana, ndvi_std, ndvi_p10, ndvi_p90, n_pixeles_validos, latitud_centro, longitud_centro, fuente` + linaje. **Filtrar `archivo_origen LIKE '%NDVI%'`** (138 NDVI; descartar 139 VI_Quality).
- **`bronze_ingemmet_geologia/_fallas`**: `OBJECTID, CODI, DESCRIP, (NAME, UNIDAD, HOJA), SHAPE.*, lon_centroide, lat_centroide, geometry_wkt` + linaje.

---

## 5. Auditoría temporal (cobertura por fuente)

| Fuente | Rango | Veredicto |
|---|---|---|
| openmeteo_horario | 2003–2023 continuo, sin huecos (~26,280/año) | ✅ |
| indeci_full / lima_huaicos | 2003–2020 | ✅ |
| sinpad_georef | 2010–2023 (vía `anio`) | ✅ (col `fecha` 85% nula → usar `anio`) |
| gpm_precipitation | 2026-06-25 (muestra reciente real) | ✅ por diseño (no histórico) |
| modis_ndvi | 2017-12 → 2023-12 | ✅ 2018–2023 |
| ingemmet/igp | estáticos/snapshot | — sin período |

> **Riesgo de modelado (escalado al grupo):** GPM/MODIS reales son **recientes**; el entrenamiento usa precipitación de **Open-Meteo** (real 2003–2023) y NDVI MODIS 2018–2023 como feature estático.

---

## 6. Cómo consultar (rápido)

```python
# kernel "Python 3.11 (BigData Bronze)"
import local_setup as s          # re-registra automáticamente todas las tablas
s.spark.sql("SHOW TABLES IN proyectobigdata").show(50, truncate=False)
s.spark.table("proyectobigdata.bronze_gpm_precipitation").show()     # 60 reales
```
