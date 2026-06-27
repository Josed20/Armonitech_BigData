# Modelo temporal de alerta — calibración de umbral y métricas

**Proyecto:** Predicción de huaicos · Big Data Analytics, ESAN · PySpark local
**Tabla:** `proyectobigdata.gold_features_temporal` · Target: `label` · **Métricas clave:** AUC-PR · Recall · F2 · MCC · Precision
**seed=42 · escalado fit solo en train · SIN undersampling · test intacto**

---

## 1. El modelo

Modelo **dinámico de alerta temprana**: para cada celda-fecha predice la probabilidad de huaico usando terreno (DEM), distancias (drenaje/falla), litología, NDVI y **lags de lluvia** (precip 3h/24h/72h, temperatura, humedad, viento) de Open-Meteo.

- **Datos:** 3,681 filas, 921 positivos (ratio 3.0:1), 2003-2020.
- **Split TEMPORAL** (sin shuffle): **TRAIN** = año≤2018 (3,115 filas, 662 pos) · **TEST** = 2019-2020 (566 filas, 259 pos).
- **4 modelos toneados** (GridSearchCV, `average_precision`, `TimeSeriesSplit(5)`): LogReg, RandomForest, XGBoost, LightGBM.

---

## 2. ¿Por qué calibrar el umbral (y no usar 0.5)?

Un clasificador entrega una **probabilidad**; el umbral decide a partir de qué probabilidad se declara "huaico". El **0.5 por defecto es arbitrario**: estos modelos emiten **probabilidades bajas** (no están calibrados a 0.5), así que a 0.5 casi todo se clasifica como "no-huaico" → **recall pésimo** (0.05–0.34) y se pierden casi todos los eventos. Para una **alerta**, perder huaicos (falsos negativos) es lo más costoso, así que el umbral hay que **bajarlo** — pero elegido con criterio, no a ojo.

> Subir el umbral (0.5→0.7) **empeora** todo: a 0.7 el recall se desploma porque los modelos rara vez superan esa probabilidad.

---

## 3. Cómo se halla el umbral (metodología)

**Regla de oro:** el umbral se elige **sobre el TRAIN** (con validación cruzada temporal), **nunca sobre el test** — si no, sería hacer trampa.

1. Para cada modelo se obtienen **probabilidades out-of-fold (OOF)** sobre el train con `TimeSeriesSplit(5)` (OOF manual: `cross_val_predict` no admite `TimeSeriesSplit` porque no es partición).
2. Se **barre el umbral 0.01–0.95** (paso 0.01) sobre esas probas OOF.
3. Se elige por **dos criterios**:
   - **umbral_MCC** = el que **maximiza MCC** en CV → punto **balanceado** (recomendado).
   - **umbral_recall80** = el **mayor umbral con recall ≥ 0.80** en CV → alerta sin degenerar.

**Por qué NO F2:** el primer intento eligió por F2 y **colapsó al piso (0.05)** en los 4 modelos. Como el test está casi balanceado y F2 pondera el recall 4×, el "óptimo" empuja a clasificar casi todo positivo. **MCC** (usa toda la matriz de confusión) da un punto mucho más sensato.

**Umbrales calibrados (en CV del train):**

| Modelo | umbral_MCC | umbral_recall80 |
|---|:---:|:---:|
| LogReg | 0.48 | 0.07 |
| RandomForest | 0.07 | 0.08 |
| XGBoost | 0.04 | 0.05 |
| LightGBM | 0.06 | 0.06 |

---

## 4. Comparación de métricas en TEST por umbral

Mismas probabilidades del modelo, distinto punto de corte. Métricas **derivadas de la matriz de confusión**.

### 4.1 Umbral fijo = **0.05**
| Modelo | Umbral | Recall | Precision | F1 | F2 | MCC | TP/FP/FN |
|---|:---:|---:|---:|---:|---:|---:|---|
| LogReg | 0.05 | 0.958 | 0.505 | 0.661 | 0.812 | 0.244 | 248/243/11 |
| RandomForest | 0.05 | 0.923 | 0.551 | 0.690 | 0.813 | 0.339 | 239/195/20 |
| XGBoost | 0.05 | 0.931 | 0.542 | 0.685 | 0.814 | 0.323 | 241/204/18 |
| LightGBM | 0.05 | 0.954 | 0.531 | 0.682 | 0.823 | 0.317 | 247/218/12 |

### 4.2 Umbral fijo = **0.07**
| Modelo | Umbral | Recall | Precision | F1 | F2 | MCC | TP/FP/FN |
|---|:---:|---:|---:|---:|---:|---:|---|
| LogReg | 0.07 | 0.942 | 0.537 | 0.684 | 0.819 | 0.323 | 244/210/15 |
| RandomForest | 0.07 | 0.907 | 0.585 | 0.711 | 0.817 | 0.399 | 235/167/24 |
| XGBoost | 0.07 | 0.888 | 0.568 | 0.693 | 0.798 | 0.351 | 230/175/29 |
| LightGBM | 0.07 | 0.911 | 0.574 | 0.704 | 0.815 | 0.381 | 236/175/23 |

### 4.3 Umbral por defecto = **0.5** (referencia, NO recomendado)
| Modelo | Umbral | Recall | Precision | F1 | F2 | MCC | TP/FP/FN |
|---|:---:|---:|---:|---:|---:|---:|---|
| LogReg | 0.50 | 0.046 | 0.429 | 0.084 | 0.056 | -0.013 | 12/16/247 |
| RandomForest | 0.50 | 0.201 | 0.839 | 0.324 | 0.237 | 0.268 | 52/10/207 |
| XGBoost | 0.50 | 0.336 | 0.777 | 0.469 | 0.379 | 0.318 | 87/25/172 |
| LightGBM | 0.50 | 0.309 | 0.777 | 0.442 | 0.351 | 0.302 | 80/23/179 |

> **Lectura:** entre 0.05 y 0.07 las métricas cambian poco (la zona buena de operación es ~0.04–0.08 para los árboles). A 0.5 el recall se hunde. LogReg es la excepción: débil y mal calibrado, su umbral_MCC sale alto (0.48) pero ahí su recall en test es ~0.06 → no usar.

---

## 5. Tabla FINAL (cada modelo en su umbral calibrado)

`recall/precision/f1/f2/mcc` en el **umbral calibrado en train**; `AUC-PR/AUC-ROC` son del modelo y **no dependen del umbral**.

| Modelo | Umbral | Recall | Precision | F1 | F2 | **MCC** | AUC-PR | AUC-ROC | TP/FP/FN | |
|---|:---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| RandomForest | 0.07 | 0.907 | 0.585 | 0.711 | 0.817 | 0.399 | 0.712 | 0.777 | 235/167/24 | ★ |
| LightGBM | 0.06 | 0.938 | 0.547 | 0.691 | 0.821 | 0.344 | 0.725 | 0.780 | 243/201/16 |  |
| XGBoost | 0.04 | 0.950 | 0.532 | 0.682 | 0.821 | 0.317 | 0.709 | 0.774 | 246/216/13 |  |
| LogReg | 0.48 | 0.062 | 0.485 | 0.110 | 0.075 | 0.014 | 0.617 | 0.729 | 16/17/243 |  |

★ = **modelo recomendado por MCC**.

---

## 6. Recomendación

- **Mejor punto de operación (MCC):** **RandomForest** @ 0.07 → Recall 0.91, Precision 0.58, F2 0.82, **MCC 0.399**.
- **Mejor calidad de modelo (independiente del umbral):** **LightGBM**, **AUC-PR 0.725** — mejor ordenamiento de positivos.
- **Para operación:** RandomForest con umbral ~0.07 (alto recall, precisión usable). Si se prioriza no perder ningún huaico, bajar a ~0.05 (más recall, más falsas alarmas).

---

## 7. Nota honesta (sustentación)

El **TEST 2019-2020 tiene ~46% de positivos**, que **no es la tasa real de huaicos** (en la realidad son rarísimos). Por eso la **precisión está optimista**: en operación real, con muchos más negativos, bajaría. La medida de **calidad del modelo independiente del umbral es el AUC-PR (~0.72)**; el umbral solo fija el punto de operación sobre esa curva.

---

## 8. Figuras (LaTeX)

\begin{figure}[h]\centering
\includegraphics[width=0.85\textwidth]{graficos_serie_tiempo/g17_umbral_por_modelo.pdf}
\caption{Primer barrido de umbral por F2 (colapsa al piso 0.05): TEST @0.5 vs @umbral\_F2.}\label{fig:g17}
\end{figure}

\begin{figure}[h]\centering
\includegraphics[width=0.95\textwidth]{graficos_serie_tiempo/g18_umbral_corregido.pdf}
\caption{Umbral corregido (criterios MCC y recall$\geq$0.80): TEST @0.5 vs @umbral\_MCC vs @umbral\_recall80.}\label{fig:g18}
\end{figure}

\begin{figure}[h]\centering
\includegraphics[width=0.85\textwidth]{graficos_serie_tiempo/g19_temporal_final.pdf}
\caption{Modelo temporal FINAL: 4 modelos toneados en su umbral calibrado (recall, precision, F2, MCC).}\label{fig:g19}
\end{figure}

---

## 9. Reproducibilidad / archivos

- Notebooks: `NB_serie_tiempo_alerta_LOCAL.ipynb` (modelos+SARIMA+alerta), `NB_umbral_corregido_temporal_LOCAL.ipynb` (calibración), `NB_temporal_FINAL_LOCAL.ipynb` (consolidación).
- CSVs: `modelos_local/metricas_temporal_tuned.csv`, `umbral_corregido_temporal.csv`, `metricas_temporal_FINAL.csv`, `comparacion_umbrales_temporal.csv`.
- **Confirmado:** umbral elegido con CV (OOF) sobre el train · test intacto · seed=42 · escalado fit solo en train · sin undersampling · métricas desde matriz de confusión.
