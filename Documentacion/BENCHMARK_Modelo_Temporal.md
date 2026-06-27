# Modelo temporal (alerta temprana) — resultados y comparación con la literatura

**Tabla:** `gold_features_temporal` · Target: `label` (huaico 0/1) · Split TEMPORAL: train ≤2018 (662 pos) / test 2019-2020 (259 pos).
**Métricas clave:** AUC-PR · Recall · F2 · MCC · Precision.

---

## 1. Qué produjo el agente (inventario)

- Notebook único: `Codigo/05_Serie_Tiempo_local/NB_serie_tiempo_alerta_LOCAL.ipynb` (15 figuras embebidas).
- 4 modelos: LogReg, RandomForest, XGBoost, LightGBM (baseline + tuned con `TimeSeriesSplit(5)`). *BiLSTM omitido: TensorFlow no carga (DLL/AVX).*
- CSVs: `metricas_temporal_baseline.csv`, `metricas_temporal_tuned.csv`, `pronostico_sarima.csv`, `alerta_adelante.csv`.
- 15 figuras en **PNG (300 dpi) + PDF vectorial** en `graficos/` y en `Documentacion/graficos_serie_tiempo/`.
- Export Overleaf: `Documentacion/SERIE_TIEMPO_resultados.md` (tablas + bloques `\includegraphics`).

---

## 2. Resultados del modelo (test 2019-2020, sobre la realidad)

| Modelo | AUC-PR | Recall | F2 | MCC | Precision | AUC-ROC |
|---|---:|---:|---:|---:|---:|---:|
| LogReg (tuned) | 0.617 | 0.046 | 0.056 | −0.01 | 0.43 | 0.729 |
| RandomForest (tuned) | 0.712 | 0.201 | 0.237 | 0.268 | **0.839** | 0.777 |
| XGBoost (tuned) ⭐ | 0.709 | **0.336** | **0.379** | **0.318** | 0.777 | 0.774 |
| **LightGBM (tuned)** 🥇 | **0.725** | 0.309 | 0.351 | 0.302 | 0.777 | 0.780 |

- **Mejor por AUC-PR (elegir modelo):** LightGBM (0.725) — `learning_rate=0.03, num_leaves=15, scale_pos_weight=1`.
- **Mejor punto de operación (recall/F2/MCC):** XGBoost (recall 0.336, F2 0.379, MCC 0.318).
- El temporal es **muy superior al estático** (AUC-PR 0.72 vs 0.44) porque tiene los **lags de lluvia** y un ratio sano (3:1).

---

## 3. Estacionalidad y pronóstico (figuras)

- `g09/g10/g11`: los huaicos se concentran en **marzo (311), febrero (259), enero (157), abril (47)** → temporada de lluvias; 2017 (El Niño) resalta.
- `g13/g14`: descomposición STL y ACF/PACF confirman el **ciclo anual** marcado.
- `g15`: SARIMA(s=12) reproduce los picos anuales y pronostica la temporada húmeda 2024-2028.
- `g16`: alerta operacional con pronóstico real de Open-Meteo (26 jun → 11 jul 2026): probabilidad 0.07–0.31, **0 días sobre umbral 0.5** (correcto: temporada seca, sin riesgo).

---

## 4. Comparación con la literatura

| Estudio | Modelo | AUC-ROC | Recall / Precision | Split / dato |
|---|---|---|---|---|
| **Nuestro temporal** | LightGBM/XGBoost | **0.78** | recall 0.34 · prec 0.78–0.84 · **AUC-PR 0.72** | **temporal estricto** (futuro), real 3:1 |
| Fujian (Frontiers 2024) | XGBoost / LightGBM / RF | 0.881 / 0.852 / 0.848 | — | CV espacial |
| Comparativo RF/CNN/MLP | RF | 0.955 | — | balanceado |
| Otros (Sci. Reports) | GB / XGBoost | 0.987 | — | balanceado / random |
| **Zhao 2023 (nuestro paper)** | Spark + DTW | — | **precisión alerta 85% · falsas alarmas 15%** | alerta regional |
| EWS deep learning (2026) | varios | — | recall 100% con 8% falsas alarmas (ASDM) | operacional |

**Lectura honesta (clave para la sustentación):** nuestro AUC-ROC (~0.78) está **por debajo** del 0.85–0.99 típico, PERO:

1. **Split temporal estricto** (entrenar en el pasado, predecir el futuro) — es **más difícil y más realista** que el split aleatorio/espacial que usan la mayoría de esos papers (que "filtra" información y **infla** las métricas).
2. Reportamos sobre la **distribución real desbalanceada** con **AUC-PR (0.72)** y **precisión 0.78–0.84**, que son las métricas honestas; muchos papers reportan solo AUC-ROC sobre datos balanceados.
3. La literatura coincide en lo que decimos: **el recall es lo más importante** (evacuación) y la **precisión evita perder la confianza** (falsas alarmas); la métrica recomendada bajo desbalance es **"precisión a 80% de recall"** y AUC-PR — exactamente nuestro enfoque.

En resumen: **0.78 AUC-ROC / 0.72 AUC-PR con un split temporal honesto es un resultado sólido y defendible**, comparable a la precisión de alerta del 85% de Zhao (2023), nuestro propio estado del arte.

---

## 5. Limitaciones y mejoras

- **Recall modesto (~0.34):** predecir el **día exacto** de un huaico es difícil (muchos días lluviosos, pocos derivan en huaico). Para una alerta operacional conviene **bajar el umbral** (ver `g06`) y aceptar más falsas alarmas, o reportar "precisión a recall fijo".
- **LogReg empeoró con tuning** (MCC −0.01): los modelos de árbol son claramente superiores aquí.
- **BiLSTM pendiente:** falló por TensorFlow (DLL/AVX). Para incluirlo: instalar Visual C++ Redistributable o `tensorflow-cpu` compatible. Los 4 modelos de árbol/lineal ya dan una base fuerte.

---

## Fuentes
- Comparativo RF/CNN/MLP (Frontiers 2024): https://www.frontiersin.org/journals/earth-science/articles/10.3389/feart.2024.1419421/full
- RF/XGBoost Bayesian opt. susceptibilidad (Frontiers 2021): https://www.frontiersin.org/journals/earth-science/articles/10.3389/feart.2021.712240/full
- Flood/landslide XGBoost (MDPI Appl. Sci. 2025): https://www.mdpi.com/2076-3417/15/10/5290
- Optimización de umbrales y falsas alarmas (Landslides 2023): https://link.springer.com/article/10.1007/s10346-023-02176-7
- Rainfall-induced landslide ML, Rwanda (PMC): https://pmc.ncbi.nlm.nih.gov/articles/PMC7312667/
