# Proyecto Huaicos Lima Este - Paquete listo para presentar

## Que se verifico localmente

- Los 11 notebooks principales existen y son JSON valido.
- Los datos locales base estan presentes:
  - 2 DEM GeoTIFF de 1620 x 1080 pixeles, resolucion aproximada 30 m.
  - 376 features de waterways GeoJSON.
  - 14 shapefiles SINPAD, anos 2010 a 2023, 93,791 registros DBF.
  - 1 XLSX INDECI con 96,531 filas.
- La ejecucion local completa no es posible en esta maquina porque los notebooks dependen de Databricks: `spark`, `dbutils`, Unity Catalog Volumes y librerias notebook-scoped.

## Como correrlo en Databricks

1. Subir la carpeta `Codigo` al Workspace o Repo de Databricks.
2. Confirmar que los datos esten en `/Volumes/workspace/huaicos_peru/bronze/` o ajustar las rutas en los notebooks.
3. Abrir `Codigo/00_Production/NB00_run_all_pipeline.py`.
4. Configurar widgets:
   - `catalog`: `workspace`
   - `schema`: `huaicos_peru`
   - `notebook_root`: ruta Workspace donde quedo `Codigo`, por ejemplo `/Workspace/Repos/usuario/ProyectoBigData/Codigo`
   - `continue_on_error`: `false`
5. Ejecutar `NB00_run_all_pipeline.py`.
6. Ejecutar `NB12_final_model_readiness_validation.py`.
7. Presentar solo metricas finales si `final_model_readiness_report` no tiene checks `FAIL`.

## Decisiones tecnicas aplicadas

- Se agrego un orquestador de pipeline para ejecutar los 11 notebooks en orden y registrar resultados en `pipeline_execution_report`.
- Se agrego una validacion final que crea tablas model-ready:
  - `gold_model_features_susceptibility`
  - `gold_model_features_temporal`
  - `final_model_readiness_report`
- Se excluyen columnas con leakage directo del entrenamiento de validacion: `num_eventos_historicos`, `recurrencia_anual`, `anios_con_evento`.
- Se valida senal predictiva de las variables con un RandomForest ligero en Spark ML y split por bloque espacial.
- Se separa claramente lo que es arquitectura/prototipo de lo que son metricas finales defendibles.

## Mensaje recomendado para la exposicion

> El pipeline Medallion esta estructurado y los datos base existen. Para no presentar metricas infladas, se agrego una compuerta final de validacion que excluye leakage, valida contratos de esquema y prueba si las variables generadas tienen senal predictiva con split espacial. Las metricas finales solo se reportan si esa compuerta queda en PASS.

## Evidencias generadas

- `outputs/local_static_validation.md`
- `outputs/local_static_validation.json`
- En Databricks, despues de correr:
  - `workspace.huaicos_peru.pipeline_execution_report`
  - `workspace.huaicos_peru.pipeline_table_validation_report`
  - `workspace.huaicos_peru.final_model_readiness_report`
