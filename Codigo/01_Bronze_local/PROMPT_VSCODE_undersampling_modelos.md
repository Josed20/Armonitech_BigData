# Prompt para el agente — Undersampling + modelos balanceados (PySpark)

Pega este bloque. REGLA: modelos de PySpark primero (sklearn solo si después se pide).
Hace undersampling, EXPORTA la data balanceada (para no repetir el proceso), y reentrena los 5 modelos.

---

```
CONTEXTO
Proyecto huaicos, 100% LOCAL (PySpark 3.5.1 + Delta). Carpeta: C:\Users\marks\Documents\Piero\BigData\Codigo\04_Modelos_local
Motor: from local_setup import spark, SCHEMA_NAME (01_Bronze_local\local_setup.py). Kernel: "Python 3.11 (BigData Bronze)".
Tabla de entrada: proyectobigdata.gold_features_susceptibility (18,352 filas, 34 positivos, ratio 538:1).
Target: is_huaico (0/1). REGLA: usar SOLO modelos de pyspark.ml (no sklearn por ahora).

──────────────────────────────────────────────
NOTEBOOK 1 — NB_undersampling_LOCAL.ipynb (balancear + EXPORTAR)
──────────────────────────────────────────────
Objetivo: balancear por undersampling SOLO el train, dejar el test REAL (desbalanceado), y EXPORTAR
ambos para no repetir el proceso.

  PASO 1 — Split estratificado primero (seed=42), 80/20:
     - Separa positivos y negativos; haz randomSplit dentro de cada clase y une -> train, test.
       Así el test conserva el desbalance real (~7 positivos). Reporta positivos en train y test.
       (NO balancear el test: las métricas deben medirse sobre la realidad.)

  PASO 2 — Undersampling del TRAIN a 1:1 (estándar de la literatura):
     pos = train.filter("is_huaico=1"); neg = train.filter("is_huaico=0")
     frac = pos.count()/neg.count()
     neg_us = neg.sample(withReplacement=False, fraction=frac, seed=42)
     train_bal = pos.unionByName(neg_us)
     Reporta el conteo final (debe quedar ~1:1, ~27+27).

  PASO 3 — EXPORTAR (Delta + CSV de respaldo, para reusar sin recalcular):
     - proyectobigdata.gold_susc_train_bal   (train balanceado 1:1)
     - proyectobigdata.gold_susc_test        (test real, desbalanceado)
     - CSV: modelos_local\gold_susc_train_bal.csv y modelos_local\gold_susc_test.csv
     Confirma que se escribieron y sus conteos.

  (Opcional) deja parametrizado el ratio (1:1 por defecto; permite 1:3, 1:5 por si quieres comparar).

──────────────────────────────────────────────
NOTEBOOK 2 — NB_modelos_balanceados_LOCAL.ipynb (5 modelos sobre el train balanceado)
──────────────────────────────────────────────
Lee proyectobigdata.gold_susc_train_bal (train) y proyectobigdata.gold_susc_test (test).
Mismo pipeline de features que antes: numéricas (pendiente_grados, dist_drenaje_m, dist_falla_m,
ndvi_promedio, twi, tri, elevacion_m, aspecto_sin, aspecto_cos, curvatura_plan, curvatura_perfil) +
litologia (StringIndexer->OneHot) -> VectorAssembler; StandardScaler para LogReg y MLP.

  PASO 1 — BASELINE balanceado (sin tuning): entrena los 5 modelos pyspark.ml sobre train_bal,
     evalúa SOBRE EL TEST REAL. Modelos: LogisticRegression, GBTClassifier, DecisionTreeClassifier,
     RandomForestClassifier, MultilayerPerceptronClassifier (layers=[n_features,16,8,2]).
     Métricas (derivadas de la matriz de confusión, NO weightedPrecision):
     TP/FP/TN/FN, accuracy, balanced_accuracy, precision, recall, specificity, f1, f2, mcc, auc_roc, auc_pr.
     Guarda en modelos_local\metricas_balanceado_baseline.csv.

  PASO 2 — TUNING CrossValidator(numFolds=5, evaluator=areaUnderPR) sobre train_bal.
     Mismos grids del experimento anterior (3 hiperparámetros x 3 valores por modelo).
     Reentrena el mejor y evalúa SOBRE EL TEST REAL. Guarda modelos_local\metricas_balanceado_tuned.csv
     (incluye mejores hiperparámetros).

  PASO 3 — Comparación: crea modelos_local\comparacion_balanceado_vs_baseline.csv con tres bloques por
     modelo: (a) sin balanceo [del experimento previo], (b) undersampling baseline, (c) undersampling tuned.
     Ordena por auc_pr. Resalta el cambio en recall y auc_pr.

REPORTA AL FINAL
  1. Positivos en train/test tras el split; conteo del train balanceado (1:1).
  2. Confirmación de que el TEST quedó desbalanceado (real) y NO se balanceó.
  3. Tabla comparativa: sin balanceo vs undersampling (baseline y tuned), con recall, f1, f2, mcc, auc_pr, auc_roc.
  4. ¿Cuánto subió el recall y el AUC-PR respecto a los baselines (que daban recall=0, auc_pr~0.02)?
  5. Mejores hiperparámetros por modelo.
No inventes métricas ni hardcodees. Si el MLP falla por layers, ajusta layers[0]=n_features real y reporta.
```

---

### Notas para Piero
- **Por qué balanceo solo el train y dejo el test real:** si balanceas todo y luego partes, el test queda artificialmente fácil y las métricas salen infladas. La forma honesta (y defendible en sustentación) es entrenar balanceado pero medir sobre la realidad desbalanceada.
- **Aviso de tamaño:** con 34 positivos, el train balanceado 1:1 queda en ~54 filas y el test con ~7 positivos. Los resultados van a ser **ruidosos** (poca data), pero deberías ver que el **recall sube de 0** y el **AUC-PR sube de ~0.02** — esa es la mejora que buscamos para acercarnos a la literatura (que reporta AUC-PR ~0.79 con balanceo).
- Mantengo la **regla**: todo en pyspark.ml; cuando lo pidas, replicamos con sklearn para contrastar.
