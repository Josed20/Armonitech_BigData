# Capítulo 3 — Capa Gold (features, pruebas estadísticas y preparación de los modelos)

**Proyecto:** Sistema de alerta temprana de huaicos · Lima Este, Perú
**Curso:** Big Data Analytics · ESAN
**Arquitectura:** Medallion (Bronze → Silver → **Gold** → Modelos) · **100% local** (PySpark 3.5.1 + Delta Lake 3.2.0)
**Esquema de tablas:** `proyectobigdata.gold_*`

> Todos los p-values, VIF, correlaciones y listas de features se extrajeron **del código real (`NB07`, `NB08`)** y de los CSV en `Resultado/gold_eda_*.csv`. Nada inventado.

---

## 1. Qué hace Gold

Gold es donde **se cruzan las fuentes** (cosa que Silver no hacía) y nace el **vector de features por celda**, listo para los modelos. Hace cuatro cosas:

1. **Construye una grilla** de 300 m sobre Lima Este y promedia el terreno del DEM (30 m → 300 m).
2. **Cruza espacialmente** cada celda con drenaje, fallas, litología y NDVI (joins en UTM 18S, en metros).
3. **Crea el target sin fuga de información** (*leakage*).
4. **Analiza estadísticamente** las features (Kruskal-Wallis, Chi², VIF, Spearman) y prepara los **dos splits** (espacial y temporal).

Resultan **dos tablas Gold**, una por modelo:

- **`gold_features_susceptibility`** → modelo **estático** (DÓNDE). Target `is_huaico`.
- **`gold_features_temporal`** → modelo **dinámico** (CUÁNDO). Target `label`.

---

## 2. Construcción de features (NB07)

### 2.1 Grilla y agregación del terreno
El DEM de 30 m se agrega a una **grilla de 300 m** promediando las variables de terreno. El **aspecto** se promedia por sus **componentes circulares** (`aspecto_sin`, `aspecto_cos`) ANTES de promediar — promediar grados directamente (359° y 1°) daría un error; con seno/coseno se promedia bien la dirección.

### 2.2 Cruces espaciales (en UTM 18S, metros)
| Feature | Método de cruce |
|---|---|
| `dist_drenaje_m` | `sjoin_nearest` celda ↔ red de drenaje (distancia en metros) |
| `dist_falla_m` | `sjoin_nearest` celda ↔ fallas geológicas (metros) |
| `litologia` | *point-in-polygon* (`within`); si cae fuera, vecino más cercano |
| `ndvi_promedio` | píxel MODIS más cercano (UTM) |

### 2.3 El target SIN leakage (la corrección clave)
El `is_huaico` se construye marcando con **1** la celda de 300 m que **contiene un evento real** de SINPAD, y 0 el resto. **No** se derivan conteos de eventos para luego usarlos como features (eso era el *target leakage* del código original: el modelo "veía la respuesta"). El contrato final **excluye explícitamente** cualquier conteo de eventos.

```
CONTRATO gold_features_susceptibility =
[latitude, longitude, elevacion_m, pendiente_grados, aspecto_sin, aspecto_cos,
 curvatura_plan, curvatura_perfil, tri, twi, dist_drenaje_m, dist_falla_m,
 litologia, ndvi_promedio, is_huaico]
```

### 2.4 Cómo y dónde nace el target de cada modelo (DATO CLAVE)

Aclaración importante: **ambos targets se crean en la fase GOLD (NB07), NO en Silver.** En Silver existe un `is_huaico` preliminar **a nivel de evento** (`silver_sinpad_events`), pero ahí casi todo es 1 (son las emergencias ya filtradas) → **no sirve como target de modelo** porque no tiene negativos reales. El target verdadero se construye en Gold.

**Target de CLASIFICACIÓN → `is_huaico`** (Gold, NB07a, `gold_features_susceptibility`)
- **Unidad:** celda de la grilla de 300 m.
- **Definición:** `is_huaico = 1` si la celda **contiene un evento real** de huaico; `0` en el resto (negativos **reales**).
- **Fuentes:** **SINPAD georreferenciado** (la ubicación lat/lon de cada huaico) + **DEM** (define la grilla de 300 m donde se hace la contención).
- **Criterio de "huaico":** la variable `emergencia` filtrada en Silver con `HUAYCO|DESLIZAMIENTO|DERRUMBE`.
- **Sin leakage:** se construye por **contención espacial**, no por conteos de eventos usados como feature.

**Target TEMPORAL → `label`** (Gold, NB07b, `gold_features_temporal`)
- **Unidad:** ubicación × fecha (día).
- **Definición:** `label = 1` en lugar+fecha **con** evento; `label = 0` en las **mismas ubicaciones** en fechas **sin** evento, a razón de **3 negativos por positivo (3:1)**, excluyendo colisiones.
- **Fuentes:** **INDECI** (emergencias con **fecha** día-a-día) para los positivos; los **negativos se generan sintéticamente** (mismas ubicaciones, fechas aleatorias sin evento).

| | Clasificación (DÓNDE) | Temporal (CUÁNDO) |
|---|---|---|
| **Target** | `is_huaico` (0/1) | `label` (0/1) |
| **Fase donde nace** | Gold · NB07a | Gold · NB07b |
| **Unidad** | celda de 300 m | ubicación × fecha (día) |
| **Positivos** | celda contiene evento real | fecha+lugar con evento (INDECI) |
| **Negativos** | celdas sin evento (reales) | fechas sin evento (sintéticas 3:1) |
| **Fuentes** | SINPAD (ubicación) + DEM (grilla) | INDECI (fecha+lugar) |
| **Criterio "huaico"** | `emergencia` ∈ {HUAYCO, DESLIZAMIENTO, DERRUMBE} | igual |

> En Silver el `is_huaico` es a nivel de evento (preliminar); en Gold se **redefine** como el target real con negativos. Es el paso donde el dato pasa de "lista de eventos" a "problema de clasificación".

### 2.5 La tabla temporal y sus negativos
- **Positivos:** eventos INDECI con fecha día-a-día (`label = 1`).
- **Negativos:** las **mismas ubicaciones** en **fechas sin evento**, a razón de **3 negativos por positivo** (ratio **3:1**), excluyendo colisiones (misma ubicación + fecha que un positivo).
- A cada fila se le pegan las **12 features estáticas** (de la celda más cercana) + los **lags de lluvia**.

```
Features de clima (temporal) = precip_instantanea, precip_3h, precip_24h, precip_72h,
                               temperatura, humedad, viento
```

Los lags 3h/24h/72h se calculan con *window functions* sobre la estación de clima más cercana a cada ubicación.

---

## 3. Análisis estadístico (NB08) — prueba por prueba

El EDA corre **4 pruebas** sobre `gold_features_susceptibility`, en este orden, y guarda cada una en CSV. **Importante:** cada prueba tiene un propósito distinto y se aplica al tipo de variable correcto.

### 3.1 Kruskal-Wallis + tamaño de efecto — variables CONTINUAS vs `is_huaico`
**Para qué:** comparar si la distribución de cada variable continua **difiere** entre celdas con huaico (1) y sin huaico (0). Se usa Kruskal (no t-test/ANOVA paramétrico) porque las variables **no son normales**. Se acompaña de **ε²** (epsilon²) y **Cohen's d** para medir el **tamaño** del efecto, no solo la significancia.

Resultados reales (ordenados por significancia), de `gold_eda_kruskal.csv`:

| Feature | H | p-value | Cohen's d | ¿Significativa (p<0.05)? | Efecto |
|---|---:|---:|---:|:---:|---|
| `dist_drenaje_m` | 23.12 | 1.5×10⁻⁶ | −0.598 | **SÍ** | medio |
| `twi` | 19.60 | 9.6×10⁻⁶ | 0.792 | **SÍ** | medio |
| `pendiente_grados` | 17.71 | 2.6×10⁻⁵ | −0.782 | **SÍ** | medio |
| `tri` | 16.44 | 5.0×10⁻⁵ | −0.734 | **SÍ** | medio |
| `ndvi_promedio` | 12.21 | 4.8×10⁻⁴ | 0.581 | **SÍ** | medio |
| `dist_falla_m` | 5.37 | 0.0205 | −0.411 | **SÍ** | pequeño |
| `elevacion_m` | 0.90 | 0.343 | −0.206 | NO | — |
| `aspecto_sin` | 1.61 | 0.205 | 0.242 | NO | — |
| `curvatura_perfil` | 1.01 | 0.315 | −0.205 | NO | — |
| `aspecto_cos` | 0.028 | 0.866 | −0.020 | NO | trivial |
| `curvatura_plan` | 0.009 | 0.926 | −0.048 | NO | trivial |

**Lectura:** **6 variables continuas tienen señal** (las más fuertes: distancia al drenaje, TWI, pendiente, TRI). **5 no son significativas** individualmente: `elevacion_m`, `aspecto_sin`, `aspecto_cos`, `curvatura_perfil`, `curvatura_plan`. El signo de Cohen's d dice la dirección: `dist_drenaje_m` negativo = **más cerca del drenaje → más huaico** (tiene sentido físico); `twi` positivo = **más humedad acumulada → más huaico**.

### 3.2 Chi² — variable CATEGÓRICA (`litologia`) vs `is_huaico`
**Para qué:** la Chi² es la prueba correcta para **categórica vs categórica** (Kruskal no aplica a litología). Mide si la proporción de huaicos **depende del tipo de roca/suelo**.

De `gold_eda_chi2.csv`:

| Variable | Chi² | p-value | gl | Nota |
|---|---:|---:|---:|---|
| `litologia` | 114.36 | 7.6×10⁻¹⁵ | 21 | **cuidado: 22 de 44 celdas esperadas <5** |

**Lectura:** la litología es **altamente significativa** (p≈0), o sea **sí discrimina** dónde ocurren huaicos. **Salvedad honesta:** la mitad de las celdas de la tabla de contingencia tienen frecuencia esperada <5, lo que **debilita el supuesto** de la Chi² — el p-value hay que tomarlo con pinzas (pocas muestras por categoría). Aun así, la litología se conserva por su sentido geológico.

### 3.3 VIF — multicolinealidad entre variables continuas
**Para qué:** detectar variables **redundantes** (que se explican entre sí). Regla: **VIF > 10 = multicolinealidad alta**.

De `gold_eda_vif.csv`:

| Feature | VIF | Estado |
|---|---:|---|
| `pendiente_grados` | **121.6** | ALTO (>10) |
| `tri` | **71.8** | ALTO (>10) |
| `twi` | **17.2** | ALTO (>10) |
| `ndvi_promedio` | 2.46 | ok |
| `elevacion_m` | 2.35 | ok |
| `curvatura_perfil` | 2.23 | ok |
| `curvatura_plan` | 2.16 | ok |
| `dist_drenaje_m` | 1.14 | ok |
| `dist_falla_m` | 1.09 | ok |
| `aspecto_cos` | 1.08 | ok |
| `aspecto_sin` | 1.04 | ok |

**Lectura:** `pendiente_grados`, `tri` y `twi` están **fuertemente correlacionadas entre sí** (las tres miden, en el fondo, "qué tan empinado/rugoso es el terreno"). Aportan **información casi duplicada**.

### 3.4 Spearman — matriz de correlación (monotónica)
**Para qué:** confirmar visualmente qué pares están correlacionados (complementa al VIF) y ver la correlación de cada feature con el target. De `gold_eda_spearman.csv`, los pares fuertes:

| Par | ρ (Spearman) | Interpretación |
|---|---:|---|
| `pendiente_grados` ↔ `tri` | **0.997** | casi idénticas |
| `pendiente_grados` ↔ `twi` | **−0.997** | casi idénticas (signo opuesto) |
| `tri` ↔ `twi` | **−0.989** | casi idénticas |
| `elevacion_m` ↔ `ndvi_promedio` | 0.800 | alta |
| `curvatura_plan` ↔ `curvatura_perfil` | −0.774 | media-alta |

Y la correlación de cada feature con el target `is_huaico` es **muy débil en todas** (|ρ| < 0.035). **Esto es clave:** ninguna variable predice el huaico **por sí sola** linealmente → **hace falta un modelo multivariado** (árboles) que combine varias. Justifica usar GBT/RF/XGBoost en vez de una regla simple.

---

## 4. La decisión de selección (y por qué se conservaron las features)

Las pruebas dejan una **tensión**: Kruskal dice que `pendiente`, `twi`, `tri` tienen señal, pero VIF+Spearman dicen que son **redundantes** (ρ≈0.99). ¿Se eliminaron?

**Decisión tomada:** los modelos finales son **basados en árboles** (GBT, RandomForest, XGBoost, LightGBM), que **son robustos a la multicolinealidad** (no se rompen si dos features están correlacionadas; simplemente reparten la importancia). Por eso **se conservaron las 11 continuas + litología** en el contrato, y el EDA quedó como **diagnóstico/justificación**, no como filtro duro.

**Qué se haría con un modelo lineal** (para la sustentación): si se usara Regresión Logística como modelo principal, por VIF se **eliminarían `tri` y `twi`** y se **conservaría `pendiente_grados`** (las tres son intercambiables, ρ≈0.99); y se podrían quitar las no significativas (`aspecto_sin/cos`, curvaturas, `elevacion_m`). Como el modelo ganador es de árbol, no fue necesario.

> Resumen honesto: **el EDA se calculó y se reporta** (CSV reproducibles), e **identifica** las features con señal (distancia al drenaje, TWI, pendiente, TRI, NDVI, litología) y las redundantes (pendiente≈tri≈twi). Las features **no se podaron** en el modelo final porque los árboles lo toleran.

---

## 5. Qué variables fueron a cada modelo

### 5.1 Modelo de CLASIFICACIÓN (estático — DÓNDE)
Tabla `gold_features_susceptibility`. **11 numéricas + 1 categórica** → target `is_huaico`:

```
Numéricas: pendiente_grados, dist_drenaje_m, dist_falla_m, ndvi_promedio, twi, tri,
           elevacion_m, aspecto_sin, aspecto_cos, curvatura_plan, curvatura_perfil
Categórica: litologia  (StringIndexer → OneHotEncoder)
```
Las de mayor señal según Kruskal: **dist_drenaje_m, twi, pendiente_grados, tri, ndvi_promedio** + **litologia** (Chi²).

### 5.2 Modelo TEMPORAL (dinámico — CUÁNDO)
Tabla `gold_features_temporal`. **12 estáticas (terreno) + 7 de clima** → target `label`:

```
Estáticas (12): elevacion_m, pendiente_grados, aspecto_sin, aspecto_cos, curvatura_plan,
                curvatura_perfil, tri, twi, dist_drenaje_m, dist_falla_m, litologia, ndvi_promedio
Clima (7):      precip_instantanea, precip_3h, precip_24h, precip_72h, temperatura, humedad, viento
```
La diferencia que hace fuerte al temporal son los **lags de lluvia** (3h/24h/72h): son los que aportan el "cuándo".

**Diferencia entre ambos modelos:** el estático usa **solo terreno** (mapa fijo de susceptibilidad); el temporal **añade la lluvia** y por eso responde "cuándo" además de "dónde".

---

## 6. Los dos splits preparados en Gold

### 6.1 Bloques espaciales (~2 km) — para el modelo estático
Se asignan **bloques deterministas de ~2 km** a cada celda (`gold_eda_bloques_espaciales.csv`, 18,352 celdas). Sirven para una **validación cruzada espacial** honesta: que celdas vecinas (autocorrelacionadas) no queden a la vez en train y test, lo que inflaría las métricas. (Corrige el bug original donde la "CV espacial" caía a bloques aleatorios.)

### 6.2 Split temporal — para el modelo dinámico
De `gold_eda_split_temporal.csv`, el EDA propuso un split de **3 vías**:

| Partición | n | positivos |
|---|---:|---:|
| train 2003–2016 | 2,361 | 208 |
| val 2017–2019 | 1,042 | 617 |
| test 2020 | 278 | 96 |

> **Nota honesta (importante):** este split de 3 vías es el que **propuso el EDA**. El modelo temporal **final** terminó usando un split de **2 vías** (train ≤2018 / test 2019–2020, con 662 y 259 positivos) para tener más positivos en cada partición. Ambos son válidos; conviene aclararlo si te preguntan por qué los números no calzan exactamente.

---

## 7. Salvedades honestas (para la sustentación)

- **Chi² de litología con celdas esperadas <5** (22 de 44): el p-value casi-cero hay que matizarlo; el supuesto de la prueba está debilitado por pocas muestras por categoría.
- **Correlación lineal con el target ≈ 0** para todas las features: por eso se usan modelos **multivariados de árbol**, no reglas univariadas.
- **El EDA no podó features**: documenta señal y redundancia, pero el modelo final (árboles) las conservó todas.
- **Dos splits temporales distintos** (EDA de 3 vías vs modelo de 2 vías): aclarado en §6.2.
- **Multicolinealidad pendiente≈tri≈twi (ρ≈0.99)**: redundancia real; relevante solo si se usara un modelo lineal.

---

## 8. Resumen ejecutivo

- Gold **cruza las fuentes** y arma dos tablas: `gold_features_susceptibility` (estática, target `is_huaico`) y `gold_features_temporal` (dinámica, target `label`).
- Se eliminó el **target leakage** (el `is_huaico` viene de contención de eventos reales, no de conteos usados como feature).
- **4 pruebas estadísticas** (orden: Kruskal-Wallis → Chi² → VIF → Spearman), todas reproducibles en `Resultado/gold_eda_*.csv`:
  - **6 continuas significativas** (lidera `dist_drenaje_m`, p=1.5×10⁻⁶); **5 no significativas**.
  - **Litología significativa** por Chi² (con salvedad de celdas esperadas <5).
  - **Multicolinealidad alta** en pendiente/tri/twi (VIF 121/72/17; Spearman ρ≈0.99).
- **Features por modelo:** clasificación = 11 numéricas + litología; temporal = 12 estáticas + 7 de clima (lags de lluvia).
- Splits preparados: **bloques espaciales ~2 km** (estático) y **split temporal** (dinámico).

---

### Archivos de referencia
- Notebooks: `Codigo/03_Gold_local/NB07_gold_feature_engineering_LOCAL.ipynb`, `NB08_gold_eda_features_LOCAL.ipynb`.
- Resultados EDA: `Resultado/gold_eda_kruskal.csv`, `gold_eda_chi2.csv`, `gold_eda_vif.csv`, `gold_eda_spearman.csv`, `gold_eda_bloques_espaciales.csv`, `gold_eda_split_temporal.csv`.
- Tablas Delta: `spark_warehouse/proyectobigdata.db/gold_features_susceptibility`, `gold_features_temporal`.
- Documento base: `Documentacion/ETAPA3_Gold.md`.
</content>
