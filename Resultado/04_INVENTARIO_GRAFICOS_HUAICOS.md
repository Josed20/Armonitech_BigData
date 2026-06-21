# Inventario de Visualizaciones Generadas

La carpeta `Resultado/graficos/` contiene 18 visualizaciones de alta calidad generadas por el pipeline de Big Data y el proceso de modelado. Estos gráficos han sido renombrados de forma ordenada y estructurados para que puedan insertarse directamente en las diapositivas de la sustentación final ante el jurado calificador.

---

## 📋 Relación de Gráficos y su Rol en la Sustentación

### Slide 4: Arquitectura General de Datos
* **Nombre de Archivo:** `01_arquitectura_general.png`
* **Descripción:** Diagrama de bloques que ilustra la arquitectura Medallion (Bronze → Silver → Gold → Modelos) desplegada sobre Databricks, mostrando los flujos de ETL y las tablas Delta generadas.
* **Mensaje Clave para el Jurado:** Gobernanza y calidad de los datos asegurada desde la ingesta cruda hasta el dataset final listo para modelar.

### Slide 5: Delimitación Geográfica
* **Nombre de Archivo:** `02_zona_estudio.png`
* **Descripción:** Mapa cartográfico con el contorno de Lima Este que delimita visualmente el Bounding Box de estudio (`[-12.05, -11.75]` lat, `[-76.85, -76.55]` lon).
* **Mensaje Clave:** Foco territorial estricto en el valle de la cuenca media del Río Rímac (Lurigancho-Chosica, Chaclacayo).

### Slide 7: Desbalance de Clases
* **Nombre de Archivo:** `03_distribucion_target.png`
* **Descripción:** Gráfico combinado de barras y diagrama de pastel que visualiza la proporción extrema de la variable objetivo binaria (`is_huaico = 0` vs `is_huaico = 1`), evidenciando el desbalance de clases de **200:1**.
* **Mensaje Clave:** Justifica el uso de métricas como el $F_2$-Score y funciones de pérdida especiales como Focal Loss en vez de Accuracy.

### Slide 8: Análisis de Correlación
* **Nombre de Archivo:** `04_matriz_correlacion.png`
* **Descripción:** Heatmap de la matriz de correlación no lineal de Spearman entre las variables continuas y el target `is_huaico`.
* **Mensaje Clave:** Muestra el grado de asociación individual y mutuo de las variables geomorfológicas y ambientales.

### Slide 9: Multicolinealidad (VIF)
* **Nombre de Archivo:** `05_vif_features.png`
* **Descripción:** Gráfico de barras que representa el Factor de Inflación de la Varianza (VIF). Muestra que `tri` y `pendiente_grados` superan el umbral convencional de 10.
* **Mensaje Clave:** Justificación del porqué se mantuvieron estas variables en el modelo XGBoost, dado su carácter no lineal y robustez frente a la colinealidad.

### Slide 11: Validación Cruzada Espacial
* **Nombre de Archivo:** `06_validacion_espacial_blocks.png`
* **Descripción:** Esquema del método de Spatial Block Cross-Validation que divide el territorio en bloques geográficos de 2x2 km usando GroupKFold.
* **Mensaje Clave:** Explicar cómo esta técnica previene la inflación artificial de métricas provocada por la autocorrelación de celdas adyacentes.

### Slide 13: Evaluación del Modelo Espacial
* **Nombre de Archivo:** `07_curvas_pr_roc_xgboost.png`
* **Descripción:** Curvas de rendimiento ROC-AUC (0.7895) y Precision-Recall AUC del modelo XGBoost.
* **Mensaje Clave:** Mapeo de la capacidad discriminativa del modelo espacial e ilustración de la necesidad de calibrar el umbral probabilístico.

### Slide 14: Matriz de Confusión del XGBoost
* **Nombre de Archivo:** `08_matriz_confusion_xgboost.png`
* **Descripción:** Matriz de confusión calibrada al umbral de 0.35, que detalla la cantidad de verdaderos positivos, verdaderos negativos, falsos positivos y falsos negativos.
* **Mensaje Clave:** Justifica una precisión del 15.34% a cambio de capturar el 86.94% de las zonas críticas (Recall), priorizando salvar vidas.

### Slide 15: Importancia de Variables Estáticas
* **Nombre de Archivo:** `09_feature_importance_xgboost.png`
* **Descripción:** Gráfico de importancia relativa de variables (Gain) estimado de manera nativa por el clasificador XGBoost.
* **Mensaje Clave:** La distancia a los ríos (`dist_drenaje_m`), la pendiente y la elevación concentran el peso físico en la susceptibilidad del suelo.

### Slide 16: Explicabilidad con SHAP
* **Nombre de Archivo:** `10_shap_summary_xgboost.png`
* **Descripción:** Beeswarm plot derivado de SHAP que explica la contribución y dirección de cada variable en la probabilidad de susceptibilidad de una celda.
* **Mensaje Clave:** Evidencia de coherencia geomorfológica: menor distancia a drenajes e inclinaciones empinadas empujan el riesgo hacia positivo.

### Slide 17: Mapa Territorial Final
* **Nombre de Archivo:** `11_mapa_susceptibilidad.png`
* **Descripción:** Mapa territorial de Lima Este rasterizado donde se proyectan las clases cualitativas de susceptibilidad (Baja, Media, Alta, Muy Alta) determinadas por XGBoost, superpuesto con los huaicos históricos.
* **Mensaje Clave:** Demostración visual de la efectividad del modelo: los eventos reales se concentran en las quebradas catalogadas con susceptibilidad Alta y Muy Alta.

### Slide 18: Partición del Modelo Temporal
* **Nombre de Archivo:** `12_split_cronologico_temporal.png`
* **Descripción:** Diagrama temporal que ilustra el split cronológico de las series meteorológicas: Entrenamiento ($\le 2020$), Validación ($2021-2023$) y Prueba independiente ($2024+$).
* **Mensaje Clave:** Prevención de data leakage temporal en el entrenamiento de la red recurrente BiLSTM.

### Slide 20: Pérdida Focal Loss
* **Nombre de Archivo:** `13_curvas_loss_bilstm.png`
* **Descripción:** Curvas de entrenamiento y validación de la pérdida Binary Focal Loss a lo largo de las épocas de entrenamiento de la red.
* **Mensaje Clave:** Muestra de convergencia estable del optimizador de la red neuronal frente al desbalance extremo, libre de sobreajuste.

### Slide 21: Matriz de Confusión del BiLSTM
* **Nombre de Archivo:** `14_matriz_confusion_bilstm.png`
* **Descripción:** Matriz de confusión del modelo BiLSTM calibrada al umbral de 0.40 en el conjunto de prueba independiente de 2024.
* **Mensaje Clave:** Demostración de que la red captura el 80.85% de los días con emergencias dinámicas reales basándose en la lluvia previa.

### Slide 22: Rendimiento del Modelo Recurrente
* **Nombre de Archivo:** `15_precision_recall_bilstm.png`
* **Descripción:** Curvas ROC y Precision-Recall del clasificador de series de tiempo BiLSTM.
* **Mensaje Clave:** Evidencia del comportamiento discriminativo frente al ruido de días con precipitaciones regulares que no disparan huaicos.

### Slide 23: Disparo de Alerta Meteorológica
* **Nombre de Archivo:** `16_serie_alerta_temporal.png`
* **Descripción:** Gráfico dinámico temporal que muestra los acumulados horarios de lluvia de las últimas 72 horas vs la probabilidad estimada por BiLSTM en un evento crítico real (Marzo 2023 - Ciclón Yaku).
* **Mensaje Clave:** Validación física del modelo temporal: la probabilidad supera el umbral de disparo de forma consistente con el pico de precipitación acumulada.

### Slide 24: Diagrama del Sistema Híbrido
* **Nombre de Archivo:** `17_diagrama_integracion_hibrido.png`
* **Descripción:** Diagrama de flujo de datos y lógica que detalla cómo se cruzan las probabilidades espaciales (XGBoost) y dinámicas (BiLSTM) mediante la matriz de reglas de 4x4.
* **Mensaje Clave:** Lógica operativa detrás de la unificación del **¿Dónde?** y el **¿Cuándo?** para generar las alertas inteligentes de Defensa Civil.

### Slide 25: Simulación de Inferencia de Riesgo Final
* **Nombre de Archivo:** `18_mapa_riesgo_final.png`
* **Descripción:** Mapa dinámico simulado que proyecta el semáforo final de riesgo (Bajo, Medio, Alto, Muy Alto) a lo largo del territorio en un día de precipitación severa.
* **Mensaje Clave:** El producto final del sistema predictivo: una visualización dinámica y en tiempo real que alerta a las autoridades qué quebradas específicas deben evacuarse.
