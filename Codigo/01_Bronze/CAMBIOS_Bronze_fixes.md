# Fixes aplicados a la capa Bronze

**Fecha:** 25 jun 2026 · **Alcance:** `01_Bronze/NB00`, `NB02` · **Respaldo:** `01_Bronze/_backup_pre_fix/`

Base: buenas prácticas medallion/Delta de Databricks y Delta Lake — Bronze debe ser *crudo, append-only, sin perder nada y con metadatos de linaje* (ingestion_timestamp, source_system, source_file), ingesta idempotente y observabilidad. Referencias al final.

---

## Qué cambié y por qué

### NB00 — Ingesta (celda de helpers, celda 5)

1. **Columnas de linaje en TODAS las tablas Bronze.** `guardar_tabla_delta` ahora añade automáticamente `_ingest_ts`, `_source_system`, `_source_file` y `_run_id` a cada tabla. Es el estándar medallion ("track metadata, lose nothing") y antes no existían. No alteran el dato de origen; solo lo trazan.

2. **Tabla de auditoría `bronze_ingestion_log` (nueva).** Cada ingesta registra una fila append-only con `run_id, tabla, fuente, filas, estado, segundos, detalle, ts_registro`. Esto **materializa en código el `ingestion_log` que el paper ya afirmaba tener** pero que no estaba implementado en estos notebooks. Da observabilidad e idempotencia por corrida.

3. **`RUN_ID` único por corrida.** Identificador `YYYYMMDDThhmmss_xxxxxxxx` para trazar y comparar ejecuciones.

4. **Sesión HTTP con reintentos + backoff exponencial** (`crear_sesion_http`, objeto `HTTP`). Reemplacé los `requests.get(...)` de Open-Meteo, INGEMMET e IGP por `HTTP.get(...)` (7 llamados). Antes, un 429/503 puntual rompía la ingesta; ahora reintenta ante `429/500/502/503/504`.

5. **Apache Arrow activado** (`spark.sql.execution.arrow.pyspark.enabled`). Acelera mucho la conversión pandas→Spark, clave para la tabla Open-Meteo (~1.14M filas), que era el cuello de botella.

6. **Conversión pandas→Spark robusta.** Si la inferencia de tipos falla (columnas mixtas/None), hace fallback a esquema string en vez de abortar la ingesta. También captura errores y los registra en el log con estado `ERROR` (antes un fallo no quedaba rastreado).

7. **Celda final de auditoría.** Nueva celda que muestra el resumen de la corrida (`bronze_ingestion_log` filtrado por `RUN_ID`) y el historial agregado por fuente.

### NB02 — Quality checks (sección 7, nueva)

8. **Auditoría de ingesta:** muestra la última corrida por fuente desde `bronze_ingestion_log`.
9. **Verificación de linaje:** comprueba que cada tabla Bronze tenga `_ingest_ts`, `_source_system`, `_run_id`.

### Compatibilidad

- `guardar_tabla_delta(df, nombre, desc)` mantiene la misma firma (los parámetros nuevos `fuente`/`archivo_origen` son opcionales), así que **todas las llamadas existentes siguen funcionando** sin tocarlas.
- Las columnas de metadatos `_*` son adicionales; Silver (NB03–06) selecciona columnas por nombre, así que **no rompen** lo aguas abajo.

---

## Lo que NO cambié (decisión deliberada — requiere tu validación en Databricks)

1. **Fallback de GPM a Open-Meteo bajo el mismo nombre de tabla.** Cuando no hay HDF5, NB00 escribe precipitación diaria de Open-Meteo dentro de `bronze_gpm_precipitation`. Es un problema de **procedencia** (una fuente disfrazada de otra). Recomendación: escribir esa alternativa en `bronze_precip_alt_openmeteo` y dejar `bronze_gpm_precipitation` vacía/ausente si no hay GPM real. No lo cambié para no romper expectativas de Silver.

2. **INGEMMET WFS guarda solo el primer punto de la geometría** (`geom["paths"][0][0]`). Para Bronze conviene **preservar la geometría completa** (WKT) y derivar centroides en Silver. Cambio de mayor superficie; lo dejo señalado.

3. **Contrato de nombres de columnas** (`latitud`/`latitude`, `elevacion_m`/`elevation`). Es la causa raíz de los problemas de Silver→Gold→Modelos. La corrección correcta es definir un esquema canónico y aplicarlo de Bronze hacia arriba; lo abordamos cuando toquemos Silver para no romper nada ahora.

4. **Cuarentena de registros mal parseados.** Best practice: enviar a una tabla `*_quarantine` en vez de descartarlos. Pendiente de diseño.

---

## Cómo probar

Ejecutar en orden en Databricks: `NB00` → `NB01` → `NB02`. Al final de NB00 verás el resumen de `bronze_ingestion_log`; en NB02, la sección 7 confirma linaje y última corrida por fuente. Si algo falla, los notebooks originales están en `_backup_pre_fix/`.

---

## Referencias
- Delta Lake — Building the Medallion Architecture: https://delta.io/blog/delta-lake-medallion-architecture/
- Databricks — What is the medallion lakehouse architecture: https://docs.databricks.com/aws/en/lakehouse/medallion
- Azure Databricks — Design Delta Lake architecture (Phase 6): https://learn.microsoft.com/en-us/azure/databricks/lakehouse-architecture/deployment-guide/delta-lake
