# Validation Report - Huaicos Pipeline

Generated: 2026-06-17T17:46:22

## Execution Status

Local execution of the Databricks notebooks is blocked in this machine because the runtime lacks spark, dbutils, pip, rasterio, and nbformat. The notebooks were parsed and statically validated; the production execution must be run in Databricks with the orchestrator provided.

## Notebook Inventory

| Notebook | JSON | Cells | Local status | Key risks |
|---|---:|---:|---|---|
| `Codigo\01_Bronze\NB01_bronze_consolidation.ipynb` | True | 14 | blocked_requires_databricks | full_table_overwrite |
| `Codigo\01_Bronze\NB02_bronze_quality_checks.ipynb` | True | 15 | blocked_requires_databricks | pandas_driver_collect |
| `Codigo\02_Silver\NB03_silver_dem_terrain.ipynb` | True | 17 | blocked_requires_databricks | full_table_overwrite, placeholder_or_fallback |
| `Codigo\02_Silver\NB04_silver_sinpad_events.ipynb` | True | 16 | blocked_requires_databricks | full_table_overwrite, pandas_driver_collect, placeholder_or_fallback |
| `Codigo\02_Silver\NB05_silver_climate_weather.ipynb` | True | 16 | blocked_requires_databricks | full_table_overwrite, placeholder_or_fallback |
| `Codigo\02_Silver\NB06_silver_geospatial_vectors.ipynb` | True | 13 | blocked_requires_databricks | full_table_overwrite |
| `Codigo\03_Gold\NB07_gold_feature_engineering.ipynb` | True | 23 | blocked_requires_databricks | full_table_overwrite, pandas_driver_collect, spatial_cross_join, python_udf, placeholder_or_fallback, known_target_leakage_features |
| `Codigo\03_Gold\NB08_gold_eda_features.ipynb` | True | 20 | blocked_requires_databricks | pandas_driver_collect |
| `Codigo\04_Modelos\NB09_model_xgboost_susceptibility.ipynb` | True | 18 | blocked_requires_databricks | pandas_driver_collect, placeholder_or_fallback, test_threshold_leakage, known_target_leakage_features |
| `Codigo\04_Modelos\NB10_model_lstm_early_warning.ipynb` | True | 15 | blocked_requires_databricks | pandas_driver_collect, test_threshold_leakage |
| `Codigo\04_Modelos\NB11_model_evaluation_comparison.ipynb` | True | 18 | blocked_requires_databricks | pandas_driver_collect, test_threshold_leakage, known_target_leakage_features |

## Raw Data Summary

- DEM files: 2
  - `Codigo\DATA-JOSE\dem_chosica_nasadem_30m.tif`: ok=True, size=1620x1080, bbox={'lon_min': -76.90013888887533, 'lon_max': -76.45013888887527, 'lat_min': -12.049861111120812, 'lat_max': -11.749861111120772}
  - `Codigo\DATA-JOSE\dem_chosica_srtmgl1_30m.tif`: ok=True, size=1620x1080, bbox={'lon_min': -76.90013888887523, 'lon_max': -76.45013888887517, 'lat_min': -12.049861111120656, 'lat_max': -11.749861111120616}
- Waterways GeoJSON: ok=True, features=376, bbox={'lon_min': -77.1475937, 'lon_max': -76.2315269, 'lat_min': -12.2732247, 'lat_max': -11.5781841}
- SINPAD shapefiles: files=14, ok_files=14, dbf_records_total=93791, years=[2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023]
- INDECI XLSX: ok=True, sheets=1
  - `xl/worksheets/sheet1.xml`: rows=96531, dimension=A1:AW96531

## Decisions

- **execution** (databricks_required): The 11 official notebooks must be executed in Databricks because they require spark, dbutils, Unity Catalog Volumes, and notebook scoped libraries.
- **ml_validation** (requires_fix_before_final_metrics): Do not present metrics as final until leakage features derived from historical target counts are excluded from model training.
- **spark_performance** (optimize): Spatial joins should use Sedona spatial partitioning or H3/S2 candidate pruning before distance calculations.
- **raw_data** (usable_for_pipeline): Local raw DEM, waterways, and SINPAD files are structurally present. Semantic cleaning still has to be confirmed in Delta after Databricks execution.

## Presentation Position

Present the pipeline as architecturally complete and ready for Databricks execution, with explicit production controls added. Do not claim final model performance until the Databricks validation notebook confirms schema contracts, leakage-free features, temporal splits, and independent test metrics.