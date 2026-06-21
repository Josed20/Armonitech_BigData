# Reporte ejecutivo final - Huaicos Lima Este

## Estado actual

El proyecto queda listo para presentacion tecnica como arquitectura Medallion en Databricks, con evidencia local de datos fuente y una compuerta final de validacion para evitar presentar metricas infladas por leakage o por splits incorrectos.

La ejecucion completa de los 11 notebooks no se pudo hacer en esta maquina local porque no existen `spark`, `dbutils`, `pip`, `rasterio`, `pyspark` ni `nbformat`. Los notebooks son Databricks notebooks y deben correrse en un cluster Databricks con Unity Catalog Volumes.

## Evidencia local de datos

DEM:
- dem_chosica_nasadem_30m.tif: 1620 x 1080 px, approx 30.26m x 30.92m, bbox {'lon_min': -76.90013888887533, 'lon_max': -76.45013888887527, 'lat_min': -12.049861111120812, 'lat_max': -11.749861111120772}
- dem_chosica_srtmgl1_30m.tif: 1620 x 1080 px, approx 30.26m x 30.92m, bbox {'lon_min': -76.90013888887523, 'lon_max': -76.45013888887517, 'lat_min': -12.049861111120656, 'lat_max': -11.749861111120616}

Waterways GeoJSON:
- features: 376
- geometry types: {'LineString': 375, 'Polygon': 1}
- bbox: {'lon_min': -77.1475937, 'lon_max': -76.2315269, 'lat_min': -12.2732247, 'lat_max': -11.5781841}

SINPAD:
- shapefiles OK: 14 de 14
- anos: [2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023]
- registros DBF totales: 93,791
- shape types: {'1': 14}

INDECI:
- XLSX OK: True
- hojas: 1
- filas primera hoja: 96,531

## Riesgos corregidos/controlados para presentacion

1. Contratos de esquema: se agrego `NB12_final_model_readiness_validation.py`, que normaliza alias comunes (`lat/lon`, `latitude/longitude`, `elevacion_m/elevation`, etc.) antes de validar modelos.
2. Leakage: `NB12` excluye de la tabla model-ready las columnas `num_eventos_historicos`, `recurrencia_anual` y `anios_con_evento`.
3. Utilidad de variables: `NB12` ejecuta una prueba ligera en Spark ML con RandomForest y split por bloque espacial para comprobar si las variables tienen senal predictiva por encima de la prevalencia base.
4. Ejecucion reproducible: `NB00_run_all_pipeline.py` corre los 11 notebooks en orden y registra resultados en Delta.
5. Validacion final: se generan `pipeline_table_validation_report` y `final_model_readiness_report`; si hay `FAIL`, no se deben presentar metricas finales.

## Como presentar sin sobreprometer

Frase recomendada:

> El pipeline ya esta organizado bajo arquitectura Medallion y los datos base fueron verificados estructuralmente. Para defender resultados, agregamos una compuerta final que valida contratos, elimina leakage y comprueba senal predictiva con split espacial. Las metricas finales se reportan solo si esa compuerta queda sin errores.

## Artefactos creados

- `Codigo/00_Production/local_static_validation.py`
- `Codigo/00_Production/outputs/local_static_validation.md`
- `Codigo/00_Production/outputs/local_static_validation.json`
- `Codigo/00_Production/NB00_run_all_pipeline.py`
- `Codigo/00_Production/NB12_final_model_readiness_validation.py`
- `Codigo/00_Production/databricks_job_config_template.json`
- `Codigo/00_Production/README_PRESENTACION.md`
