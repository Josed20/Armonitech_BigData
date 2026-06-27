# Reporte de migración y ejecución — Capa Bronze en LOCAL

**Proyecto:** Sistema de predicción de huaicos (Big Data, ESAN) · Arquitectura medallion (Bronze → Silver → Gold → Modelos)
**Fecha:** 25 jun 2026 · **Máquina:** Windows 11 · **Objetivo:** correr la capa Bronze 100% local con PySpark + Delta Lake, **sin Databricks**.

> Resultado: **los notebooks Bronze (NB00 → NB01 → NB02, + NB00B/C/D) corren completos** y dejan **10 tablas Delta** persistentes, con **GPM y MODIS REALES de NASA** e **INGEMMET**. Ver datos en [`REPORTE_DATA_NB00.md`](REPORTE_DATA_NB00.md).
>
> **Actualización (datos reales):** ya no hay fallback — se agregaron INGEMMET (geología/fallas), GPM IMERG real y MODIS NDVI real 2018–2023. Detalle en la **sección 8**.

---

## 1. Qué se hizo (resumen)

1. Se montó un **entorno local** equivalente a Databricks: JDK 17 + Hadoop/winutils + PySpark 3.5.1 + Delta Lake 3.2.0.
2. Se diagnosticaron y resolvieron **6 bloqueos de entorno** y **4 problemas de datos/código** (detalle abajo).
3. Se ejecutaron en orden **NB00 → NB01 → NB02** con `nbconvert`, validando filas y esquemas.
4. Se dejó la data **persistente y respaldada** para no volver a descargar de las APIs.

---

## 2. Entorno local instalado

| Componente | Versión | Ruta |
|---|---|---|
| JDK | 17.0.12 | `C:\Users\marks\BigDataEnv\jdk-17.0.12` |
| Hadoop (winutils) | 3.3.6 | `C:\Users\marks\BigDataEnv\hadoop-3.3.6` |
| **Python (para Spark)** | **3.11.9** | `C:\Users\marks\BigDataEnv\venv311` (venv) |
| PySpark | 3.5.1 | dentro del venv311 |
| Delta Lake | 3.2.0 | JAR en `pyspark/jars` del venv |
| Kernel Jupyter | `bigdata311` | "Python 3.11 (BigData Bronze)" |

**Variables de entorno (usuario, persistentes):**
```
JAVA_HOME              = C:\Users\marks\BigDataEnv\jdk-17.0.12
HADOOP_HOME            = C:\Users\marks\BigDataEnv\hadoop-3.3.6
PYSPARK_PYTHON         = C:\Users\marks\BigDataEnv\venv311\Scripts\python.exe
PYSPARK_DRIVER_PYTHON  = C:\Users\marks\BigDataEnv\venv311\Scripts\python.exe
```
El kernel `bigdata311` además lleva estas variables **embebidas** en su `kernel.json`, así que funciona igual desde VS Code que desde `nbconvert`.

---

## 3. Bloqueos resueltos (entorno)

| # | Problema | Causa | Solución |
|---|---|---|---|
| 1 | JAR de Delta no descargaban (`PKIX path building failed`) | Norton intercepta SSL; Java no valida el cert de Maven | Descargar `delta-spark` y `delta-storage` 3.2.0 a mano al classpath de PySpark |
| 2 | `Java gateway exited` / `no se encontró Python` | Alias de ejecución de Python de Windows (Microsoft Store) | Fijar `PYSPARK_PYTHON` a la ruta real del `python.exe` |
| 3 | `No module named 'distutils'` | Python 3.13 eliminó `distutils` | `pip install setuptools` |
| 4 | **Worker crashea (`WinError 10038`)** | **PySpark 3.5.1 NO soporta Python 3.13** | **Instalar Python 3.11 + venv dedicado** |
| 5 | `Connection reset` al escribir 1.14M filas | Faltaba `pyarrow` (Spark caía a modo lento) | `pip install pyarrow` en el venv |
| 6 | `PYTHON_VERSION_MISMATCH` (driver 3.13 vs worker 3.11) | `nbconvert` usaba el kernel del sistema (3.13) | Registrar y usar el kernel `bigdata311` (3.11) |

---

## 4. Problemas de datos/código corregidos

> Estos sí tocaron código; se documentan para trazabilidad. Las correcciones son seguras para una capa Bronze (cruda).

### `local_setup.py` (motor local)
- **Carga de Delta sin red:** si los JAR ya están en el classpath, arranca sin resolver desde Maven (evita el bloqueo SSL).
- **Auto-redescubrimiento de tablas Delta:** el catálogo local es *en memoria* (no persiste entre sesiones). Se agregó una rutina que, al arrancar, **re-registra automáticamente** las carpetas Delta del warehouse como `proyectobigdata.<tabla>`. Así cada sesión ve los datos **sin re-ingestar ni re-descargar**.

### `NB01_bronze_consolidation_LOCAL.ipynb`
- **`FECHA` con tipos mezclados** (fecha en unos años, texto en otros) rompía la inferencia de esquema de Spark → se normalizan las columnas de texto/objeto a `string`.
- **Colisión de columnas por mayús/minús** (`ANHO` vs `anho`, ~77 pares) → se pasan los nombres a minúscula y se **fusionan (coalesce)** los duplicados. Resultado: 167 → 84 columnas, sin perder datos.

### `NB02_bronze_quality_checks_LOCAL.ipynb`
- **Nombres con punto** (`dpto.`, `prov.`, `dist.`, `cod._distrito`) rompían `F.col()` → se escapan con backticks.
- **Conversión ancha + Arrow** fallaba → se usa `collect()` con alias seguros (`c0, c1, …`).
- **Columna de linaje excluida del null-check** (ver bug abierto #1 abajo).

---

## 5. ⚠️ Qué tener en cuenta al trabajar en LOCAL (checklist)

1. **Usa SIEMPRE el kernel `Python 3.11 (BigData Bronze)`** en VS Code (arriba a la derecha). El Python 3.13 del sistema **NO** sirve para PySpark 3.5.1.
2. **No ejecutes el mismo notebook dos veces a la vez.** El metastore local (Derby) admite **una sola sesión de Spark**; correr en paralelo (p.ej. nbconvert + "Run All") choca y falla.
3. **La primera ejecución necesita internet** (descarga JAR de Delta una vez y llama a las APIs Open-Meteo/INGEMMET/IGP). Las siguientes leen del warehouse.
4. **Norton / antivirus:** puede avisar por `winutils.exe`/`java.exe`. Elegir **Permitir/Confiar**, nunca "Cuarentena". Causó además el fallo SSL inicial (HTTPS scanning).
5. **Faltan datos GPM y MODIS reales** en `data_bronze_upload\`: NB00 usa *fallback* (precipitación diaria de Open-Meteo). Si quieres los reales, copia los archivos a `data_bronze_upload\gpm\` y `\modis\`.
6. **Codificación:** Windows usa cp1252; al correr scripts sueltos exporta `PYTHONUTF8=1` para que los emojis de los `print` no rompan. (En notebooks no hace falta.)
7. **Empezar de cero:** borrar la carpeta `spark_warehouse\` (y `metastore_db\` si existe) y re-ejecutar NB00.
8. **Respaldo:** copia de las tablas en `C:\Users\marks\BigDataEnv\backups\spark_warehouse_bronze_20260625`.

---

## 6. 🐞 Bugs abiertos (requieren decisión + re-ejecución)

1. **`_source_file` es tipo `void`** en las tablas INDECI (y `double` nulo en Open-Meteo): no se puede leer/agregar. La crea `guardar_tabla_delta` (NB00) sin valor/tipo. *Impacto bajo* — el linaje útil (`_ingest_ts`, `_source_system`, `_run_id`) sí funciona. Para corregir hay que ajustar NB00 y re-ingestar.
2. **`bronze_sinpad_georef` no tiene columnas de linaje** (`_ingest_ts`, `_source_system`, `_run_id`): NB01 la escribe con `saveAsTable` directo sin pasar por `guardar_tabla_delta`.

---

## 7. Cómo re-ejecutar (referencia rápida)

Desde PowerShell, en `01_Bronze_local`, con el venv:
```powershell
$venv="C:\Users\marks\BigDataEnv\venv311\Scripts\python.exe"
$env:JAVA_HOME="C:\Users\marks\BigDataEnv\jdk-17.0.12"
$env:HADOOP_HOME="C:\Users\marks\BigDataEnv\hadoop-3.3.6"
$env:PYSPARK_PYTHON=$venv; $env:PYSPARK_DRIVER_PYTHON=$venv; $env:PYTHONUTF8="1"
& $venv -m jupyter nbconvert --to notebook --execute --inplace `
  --ExecutePreprocessor.kernel_name=bigdata311 --ExecutePreprocessor.timeout=2400 `
  NB00_bronze_ingesta_apis_LOCAL.ipynb   # luego NB01..., NB02...
```
O en VS Code: abrir cada `.ipynb`, seleccionar kernel **"Python 3.11 (BigData Bronze)"** y *Run All*, en orden NB00 → NB01 → NB02.

---

## 8. 🛰️ Ampliación: INGEMMET + GPM/MODIS REALES (NB00B / NB00C / NB00D)

Se eliminaron los *fallback* sintéticos. Tres notebooks nuevos traen las fuentes que faltaban:

| Notebook | Trae | Resultado |
|---|---|---|
| `NB00B_bronze_ingemmet_LOCAL.ipynb` | INGEMMET geocatmin (WFS/ArcGIS) | `bronze_ingemmet_geologia` (155) + `bronze_ingemmet_fallas` (33) |
| `NB00C_bronze_gpm_LOCAL.ipynb` | NASA GPM IMERG (GESDISC) | `bronze_gpm_precipitation` **real** = `NASA_GPM_IMERG` (60, 2026-06-25) |
| `NB00D_bronze_modis_LOCAL.ipynb` | NASA MODIS NDVI (AppEEARS) | `bronze_modis_ndvi` **real** 2018–2023 (277 = 138 NDVI + 139 VI_Quality) |

### Credenciales NASA (Earthdata)
- Guardadas en **variables de entorno** (User) y en `kernel.json` del kernel `bigdata311` → **fuera del repo git** (los notebooks leen `os.environ["NASA_USER"]`/`["NASA_PASSWORD"]`, ya no hardcodeadas).
- Requiere autorizar la app **"NASA GESDISC DATA ARCHIVE"** en Earthdata para GPM.

### Fixes aplicados en NB00B/C/D (adaptación local que faltaba)
1. **`guardar_tabla_delta` + `HTTP`** no existían en estos notebooks (venían del NB00 grande) → **portados a `local_setup.py`** (disponibles vía import para todos). De paso, `_source_file` ahora se guarda como **string** (evita el bug `void`).
2. **Variables de config faltantes** en el bootstrap local → definidas: `GPM_PATH`/`MODIS_PATH` (desde `BRONZE_BASE`), `LAT_MIN/LAT_MAX/LON_MIN/LON_MAX` (bbox Lima Este), `FECHA_INICIO/FECHA_FIN`.
3. **Imports faltantes** en celdas de parseo: `numpy`, `pandas`, `h5py`, `rasterio`, `os`.
4. **Parseo de fecha**:
   - GPM: el nombre IMERG trae fecha+hora unidas por guiones (`…3IMERG.20260625-S043000-…`) → regex `(\d{8})-S(\d{2})…`.
   - MODIS: AppEEARS nombra `doyYYYYDDD` (no `AYYYYDDD`) → regex `doy(\d{4})(\d{3})` + `datetime.date`.
5. **MODIS histórico**: payload AppEEARS fijado a `01-01-2018`/`12-31-2023`.
6. **Descarga robusta MODIS**: idempotente (saltea TIF ya bajados) + reintento ante cortes de red (`ChunkedEncodingError`); reanudable con el `task_id` ya completado para no re-encolar.

### Pendientes señalados
- **MODIS** mezcla 2 capas: filtrar `archivo_origen LIKE '%NDVI%'` (138 reales) en Silver. *(Ya resuelto en `02_Silver_local`.)*
- **GPM/MODIS reales son recientes**: no se solapan con eventos 2003–2020 → entrenamiento usa Open-Meteo (lluvia) + MODIS 2018–2023 (NDVI estático). GPM = demo tiempo-real.
