# Etapa 1 — Capa Bronze (ingesta cruda)

**Proyecto:** Sistema de predicción de huaicos · Big Data Analytics, ESAN
**Arquitectura:** medallion (Bronze → Silver → Gold → Modelos) · **100% local** (PySpark 3.5.1 + Delta Lake 3.2.0)
**Esquema de tablas:** `proyectobigdata.bronze_*`

---

## 1. Qué es la capa Bronze

Bronze es la **zona de aterrizaje del dato crudo**: cada fuente se descarga/lee y se guarda **tal como llega**, sin transformar el contenido. Lo único que se agrega son **columnas de linaje** (metadatos de trazabilidad) y una **tabla de auditoría**. Regla del estándar medallion: *ingerir todo, no perder nada, registrar de dónde vino*.

Por eso en Bronze **casi no hay variables nuevas**: las features (pendiente, NDVI, distancias, etc.) se fabrican recién en Silver y Gold.

---

## 2. Cómo se sacó cada fuente (método de extracción)

| Fuente | Responsable | Método de extracción | Formato crudo |
|---|---|---|---|
| Open-Meteo (clima ERA5) | Nilmar | API pública `archive-api.open-meteo.com` (requests), por año y por estación | JSON |
| INDECI (emergencias) | Lucero | Archivo XLSX local (pandas); se detectó el encabezado en la fila 3 | XLSX |
| SINPAD (georef. eventos) | Lucero | 14 shapefiles (2010–2023) consolidados con geopandas (coalesce de nombres) | SHP |
| INGEMMET geología | Jose | API geocatmin ArcGIS, servicio `SERV_MAPAS_GEOLOGICOS`, capa 11 | GeoJSON |
| INGEMMET fallas | Jose | Misma API, capa 8 | GeoJSON |
| DEM (elevación) | Jose | Archivos GeoTIFF locales (se usan en Silver, no generan tabla Bronze) | GeoTIFF |
| MODIS NDVI | Ana | API NASA AppEEARS (login Earthdata, tarea asíncrona) | GeoTIFF |
| GPM IMERG | Ana | NASA Earthdata: búsqueda CMR + descarga con curl/netrc | HDF5 |
| IGP estaciones | Piero | API `grd.igp.gob.pe` (snapshot tiempo real) | JSON |

---

## 3. Cuánto hay de cada fuente (filas) y cuánto pesa

> Pesos medidos sobre el repo: datos crudos en `data_bronze_upload/` (1.5 GB) y tablas Delta en `spark_warehouse/proyectobigdata.db/` (153 MB total). El Delta pesa mucho menos que el crudo porque es columnar y comprimido (Parquet), y porque para satélite/raster la tabla guarda valores agregados, no el píxel crudo.

| Tabla Bronze | Filas | Peso tabla Delta | Peso crudo de origen |
|---|---:|---:|---|
| `bronze_openmeteo_horario` | 552,240 | 5.4 MB | (API, sin archivo local) |
| `bronze_indeci_full` | 96,528 | 3.0 MB | XLSX ≈ 18 MB (carpeta `sinpad/` 229 MB) |
| `bronze_sinpad_georef` | 93,791 | 4.2 MB | shapefiles (carpeta `sinpad/` 229 MB) |
| `bronze_indeci_lima_huaicos` | 1,047 | 372 KB | (derivada del XLSX) |
| `bronze_modis_ndvi` | 277 | 624 KB | GeoTIFF `modis/` 1.3 GB (278 archivos) |
| `bronze_ingemmet_geologia` | 155 | 7.6 MB | GeoJSON `ingemmet/` 16 MB |
| `bronze_gpm_precipitation` | 60 | 388 KB | HDF5 `gpm/` 38 MB (3 archivos) |
| `bronze_ingemmet_fallas` | 33 | 416 KB | GeoJSON `ingemmet/` 16 MB |
| `bronze_igp_estaciones` | 6 | 36 KB | (API, snapshot) |
| `bronze_ingestion_log` | 15 | 212 KB | (auditoría interna) |

**Crudo por carpeta:** `modis/` 1.3 GB · `sinpad/` 229 MB · `gpm/` 38 MB · `ingemmet/` 16 MB · `dem/` 7.8 MB.

> Nota: MODIS pesa 1.3 GB en crudo (278 GeoTIFF) pero la tabla Delta son 624 KB, porque Bronze guarda el **NDVI resumido por escena**, no el ráster completo. El ráster completo se reprocesa a NDVI por píxel en Silver.

---

## 4. Qué columnas se crearon en el Delta Log (linaje)

Cada tabla Bronze se escribió con la función `guardar_tabla_delta`, que añade **4 columnas de linaje** a las columnas originales de la fuente:

| Columna de linaje | Tipo | Para qué sirve |
|---|---|---|
| `_ingest_ts` | string (timestamp) | cuándo se ingirió la fila |
| `_source_system` | string | de qué fuente vino (ej. `openmeteo`, `ingemmet`) |
| `_source_file` | string * | archivo de origen (cuando aplica) |
| `_run_id` | string | identificador único de la corrida de ingesta |

Verificado en el `_delta_log` de cada tabla: las 4 columnas están presentes en **8 de las 10 tablas**.

**Excepciones (a corregir):**
- `bronze_sinpad_georef` y `bronze_ingestion_log` **no** llevan columnas de linaje: la primera se escribió directo en NB01 sin pasar por el helper; la segunda es la propia tabla de auditoría.
- `_source_file` quedó tipado como `double` (nulo) en vez de `string` en las tablas de NB00 — bug menor de tipado, no afecta el dato útil (`_ingest_ts`/`_source_system`/`_run_id` sí funcionan).

### Tabla de auditoría `bronze_ingestion_log`

Append-only, una fila por cada ingesta. Columnas:

`run_id`, `tabla`, `fuente`, `filas`, `estado` (OK/ERROR), `segundos`, `detalle`, `ts_registro`.

Permite responder "¿cuántas filas escribió cada fuente, en cuánto tiempo y con qué estado?" sin abrir las tablas.

---

## 5. Resumen

- **9 fuentes reales** ingeridas (sin datos sintéticos) + 1 tabla de auditoría = **10 tablas Delta**.
- **Bronze no transforma el dato**: solo lo aterriza y lo rastrea con 4 columnas de linaje.
- Tamaño total: **1.5 GB** de crudo → **153 MB** en Delta.
- Cobertura temporal: clima y eventos **2003–2023**; MODIS **2018–2023**; GPM muestra reciente; geología/DEM estáticos.
- Siguiente etapa (Silver): limpieza, estandarización de nombres (`latitude`/`longitude`), reproyección a metros (UTM 18S) y **derivación de las primeras variables** (pendiente, NDVI por píxel, etc.).
