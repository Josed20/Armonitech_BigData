# Prompt para el agente de VS Code — Revisar los PERÍODOS descargados (Bronze)

Pega este bloque en tu agente. Verifica que el rango temporal de cada tabla Bronze sea el correcto.

---

```
CONTEXTO
Capa Bronze local (PySpark + Delta). Carpeta: C:\Users\marks\Documents\Piero\BigData\Codigo\01_Bronze_local
Kernel: "Python 3.11 (BigData Bronze)" (bigdata311). Las tablas están en proyectobigdata.<tabla>.

OBJETIVO
Auditar la COBERTURA TEMPORAL de cada fuente: detectar la columna de fecha/año, sacar el
rango (min/max), el conteo por año, y compararlo contra el período esperado. NO cambies datos;
solo reporta. Marca cada tabla como ✅ correcto, ⚠️ incompleto o ❌ fuera de rango.

PERÍODOS ESPERADOS (regla: lo dinámico debe cubrir el rango de los eventos)
  - bronze_openmeteo_horario      -> 2003–2023, continuo, sin años faltantes  (clima/lluvia)
  - bronze_indeci_full            -> 2003–2020  (XLSX validado)
  - bronze_indeci_lima_huaicos    -> 2003–2020  (subset del anterior)
  - bronze_sinpad_georef          -> 2010–2023  (shapefiles)
  - bronze_gpm_precipitation      -> MUESTRA reciente (pocos días) — NO se espera histórico completo
  - bronze_modis_ndvi             -> idealmente 2–3 años (p.ej. 2018–2023); si solo trae ~30 días, marcar ⚠️
  - bronze_ingemmet_geologia/fallas, dem -> estáticos, SIN período (omitir)
  - bronze_igp_estaciones         -> snapshot tiempo real, SIN período (omitir)

CÓDIGO A EJECUTAR (en el kernel bigdata311, desde 01_Bronze_local)
  Pega y corre esto; detecta la columna temporal automáticamente y reporta:

----------------------------------------------------------------
import local_setup as s
from pyspark.sql import functions as F

spark = s.spark
SCHEMA = "proyectobigdata"

# columnas candidatas a fecha/año (en orden de preferencia)
CAND_FECHA = ["datetime_hora","fecha","fecha__de_la_emer","fecha_evento","timestamp","date"]
CAND_ANIO  = ["anio","año","anho","year","ano"]

tablas = [r.tableName for r in spark.sql(f"SHOW TABLES IN {SCHEMA}").collect()]
print("Tablas:", tablas)

def reporta(t):
    df = spark.table(f"{SCHEMA}.{t}")
    cols = [c.lower() for c in df.columns]
    real = {c.lower(): c for c in df.columns}
    print("="*70); print(f"TABLA: {t}  (filas={df.count():,})")
    # 1) intentar columna de fecha
    fcol = next((real[c] for c in CAND_FECHA if c in cols), None)
    acol = next((real[c] for c in CAND_ANIO  if c in cols), None)
    if fcol:
        try:
            d = df.withColumn("_f", F.to_timestamp(F.col(fcol).cast("string")))
            mn, mx = d.agg(F.min("_f"), F.max("_f")).collect()[0]
            print(f"  columna fecha: {fcol}  ->  min={mn}  max={mx}")
            (d.withColumn("_y", F.year("_f")).groupBy("_y").count().orderBy("_y")
               .show(60, truncate=False))
        except Exception as e:
            print(f"  ⚠️ no se pudo parsear {fcol}: {e}")
    if acol:
        print(f"  columna año: {acol}  -> distribución:")
        df.groupBy(acol).count().orderBy(acol).show(60, truncate=False)
    if not fcol and not acol:
        print("  (sin columna de fecha/año detectada — probablemente estática)")

for t in ["bronze_openmeteo_horario","bronze_indeci_full","bronze_indeci_lima_huaicos",
          "bronze_sinpad_georef","bronze_gpm_precipitation","bronze_modis_ndvi"]:
    if t in tablas:
        reporta(t)
    else:
        print(f"❌ FALTA la tabla {t}")
----------------------------------------------------------------

REPORTA AL FINAL (por cada tabla)
  1. Columna temporal usada, min, max y conteo por año.
  2. Veredicto vs período esperado: ✅ correcto / ⚠️ incompleto (qué años faltan) / ❌ fuera de rango.
  3. Foco especial:
     - openmeteo: ¿cubre 2003–2023 SIN huecos de años? Si falta algún año, lístalo.
     - indeci/sinpad: ¿el rango de eventos coincide con 2003–2020 / 2010–2023?
     - gpm: ¿qué fechas/cuántos archivos trajo? (se espera muestra, confírmalo).
     - modis: ¿cuántas fechas/compuestos y de qué rango? Si es solo ~30 días, recomiéndame ampliar a 2018–2023.
  4. Si alguna tabla dinámica NO cubre el rango de los eventos, márcalo como riesgo para el modelo.

No cambies nada ni re-ingestes; esto es solo lectura/diagnóstico.
```

---

### Nota para Piero
Lo más importante a confirmar: que **Open-Meteo cubra 2003–2023 sin años faltantes** (es la lluvia
de entrenamiento) y que el **rango de eventos** sea coherente. Si MODIS trajo solo ~30 días o GPM
solo unos archivos, es esperado/ajustable — me pasas el reporte y decidimos si ampliar.
