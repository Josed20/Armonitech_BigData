# Etapa 3 — Capa Gold (feature engineering + selección estadística)

**Proyecto:** Sistema de predicción de huaicos · Big Data Analytics, ESAN
**Esquema:** `proyectobigdata.gold_*` · **EDA:** `Resultado/gold_eda_*.csv`

---

## 1. Qué hace Gold

Silver dejó cada fuente limpia pero **en tablas separadas**. Gold hace dos cosas:

1. **Feature engineering:** cruza todas las fuentes para armar, por celda/evento, **un solo vector de variables** (la fila que come el modelo).
2. **Selección estadística (NB08):** evalúa cada variable contra el target `is_huaico` (Kruskal-Wallis, Chi², VIF, Spearman) para decidir cuáles aportan.

Salen **2 tablas**:

| Tabla Gold | Para qué modelo | Registros | Columnas | Balance de clases |
|---|---|---:|---:|---|
| `gold_features_susceptibility` | mapa estático (XGBoost) | 18,352 celdas | 15 | 538.8 : 1 (**34 positivos**) |
| `gold_features_temporal` | alerta temprana (LSTM) | 3,681 | 23 | 3.00 : 1 (**921 positivos**) |

---

## 2. El feature engineering, supuesto por supuesto

Cada paso lleva un **supuesto** detrás. Aquí están explícitos:

### Paso 1 — Agregar la grilla a 300 m
De 1.76M celdas (30 m) se pasó a ~18 mil celdas (300 m), promediando el terreno.
**Supuesto:** la susceptibilidad a huaico es relativamente homogénea dentro de 300 m (es un mapa regional, no parcela por parcela). **Por qué:** hace viable el cómputo en laptop y reduce el ruido.

### Paso 2 — Distancia a falla y a drenaje (`dist_falla_m`, `dist_drenaje_m`)
Para cada celda se calcula, **en UTM 18S (metros)**, la distancia a la **falla más cercana** y al **cauce más cercano** (join espacial punto→línea con `sjoin_nearest`).
**Supuesto:** el riesgo **decae con la distancia** — mientras más cerca de una quebrada/falla, más expuesto. **Por qué physical:** los huaicos bajan por cauces y las fallas debilitan el terreno.

### Paso 3 — Litología (`litologia`)
A cada celda se le asigna la litología del **polígono geológico que la contiene** (point-in-polygon).
**Supuesto:** el tipo de suelo del polígono aplica a toda la celda de 300 m. **Por qué:** suelos sueltos (coluviales) son mucho más susceptibles.

### Paso 4 — NDVI (`ndvi_promedio`)
A cada celda se le asigna el NDVI del **píxel MODIS más cercano**.
**Supuesto:** el píxel de 1 km representa la vegetación de la celda. **Por qué:** la vegetación sujeta el suelo.

### Paso 5 — Aspecto → seno y coseno (`aspecto_sin`, `aspecto_cos`)
El aspecto (0–360°) se parte en `sin(aspecto)` y `cos(aspecto)`.
**Supuesto:** el ángulo es **circular** (1° y 359° son casi iguales); un modelo no lo entiende como número crudo, pero sí como par seno/coseno. **Por qué:** evita que el modelo crea que "360 es lejísimos de 0".

### Paso 6 — Target `is_huaico` (sin leakage)
Una celda es **1** si **contiene un evento real** de huaico (coordenadas reales de SINPAD), **0** si no.
**Supuesto crítico:** la ocurrencia pasada marca la celda como susceptible. **Lo que NO se hizo (y antes sí, era el bug):** usar el *conteo* de eventos de la celda como variable predictora. Eso sería **leakage** — el modelo "adivinaría" el target con su propia respuesta. Aquí esas variables (`num_eventos_historicos`, `recurrencia_anual`) **quedaron fuera del set de entrenamiento**.

### Paso 7 — Negativos y lags de lluvia (tabla temporal)
Para `gold_features_temporal`: los **positivos** son eventos con su fecha real; los **negativos** son las mismas ubicaciones en **fechas sin evento** (ratio 3:1). A cada fila se le agregan los **lags de precipitación** `precip_3h / 24h / 72h` (sumas móviles sobre el clima horario) + temperatura, humedad, viento.
**Supuesto:** la lluvia **acumulada** en las horas previas (no la instantánea) es la que dispara el huaico. **Por qué:** el suelo se satura progresivamente.

---

## 3. Evaluación estadística — los números reales

### 3.1 Kruskal-Wallis (variables continuas vs `is_huaico`)
Se usó Kruskal-Wallis (no ANOVA) porque las variables son **asimétricas** y no normales. Mide si la mediana de la variable difiere entre celdas con y sin huaico. Ordenado por significancia:

| Variable | H | p-value | Cohen d | ¿Significativa? | Efecto |
|---|---:|---:|---:|:--:|---|
| `dist_drenaje_m` | 23.12 | **0.0000015** | −0.60 | ✅ sí | medio |
| `twi` | 19.60 | **0.0000096** | 0.79 | ✅ sí | medio |
| `pendiente_grados` | 17.71 | **0.000026** | −0.78 | ✅ sí | medio |
| `tri` | 16.44 | **0.000050** | −0.73 | ✅ sí | medio |
| `ndvi_promedio` | 12.21 | **0.00048** | 0.58 | ✅ sí | medio |
| `dist_falla_m` | 5.37 | **0.0205** | −0.41 | ✅ sí | pequeño |
| `elevacion_m` | 0.90 | 0.343 | −0.21 | ❌ no | — |
| `aspecto_sin` | 1.61 | 0.205 | 0.24 | ❌ no | — |
| `curvatura_perfil` | 1.01 | 0.315 | −0.20 | ❌ no | — |
| `aspecto_cos` | 0.03 | 0.866 | −0.02 | ❌ no | — |
| `curvatura_plan` | 0.01 | 0.926 | −0.05 | ❌ no | — |

**Lectura:** **6 variables significativas** (p<0.05): distancia a drenaje, TWI, pendiente, TRI, NDVI, distancia a falla. Las **5 restantes** (elevación, aspecto, curvaturas) **no discriminan** el huaico por sí solas.

> Matiz honesto: el tamaño de efecto ε² es ~0.001 (casi nulo) porque hay solo **34 celdas positivas** entre 18 mil → explican muy poca varianza total, aunque su mediana sí difiera (Cohen d medio). Con tan pocos positivos, estas conclusiones son **preliminares**.

### 3.2 Chi-cuadrado (variable categórica `litologia`)

| Variable | chi² | p-value | dof | Aviso |
|---|---:|---:|---:|---|
| `litologia` | 114.36 | **7.6e-15** | 21 | ⚠️ 22 de 44 celdas esperadas <5 |

**Lectura:** la litología está **fuertemente asociada** al huaico (p ínfimo), PERO el test es **frágil**: hay demasiadas categorías con muy pocos casos (celdas esperadas <5 violan el supuesto del Chi²). Conviene **agrupar litologías raras** antes de confiar plenamente en el p-value.

### 3.3 VIF — multicolinealidad

| Variable | VIF | Estado |
|---|---:|---|
| `pendiente_grados` | 121.6 | 🔴 ALTO |
| `tri` | 71.8 | 🔴 ALTO |
| `twi` | 17.2 | 🔴 ALTO |
| `ndvi_promedio` | 2.46 | ✅ ok |
| `elevacion_m` | 2.35 | ✅ ok |
| `curvatura_perfil` | 2.23 | ✅ ok |
| `curvatura_plan` | 2.16 | ✅ ok |
| `dist_drenaje_m` | 1.14 | ✅ ok |
| `dist_falla_m` | 1.09 | ✅ ok |
| `aspecto_cos` | 1.08 | ✅ ok |
| `aspecto_sin` | 1.04 | ✅ ok |

**Lectura clave:** `pendiente_grados`, `tri` y `twi` están **casi perfectamente correlacionadas** entre sí (Spearman: pendiente↔tri = **0.997**, pendiente↔twi = **−0.997**, tri↔twi = **−0.989**). Tiene sentido: TRI es rugosidad (≈pendiente) y TWI = `ln(área/tan(pendiente))` depende directo de la pendiente. **Son la misma información** → para un modelo lineal hay que **quedarse con UNA**. (XGBoost lo tolera, pero es redundante.)

### 3.4 Spearman — otros hallazgos
- `elevacion_m` ↔ `ndvi_promedio` = **0.80** (a más altura, más verde aquí) → algo redundantes.
- `curvatura_plan` ↔ `curvatura_perfil` = **−0.77**.
- Correlación de cada variable con `is_huaico` es **casi 0** (máx ~0.03): es normal, porque con 34 positivos en 18 mil, una correlación monótona no capta la señal (Kruskal sí la capta comparando medianas).

---

## 4. ¿Con qué conjunto de variables nos quedamos?

Cruzando significancia (Kruskal/Chi²) con redundancia (VIF/Spearman):

**Se quedan (aportan y no son redundantes):**

| Variable | Razón | p-value |
|---|---|---|
| `pendiente_grados` | representante del grupo pendiente/tri/twi (el más físico) | 0.000026 |
| `dist_drenaje_m` | la más significativa; riesgo por cercanía a quebrada | 0.0000015 |
| `dist_falla_m` | inestabilidad tectónica | 0.0205 |
| `ndvi_promedio` | vegetación que sujeta el suelo | 0.00048 |
| `litologia` | tipo de suelo (categórica, con cautela) | 7.6e-15 |

**Se descartan / quedan en banca:**
- `tri` y `twi` → **redundantes** con `pendiente_grados` (VIF >10, r≈0.99). Se mantiene solo pendiente.
- `elevacion_m`, `aspecto_sin`, `aspecto_cos`, `curvatura_plan`, `curvatura_perfil` → **no significativas** (p>0.05). Para un modelo parsimonioso, fuera; en XGBoost se pueden dejar con bajo peso, pero no aportan señal clara.

**Set final recomendado (estático):** `pendiente_grados`, `dist_drenaje_m`, `dist_falla_m`, `ndvi_promedio`, `litologia` — **5 variables, una por factor físico**: qué tan empinado, qué tan cerca de quebrada, qué tan cerca de falla, cuánta vegetación, qué suelo.

---

## 5. Particiones (para que el modelado sea válido)

### Split temporal (tabla temporal) — con positivos en cada partición ✅
| Partición | n | positivos |
|---|---:|---:|
| train 2003–2016 | 2,361 | 208 |
| val 2017–2019 | 1,042 | 617 |
| test 2020 | 278 | 96 |

Cada partición tiene positivos (antes el bug ponía test en 2024+ → 0 positivos). El pico de val (617) es 2017 = El Niño Costero.

### Bloques espaciales (tabla estática)
`gold_eda_bloques_espaciales.csv` tiene 18,352 filas con un `bloque` construido desde `latitude/longitude` reales (ej. `168_4338`) → la validación cruzada es **espacial real**, NO aleatoria.

---

## 6. Supuestos y limitaciones críticas (para la sustentación)

1. **Solo 34 celdas positivas** en el mapa estático (538:1). Es muy poco para una selección de variables robusta → los p-values son **significativos pero de baja potencia**; trátalos como preliminares.
2. **Chi² de litología frágil** (categorías con <5 casos) → agrupar litologías antes de citar el p-value.
3. **Multicolinealidad fuerte** pendiente/tri/twi → quedarse con una.
4. **NDVI a 1 km** sobre celdas de 300 m: la vegetación es algo gruesa.
5. **GPM no entra** al entrenamiento (la lluvia sale de Open-Meteo, real 2003–2023).

---

## 7. Resumen

- Gold cruza las fuentes y arma **2 tablas de features**: estática (18,352 celdas) y temporal (3,681 filas), **sin leakage**.
- La selección estadística es **real y calculada** (no inventada como en la versión original): 6 continuas significativas + litología, con multicolinealidad detectada.
- **Set final:** `pendiente_grados`, `dist_drenaje_m`, `dist_falla_m`, `ndvi_promedio`, `litologia`.
- Limitación principal: **pocos positivos** → conclusiones preliminares; el valor está en el pipeline correcto y reproducible.
