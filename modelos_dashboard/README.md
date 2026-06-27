# modelos_dashboard — modelos exportados (proyecto huaicos)

Modelos listos para servir en un dashboard. Cargar con `joblib.load(...)`; cada `.joblib` es un dict
con `model` (estimador sklearn) + spec de features (`cols`, `num`, `litologias`, `medians`, `umbral`).

## 1. Modelo temporal (alerta temprana) — `temporal_rf.joblib`
- **Algoritmo:** RandomForestClassifier (n_estimators=100, max_depth=10, seed=42).
- **Umbral de decisión:** **0.07** (calibrado por MCC en CV temporal del train; no en el test).
- **Desempeño out-of-sample (test 2019-2020):** Recall 0.91 · Precision 0.58 · F2 0.82 · MCC 0.399 · AUC-PR 0.712.
- **Uso:**
  ```python
  import joblib, numpy as np
  b = joblib.load("temporal_rf.joblib")
  # X: DataFrame con columnas = b["cols"] (numericas b["num"] + OHE de litologia)
  proba = b["model"].predict_proba(X[b["cols"]].values)[:,1]
  alerta = proba >= b["umbral"]
  ```

## 2. Modelo de susceptibilidad (mapa estatico) — `clasificacion_susc.joblib`
- **Algoritmo:** GradientBoostingClassifier (seed=42), sin balanceo.
- **Entrenado en:** `gold_susc_buffer` (corredor de quebradas: buffer 500 m + dist_drenaje ≤ 500 m).
- **Desempeño holdout 80/20 (seed=42):** AUC-PR 0.332 · MCC 0.191 · Precision 0.67.
- Predice susceptibilidad **dentro del corredor de quebradas**, no en todo Lima Este.

## 3. Mapa — `susceptibilidad_quebradas.geojson`
- FeatureCollection de **4819 celdas** (puntos lat/lon, CRS84).
- Propiedades por celda: `susceptibilidad` (0-1), `is_huaico` (0/1 historico), `dist_drenaje_m`.

## Notas
- AUC-PR/AUC-ROC no dependen del umbral; recall/precision/f2/mcc del temporal son al umbral 0.07.
- El test temporal 2019-2020 tiene ~46% de positivos (no es la tasa real) → precision optimista.
- Reentrenables con `export_modelos.py` desde las tablas `gold_*` (PySpark local).
