# Reporte — Capa GOLD en LOCAL

**Proyecto:** Predicción de huaicos (ESAN) · medallion Bronze → Silver → **Gold** → Modelos
**Fecha:** 25 jun 2026 · **Kernel:** Python 3.11 (BigData Bronze) · **Carpeta:** `Codigo/03_Gold_local/`
**Tablas:** `proyectobigdata.gold_*` · **CSVs EDA:** `Resultado/gold_eda_*.csv`

> 2 tablas Gold construidas con contrato canónico, **sin leakage**, distancias en **metros (UTM 18S)**, joins espaciales (no float), y EDA con estadísticos **calculados** (no narrados).

---

## 1. Diagnóstico (Fase A) — bugs confirmados en NB07/NB08 originales

| # | Bug | Evidencia | Corregido |
|---|---|---|---|
| a | **Silent-drop** de features | `[c for c in columnas_susceptibilidad if c in df.columns]` | ✅ select explícito + assert |
| b | **Distancias en grados / ×111320** | `ST_Distance(...)*111320` + haversine; sin UTM; `crossJoin` de 1.76M | ✅ EPSG:32718 + `sjoin_nearest` (metros) |
| c | **Joins por igualdad de float** | eventos/NDVI/litología `on=["latitude","longitude"]` exacto → casi todo nulo | ✅ vecino más cercano / point-in-polygon / contención |
| d | **Target leakage (grave)** | `is_huaico = num_eventos_historicos>0` **y** esos conteos como features | ✅ target por contención de eventos reales; conteos **excluidos** |
| e | **CV no espacial** | NB08 usaba `train_test_split` aleatorio | ✅ bloques espaciales ~2km + split temporal |
| f | **EDA sin efecto/CSV** | f_oneway/chi2/VIF se calculaban pero sin tamaño de efecto ni CSV; ANOVA en vez de Kruskal | ✅ Kruskal + eta²/Cohen + CSV |

**Choques de nombres** (NB07 usaba nombres viejos): `datetime`→`datetime_hora`, `temperature`→`temperature_2m`, `humidity`→`relative_humidity_2m`, `precipitation`(gpm)→`precipitacion_mm`, `ndvi`→`ndvi_promedio`. Corregidos con rename explícito.

---

## 2. Decisiones aplicadas (Fase B)

1. **NDVI por píxel:** se reprocesó `silver_ndvi` leyendo 138 escenas MODIS (1 corrupta saltada) → **2,419 píxeles** (1km). Gold asigna a cada celda el píxel NDVI más cercano.
2. **Grilla 300m:** el DEM de 1.76M celdas (30m) se agregó a **18,352 celdas de 300m** (promedio de terreno) antes de los joins espaciales.
3. **Target estático** desde `bronze_sinpad_georef` (coords REALES, filtro HUAYCO/DESLIZAMIENTO/DERRUMBE en bbox Lima Este) por **contención** en la celda de 300m — NO centroides distritales.

---

## 3. Tablas Gold

### `gold_features_susceptibility` (estático, XGBoost) — **18,352 filas, 15 cols**
`latitude, longitude, elevacion_m, pendiente_grados, aspecto_sin, aspecto_cos, curvatura_plan, curvatura_perfil, tri, twi, dist_drenaje_m, dist_falla_m, litologia, ndvi_promedio, is_huaico`
- **Ratio clases:** 18,318 neg : **34 pos** = **538.8 : 1** (usar `scale_pos_weight≈539` en XGBoost).
- **dist_drenaje_m:** 0.2–12,012 m · **dist_falla_m:** 0.06–17,121 m (metros reales UTM 18S).
- **litología:** 22 tipos (point-in-polygon, 0 nulos). **NDVI:** vecino más cercano.
- **% nulos:** 0% en claves; 0.38% en pendiente/aspecto/tri/twi (bordes del DEM — XGBoost maneja NaN).
- ✅ **SIN features de leakage** (`num_eventos_historicos/recurrencia_anual/anios_con_evento` excluidos).

### `gold_features_temporal` (dinámico, alerta) — **3,681 filas, 23 cols**
`latitude, longitude, fecha, [12 features estáticas], precip_instantanea, precip_3h, precip_24h, precip_72h, temperatura, humedad, viento, label`
- **Positivos:** 921 (eventos INDECI `silver_sinpad_events`, fecha día-a-día 2003–2020).
- **Negativos:** 2,760 (mismas ubicaciones, fechas sin evento) → **ratio 3.00 : 1**.
- **Lags precip:** ventanas móviles **3h/24h/72h** (window functions sobre `silver_weather_hourly` por estación), no agregación diaria.
- **% nulos clave:** 0%.

---

## 4. EDA — resultados REALES (CSV en `Resultado/`)

**Kruskal-Wallis vs `is_huaico`** (`gold_eda_kruskal.csv`) — top por tamaño de efecto:

| feature | H | p-value | Cohen d | efecto | signif. |
|---|---:|---:|---:|---|:--:|
| dist_drenaje_m | 23.12 | 2.0e-6 | −0.60 | medio | sí |
| twi | 19.60 | 1.0e-5 | 0.79 | medio | sí |
| pendiente_grados | 17.71 | 2.6e-5 | −0.78 | medio | sí |
| tri | 16.44 | 5.0e-5 | −0.73 | medio | sí |
| ndvi_promedio | 12.21 | 4.8e-4 | 0.58 | medio | sí |
| dist_falla_m | 5.37 | 0.020 | −0.41 | pequeño | sí |
| elevacion_m / aspecto / curvaturas | — | >0.05 | trivial–pequeño | — | no |

- **Chi² litología** (`gold_eda_chi2.csv`): χ²=114.4, p=7.6e-15, dof=21 — ⚠️ **22/44 celdas esperadas <5** (poco fiable por solo 34 positivos; anotado en el CSV).
- **VIF** (`gold_eda_vif.csv`): `pendiente_grados`=121.6, `tri`=71.8, `twi`=17.2 → **ALTO** (rugosidad colineal; considerar dejar 1 de las 3). Resto <2.5.
- **Spearman** (`gold_eda_spearman.csv`): correlaciones con el target débiles (~0.03), esperado con desbalance 538:1.

> **Tamaño de efecto reportado** (Cohen d) además del p-valor: con N grande casi todo sale significativo, pero el efecto separa lo relevante (dist_drenaje, twi, pendiente, tri, ndvi).

---

## 5. Validación (para que el modelado no se rompa)

- **Bloques espaciales ~2km** (`gold_eda_bloques_espaciales.csv`): 464 bloques desde `latitude/longitude` REALES, 27 con positivos. **Assert de determinismo pasó** → NO aleatorio (`np.random`).
- **Split temporal** (`gold_eda_split_temporal.csv`), tabla temporal:

| partición | n | positivos |
|---|---:|---:|
| train 2003–2016 | 2,361 | **208** |
| val 2017–2019 | 1,042 | **617** |
| test 2020 | 278 | **96** |

  **Cada partición tiene positivos** (assert pasó). Nada de `train_test_split` aleatorio ni test en 2024+.

---

## 6. Confirmaciones solicitadas

1. ✅ **Ningún feature de leakage** entró al set de entrenamiento (excluidos `num_eventos_historicos/recurrencia_anual/anios_con_evento`; target por contención, no por conteo).
2. ✅ **`dist_*` en metros (UTM 18S)** y joins espaciales **sin nulos masivos** (0% en claves).
3. ✅ **Bloques de CV espaciales** (deterministas de coords), **no aleatorios**.
4. ✅ **Cada split temporal con positivos**.
5. ✅ **Ratio real** documentado: susceptibilidad 538:1 (→ `scale_pos_weight`), temporal 3:1.

---

## 7. A tener en cuenta para Modelos (NB09/NB10)
- **Susceptibilidad:** 34 positivos es pocos → usar `scale_pos_weight≈539`, CV por **bloques espaciales** (no aleatoria), métrica PR-AUC (no accuracy).
- **VIF alto** en pendiente/tri/twi → elegir 1–2; XGBoost tolera colinealidad pero ayuda a interpretar.
- **Temporal/LSTM:** escalar features SOLO con train; `log1p` a precipitación (asimétrica); guardar el scaler.
- **`silver_ndvi`/`gold` NDVI:** 1 escena corrupta (`doy2021177`) saltada (138/139); re-descargable si se quiere completar.

---

## 8. Cómo re-ejecutar
VS Code (kernel **Python 3.11 (BigData Bronze)**), en orden: `NB07_gold_feature_engineering_LOCAL.ipynb` → `NB08_gold_eda_features_LOCAL.ipynb`. No correr dos notebooks Spark a la vez.
