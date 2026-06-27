# Benchmark de la literatura — métricas en predicción de deslizamientos/huaicos con Big Data

**Objetivo:** saber qué métricas reportan los trabajos del estado del arte (los nuestros + otros) que predicen
deslizamientos/flujos de detritos, y cómo manejan el **desbalance de clases**, para comparar contra nuestros
baselines (538:1, sin balanceo).

---

## 1. Nuestros 6 papers del estado del arte (los del informe)

| Trabajo | Tecnología Big Data | Tipo de métrica | Resultados reportados |
|---|---|---|---|
| **Khattach (2025)** | Kafka + Spark Streaming + InfluxDB + MLflow | rendimiento del pipeline | latencia 50–70 ms; throughput 0.85 reg/s; Spark como cuello de botella |
| **Lunga (2020)** | Spark RDD + GPU + CNN | rendimiento | 28 días → 21 h; 5,245 km²/s de inferencia satelital |
| **Wang (2025)** | Flink + Kafka + LSTM + APSO | error de regresión | **LSTM MAE = 2.024** vs BP 2.612; throughput +5.4%; calidad >90% |
| **Zhao (2023)** | Apache Spark + DTW | alerta (clasificación) | **precisión de alerta 85%; falsas alarmas 15%**; predice 3 h antes |
| **Akanbi (2020)** | Kafka Confluent + KSQL | streaming | latencia 70 ms; índice EDI = 0.85 |
| **Sreepathy (2023)** | Data Lake + Flask + regresión logística | clasificación | r = 0.954/0.959; Deviance R-Sq 98.92%; **ROC AUC = 1.0000** |

**Lectura:** la mayoría de NUESTROS papers reportan métricas de **pipeline** (latencia, throughput), no de clasificación. Solo **Zhao** (precisión 85% / falsas alarmas 15%) y **Sreepathy** (ROC AUC = 1.0) dan métricas predictivas — y el AUC=1.0 de Sreepathy es sospechosamente perfecto (típico de sobreajuste o test con fuga).

---

## 2. Literatura adicional de clasificación de deslizamientos (RF / XGBoost / CNN / MLP)

Estos sí reportan métricas de clasificación comparables a nuestros modelos:

| Estudio | Modelos | AUC-ROC | Accuracy | Recall / F1 | Nota |
|---|---|---|---|---|---|
| Comparativo Fujian (Frontiers 2024) | **RF, CNN, MLP** | RF 0.955 · CNN 0.940 · MLP 0.930 | 0.93–0.957 | — | RF el mejor; los 3 muy parejos |
| Yunnan (Sci. Reports 2024) | RF | 0.954 | 0.906 | POD 0.96 | mapa de susceptibilidad |
| Corea del Sur (Landslides 2025) | RF | **0.98** | 0.93 | **F1 = 0.98** | datos 2016–2022 |
| Estudio susceptibilidad (Springer) | RF, XGBoost, KNN, NB | RF 0.831 · XGB 0.822 · KNN 0.803 · NB 0.729 | — | — | comparación de 4 modelos |
| Estudio con PR-curve | XGBoost, RF | XGB **0.9501** · — | — | XGB recall 83.7% · **RF AUC-PR 0.794**, recall 88%, especificidad 88.7% | usa AUC-PR |

**Lectura:** el rango "normal" reportado es **AUC-ROC 0.83–0.98** y **recall/F1 0.85–0.98**. Random Forest suele ganar o empatar. Pero hay una trampa (siguiente sección).

---

## 3. Cómo tratan el desbalance (lo más importante para nuestro caso)

Los deslizamientos son **eventos raros** → desbalance severo, igual que el nuestro. Lo que hace la literatura:

- **Balancean ANTES de entrenar.** En mapas de susceptibilidad es estándar muestrear **1:1** (igual número de celdas con y sin deslizamiento). Por eso reportan AUC alto y recall bueno: **no entrenan con 538:1, lo bajan a ~1:1**.
- Técnicas usadas: **undersampling** de la clase mayoritaria, **SMOTE**/oversampling de la minoritaria, undersampling por K-means, y enfoques *cost-sensitive* (XGBoost ponderado, EasyEnsemble).
- **Dato clave (directamente aplicable a nosotros):** en un estudio, al detectar el desbalance con la curva precision-recall y aplicar **undersampling**, el **AUC-PR de XGBoost saltó de 40% a 87%**. Es decir, el balanceo es lo que hace la diferencia.
- **Métrica honesta bajo desbalance:** varios usan **"precisión al 80% de recall"** y **AUC-PR** en vez de accuracy/ROC, porque el ROC y el accuracy engañan cuando una clase es <1%.

---

## 4. ¿Y el rol de Spark / Hadoop / Databricks?

Hallazgo honesto de la búsqueda: **la literatura de clasificación de deslizamientos casi no usa Spark/Hadoop para el modelo en sí** — usa scikit-learn/R. Spark/Hadoop aparece en el **pipeline** (ingesta, procesamiento distribuido, streaming), que es justo el rol que cumplen en nuestros 6 papers (Kafka+Spark, Flink, Data Lake). Spark es ~5–10× más rápido que Hadoop MapReduce en entrenamiento iterativo, por eso se prefiere para el procesamiento.

**Conclusión para tu proyecto:** la **contribución Big Data** está en el *pipeline* medallion + procesamiento distribuido (PySpark/Delta), y el modelo de clasificación se evalúa con las métricas estándar de la literatura de deslizamientos (AUC-ROC, AUC-PR, recall, F1).

---

## 5. Comparación con NUESTROS baselines (sin balanceo)

| | Literatura (balanceada ~1:1) | Nuestros baselines (538:1, SIN balanceo) |
|---|---|---|
| AUC-ROC | 0.83 – 0.98 | **0.91 – 0.92** (¡parece bueno, pero engaña!) |
| AUC-PR | 0.79 (RF, balanceado) | **0.02 – 0.03** (la verdad bajo desbalance) |
| Recall (clase huaico) | 0.83 – 0.98 | **0.00** (4 de 5 modelos predicen "todo negativo") |
| F1 | 0.85 – 0.98 | **0.00** |

**Interpretación:** nuestro AUC-ROC de ~0.92 está en el rango de la literatura, **pero es un espejismo**: el AUC-PR (0.02) y el recall (0) muestran que sin balanceo el modelo no detecta ningún huaico. La literatura obtiene sus buenos números **porque balancea primero**. Eso valida que el siguiente paso (balanceo) debería llevar nuestro AUC-PR y recall hacia el rango de ellos — tal como el caso documentado de XGBoost (AUC-PR 40% → 87% con undersampling).

**Qué métrica usar para reportar (recomendado por la literatura bajo desbalance):** AUC-PR, recall de la clase positiva, F1/F2, y precisión a un recall fijo (ej. 80%). No accuracy ni ROC a secas.

---

## 6. Resumen ejecutivo

1. Nuestros 6 papers reportan sobre todo métricas de **pipeline** (latencia/throughput); solo Zhao (85% precisión, 15% falsas alarmas) y Sreepathy (ROC AUC=1.0, sospechoso) dan métricas predictivas.
2. La literatura de clasificación de deslizamientos reporta **AUC-ROC 0.83–0.98 y F1 0.85–0.98**, casi siempre **tras balancear a ~1:1**.
3. El **balanceo es decisivo**: caso documentado de **AUC-PR 40% → 87%** con undersampling.
4. **Spark/Hadoop = pipeline**, no el clasificador; ahí está nuestra contribución Big Data.
5. Nuestros baselines (recall 0, AUC-PR 0.02) son el "antes"; el balanceo es el "después" — y la literatura predice una mejora grande.

---

## Fuentes
- Comparativo RF/CNN/MLP (Fujian): https://www.frontiersin.org/journals/earth-science/articles/10.3389/feart.2024.1419421/full
- Yunnan, ML early warning (Sci. Reports 2024): https://www.nature.com/articles/s41598-024-64679-0
- Corea del Sur, RF susceptibilidad + alerta (Landslides 2025): https://link.springer.com/article/10.1007/s10346-025-02513-y
- Susceptibilidad con parámetros geotécnicos (Earth Sci. Informatics 2025): https://link.springer.com/article/10.1007/s12145-025-01761-9
- Meta-RFE + meta-learning susceptibilidad (Scientific Reports 2025): https://www.nature.com/articles/s41598-025-87587-3
- Rainfall-induced landslide, Rwanda (PMC): https://pmc.ncbi.nlm.nih.gov/articles/PMC7312667/
- Debris flow susceptibility, Nujiang (PMC): https://pmc.ncbi.nlm.nih.gov/articles/PMC11114124/
- Hadoop vs Spark benchmark (Journal of Big Data): https://journalofbigdata.springeropen.com/articles/10.1186/s40537-020-00388-5
- Big data/ML/DL para deslizamientos (ResearchGate): https://www.researchgate.net/publication/398446433
