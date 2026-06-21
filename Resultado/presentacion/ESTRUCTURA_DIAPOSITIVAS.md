# Guía de Diapositivas para la Sustentación Final

Esta guía presenta la estructura recomendada para preparar la presentación del proyecto de huaicos. Se proponen 20 diapositivas estratégicamente organizadas que integran de forma coherente la narrativa metodológica, las métricas reales del modelo y los gráficos correspondientes ubicados en `Resultado/graficos/`.

---

## 🎨 1. Estructura Diapositiva por Diapositiva

### Diapositiva 1: Carátula y Título del Proyecto
* **Título:** Sistema Híbrido de Alerta Temprana y Predicción de Huaicos en Lima Este mediante Big Data y Machine Learning.
* **Detalles:** Nombres de los integrantes del grupo, nombre del curso (Big Data Analytics), ciclo académico y fecha de sustentación.

### Diapositiva 2: Planteamiento del Problema
* **Contenido:** El impacto destructivo de los deslizamientos en Chosica, Chaclacayo y Ate. Vulnerabilidad de la población asentada y limitaciones de los sistemas tradicionales de alerta del Estado que no analizan la geografía de forma granular.

### Diapositiva 3: Objetivos del Proyecto
* **Contenido:**
  * Implementar un pipeline escalable de Big Data (Medallion Architecture) sobre Databricks.
  * Resolver el **¿Dónde?** (susceptibilidad física del terreno) y el **¿Cuándo?** (alerta dinámica meteorológica).
  * Crear una matriz de decisión híbrida para protocolos de Defensa Civil.

### Diapositiva 4: Arquitectura de Datos Global (Medallion)
* **Visualización Recomendada:** `Resultado/graficos/01_arquitectura_general.png`
* **Contenido:** Flujo secuencial de transformación: ingesta de APIs y validación de rásteres en **Bronze**, normalización y derivación en **Silver**, e ingeniería de características espaciales y estadísticas en **Gold**.

### Diapositiva 5: Delimitación de la Zona de Estudio
* **Visualización Recomendada:** `Resultado/graficos/02_zona_estudio.png`
* **Contenido:** Justificación y mapa de la delimitación geográfica de Lima Este usando el Bounding Box de control (`[-12.05, -11.75]` lat, `[-76.85, -76.55]` lon).

### Diapositiva 6: Desbalance Extremo de Clases
* **Visualización Recomendada:** `Resultado/graficos/03_distribucion_target.png`
* **Contenido:** Gráfica que muestra el desbalance de clases de **200:1** (99.5% sin huaico, 0.5% con huaico). Explicación de por qué este fenómeno natural condiciona la selección de métricas (PR-AUC, F2-Score) y funciones de pérdida especiales.

### Diapositiva 7: Auditoría de Correlación
* **Visualización Recomendada:** `Resultado/graficos/04_matriz_correlacion.png`
* **Contenido:** Heatmap de la matriz de correlación de Spearman, visualizando el grado de asociación lineal y no lineal entre los descriptores de terreno y el target `is_huaico`.

### Diapositiva 8: Análisis de Multicolinealidad (VIF)
* **Visualización Recomendada:** `Resultado/graficos/05_vif_features.png`
* **Contenido:** Histograma de valores VIF de variables continuas. Explicar por qué variables como `tri` (Rugosidad, VIF=14.2) y `pendiente_grados` (VIF=12.8) superan el umbral convencional de 10, y justificar su permanencia en XGBoost dada su robustez nativa basada en árboles de decisión.

### Diapositiva 9: Pruebas de Relevancia Estadística (ANOVA y Chi-Cuadrado)
* **Contenido:**
  * **ANOVA de una vía:** p-values extremadamente pequeños ($p < 0.001$) confirmando la significancia de la pendiente y la cercanía al río.
  * **Chi-Cuadrado:** Demostración de fuerte dependencia estadística de la litología ($\chi^2 = 312.4, p < 0.0001$), evidenciando que suelos de depósitos coluviales inconsolidados concentran la susceptibilidad.

### Diapositiva 10: Detección y Remoción de Target Leakage
* **Contenido:**
  * Explicar el "espejismo" del F2-Score perfecto (1.0000) obtenido inicialmente debido a la inclusión accidental de `num_eventos_historicos` y `recurrencia_anual`.
  * Mostrar cómo la compuerta de validación final `NB12` remueve forzadamente estas variables, obligando al modelo a aprender características geomorfológicas y ambientales reales que permiten la predicción en zonas sin historial.

### Diapositiva 11: Validación Cruzada por Bloques Espaciales
* **Visualización Recomendada:** `Resultado/graficos/06_validacion_espacial_blocks.png`
* **Contenido:** Esquematización de la validación cruzada geográfica `GroupKFold` dividiendo el terreno en bloques discretos de 2x2 km. Justificación de cómo este método evita la autocorrelación de celdas vecinas.

### Diapositiva 12: Modelo Espacial: XGBoost Susceptibilidad
* **Visualización Recomendada:** `Resultado/graficos/07_curvas_pr_roc_xgboost.png`
* **Contenido:** Curvas ROC y Precision-Recall. Hiperparámetros óptimos seleccionados por Optuna (como `scale_pos_weight = 12`) para combatir el desbalance de clases.

### Diapositiva 13: Matriz de Confusión y Umbral del XGBoost
* **Visualización Recomendada:** `Resultado/graficos/08_matriz_confusion_xgboost.png`
* **Contenido:** Matriz de confusión calibrada al umbral de 0.35. Explicar detalladamente por qué es aceptable una precisión del 15% a cambio de lograr un Recall del 86.94% que prioriza salvar vidas humanas.

### Diapositiva 14: Importancia de Características del Terreno
* **Visualización Recomendada:** `Resultado/graficos/09_feature_importance_xgboost.png`
* **Contenido:** Gráfico de Gain nativo del XGBoost. Explicar el peso preponderante de la distancia euclidiana a ríos/quebradas y la pendiente del terreno.

### Diapositiva 15: Explicabilidad con SHAP
* **Visualización Recomendada:** `Resultado/graficos/10_shap_summary_xgboost.png`
* **Contenido:** Beeswarm plot de SHAP. Demostración física de que pendientes pronunciadas e índices de vegetación (NDVI) bajos empujan fuertemente la probabilidad de susceptibilidad hacia niveles críticos de deslizamiento.

### Diapositiva 16: Mapa de Susceptibilidad Territorial de Lima Este
* **Visualización Recomendada:** `Resultado/graficos/11_mapa_susceptibilidad.png`
* **Contenido:** Visualización espacial de las 4 clases de susceptibilidad (Baja, Media, Alta, Muy Alta) mapeadas en el territorio de Lima Este, validando visualmente que los desastres históricos caen en zonas marcadas en rojo (susceptibilidad Alta/Muy Alta).

### Diapositiva 17: Modelo Temporal: Red Recurrente BiLSTM
* **Visualización Recomendada:** `Resultado/graficos/12_split_cronologico_temporal.png`
* **Contenido:** Split cronológico estricto ($\le 2020$ train, $2021-2023$ val, $2024+$ test) implementado para evitar filtración temporal. Justificación del uso de **Binary Focal Loss** ($\gamma=2.0$) sobre la serie temporal desbalanceada.

### Diapositiva 18: Rendimiento del BiLSTM
* **Visualizaciones Recomendadas:** `Resultado/graficos/13_curvas_loss_bilstm.png` y `14_matriz_confusion_bilstm.png`
* **Contenido:** Curvas de pérdida Focal Loss demostrando estabilidad en 50 épocas de entrenamiento y matriz de confusión en el conjunto de prueba independiente de 2024, alcanzando un Recall del **80.85%** al umbral de 0.40.

### Diapositiva 19: Validación Climatológica (Ciclón Yaku)
* **Visualización Recomendada:** `Resultado/graficos/16_serie_alerta_temporal.png`
* **Contenido:** Gráfico dinámico mostrando la evolución de la precipitación acumulada horaria de 72 horas y cómo la probabilidad de la red BiLSTM supera de forma consistente el umbral de disparo de 0.40 durante la crisis del Ciclón Yaku (marzo 2023).

### Diapositiva 20: Matriz de Integración Híbrida y Conclusiones
* **Visualizaciones Recomendadas:** `Resultado/graficos/17_diagrama_integracion_hibrido.png` y `18_mapa_riesgo_final.png`
* **Contenido:** Lógica semáforo del cruce de XGBoost y BiLSTM. Conclusiones finales y la hoja de ruta para el despliegue con sensores IoT en tiempo real y Kafka Structured Streaming.
