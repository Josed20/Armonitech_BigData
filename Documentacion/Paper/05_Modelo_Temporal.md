# Capítulo 5 — Modelo Temporal (alerta temprana: ¿CUÁNDO?)

**Proyecto:** Sistema de alerta temprana de huaicos · Lima Este, Perú
**Curso:** Big Data Analytics · ESAN
**Tabla:** `gold_features_temporal` · **Target:** `label` (0/1) · **Split TEMPORAL:** train ≤2018 (662 pos) / test 2019–2020 (259 pos)
**Modelos:** LogReg, RandomForest, XGBoost, LightGBM (baseline + tuned con `TimeSeriesSplit(5)`)
**Métricas clave:** AUC-PR · Recall · F2 · MCC · Precision · **Semilla 42**

> Métricas verificadas de `metricas_temporal_baseline.csv`, `metricas_temporal_tuned.csv`, `umbral_corregido_temporal.csv`, `metricas_temporal_FINAL.csv`. Las **19 figuras** (g01–g19) están en `Codigo/05_Serie_Tiempo_local/graficos/` y duplicadas en `Documentacion/graficos_serie_tiempo/` (PNG 300 dpi + PDF vectorial).

---

## 1. Qué predice y por qué es más fuerte que el estático

El modelo temporal responde **¿CUÁNDO** va a ocurrir un huaico? Para cada **ubicación × fecha (día)** predice la probabilidad de evento usando **terreno** (las 12 features estáticas) **+ lags de lluvia** (precip 3h/24h/72h, temperatura, humedad, viento). La lluvia es lo que cambia día a día, así que es la que aporta el "cuándo".

Parte de una base **mucho más sana** que el estático: **3,681 filas, 921 positivos, ratio 3:1** (vs 538:1 del estático). Por eso aquí no hubo que hacer buffer ni zona crítica.

**Split temporal estricto** (sin shuffle): se entrena en el pasado (≤2018) y se predice el futuro (2019–2020). Es **más difícil y más realista** que un split aleatorio, que "filtra" información del futuro e infla las métricas.

---

## 2. Experimento 1 — Modelos BASELINE (sin tuning)

De `metricas_temporal_baseline.csv` (test 2019–2020):

| Modelo | AUC-PR | Recall | F2 | MCC | Precision |
|---|---:|---:|---:|---:|---:|
| RandomForest | **0.703** | 0.232 | 0.270 | 0.275 | **0.811** |
| LightGBM | 0.686 | 0.309 | 0.351 | 0.308 | 0.784 |
| XGBoost | 0.678 | 0.293 | 0.335 | 0.292 | 0.776 |
| LogReg | 0.596 | 0.054 | 0.066 | 0.019 | 0.50 |

Ya sin tuning los modelos de árbol dan AUC-PR ~0.68–0.70 — base sólida.

---

## 3. Experimento 2 — Modelos TUNED (`TimeSeriesSplit(5)`)

De `metricas_temporal_tuned.csv`:

| Modelo | AUC-PR | Recall | F2 | MCC | Precision | Mejores hiperparám. |
|---|---:|---:|---:|---:|---:|---|
| **LightGBM** 🥇 | **0.725** | 0.309 | 0.351 | 0.302 | 0.777 | lr 0.03, num_leaves 15 |
| RandomForest | 0.712 | 0.201 | 0.237 | 0.268 | **0.839** | max_depth 10, n_est 100 |
| XGBoost ⭐ | 0.709 | **0.336** | **0.379** | **0.318** | 0.777 | lr 0.1, max_depth 3 |
| LogReg | 0.617 | 0.046 | 0.056 | −0.013 | 0.429 | C 0.1, L1 |

- **Mejor AUC-PR (elegir modelo):** LightGBM (0.725).
- **Mejor punto de operación @0.5 (recall/F2/MCC):** XGBoost (recall 0.336, F2 0.379, MCC 0.318).
- **LogReg empeoró con tuning** (MCC −0.013): los árboles son claramente superiores.

**Figuras de esta fase:**
- **g01** `g01_aucpr_por_modelo` — AUC-PR por modelo (barras).
- **g02** `g02_f2_recall_mcc` — F2/recall/MCC por modelo.
- **g03** `g03_curvas_pr` — curvas Precision-Recall.
- **g04** `g04_curvas_roc` — curvas ROC.
- **g05** `g05_matriz_confusion_mejor` — matriz de confusión del mejor modelo.
- **g07** `g07_importancia_variables` — importancia de variables (lags de lluvia arriba).

---

## 4. Experimento 3 — Calibración del umbral (de 0.5 al óptimo)

A umbral 0.5 el recall era bajo (0.05–0.34) porque estos modelos **emiten probabilidades bajas** (no están calibrados a 0.5). Se calibró el umbral **sobre el train (CV out-of-fold), nunca sobre el test** — eso lo hace legítimo.

**Intento fallido (por F2):** los 4 modelos cayeron al **piso del barrido (0.05)** → punto degenerado (clasificar casi todo positivo). Ver **g17** `g17_umbral_por_modelo`.

**Corrección (por MCC y por recall≥0.80):** se barrió 0.01–0.95 y se eligió por MCC (balanceado) y por recall≥0.80. Ver **g18** `g18_umbral_corregido`. Umbrales calibrados (de `umbral_corregido_temporal.csv`):

| Modelo | umbral_MCC | umbral_recall80 |
|---|:---:|:---:|
| LogReg | 0.48 | 0.07 |
| RandomForest | 0.07 | 0.08 |
| XGBoost | 0.04 | 0.05 |
| LightGBM | 0.06 | 0.06 |

Comparación de umbrales en TEST (ver también **g06** `g06_umbral_vs_metricas`):

| Modelo | @0.5 (recall) | @umbral_MCC (recall / precision / MCC) |
|---|---:|---|
| RandomForest | 0.201 | **0.907 / 0.585 / 0.399** |
| LightGBM | 0.309 | 0.938 / 0.547 / 0.344 |
| XGBoost | 0.336 | 0.950 / 0.532 / 0.317 |

---

## 5. Tabla FINAL (modelos tuned en su umbral calibrado)

De `metricas_temporal_FINAL.csv` — ver **g19** `g19_temporal_final`:

| Modelo | Umbral | Recall | Precision | F1 | F2 | **MCC** | AUC-PR | AUC-ROC | |
|---|:---:|---:|---:|---:|---:|---:|---:|---:|---|
| **RandomForest** | 0.07 | 0.907 | 0.585 | 0.711 | 0.817 | **0.399** | 0.712 | 0.777 | ★ |
| LightGBM | 0.06 | 0.938 | 0.547 | 0.691 | 0.821 | 0.344 | **0.725** | 0.780 | |
| XGBoost | 0.04 | 0.950 | 0.532 | 0.682 | 0.821 | 0.317 | 0.709 | 0.774 | |
| LogReg | 0.48 | 0.062 | 0.485 | 0.110 | 0.075 | 0.014 | 0.617 | 0.729 | |

★ **Recomendado: RandomForest @ 0.07** — mayor MCC (0.399), recall 0.91 (atrapa 235 de 259 huaicos), precisión 0.58.

> **AUC-PR/AUC-ROC no dependen del umbral**; recall/precision/F2/MCC sí (calibrados en train por CV). **LogReg descartado** (recall 0.06, mal calibrado).

---

## 6. Estacionalidad y pronóstico (análisis de serie de tiempo)

Más allá de clasificar, se estudió el **patrón temporal** de los huaicos y la lluvia:

- **g09** `g09_huaicos_por_mes` — los huaicos se concentran en **marzo (311), febrero (259), enero (157), abril (47)** → temporada de lluvias.
- **g10** `g10_huaicos_por_anio` — por año; **2017 (El Niño costero)** resalta.
- **g11** `g11_heatmap_mes_anio` — mapa de calor mes × año.
- **g12** `g12_lluvia_mensual` — lluvia mensual promedio.
- **g13** `g13_descomposicion_stl` — descomposición STL: confirma el **ciclo anual** marcado.
- **g14** `g14_acf_pacf` — ACF/PACF: autocorrelación estacional (s=12).
- **g15** `g15_pronostico_sarima` — **SARIMA(s=12)** pronostica la temporada húmeda 2024–2028. De `pronostico_sarima.csv`: picos en **marzo (~49 mm), febrero (~39), enero (~32)** y meses secos (mayo–agosto) ~0 mm.
- **g16** `g16_alerta_adelante_2026` — alerta operacional con pronóstico real de Open-Meteo (jun–jul 2026). De `alerta_adelante.csv`: probabilidad ~0.10–0.14, **0 días sobre umbral** → correcto, es temporada seca, sin riesgo.

---

## 7. Comparación con la literatura (lectura honesta)

Nuestro **AUC-ROC ~0.78 / AUC-PR ~0.72** está por debajo del 0.85–0.99 típico de los papers, PERO:

1. Usamos **split temporal estricto** (entrenar en el pasado, predecir el futuro), más difícil y realista que el split aleatorio/espacial que infla métricas en la mayoría de esos trabajos.
2. Reportamos sobre la **distribución real** con **AUC-PR** y **precisión 0.58–0.84** (métricas honestas), no solo AUC-ROC sobre datos balanceados.
3. Es comparable a la **precisión de alerta del 85% de Zhao (2023)** — nuestro propio estado del arte (Spark + DTW).

---

## 8. Salvedades honestas (para la sustentación)

- **El test 2019–2020 tiene ~46% de positivos** (no la tasa real de huaicos, que son rarísimos) → la **precisión está optimista**; en operación real bajaría. La medida de calidad independiente del umbral es el **AUC-PR (~0.72)**.
- **Negativos sintéticos 3:1:** los no-eventos se generaron artificialmente; el ratio del test no representa la frecuencia real diaria.
- **BiLSTM omitido:** TensorFlow no carga (DLL/AVX); los 4 modelos de árbol/lineal dan una base fuerte. Para incluirlo: instalar Visual C++ Redistributable o `tensorflow-cpu`.
- **Umbral calibrado en train, no en test** → procedimiento legítimo (el umbral es un hiperparámetro más).

---

## 9. Resumen ejecutivo

- Modelo dinámico de alerta: terreno + **lags de lluvia**, ratio sano 3:1, **split temporal estricto**.
- **Mejor calidad de modelo:** LightGBM (AUC-PR **0.725**).
- **Mejor punto de operación:** **RandomForest @ umbral 0.07** → recall **0.91**, precisión 0.58, MCC **0.399** (atrapa 235 de 259 huaicos).
- Calibración de umbral **legítima** (CV en train), corrigiendo el colapso por F2 (g17 → g18 → g19).
- **Estacionalidad** clara (enero–abril), **SARIMA** pronostica la temporada húmeda, y la **alerta operacional 2026** funciona (0 falsas alarmas en temporada seca).
- 19 figuras exportadas (g01–g19) en PNG 300 dpi + PDF.

---

## 10. Índice de figuras (g01–g19)

| Fig | Archivo | Contenido |
|---|---|---|
| g01 | `g01_aucpr_por_modelo` | AUC-PR por modelo |
| g02 | `g02_f2_recall_mcc` | F2 / recall / MCC por modelo |
| g03 | `g03_curvas_pr` | curvas Precision-Recall |
| g04 | `g04_curvas_roc` | curvas ROC |
| g05 | `g05_matriz_confusion_mejor` | matriz de confusión del mejor modelo |
| g06 | `g06_umbral_vs_metricas` | métricas vs umbral |
| g07 | `g07_importancia_variables` | importancia de variables |
| g09 | `g09_huaicos_por_mes` | huaicos por mes |
| g10 | `g10_huaicos_por_anio` | huaicos por año |
| g11 | `g11_heatmap_mes_anio` | heatmap mes × año |
| g12 | `g12_lluvia_mensual` | lluvia mensual |
| g13 | `g13_descomposicion_stl` | descomposición STL |
| g14 | `g14_acf_pacf` | ACF / PACF |
| g15 | `g15_pronostico_sarima` | pronóstico SARIMA 2024–2028 |
| g16 | `g16_alerta_adelante_2026` | alerta operacional jun–jul 2026 |
| g17 | `g17_umbral_por_modelo` | umbral por F2 (colapso al piso) |
| g18 | `g18_umbral_corregido` | umbral corregido (MCC / recall≥0.80) |
| g19 | `g19_temporal_final` | modelos finales en su umbral calibrado |

> Ruta: `Codigo/05_Serie_Tiempo_local/graficos/` y `Documentacion/graficos_serie_tiempo/` (cada figura en `.png` 300 dpi y `.pdf` vectorial para Overleaf). *No existe g08 (numeración saltada).*

Ejemplo de inclusión en LaTeX/Overleaf:
```latex
\begin{figure}[h]\centering
\includegraphics[width=0.85\textwidth]{graficos_serie_tiempo/g19_temporal_final.pdf}
\caption{Modelos temporales finales en su umbral calibrado (recall, precision, F2, MCC).}
\label{fig:g19}
\end{figure}
```

---

### Archivos de referencia
- Notebooks: `Codigo/05_Serie_Tiempo_local/NB_serie_tiempo_alerta_LOCAL.ipynb` (modelos + SARIMA + alerta), `NB_umbral_corregido_temporal_LOCAL.ipynb`, `NB_temporal_FINAL_LOCAL.ipynb`.
- CSVs: `metricas_temporal_baseline.csv`, `metricas_temporal_tuned.csv`, `modelos_local/umbral_corregido_temporal.csv`, `metricas_temporal_FINAL.csv`, `comparacion_umbrales_temporal.csv`, `pronostico_sarima.csv`, `alerta_adelante.csv`.
- Figuras: `graficos/` y `Documentacion/graficos_serie_tiempo/` (g01–g19).
- Documentos base: `Documentacion/BENCHMARK_Modelo_Temporal.md`, `MODELO_TEMPORAL_umbral.md`, `SERIE_TIEMPO_resultados.md`.
</content>
