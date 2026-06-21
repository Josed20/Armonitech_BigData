# Matriz de Evidencias y Trazabilidad Científica

Para garantizar la máxima transparencia en la sustentación final ante el jurado calificador, esta matriz correlaciona cada afirmación técnica y metodológica contenida en el reporte con el notebook específico, script o celda de código de Databricks donde se ejecuta la operación correspondiente.

---

| Afirmación Técnica o Metodológica | Notebook de Evidencia | Ubicación / Celda del Código |
| :--- | :--- | :--- |
| **Ingesta de APIs Meteorológicas y Sismológicas** | `01_Bronze/NB00_bronze_ingesta_apis.ipynb` | **Celda 3:** Configuración de peticiones parametrizadas HTTP a Open-Meteo. <br>**Celda 5:** Registro automatizado de transacciones en la tabla Delta `ingestion_log`. |
| **Auditoría Física del DEM con Rasterio** | `01_Bronze/NB01_bronze_consolidation.ipynb` | **Celda 6:** Apertura del archivo TIFF, verificación de la proyección WGS84, y comprobación de valores nulos o erróneos en la matriz. |
| **Consolidación de Shapefiles Históricos** | `01_Bronze/NB01_bronze_consolidation.ipynb` | **Celda 9:** Lectura recursiva de shapefiles georreferenciados del SINPAD (periodo 2010-2023) mediante GeoPandas y almacenamiento unificado. |
| **Control de Calidad Climática y Cuarentena** | `01_Bronze/NB02_bronze_quality_checks.ipynb` | **Celda 4:** Reglas de validación física e inserción condicional de registros climáticos anómalos a una tabla Delta de cuarentena. |
| **Cálculo de Variables Topográficas (Pendiente, TWI, TRI)** | `02_Silver/NB03_silver_dem_terrain.ipynb` | **Celda 8:** Implementación matemática usando NumPy `gradient` para calcular la inclinación y derivadas del relieve del DEM. |
| **Normalización de Variables del Target** | `02_Silver/NB04_silver_sinpad_events.ipynb` | **Celda 5:** Creación de la variable binaria `is_huaico = 1` si la descripción coincide con desprendimiento, aluvión o huaico. |
| **Cálculo de Ventanas Acumulativas de Lluvia** | `02_Silver/NB05_silver_climate_weather.ipynb` | **Celda 7:** Uso de `Window.rangeBetween` en Spark SQL para estimar los acumulados de precipitación en 3h, 6h y 24h. |
| **Joins Espaciales con Sedona e Haversine Fallback** | `03_Gold/NB07_gold_feature_engineering.ipynb` | **Celda 3:** Importación condicional de Apache Sedona. <br>**Celda 4:** Declaración matemática de la UDF `haversine_udf` para distancias ortodrómicas. |
| **Análisis de Colinealidad y Cálculo de VIF** | `03_Gold/NB08_gold_eda_features.ipynb` | **Celda 9:** Estandarización del dataframe Pandas y ejecución del algoritmo `variance_inflation_factor` sobre las variables continuas. |
| **Pruebas Estadísticas ANOVA y Chi-Cuadrado** | `03_Gold/NB08_gold_eda_features.ipynb` | **Celda 11:** Implementación de `scipy.stats.f_oneway` (ANOVA para continuas) y `chi2_contingency` (para litología vs target). |
| **Control Anti-Leakage y Remoción de Variables** | `00_Production/NB12_final_readiness_validation.py` | **Celda 32:** Declaración de la lista `LEAKAGE_COLUMNS` y remoción forzada de variables históricas del target antes de escribir en las tablas Gold definitivas. |
| **Validación Cruzada Geográfica (Spatial Blocks)** | `04_Modelos/NB09_model_xgboost_susceptibility.ipynb`| **Celda 12:** Creación de bloques geográficos de 2x2 km. <br>**Celda 15:** Declaración de `GroupKFold` de scikit-learn con bloque como identificador de grupo. |
| **Optimización Bayesiana de Hiperparámetros** | `04_Modelos/NB09_model_xgboost_susceptibility.ipynb`| **Celda 18:** Creación del estudio Optuna enfocado en maximizar el PR-AUC, sintonizando `scale_pos_weight` y `max_depth`. |
| **Explicabilidad del Modelo Espacial con SHAP** | `04_Modelos/NB09_model_xgboost_susceptibility.ipynb`| **Celda 24:** Instanciación de `TreeExplainer` de SHAP y graficación del Beeswarm Plot de variables estáticas. |
| **Partición Temporal Cronológica Estricta** | `04_Modelos/NB10_model_lstm_early_warning.ipynb` | **Celda 6:** Segmentación del dataset en base al año del evento: Train ($\le 2020$), Val ($2021-2023$) y Test independiente ($2024+$). |
| **Mitigación de Desbalance con Focal Loss** | `04_Modelos/NB10_model_lstm_early_warning.ipynb` | **Celda 11:** Definición matemática de la función de pérdida `BinaryFocalLoss` en TensorFlow/Keras para evadir SMOTE sobre series. |
| **Cruce Híbrido y Proyección de Alertas** | `04_Modelos/NB11_model_evaluation_comparison.ipynb`| **Celda 15:** Implementación de la matriz de decisión y exportación del mapa de susceptibilidad y riesgo final de Lima Este. |
