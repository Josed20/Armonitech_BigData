# Prompt para el agente — Modelos clasificadores (PySpark, SIN balanceo)

Pega este bloque en tu agente. Entrena 5 clasificadores de PySpark sobre la tabla estática,
SIN ningún método de balanceo, saca todas las métricas, y luego optimiza con CrossValidator (CV=5).

---

```
CONTEXTO
Proyecto huaicos, 100% LOCAL (PySpark 3.5.1 + Delta). Carpeta: C:\Users\marks\Documents\Piero\BigData\Codigo
Crea una carpeta nueva: 04_Modelos_local\  (notebook NB_modelos_clasificadores_LOCAL.ipynb + salidas en modelos_local\)
Motor: from local_setup import spark, SCHEMA_NAME (en 01_Bronze_local\local_setup.py). Kernel: "Python 3.11 (BigData Bronze)".
Tabla de entrada: proyectobigdata.gold_features_susceptibility  (modelo estático de susceptibilidad).
IMPORTANTE: NO uses NINGÚN método de balanceo (sin class weights, sin scale_pos_weight, sin SMOTE,
sin under/over-sampling). Quiero ver el desempeño crudo con la data desbalanceada (538:1).

PASO 0 — Diagnóstico de balance
  Imprime el conteo de is_huaico (0 vs 1) y el ratio. Confírmame el desbalance.

PASO 1 — Pipeline de features (pyspark.ml)
  - Features numéricas: pendiente_grados, dist_drenaje_m, dist_falla_m, ndvi_promedio, twi, tri,
    elevacion_m, aspecto_sin, aspecto_cos, curvatura_plan, curvatura_perfil.
  - Categórica: litologia  -> StringIndexer -> OneHotEncoder.
  - VectorAssembler(numéricas + litologia_ohe) -> columna "features".
  - StandardScaler("features"->"features_scaled") para Logística y MLP (los árboles no lo necesitan).
    (Escalar NO es balancear; está permitido.)
  - Label: is_huaico (cast a entero), columna "label".

PASO 2 — Split
  trainTest = df.randomSplit([0.8, 0.2], seed=42). Reporta cuántos positivos quedaron en train y en test.

PASO 3 — Entrenar 5 modelos BASELINE (sin tuning, sin balanceo) y sacar TODAS las métricas
  Modelos (pyspark.ml.classification):
   1. LogisticRegression           (sobre features_scaled)
   2. GBTClassifier                (= Gradient Boosting nativo de Spark; equivale a XGBoost)
   3. DecisionTreeClassifier       (Árboles)
   4. RandomForestClassifier
   5. MultilayerPerceptronClassifier (MLP)  -> layers=[n_features, 16, 8, 2]
        (n_features = tamaño del vector "features" tras el assembler; calcúlalo y úsalo)
  Para CADA modelo, calcula sobre el TEST y guarda en modelos_local\metricas_baseline.csv:
   - matriz de confusión: TP, FP, TN, FN
   - accuracy, balanced_accuracy
   - precision (clase positiva), recall/sensibilidad (positiva), specificity
   - f1, f2 (beta=2)
   - mcc (Matthews)
   - auc_roc  (BinaryClassificationEvaluator areaUnderROC)
   - auc_pr   (BinaryClassificationEvaluator areaUnderPR)
  Deriva precision/recall/f1/f2/mcc de la matriz de confusión (NO uses weightedPrecision, que esconde
  la clase minoritaria). Si un modelo predice todo 0, repórtalo (recall=0) — es un resultado válido.

PASO 4 — Optimización con CrossValidator (CV=5) + ParamGridBuilder
  Para cada modelo, grid de MÍNIMO 3 hiperparámetros × 3 valores. CrossValidator(numFolds=5,
  evaluator=BinaryClassificationEvaluator(metricName="areaUnderPR")  # PR-AUC por el desbalance
  ). Grids sugeridos:
   - LogisticRegression: regParam [0.0, 0.01, 0.1] · elasticNetParam [0.0, 0.5, 1.0] · maxIter [50, 100, 200]
   - GBTClassifier:      maxDepth [3, 5, 7] · maxIter [20, 50, 100] · stepSize [0.05, 0.1, 0.2]
   - DecisionTree:       maxDepth [3, 5, 10] · maxBins [16, 32, 64] · minInstancesPerNode [1, 5, 10]
   - RandomForest:       numTrees [50, 100, 200] · maxDepth [5, 10, 15] · subsamplingRate [0.7, 0.85, 1.0]
   - MLP:                maxIter [50, 100, 200] · stepSize [0.01, 0.03, 0.1] ·
                         layers [[n,8,2], [n,16,2], [n,16,8,2]]   (n = n_features)
  Reentrena el mejor de cada modelo en train y evalúa en test con las MISMAS métricas del Paso 3.
  Guarda en modelos_local\metricas_tuned.csv (incluye los mejores hiperparámetros por modelo).

PASO 5 — Guardar y comparar
  - Guarda cada mejor modelo en modelos_local\<modelo>\ (model.save).
  - Crea modelos_local\comparacion_modelos.csv con baseline vs tuned (todas las métricas) ordenado por auc_pr.

REPORTA AL FINAL
  1. El ratio de clases (Paso 0) y positivos en train/test (Paso 2).
  2. Tabla baseline (5 modelos × todas las métricas).
  3. Tabla tuned (5 modelos × métricas + mejores hiperparámetros).
  4. Qué modelos colapsaron a "predecir todo negativo" (recall=0) y cuáles no.
  5. Confirma explícitamente que NO se aplicó ningún balanceo.
No inventes métricas ni hardcodees resultados. Si el MLP falla por el tamaño de layers, ajusta layers[0]
al n_features real y reporta el valor usado.
```

---

### Nota para Piero
Con 34 positivos (538:1) y split 80/20, en test quedan ~7 positivos y en cada fold de CV ~5–6. Es muy
poco, así que es esperable que varios modelos den **recall 0** (predicen todo "no huaico"). Eso NO es un
error: es la demostración de por qué luego hará falta balancear. Por eso optimizamos con **PR-AUC** (no
accuracy ni ROC), que es la métrica honesta bajo desbalance extremo. Cuando veas los resultados, en la
siguiente petición aplicamos balanceo y comparamos.
