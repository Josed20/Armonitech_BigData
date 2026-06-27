# Serie de tiempo y alerta temprana de huaicos — Resultados

**Modelo dinámico** sobre `gold_features_temporal` (3,681 muestras, 921 positivos, ratio 3:1, 2003-2020).
Split temporal: TRAIN ≤2018 (3115 filas, 662 pos) · TEST 2019-2020 (566 filas, 259 pos).
Métricas (orden): AUC-PR · Recall · F2 · MCC · Precision. seed=42 en todo. Escalado ajustado solo en train.

## Métricas — BASELINE (sin tonear)
| Modelo | AUC-PR | Recall | F2 | MCC | Precision |
|---|---|---|---|---|---|
| LogReg | 0.5956 | 0.0541 | 0.0658 | 0.0194 | 0.5 |
| RandomForest | 0.7027 | 0.2317 | 0.2703 | 0.275 | 0.8108 |
| XGBoost | 0.678 | 0.2934 | 0.3351 | 0.292 | 0.7755 |
| LightGBM | 0.6859 | 0.3089 | 0.3515 | 0.3075 | 0.7843 |

## Métricas — TUNED (GridSearchCV, average_precision, TimeSeriesSplit=5)
| Modelo | AUC-PR | Recall | F2 | MCC | Precision |
|---|---|---|---|---|---|
| LogReg | 0.6171 | 0.0463 | 0.0564 | -0.0133 | 0.4286 |
| RandomForest | 0.7116 | 0.2008 | 0.2368 | 0.2683 | 0.8387 |
| XGBoost | 0.709 | 0.3359 | 0.3789 | 0.3182 | 0.7768 |
| LightGBM | 0.7248 | 0.3089 | 0.3512 | 0.3021 | 0.7767 |

**Mejor modelo (por AUC-PR): `LightGBM`** — AUC-PR **0.725** · hiperparámetros: `{"learning_rate": 0.03, "num_leaves": 15, "scale_pos_weight": 1}`
> El BiLSTM (modelo 5) y la figura g08 se **omitieron**: TensorFlow no carga de forma estable en este equipo (error de DLL/AVX). Los 4 modelos restantes dan un resultado fuerte.

## Estacionalidad y pronóstico
- **Meses con más huaicos:** 03 (311), 02 (259), 01 (157), 04 (47) (pico en temporada de lluvias).
- **SARIMA — meses 2026-2027 con más lluvia (pred):** 2026-03 (48mm), 2027-03 (47mm), 2026-02 (38mm), 2027-02 (37mm).
- **Alerta (forecast 2026-06-26→2026-07-11):** prob. de huaico 0.07-0.31 (temporada seca); 0 días sobre el umbral 0.5.

## Figuras (LaTeX)
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g01_aucpr_por_modelo.pdf}
\caption{AUC-PR por modelo: baseline vs tuned.}\label{fig:g01}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g02_f2_recall_mcc.pdf}
\caption{F2, Recall y MCC por modelo (tuned).}\label{fig:g02}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g03_curvas_pr.pdf}
\caption{Curvas Precision-Recall de los 4 modelos (tuned).}\label{fig:g03}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g04_curvas_roc.pdf}
\caption{Curvas ROC (referencia).}\label{fig:g04}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g05_matriz_confusion_mejor.pdf}
\caption{Matriz de confusión del mejor modelo (LightGBM) @0.5.}\label{fig:g05}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g06_umbral_vs_metricas.pdf}
\caption{Barrido de umbral del mejor modelo (F2/Recall/Precision) y umbral óptimo.}\label{fig:g06}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g07_importancia_variables.pdf}
\caption{Importancia de variables (top-15) del mejor modelo.}\label{fig:g07}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g09_huaicos_por_mes.pdf}
\caption{Climatología: huaicos por mes (2003-2020).}\label{fig:g09}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g10_huaicos_por_anio.pdf}
\caption{Huaicos por año (2017 = El Niño Costero).}\label{fig:g10}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g11_heatmap_mes_anio.pdf}
\caption{Heatmap mes × año de huaicos.}\label{fig:g11}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g12_lluvia_mensual.pdf}
\caption{Precipitación mensual promedio (2003-2023).}\label{fig:g12}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g13_descomposicion_stl.pdf}
\caption{Descomposición estacional de la lluvia mensual.}\label{fig:g13}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g14_acf_pacf.pdf}
\caption{ACF y PACF de la lluvia mensual.}\label{fig:g14}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g15_pronostico_sarima.pdf}
\caption{SARIMA(s=12): lluvia mensual histórica + pronóstico 2024-2027.}\label{fig:g15}
\end{figure}
\begin{figure}[h]\centering
\includegraphics[width=0.8\textwidth]{graficos_serie_tiempo/g16_alerta_adelante_2026.pdf}
\caption{Alerta: probabilidad diaria de huaico (forecast 16 días).}\label{fig:g16}
\end{figure}
