# Capítulo 1 — Capa Bronze (ingesta del dato crudo)

**Proyecto:** Sistema de alerta temprana de huaicos · Lima Este, Perú
**Curso:** Big Data Analytics · ESAN
**Arquitectura:** Medallion (Bronze → Silver → Gold → Modelos) · **100% local** (PySpark 3.5.1 + Delta Lake 3.2.0, sin Databricks)
**Esquema de tablas:** `proyectobigdata.bronze_*`

> Todos los números (filas, pesos, fechas, formatos) de este documento fueron **medidos directamente sobre el repositorio**, no estimados.

---

## 1. Qué es la capa Bronze (y qué NO hace)

Bronze es la **zona de aterrizaje del dato crudo**. Cada fuente se descarga o se lee y se guarda **tal como llega**, sin transformar su contenido. Es el primer eslabón de la arquitectura medallion y su regla es simple:

> **Ingerir todo, no perder nada, registrar de dónde vino.**

Lo único que se le añade al dato son **4 columnas de linaje** (trazabilidad) y una **tabla de auditoría** que registra cada corrida de ingesta. Por diseño, **en Bronze casi no se crean variables nuevas**: la pendiente del terreno, el NDVI por píxel, las distancias a quebradas o fallas, etc., se fabrican recién en **Silver** y **Gold**. Bronze solo conserva la materia prima y su procedencia.

Esto es importante para la sustentación: si alguien pregunta "¿por qué Bronze no tiene features?", la respuesta es que **no es su rol** — separar la ingesta (Bronze) del procesamiento (Silver/Gold) es justamente lo que hace robusta y auditable a la arquitectura medallion.

---

## 2. Área de estudio

Toda la ingesta se acota a una **ventana geográfica de Lima Este** (cuencas del Rímac y Huaycoloro), la zona históricamente más golpeada por huaicos:

| Parámetro | Valor |
|---|---|
| Longitud (oeste–este) | **−76.85° a −76.55°** |
| Latitud (sur–norte) | **−12.05° a −11.75°** |
| Distritos cubiertos | Lurigancho, **Chosica**, Chaclacayo, Ate, Santa Anita |
| Centro de referencia | Chosica (**−11.9333, −76.7000**) |
| Cuencas | Rímac, Huaycoloro |

Esta ventana (el *bounding box* `BBOX`) se reutiliza para recortar la geología de INGEMMET, el clima de Open-Meteo y los rásteres satelitales. La referencia metodológica del área es Rozas-Flores et al. (2023), Chaclacayo–Chosica.

---

## 3. Las 9 fuentes reales (sin datos sintéticos)

El proyecto ingiere **9 fuentes de datos reales** más **1 tabla de auditoría**, dando **10 tablas Delta** en total. Cada integrante del equipo se encargó de una o varias fuentes.

### 3.1 Resumen de extracción

| Fuente | Responsable | Método de extracción | Formato crudo | Cobertura temporal |
|---|---|---|---|---|
| **Open-Meteo** (clima ERA5) | Nilmar | API pública `archive-api.open-meteo.com` (requests), por año y por estación | JSON | **2003-01-01 → 2023-12-31** |
| **INDECI / SINPAD integrado** (emergencias) | Lucero | XLSX local con pandas; encabezado detectado en la **fila 3** | XLSX | **2003–2020** |
| **SINPAD georreferenciado** (eventos) | Lucero | 14 shapefiles anuales consolidados con geopandas | SHP | **2010–2023** |
| **INGEMMET geología** | Jose | API geocatmin ArcGIS, servicio `SERV_MAPAS_GEOLOGICOS`, **capa 11** | GeoJSON | estático |
| **INGEMMET fallas** | Jose | Misma API ArcGIS, **capa 8** | GeoJSON | estático |
| **DEM** (elevación) | Jose | GeoTIFF locales (NASADEM y SRTM 30 m) | GeoTIFF | estático |
| **MODIS NDVI** (vegetación) | Ana | API NASA **AppEEARS** (login Earthdata, tarea asíncrona) | GeoTIFF | **dic-2017 → dic-2023** |
| **GPM IMERG** (lluvia satelital) | Ana | NASA Earthdata: búsqueda **CMR** + descarga con curl/netrc | HDF5 | muestra reciente (jun-2026) |
| **IGP estaciones** | Piero | API `cendeha.igp.gob.pe` (snapshot tiempo real) | JSON | snapshot |

### 3.2 Detalle por fuente

**Open-Meteo (clima ERA5).** Es la **columna vertebral temporal** del proyecto. Se descarga por año y por estación dentro del bounding box, con variables **horarias** (`temperature_2m`, `precipitation`) y **diarias** (`precipitation_sum`, `rain_sum`). El reanálisis ERA5 da una serie continua 2003–2023 sin huecos, lo que después permite construir los *lags* de lluvia del modelo temporal. → `bronze_openmeteo_horario` (**552,240 filas**).

**INDECI / SINPAD integrado (emergencias).** Proviene del XLSX oficial `BD-EMER-Y-DAÑOS-INTEGRADA-2003-2020-validada.xlsx`. De aquí se filtra la tabla clave del proyecto: **los huaicos** (`bronze_indeci_lima_huaicos`, **1,047 eventos**), seleccionando emergencias de tipo "HUAYCO" en provincias de Lima/Huarochirí. → `bronze_indeci_full` (**96,528 filas**).

**SINPAD georreferenciado.** 14 shapefiles anuales (2010–2023) con la ubicación puntual de las emergencias, unidos con geopandas (resolviendo choques de nombres de columnas con *coalesce*). Aporta la **geometría** de los eventos. → `bronze_sinpad_georef` (**93,791 filas**).

**INGEMMET geología y fallas.** Mapas geológicos y de fallas activas vía la API ArcGIS de geocatmin (capas 11 y 8). Definen la **litología** (tipo de roca/suelo) y la cercanía a fallas, variables clave de susceptibilidad. → `bronze_ingemmet_geologia` (**155 filas**), `bronze_ingemmet_fallas` (**33 filas**).

**DEM (modelo de elevación).** Dos GeoTIFF a 30 m de resolución (NASADEM y SRTM) más la red de cauces (`waterways_chosica.geojson`). No genera tabla Bronze: se consume directamente en Silver para derivar pendiente, orientación, curvaturas, TWI, TRI.

**MODIS NDVI (vegetación).** 278 tiles GeoTIFF, uno cada 16 días, de **dic-2017 a dic-2023**, descargados de AppEEARS. El NDVI mide cobertura vegetal: suelo desnudo = más propenso a deslizar. → `bronze_modis_ndvi` (**277 filas**: NDVI resumido por escena).

**GPM IMERG (lluvia satelital).** 5 archivos HDF5 de media hora, fechados el **25-jun-2026**. Es una **muestra reciente** usada para validar el pipeline de lluvia satelital de extremo a extremo (no una serie histórica larga). → `bronze_gpm_precipitation` (**60 filas**).

**IGP estaciones.** Catálogo de 6 estaciones meteorológicas del Instituto Geofísico del Perú en las cuencas Rímac y Huaycoloro (con coordenadas, altitud y cuenca). Es un *snapshot* del catálogo, no una serie. → `bronze_igp_estaciones` (**6 filas**).

---

## 4. Parámetros técnicos de la ingesta

Para reproducibilidad, los parámetros fijados en el notebook de ingesta (`NB00_bronze_ingesta_apis_LOCAL.ipynb`):

```
Ventana temporal:   FECHA_INICIO = 2003-01-01   ·   FECHA_FIN = 2023-12-31
Bounding box:       LON_MIN,LON_MAX = -76.85, -76.55
                    LAT_MIN,LAT_MAX = -12.05, -11.75
Open-Meteo horario: temperature_2m, precipitation
Open-Meteo diario:  precipitation_sum, rain_sum
Centro de descarga: Chosica (-11.9333, -76.7000)
```

**Estaciones IGP (Lima Este)** — las 6 estaciones del catálogo, todas en cuenca Rímac salvo una en Huaycoloro:

| Latitud | Longitud | Altitud (msnm) | Cuenca |
|---:|---:|---:|---|
| −11.9000 | −76.7500 | 590 | Rímac |
| −11.9167 | −76.8167 | 480 | Rímac |
| −11.9333 | −76.7000 | 852 | Rímac |
| −11.9500 | −76.7833 | 615 | Huaycoloro |
| −11.9667 | −76.7667 | 890 | Rímac |
| −11.9833 | −76.8333 | 540 | Rímac |

---

## 5. Linaje y auditoría (trazabilidad)

Cada tabla Bronze se escribió con la función `guardar_tabla_delta`, que añade **4 columnas de linaje** sobre las columnas originales de la fuente:

| Columna | Tipo | Para qué sirve |
|---|---|---|
| `_ingest_ts` | string (timestamp) | cuándo se ingirió la fila |
| `_source_system` | string | de qué fuente vino (ej. `openmeteo`, `ingemmet`) |
| `_source_file` | string | archivo de origen (cuando aplica) |
| `_run_id` | string | identificador único de la corrida de ingesta |

Además existe la tabla de auditoría **`bronze_ingestion_log`** (append-only, una fila por ingesta) con columnas `run_id`, `tabla`, `fuente`, `filas`, `estado` (OK/ERROR), `segundos`, `detalle`, `ts_registro`. Permite responder *"¿cuántas filas escribió cada fuente, en cuánto tiempo, con qué estado?"* sin abrir las tablas.

**Salvedad honesta (verificada en el `_delta_log`):** el linaje está completo en 8 de las 10 tablas. En `bronze_sinpad_georef` y en el propio log no está (la primera se escribió directo sin pasar por el helper; el log es la auditoría misma), y `_source_file` quedó mal tipado (`double` nulo en vez de `string`) en las tablas de NASA — bug menor que no afecta el dato útil (`_ingest_ts`, `_source_system`, `_run_id` sí funcionan).

---

## 6. Volumen: cuánto pesa cada cosa

### 6.1 Filas y peso por tabla Delta

| Tabla Bronze | Filas | Peso Delta |
|---|---:|---:|
| `bronze_openmeteo_horario` | 552,240 | 5.4 MB |
| `bronze_indeci_full` | 96,528 | 3.0 MB |
| `bronze_sinpad_georef` | 93,791 | 4.2 MB |
| `bronze_indeci_lima_huaicos` | 1,047 | 372 KB |
| `bronze_modis_ndvi` | 277 | 624 KB |
| `bronze_ingemmet_geologia` | 155 | 7.6 MB |
| `bronze_gpm_precipitation` | 60 | 388 KB |
| `bronze_ingemmet_fallas` | 33 | 416 KB |
| `bronze_igp_estaciones` | 6 | 36 KB |
| `bronze_ingestion_log` | 15 | 212 KB |

### 6.2 Peso del dato crudo de origen

| Carpeta | Peso | Nº de archivos |
|---|---:|---:|
| `modis/` | **1.3 GB** | 285 (278 GeoTIFF NDVI) |
| `sinpad/` | 229 MB | 57 (shapefiles) |
| `gpm/` | 38 MB | 5 HDF5 |
| `ingemmet/` | 16 MB | 2 GeoJSON |
| `dem/` | 7.8 MB | 3 |
| **TOTAL crudo** | **≈ 1.5 GB** | |

### 6.3 La compresión Delta (dato para la expo)

El dato crudo pesa **≈ 1.5 GB**, pero el total de tablas Delta es **≈ 153 MB**. Dos motivos:

1. **Delta es columnar y comprimido (Parquet)** → menos peso que el crudo equivalente.
2. **Para satélite/ráster, Bronze guarda valores agregados, no el píxel crudo.** El caso extremo: MODIS pesa **1.3 GB** en 278 GeoTIFF, pero su tabla Delta son solo **624 KB**, porque se guarda el NDVI **resumido por escena**. El ráster completo se reprocesa píxel por píxel recién en Silver.

---

## 7. Bugs encontrados y corregidos en Bronze

Estos problemas **solo aparecieron al tocar la data real** (no se veían en el código teórico), y son un buen ejemplo de "ingeniería de datos de verdad" para la sustentación:

1. **INDECI — encabezado mal ubicado.** El Excel traía el encabezado real en la **fila 3**; al leerlo normal, las columnas salían como `Unnamed`. Además la columna de tipo se llamaba `emergencia` (no "tipo") y el valor era **"HUAYCO"** (no "huaico"). Al corregir las tres cosas, los huaicos filtrados subieron a **1,047**.
2. **SINPAD — tipos inconsistentes.** La columna `FECHA` mezclaba tipos (se forzó a string) y había choques de mayúsculas entre `ANHO`/`anho` (se resolvió con `coalesce` en minúsculas).
3. **GPM — import faltante.** La extracción del HDF5 fallaba con `name 'np' is not defined`; se agregó `import numpy as np`.

---

## 8. Limitaciones y salvedades honestas

- **GPM es una muestra reciente, no serie histórica.** Los 5 HDF5 son de jun-2026; sirvieron para validar el pipeline de lluvia satelital, pero la serie de lluvia que alimenta los modelos viene de **Open-Meteo** (2003–2023), que sí es continua.
- **MODIS arranca en dic-2017**, así que el NDVI por píxel solo cubre 2018–2023; para fechas anteriores se usa el promedio climatológico.
- **Linaje incompleto en 2 tablas** (ver §5), pendiente de homogenizar.
- **Solapamiento de nombres** entre `bronze_indeci_full` (XLSX integrado SINPAD 2003–2020) y `bronze_sinpad_georef` (shapefiles 2010–2023): son fuentes distintas del mismo fenómeno (una tabular, otra geográfica); conviene aclararlo al exponer.

---

## 9. Resumen ejecutivo

- **9 fuentes reales** + 1 tabla de auditoría = **10 tablas Delta** en el esquema `proyectobigdata.bronze_*`.
- **Bronze no transforma el dato**: solo lo aterriza y lo rastrea con 4 columnas de linaje.
- Tamaño: **≈ 1.5 GB** de crudo → **≈ 153 MB** en Delta.
- **Cobertura temporal:** clima y eventos **2003–2023**; MODIS **2018–2023**; GPM muestra reciente; geología, fallas y DEM **estáticos**.
- **Área:** ventana de Lima Este (Lurigancho, Chosica, Chaclacayo, Ate, Santa Anita), cuencas Rímac y Huaycoloro.
- **Siguiente etapa (Silver):** limpieza, estandarización de nombres canónicos (`latitude`/`longitude`), reproyección a metros (UTM 18S) y derivación de las primeras variables (pendiente, NDVI por píxel, distancias).

---

### Archivos de referencia

- Notebooks: `Codigo/01_Bronze_local/NB00_bronze_ingesta_apis_LOCAL.ipynb` (APIs), `NB00B/C/D` (INGEMMET, GPM, MODIS), `NB01_bronze_consolidation_LOCAL.ipynb`, `NB02_bronze_quality_checks_LOCAL.ipynb`.
- Motor local: `Codigo/01_Bronze_local/local_setup.py`.
- Datos crudos: `data_bronze_upload/` · Tablas Delta: `spark_warehouse/proyectobigdata.db/bronze_*`.
- Documento base: `Documentacion/ETAPA1_Bronze.md`.
</content>
</invoke>
