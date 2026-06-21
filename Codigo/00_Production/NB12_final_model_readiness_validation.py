# Databricks notebook source
# MAGIC %md
# MAGIC # NB12 - Final model readiness validation
# MAGIC
# MAGIC This notebook is the final presentation gate. It creates model-ready feature
# MAGIC tables, excludes leakage columns, validates schema and target balance, and
# MAGIC runs a lightweight Spark ML signal test to confirm whether generated
# MAGIC variables have useful predictive signal before presenting model results.

# COMMAND ----------

from datetime import datetime
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, LongType

# COMMAND ----------

try:
    dbutils.widgets.text("catalog", "workspace")
    dbutils.widgets.text("schema", "huaicos_peru")
except Exception:
    pass

CATALOG = dbutils.widgets.get("catalog") if "dbutils" in globals() else "workspace"
SCHEMA = dbutils.widgets.get("schema") if "dbutils" in globals() else "huaicos_peru"
FULL_SCHEMA = f"{CATALOG}.{SCHEMA}"
spark.sql(f"USE {FULL_SCHEMA}")
print(f"Schema: {FULL_SCHEMA}")

# COMMAND ----------

LEAKAGE_COLUMNS = {
    "num_eventos_historicos",
    "recurrencia_anual",
    "anios_con_evento",
    "event_count",
    "historical_event_count",
    "is_huaico_future",
}

SUSCEPTIBILITY_ALIASES = {
    "latitude": ["latitude", "lat", "latitud", "y"],
    "longitude": ["longitude", "lon", "longitud", "lng", "x"],
    "elevacion_m": ["elevacion_m", "elevation", "elevacion", "altitud"],
    "pendiente_grados": ["pendiente_grados", "slope", "pendiente"],
    "curvatura_plan": ["curvatura_plan", "plan_curv", "plan_curvature"],
    "curvatura_perfil": ["curvatura_perfil", "profile_curv", "profile_curvature"],
    "twi": ["twi"],
    "tri": ["tri"],
    "dist_drenaje_m": ["dist_drenaje_m", "dist_drenaje", "distance_water_m"],
    "dist_falla_m": ["dist_falla_m", "dist_falla", "distance_fault_m"],
    "ndvi_promedio": ["ndvi_promedio", "ndvi_mean", "ndvi_avg"],
    "ndvi_varianza": ["ndvi_varianza", "ndvi_variance", "ndvi_var"],
    "ndvi_min": ["ndvi_min"],
    "ndvi_max": ["ndvi_max"],
    "litologia": ["litologia", "lithology"],
    "is_huaico": ["is_huaico", "label", "target"],
    "event_year": ["event_year", "anio", "year"],
}

TEMPORAL_ALIASES = {
    "latitude": ["latitude", "lat", "latitud"],
    "longitude": ["longitude", "lon", "longitud"],
    "event_timestamp": ["event_timestamp", "fecha_evento", "fecha", "timestamp", "datetime"],
    "label": ["label", "is_huaico", "target"],
    "precip_3h": ["precip_3h"],
    "precip_6h": ["precip_6h"],
    "precip_24h": ["precip_24h", "precip_acum_1d", "precip_diaria_mm"],
    "precip_72h": ["precip_72h", "precip_acum_3d"],
    "precip_7d": ["precip_acum_7d"],
    "precip_14d": ["precip_acum_14d"],
    "temp_promedio": ["temp_promedio", "temperature", "temperature_2m"],
    "humedad_promedio": ["humedad_promedio", "humidity", "relative_humidity_2m"],
}

# COMMAND ----------

def first_existing(cols, candidates):
    lower_map = {c.lower(): c for c in cols}
    for c in candidates:
        if c.lower() in lower_map:
            return lower_map[c.lower()]
    return None


def canonicalize(df, aliases):
    exprs = []
    found = {}
    for out_col, candidates in aliases.items():
        found_col = first_existing(df.columns, candidates)
        found[out_col] = found_col
        if found_col:
            exprs.append(F.col(found_col).alias(out_col))
        else:
            exprs.append(F.lit(None).alias(out_col))
    passthrough = [c for c in df.columns if c not in set(v for v in found.values() if v)]
    return df.select(*exprs, *[F.col(c) for c in passthrough]), found


def add_report(rows, area, check_name, status, detail, metric_value=None):
    rows.append({
        "area": area,
        "check_name": check_name,
        "status": status,
        "detail": str(detail)[:2000],
        "metric_value": float(metric_value) if metric_value is not None else None,
    })


def numeric_existing(df, candidates):
    numeric_types = {"double", "float", "int", "bigint", "long", "smallint", "tinyint"}
    dtypes = dict(df.dtypes)
    return [c for c in candidates if c in df.columns and dtypes.get(c) in numeric_types]

# COMMAND ----------

report = []

# Susceptibility feature table
try:
    source_suscept = spark.table(f"{FULL_SCHEMA}.gold_features_susceptibility")
    n_source = source_suscept.count()
    add_report(report, "susceptibility", "source_table_exists", "PASS", f"rows={n_source}", n_source)
except Exception as exc:
    source_suscept = None
    add_report(report, "susceptibility", "source_table_exists", "FAIL", exc, 0)

if source_suscept is not None:
    df_suscept, found_suscept = canonicalize(source_suscept, SUSCEPTIBILITY_ALIASES)
    df_suscept = (
        df_suscept
        .withColumn("latitude", F.col("latitude").cast("double"))
        .withColumn("longitude", F.col("longitude").cast("double"))
        .withColumn("label", F.col("is_huaico").cast("int"))
        .withColumn("spatial_block", F.concat_ws("_", F.floor(F.col("latitude") / F.lit(0.018)), F.floor(F.col("longitude") / F.lit(0.018))))
    )

    required_missing = [k for k in ["latitude", "longitude", "is_huaico"] if not found_suscept.get(k)]
    add_report(report, "susceptibility", "schema_contract", "PASS" if not required_missing else "FAIL", f"missing={required_missing}; found={found_suscept}", len(required_missing))

    present_leakage = sorted([c for c in df_suscept.columns if c.lower() in LEAKAGE_COLUMNS])
    add_report(report, "susceptibility", "leakage_columns_present_but_excluded", "PASS" if present_leakage else "PASS", f"excluded={present_leakage}", len(present_leakage))

    safe_candidates = [
        "elevacion_m", "pendiente_grados", "curvatura_plan", "curvatura_perfil",
        "twi", "tri", "dist_drenaje_m", "dist_falla_m", "ndvi_promedio",
        "ndvi_varianza", "ndvi_min", "ndvi_max",
    ]
    safe_features = numeric_existing(df_suscept, safe_candidates)
    safe_features = [c for c in safe_features if c.lower() not in LEAKAGE_COLUMNS]
    add_report(report, "susceptibility", "safe_feature_count", "PASS" if len(safe_features) >= 5 else "FAIL", safe_features, len(safe_features))

    keep_cols = ["latitude", "longitude", "label", "spatial_block", "litologia"] + safe_features
    keep_cols = [c for c in keep_cols if c in df_suscept.columns]
    model_suscept = df_suscept.select(*keep_cols).filter("label is not null and latitude is not null and longitude is not null")
    model_suscept.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.gold_model_features_susceptibility")

    n_model = model_suscept.count()
    pos = model_suscept.filter(F.col("label") == 1).count()
    prevalence = pos / max(n_model, 1)
    add_report(report, "susceptibility", "model_table_non_empty", "PASS" if n_model > 0 else "FAIL", f"rows={n_model}", n_model)
    add_report(report, "susceptibility", "positive_class_available", "PASS" if pos > 0 else "FAIL", f"positives={pos}; prevalence={prevalence:.6f}", prevalence)

    # Lightweight spatial-block signal test with Spark ML.
    if n_model > 0 and pos > 0 and len(safe_features) >= 2:
        try:
            from pyspark.ml import Pipeline
            from pyspark.ml.classification import RandomForestClassifier
            from pyspark.ml.evaluation import BinaryClassificationEvaluator
            from pyspark.ml.feature import Imputer, VectorAssembler

            split_df = model_suscept.withColumn("split_bucket", F.pmod(F.abs(F.hash(F.col("spatial_block"))), F.lit(10)))
            train_df = split_df.filter(F.col("split_bucket") <= 6)
            test_df = split_df.filter(F.col("split_bucket") >= 7)
            train_n = train_df.count()
            test_n = test_df.count()
            test_pos = test_df.filter(F.col("label") == 1).count()
            add_report(report, "susceptibility", "spatial_split", "PASS" if train_n > 0 and test_n > 0 and test_pos > 0 else "FAIL", f"train={train_n}; test={test_n}; test_pos={test_pos}", test_n)

            imputed_cols = [f"{c}_imputed" for c in safe_features]
            pipeline = Pipeline(stages=[
                Imputer(inputCols=safe_features, outputCols=imputed_cols, strategy="median"),
                VectorAssembler(inputCols=imputed_cols, outputCol="features", handleInvalid="keep"),
                RandomForestClassifier(labelCol="label", featuresCol="features", numTrees=60, maxDepth=7, seed=42),
            ])
            fitted = pipeline.fit(train_df)
            pred = fitted.transform(test_df)
            evaluator = BinaryClassificationEvaluator(labelCol="label", rawPredictionCol="rawPrediction", metricName="areaUnderPR")
            pr_auc = evaluator.evaluate(pred)
            baseline = test_pos / max(test_n, 1)
            lift = pr_auc / baseline if baseline > 0 else None
            status = "PASS" if baseline > 0 and pr_auc >= baseline * 1.5 and pr_auc >= baseline + 0.02 else "WARN"
            add_report(report, "susceptibility", "feature_signal_pr_auc", status, f"pr_auc={pr_auc:.6f}; baseline={baseline:.6f}; lift={lift}", pr_auc)

            rf_model = fitted.stages[-1]
            importances = list(zip(safe_features, [float(v) for v in rf_model.featureImportances.toArray()]))
            importances = sorted(importances, key=lambda x: x[1], reverse=True)
            top_detail = ", ".join([f"{k}:{v:.4f}" for k, v in importances[:10]])
            add_report(report, "susceptibility", "top_feature_importance", "PASS" if importances and importances[0][1] > 0 else "WARN", top_detail, importances[0][1] if importances else 0)
        except Exception as exc:
            add_report(report, "susceptibility", "feature_signal_pr_auc", "FAIL", exc, 0)

# COMMAND ----------

# Temporal feature table readiness
try:
    source_temporal = spark.table(f"{FULL_SCHEMA}.gold_features_temporal")
    n_temp_source = source_temporal.count()
    add_report(report, "temporal", "source_table_exists", "PASS", f"rows={n_temp_source}", n_temp_source)
except Exception as exc:
    source_temporal = None
    add_report(report, "temporal", "source_table_exists", "FAIL", exc, 0)

if source_temporal is not None:
    df_temp, found_temp = canonicalize(source_temporal, TEMPORAL_ALIASES)
    df_temp = (
        df_temp
        .withColumn("latitude", F.col("latitude").cast("double"))
        .withColumn("longitude", F.col("longitude").cast("double"))
        .withColumn("label", F.col("label").cast("int"))
        .withColumn("event_timestamp", F.to_timestamp("event_timestamp"))
        .withColumn("event_year", F.year("event_timestamp"))
    )
    temporal_features = numeric_existing(df_temp, ["precip_3h", "precip_6h", "precip_24h", "precip_72h", "precip_7d", "precip_14d", "temp_promedio", "humedad_promedio"])
    keep_temp = ["latitude", "longitude", "event_timestamp", "event_year", "label"] + temporal_features
    keep_temp = [c for c in keep_temp if c in df_temp.columns]
    model_temp = df_temp.select(*keep_temp).filter("label is not null")
    model_temp.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.gold_model_features_temporal")

    n_temp = model_temp.count()
    pos_temp = model_temp.filter(F.col("label") == 1).count()
    add_report(report, "temporal", "model_table_non_empty", "PASS" if n_temp > 0 else "FAIL", f"rows={n_temp}", n_temp)
    add_report(report, "temporal", "temporal_feature_count", "PASS" if len(temporal_features) >= 3 else "WARN", temporal_features, len(temporal_features))
    add_report(report, "temporal", "positive_class_available", "PASS" if pos_temp > 0 else "FAIL", f"positives={pos_temp}", pos_temp)

    split_counts = model_temp.groupBy(
        F.when(F.col("event_year") <= 2020, "train")
        .when((F.col("event_year") >= 2021) & (F.col("event_year") <= 2023), "val")
        .when(F.col("event_year") >= 2024, "test")
        .otherwise("unknown")
        .alias("split")
    ).count().collect()
    split_detail = {r["split"]: r["count"] for r in split_counts}
    has_strict_test = split_detail.get("test", 0) > 0
    add_report(report, "temporal", "strict_temporal_test_2024_plus", "PASS" if has_strict_test else "WARN", split_detail, split_detail.get("test", 0))

    lstm_contract_ok = all(c in temporal_features for c in ["precip_3h", "precip_24h", "precip_72h"])
    add_report(report, "temporal", "lstm_72h_contract", "PASS" if lstm_contract_ok else "WARN", "Requires hourly rows and precip_3h/24h/72h for the 72h sequence model", 1 if lstm_contract_ok else 0)

# COMMAND ----------

schema_report = StructType([
    StructField("area", StringType(), False),
    StructField("check_name", StringType(), False),
    StructField("status", StringType(), False),
    StructField("detail", StringType(), True),
    StructField("metric_value", DoubleType(), True),
])
report_df = spark.createDataFrame(report, schema_report).withColumn("_validated_at", F.current_timestamp())
report_df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{FULL_SCHEMA}.final_model_readiness_report")
display(report_df.orderBy("status", "area", "check_name"))

fail_count = report_df.filter(F.col("status") == "FAIL").count()
warn_count = report_df.filter(F.col("status") == "WARN").count()
pass_count = report_df.filter(F.col("status") == "PASS").count()

print("=" * 80)
print("FINAL MODEL READINESS")
print(f"PASS={pass_count} WARN={warn_count} FAIL={fail_count}")
if fail_count == 0 and warn_count == 0:
    print("VERDICT: READY_FOR_PRESENTATION_AND_MODEL_REPORTING")
elif fail_count == 0:
    print("VERDICT: READY_FOR_PRESENTATION_WITH_EXPLICIT_WARNINGS")
else:
    print("VERDICT: NOT_READY_FOR_FINAL_MODEL_METRICS")
print("Generated tables:")
print(f"- {FULL_SCHEMA}.gold_model_features_susceptibility")
print(f"- {FULL_SCHEMA}.gold_model_features_temporal")
print(f"- {FULL_SCHEMA}.final_model_readiness_report")
print("=" * 80)

if fail_count > 0:
    raise RuntimeError(f"Final readiness validation has {fail_count} failed checks. Fix before presenting final metrics.")
