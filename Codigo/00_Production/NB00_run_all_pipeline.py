# Databricks notebook source
# MAGIC %md
# MAGIC # NB00 - Run all Medallion notebooks and validate pipeline
# MAGIC
# MAGIC Production orchestrator for the huaicos project. Upload this file to Databricks
# MAGIC beside the project folders, set `notebook_root`, and run it as a job task.

# COMMAND ----------

from datetime import datetime
import json
import time
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType, LongType, DoubleType, TimestampType

# COMMAND ----------

try:
    dbutils.widgets.text("catalog", "workspace")
    dbutils.widgets.text("schema", "huaicos_peru")
    dbutils.widgets.text("notebook_root", "")
    dbutils.widgets.dropdown("continue_on_error", "false", ["false", "true"])
    dbutils.widgets.text("timeout_seconds", "0")
except Exception:
    pass

CATALOG = dbutils.widgets.get("catalog") if "dbutils" in globals() else "workspace"
SCHEMA = dbutils.widgets.get("schema") if "dbutils" in globals() else "huaicos_peru"
FULL_SCHEMA = f"{CATALOG}.{SCHEMA}"
NOTEBOOK_ROOT = dbutils.widgets.get("notebook_root") if "dbutils" in globals() else ""
CONTINUE_ON_ERROR = (dbutils.widgets.get("continue_on_error").lower() == "true") if "dbutils" in globals() else False
TIMEOUT_SECONDS = int(dbutils.widgets.get("timeout_seconds") or "0") if "dbutils" in globals() else 0

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {FULL_SCHEMA}")
spark.sql(f"USE {FULL_SCHEMA}")

print(f"Schema: {FULL_SCHEMA}")
print(f"Notebook root: {NOTEBOOK_ROOT or '[relative paths]'}")
print(f"Continue on error: {CONTINUE_ON_ERROR}")

# COMMAND ----------

NOTEBOOKS = [
    ("01_Bronze/NB01_bronze_consolidation", "bronze_consolidation"),
    ("01_Bronze/NB02_bronze_quality_checks", "bronze_quality"),
    ("02_Silver/NB03_silver_dem_terrain", "silver_dem_terrain"),
    ("02_Silver/NB04_silver_sinpad_events", "silver_sinpad_events"),
    ("02_Silver/NB05_silver_climate_weather", "silver_climate_weather"),
    ("02_Silver/NB06_silver_geospatial_vectors", "silver_geospatial_vectors"),
    ("03_Gold/NB07_gold_feature_engineering", "gold_feature_engineering"),
    ("03_Gold/NB08_gold_eda_features", "gold_eda"),
    ("00_Production/NB12_final_model_readiness_validation", "model_readiness_validation"),
    ("04_Modelos/NB09_model_xgboost_susceptibility", "model_xgboost"),
    ("04_Modelos/NB10_model_lstm_early_warning", "model_lstm"),
    ("04_Modelos/NB11_model_evaluation_comparison", "model_evaluation"),
]

EXPECTED_TABLES = {
    "bronze_sinpad_georef": ["latitud", "longitud"],
    "bronze_quality_report": ["tabla", "regla", "aprobado"],
    "silver_dem_terrain": [["lat", "latitude"], ["lon", "longitude"], ["elevacion_m", "elevation"]],
    "silver_sinpad_events": [["lat", "latitude"], ["lon", "longitude"], "is_huaico"],
    "silver_weather_hourly": [["timestamp_utc", "datetime", "timestamp"], ["precipitation", "precipitation_mm"]],
    "silver_gpm_precipitation": [["timestamp", "datetime"], ["precipitation_mm_hr", "precipitation"]],
    "silver_ndvi": [["fecha", "date"], "ndvi"],
    "silver_waterways": ["geometry_json"],
    "silver_fallas_geologicas": ["geometry_json"],
    "silver_geologia": ["geometry_json", "litologia"],
    "gold_features_susceptibility": [["lat", "latitude"], ["lon", "longitude"], "is_huaico"],
    "gold_features_temporal": [["fecha_evento", "fecha", "timestamp"], ["label", "is_huaico"]],
}

BBOX = {"lat_min": -12.05, "lat_max": -11.75, "lon_min": -76.85, "lon_max": -76.55}

# COMMAND ----------

def notebook_path(rel_path: str) -> str:
    if NOTEBOOK_ROOT:
        return f"{NOTEBOOK_ROOT.rstrip('/')}/{rel_path}"
    return f"../{rel_path}"


def run_notebook(rel_path: str, task_name: str) -> dict:
    start = datetime.utcnow()
    t0 = time.time()
    status = "SUCCESS"
    message = ""
    path = notebook_path(rel_path)
    try:
        result = dbutils.notebook.run(path, TIMEOUT_SECONDS, {})
        message = str(result)[:1000]
    except Exception as exc:
        status = "FAILED"
        message = str(exc)[:4000]
        if not CONTINUE_ON_ERROR:
            end = datetime.utcnow()
            return {
                "task_name": task_name,
                "notebook_path": path,
                "status": status,
                "message": message,
                "started_at": start,
                "ended_at": end,
                "duration_seconds": float(time.time() - t0),
            }
    end = datetime.utcnow()
    return {
        "task_name": task_name,
        "notebook_path": path,
        "status": status,
        "message": message,
        "started_at": start,
        "ended_at": end,
        "duration_seconds": float(time.time() - t0),
    }


def first_existing(cols, candidates):
    if isinstance(candidates, str):
        candidates = [candidates]
    lower_map = {c.lower(): c for c in cols}
    for c in candidates:
        if c.lower() in lower_map:
            return lower_map[c.lower()]
    return None


def validate_table(table_name: str, required) -> list[dict]:
    fqn = f"{FULL_SCHEMA}.{table_name}"
    checks = []
    try:
        df = spark.table(fqn)
        n = df.count()
        checks.append({"table_name": table_name, "check_name": "exists", "status": "PASS", "detail": f"rows={n}", "metric_value": float(n)})
        if n <= 0:
            checks.append({"table_name": table_name, "check_name": "non_empty", "status": "FAIL", "detail": "table is empty", "metric_value": 0.0})
        else:
            checks.append({"table_name": table_name, "check_name": "non_empty", "status": "PASS", "detail": "table has rows", "metric_value": float(n)})
        for req in required:
            if isinstance(req, list):
                found = first_existing(df.columns, req)
                status = "PASS" if found else "FAIL"
                checks.append({"table_name": table_name, "check_name": "column_alias", "status": status, "detail": f"required one of {req}; found={found}", "metric_value": 1.0 if found else 0.0})
            else:
                status = "PASS" if req in df.columns else "FAIL"
                checks.append({"table_name": table_name, "check_name": "column", "status": status, "detail": req, "metric_value": 1.0 if status == "PASS" else 0.0})
        lat_col = first_existing(df.columns, ["latitude", "lat", "latitud"])
        lon_col = first_existing(df.columns, ["longitude", "lon", "longitud"])
        if lat_col and lon_col and n > 0:
            outside = df.filter(
                (F.col(lat_col) < BBOX["lat_min"]) |
                (F.col(lat_col) > BBOX["lat_max"]) |
                (F.col(lon_col) < BBOX["lon_min"]) |
                (F.col(lon_col) > BBOX["lon_max"])
            ).count()
            pct_out = outside / max(n, 1)
            checks.append({"table_name": table_name, "check_name": "bbox_contract", "status": "PASS" if pct_out <= 0.05 else "WARN", "detail": f"outside_bbox={outside}/{n}", "metric_value": float(pct_out)})
    except Exception as exc:
        checks.append({"table_name": table_name, "check_name": "exists", "status": "FAIL", "detail": str(exc)[:1000], "metric_value": 0.0})
    return checks

# COMMAND ----------

run_rows = []
for rel_path, task_name in NOTEBOOKS:
    print(f"Running {task_name}: {rel_path}")
    row = run_notebook(rel_path, task_name)
    run_rows.append(row)
    print(f"  {row['status']} in {row['duration_seconds']:.1f}s")
    if row["status"] == "FAILED" and not CONTINUE_ON_ERROR:
        break

schema_run = StructType([
    StructField("task_name", StringType(), False),
    StructField("notebook_path", StringType(), False),
    StructField("status", StringType(), False),
    StructField("message", StringType(), True),
    StructField("started_at", TimestampType(), True),
    StructField("ended_at", TimestampType(), True),
    StructField("duration_seconds", DoubleType(), True),
])

run_df = spark.createDataFrame(run_rows, schema_run).withColumn("_logged_at", F.current_timestamp())
run_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.pipeline_execution_report")
display(run_df)

failed = [r for r in run_rows if r["status"] == "FAILED"]
if failed and not CONTINUE_ON_ERROR:
    raise RuntimeError(f"Pipeline stopped at failed task: {failed[-1]['task_name']} - {failed[-1]['message'][:500]}")

# COMMAND ----------

validation_rows = []
for table_name, required in EXPECTED_TABLES.items():
    validation_rows.extend(validate_table(table_name, required))

schema_val = StructType([
    StructField("table_name", StringType(), False),
    StructField("check_name", StringType(), False),
    StructField("status", StringType(), False),
    StructField("detail", StringType(), True),
    StructField("metric_value", DoubleType(), True),
])

validation_df = spark.createDataFrame(validation_rows, schema_val).withColumn("_validated_at", F.current_timestamp())
validation_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.pipeline_table_validation_report")
display(validation_df.orderBy("status", "table_name", "check_name"))

fail_count = validation_df.filter(F.col("status") == "FAIL").count()
warn_count = validation_df.filter(F.col("status") == "WARN").count()
print(f"Validation complete. FAIL={fail_count}, WARN={warn_count}")
if fail_count > 0:
    raise RuntimeError(f"Pipeline table validation failed: {fail_count} failed checks")
