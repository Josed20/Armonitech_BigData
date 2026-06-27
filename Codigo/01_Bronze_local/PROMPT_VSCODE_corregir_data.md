# Prompt para el agente — Corregir la data del Bronze y dejarla lista para modelar

Pega este bloque en tu agente. Deja el Bronze con datos REALES y alineados para entrenar/probar modelos.

---

```
CONTEXTO
Capa Bronze local (PySpark + Delta). Carpeta: C:\Users\marks\Documents\Piero\BigData\Codigo\01_Bronze_local
Kernel obligatorio: "Python 3.11 (BigData Bronze)" (bigdata311). Tablas en proyectobigdata.<tabla>.
No corras dos notebooks Spark a la vez. Si una descarga falla por antivirus/SSL, permite java/python/curl y reintenta.

DECISIÓN DE DISEÑO (léela antes de actuar — evita trabajo inútil)
- Precipitación de ENTRENAMIENTO = Open-Meteo (ya es real y completa 2003–2023, columna 'precipitation').
  NO hace falta descargar el histórico de GPM (serían TB de archivos de 30 min, inviable).
- GPM = solo muestra reciente REAL, para demostrar el componente de "tiempo real" (no es feature de entrenamiento).
- MODIS NDVI = sí conviene HISTÓRICO (2018–2023) para el feature de vegetación del modelo estático.
- Fechas día a día de los eventos = bronze_indeci_lima_huaicos (fecha__de_la_emer, 2003–2020).
  El 'anio' de sinpad_georef (2010–2023) es la columna temporal confiable de esa tabla.

────────────────────────────────────────────────────────
FIX 1 — GPM: arreglar la extracción (bug 'np' no definido)
────────────────────────────────────────────────────────
En NB00C_bronze_gpm_LOCAL.ipynb, en la celda que parsea los HDF5 (la que imprime
"FUENTE 4: NASA GPM"), añade al inicio de la celda los imports que faltan:

    import numpy as np
    import h5py, os

Vuelve a ejecutar SOLO ese notebook (Run All). Mantén la muestra reciente (DIAS=2, MAX_ARCHIVOS=3);
NO intentes bajar histórico de GPM. Verifica:
  - que los 3 HDF5 reales se parsean (no quedan en fallback),
  - que proyectobigdata.bronze_gpm_precipitation tenga fuente = 'NASA_GPM_IMERG',
  - count() y la fecha de los registros (será reciente; es lo esperado para el demo de tiempo real).
Si sigue cayendo a fallback, pégame el error textual.

────────────────────────────────────────────────────────
FIX 2 — MODIS: descargar NDVI HISTÓRICO (2018–2023)
────────────────────────────────────────────────────────
En NB00D_bronze_modis_LOCAL.ipynb, en la celda de descarga (función descargar_modis / payload de AppEEARS),
fija el rango de fechas a histórico. Cambia las fechas del payload para que queden EXACTAS:

    "dates": [{ "startDate": "01-01-2018", "endDate": "12-31-2023" }],

(AppEEARS usa formato MM-DD-YYYY. Producto MOD13A2.061, 16 días, 1 km — ~138 compuestos para ese rango.)
Asegúrate también de que la celda de parseo de TIF tenga al inicio:

    import numpy as np
    import rasterio, os

Ejecuta NB00D (Run All). La tarea AppEEARS es ASÍNCRONA: puede tardar varios minutos (espera hasta 60).
Si se agota el tiempo, guarda el task_id que imprime y reintenta solo la parte de descarga.
Verifica count(), printSchema() y el rango de fechas de proyectobigdata.bronze_modis_ndvi (debe caer en 2018–2023, NO fallback).

────────────────────────────────────────────────────────
FIX 3 — sinpad_georef.fecha (85% nula): no bloquea
────────────────────────────────────────────────────────
La columna 'anio' (2010–2023) es correcta y será la columna temporal de esa tabla.
NO reproceses toda la tabla por esto. Solo confírmame:
  - que 'anio' no tiene nulos relevantes,
  - cuántas filas tienen lat/lon válidas (para usar la geometría de los eventos en Silver).
Las fechas día a día de eventos saldrán de bronze_indeci_lima_huaicos (fecha__de_la_emer), no de aquí.

────────────────────────────────────────────────────────
PASO FINAL — Verificación
────────────────────────────────────────────────────────
Ejecuta NB02_bronze_quality_checks_LOCAL.ipynb (Run All) y pégame:
  python -c "import local_setup as s; s.spark.sql('SHOW TABLES IN proyectobigdata').show(50, truncate=False)"
  python -c "import local_setup as s; s.spark.table('proyectobigdata.bronze_ingestion_log').select('tabla','fuente','filas','estado','segundos','ts_registro').orderBy('ts_registro').show(50, truncate=False)"

REPORTA AL FINAL
  1. GPM: ¿quedó real (NASA_GPM_IMERG) o fallback? count + fecha de la muestra.
  2. MODIS: ¿quedó real con rango 2018–2023? count + min/max de fecha + printSchema.
  3. sinpad_georef: nulos de 'anio' y nº de filas con lat/lon válidas.
  4. Lista final de tablas bronze_* y el bronze_ingestion_log completo.
  5. Marca qué fuentes quedaron REALES y cuáles siguen en fallback (si alguna).
No inventes datos ni hardcodees resultados; ante error externo, repórtalo textual.
```

---

### Nota para Piero
Con esto el Bronze queda **listo para modelar**: terreno (DEM) + geología/fallas (INGEMMET) + drenaje
(waterways) + NDVI real (MODIS 2018–2023) + lluvia/clima real (Open-Meteo 2003–2023) + eventos (INDECI
2003–2020). GPM queda como muestra real del componente tiempo-real. **CENEPRED** sigue pendiente (faltan
los ZIP) pero no bloquea.

Cuando el agente confirme esto, **yo te armo los notebooks locales de Silver y Gold** (igual que hice con
Bronze): primero el contrato de nombres canónico (latitude/longitude, etc.), luego terreno + joins
espaciales (dist_falla, dist_drenaje, litología) + NDVI, y el ensamblado de features. Eso lo hago yo
para no repetir los bugs de cableado que te encontré en la versión de Jose.
```
