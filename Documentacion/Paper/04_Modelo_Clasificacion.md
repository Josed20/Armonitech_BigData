# Capítulo 4 — Modelo de Clasificación (susceptibilidad: ¿DÓNDE?)

**Proyecto:** Sistema de alerta temprana de huaicos · Lima Este, Perú
**Curso:** Big Data Analytics · ESAN
**Tabla:** `gold_features_susceptibility` (estática) · **Target:** `is_huaico` (0/1)
**Motor:** PySpark `pyspark.ml`, 100% local · **Semilla 42** en todo (split, sample, modelos, CV)
**Métricas clave (orden):** AUC-PR · Recall · F2 · MCC · Precision (se evita accuracy/AUC-ROC por el desbalance)

> Todos los números provienen de los CSV en `Codigo/04_Modelos_local/modelos_local/`. Nada inventado.

---

## 1. El problema: un desbalance que rompe los modelos

La tabla estática tiene **18,352 celdas y solo 34 positivos** → ratio **538:1**. Con un split 80/20 (seed 42), el **test queda con ~7 positivos**. Ese desbalance extremo es el villano de todo el capítulo: hace que un modelo que predice "no hay huaico" siempre acierte el 99.8% (accuracy engañoso) sin detectar nada.

**Configuración común a todos los experimentos:**
- **5 modelos** `pyspark.ml`: LogisticRegression, GBTClassifier (≈ gradient boosting), DecisionTree, RandomForest, MultilayerPerceptron (MLP).
- **Features:** 11 numéricas (pendiente, dist_drenaje_m, dist_falla_m, ndvi, twi, tri, elevación, aspecto_sin/cos, curvatura_plan/perfil) + `litologia` (StringIndexer→OneHot). `StandardScaler` para LogReg y MLP.
- **Tuning:** `CrossValidator(numFolds=5, evaluator=areaUnderPR)` — se optimiza por **PR-AUC** porque es la métrica honesta bajo desbalance.

---

## 2. Bitácora de experimentos (en orden)

### Experimento 1 — Baseline SIN balanceo (538:1)
Los 5 modelos **colapsan a "todo negativo"** (recall 0). El accuracy de 0.998 es un espejismo.

| Modelo | Recall | Precision | F2 | MCC | AUC-PR | ¿Colapsó? |
|---|---:|---:|---:|---:|---:|:---:|
| LogReg | 0.00 | 0.00 | 0.00 | 0.00 | 0.0227 | sí |
| GBT | 0.00 | 0.00 | 0.00 | −0.001 | 0.0161 | sí |
| DecisionTree | 0.00 | 0.00 | 0.00 | −0.001 | 0.0055 | sí |
| RandomForest | 0.00 | 0.00 | 0.00 | 0.00 | 0.0257 | sí |
| MLP | 0.00 | 0.00 | 0.00 | −0.0015 | 0.0266 | sí |

### Experimento 2 — TUNED sin balanceo (CV5)
El tuning **no rescata** el desbalance: siguen colapsando. Solo el DecisionTree detecta 1 positivo (recall 0.14). AUC-PR sigue en ~0.02–0.03.

| Modelo | Recall | Precision | F2 | MCC | AUC-PR | Mejores hiperparám. |
|---|---:|---:|---:|---:|---:|---|
| DecisionTree | 0.143 | 0.125 | 0.139 | 0.132 | 0.002 | maxDepth 10 |
| (resto) | 0.00 | 0.00 | 0.00 | ~0 | 0.009–0.031 | colapso |

**Conclusión 1–2:** el cuello de botella **no es el modelo ni los hiperparámetros**, es el dato.

### Experimento 3 — Undersampling baseline (train 1:1, test real 538:1)
Se balancea **solo el train** a 1:1 (el test queda real). El recall **se dispara** (rompe el colapso) pero la **precisión se desploma** a ~0.005: un **mar de falsas alarmas** (1,155–1,431 FP sobre 7 positivos).

| Modelo | Recall | Precision | F2 | MCC | AUC-PR |
|---|---:|---:|---:|---:|---:|
| GBT | 1.00 | 0.0052 | 0.026 | 0.057 | 0.0072 |
| MLP | 1.00 | 0.0060 | 0.029 | 0.064 | 0.0052 |
| RandomForest | 0.857 | 0.0046 | 0.023 | 0.045 | 0.0073 |
| LogReg | 0.714 | 0.0041 | 0.020 | 0.035 | 0.0096 |

> El "recall 1.00" aquí es **degenerado**: predice casi todo positivo. No es comparable con un recall real.

### Experimento 4 — Undersampling tuned + barrido de umbral
Con CV5 y subiendo el umbral (0.5 → 0.7) la precisión mejora un poco pero sigue siendo inservible. El **barrido de umbral óptimo por F2** (`barrido_umbral.csv`) confirma el techo estructural:

| Modelo | Umbral F2-opt | Recall | Precision | F2 | MCC |
|---|---:|---:|---:|---:|---:|
| LogReg | 0.80 | 0.429 | 0.021 | 0.086 | 0.087 |
| GBT | 0.90 | 0.714 | 0.011 | 0.052 | 0.079 |
| RandomForest | 0.85 | 0.286 | 0.022 | 0.085 | 0.074 |

**Conclusión 3–4:** ni el undersampling ni el umbral arreglan el problema **mientras haya solo 34 positivos ahogados en 18 mil negativos**. Hace falta atacar el **dato**.

---

## 3. Experimento 5 — Buffer + zona crítica (LA SOLUCIÓN)

La idea ganadora: **achicar y reetiquetar la región**, con dos cambios geográficos (parámetros reales del notebook):

```
BUFFER_M  = 500   →  is_huaico_buf = 1 si la celda está a ≤500 m de un evento (zona de influencia)
DRENAJE_M = 500   →  zona crítica = solo celdas con dist_drenaje_m ≤ 500 m (corredor de quebradas)
```

Esto **baja el desbalance de 538:1 a ~27.5:1** (la grilla es de 300 m, así que 500 m capta el vecindario 3×3 del evento). El test queda con **970 celdas, 32 positivos** (antes 7). Resultado: modelos que pasan de inútiles a **reales**.

### 5a — Buffer, SIN balanceo, baseline

| Modelo | Recall | Precision | F2 | MCC | AUC-PR |
|---|---:|---:|---:|---:|---:|
| GBT | 0.0625 | **0.50** | 0.076 | 0.168 | 0.224 |
| MLP | 0.125 | 0.25 | 0.139 | 0.157 | 0.103 |

### 5b — Buffer, SIN balanceo, TUNED (CV5) ⭐ EL MEJOR
Aquí está el **mejor clasificador del proyecto**:

| Modelo | Recall | Precision | F2 | MCC | **AUC-PR** | Mejores hiperparám. |
|---|---:|---:|---:|---:|---:|---|
| **GBT** ⭐ | 0.156 | **0.714** | 0.185 | **0.325** | **0.4387** | maxDepth 5, maxIter 100, stepSize 0.2 |
| MLP | 0.219 | 0.35 | 0.236 | 0.258 | 0.373 | layers [31,16,2] |
| RandomForest | 0.00 | 0.00 | 0.00 | 0.00 | 0.326 | numTrees 100, maxDepth 15 |

→ El **GBTClassifier tuned** pasó de AUC-PR **0.009 → 0.439**, precision **0 → 0.714**, MCC **0 → 0.325**. Es el mejor **ranking** de positivos.

### 5c — Buffer + undersampling tuned (punto de operación de alta cobertura)
Si lo que importa es **no perder huaicos** (recall alto), combinar buffer + undersampling da el mejor punto de operación:

| Modelo | Umbral | Recall | Precision | F2 | MCC | AUC-PR |
|---|---:|---:|---:|---:|---:|---:|
| GBT | 0.5 | **0.844** | 0.109 | 0.360 | 0.250 | 0.222 |
| RandomForest | 0.5 | 0.812 | 0.130 | **0.396** | **0.277** | 0.175 |
| GBT | 0.7 | 0.719 | 0.142 | 0.397 | 0.273 | 0.222 |

### 5d — Buffer, barrido de umbral óptimo por F2 (sin balanceo)
Ajustando el umbral sobre el modelo sin balanceo (`barrido_buffer.csv`):

| Modelo | Umbral F2-opt | Recall | Precision | F2 | MCC |
|---|---:|---:|---:|---:|---:|
| GBT | 0.80 | 0.656 | 0.171 | **0.418** | 0.294 |
| RandomForest | 0.55 | 0.75 | 0.144 | 0.407 | 0.283 |
| LogReg | 0.60 | 0.75 | 0.116 | 0.358 | 0.242 |

→ El GBT con umbral 0.80 logra **F2 0.418 con recall 0.66** — buen balance cobertura/precisión.

---

## 4. El salto: ANTES (538:1) → DESPUÉS (buffer 27.5:1)

| Métrica (GBT tuned) | Sin balanceo 538:1 | Buffer 27.5:1 |
|---|---:|---:|
| AUC-PR | 0.009 | **0.439** |
| Precision | 0.00 | **0.714** |
| MCC | 0.00 | **0.325** |
| Recall | 0.00 | 0.156 (→ 0.84 con umbral/US) |

El AUC-PR subió **~10–50×** en todos los modelos. La precisión pasó de ~0 a **0.5–0.71**.

---

## 5. Mejor modelo y punto de operación

Hay **dos "mejores" válidos según el objetivo**:

- **Para elegir modelo (ranking honesto):** `GBTClassifier` tuned (buffer, sin balanceo) → **AUC-PR 0.439, precision 0.714, MCC 0.325**. El mejor ordenamiento de positivos.
- **Para operar la alerta (recall alto):** buffer + undersampling → `GBT`/`RandomForest` con **recall ~0.81–0.84 y F2 ~0.36–0.40** (precision ~0.11–0.13). Listo si la prioridad es no perder eventos.

**Recomendación:** seleccionar por **AUC-PR (GBT, 0.439)** y fijar el umbral según el recall que se quiera para la operación.

---

## 6. Por qué funcionó (la lección)

El cuello de botella era el **dato**, no el modelo. 34 positivos ahogados en 18 mil negativos, la mayoría irrelevantes (cerros planos lejos de toda quebrada). Dos cambios geográficos lo resolvieron:

1. **Buffer de 500 m:** etiquetar la zona de influencia del evento, no solo el píxel exacto (34 → ~169 celdas positivas).
2. **Restringir a zona crítica (drenaje ≤ 500 m):** modelar solo el corredor de quebradas (18,352 → ~4,819 celdas), quitando negativos irrelevantes.

Ratio **538:1 → 27.5:1**, y modelos que pasaron de MCC≈0 a MCC 0.33.

---

## 7. Salvedades honestas (para la sustentación)

- **Pocos positivos:** aún con buffer, el test tiene 32 positivos → métricas algo ruidosas.
- **El buffer y la zona crítica son supuestos de modelado** (prácticas estándar en susceptibilidad de deslizamientos: etiquetado de zona de influencia + restricción al área plausible), **no trucos**. El modelo predice susceptibilidad **dentro del corredor de quebradas**, no en todo Lima Este (alcance honesto).
- **El test siempre fue real** (desbalanceado); el undersampling se aplicó **solo al train**.
- El "recall 1.00" de los experimentos 3–4 era **degenerado** (precision 0.005) — no comparable con el recall real del experimento 5.

---

## 8. Resumen ejecutivo

- Problema: desbalance **538:1** (34 positivos) → los 5 modelos colapsan (recall 0, AUC-PR ~0.02).
- Undersampling y umbral **no bastan** (precision se desploma a ~0.005).
- **Buffer 500 m + zona crítica (drenaje ≤500 m)** baja el ratio a **27.5:1** y transforma el resultado: **GBT tuned AUC-PR 0.009→0.439, precision 0→0.714, MCC 0→0.325**.
- Dos puntos de operación: **GBT** (mejor ranking, AUC-PR 0.439) y **buffer+undersampling** (recall ~0.84 para alerta).
- Lección: **el dato, no el modelo**, era el cuello de botella.

---

### Archivos de referencia
- Notebooks: `Codigo/04_Modelos_local/NB_modelos_clasificadores_LOCAL.ipynb`, `NB_undersampling_modelos_LOCAL.ipynb`, `NB_undersampling_tuned_umbral_LOCAL.ipynb`, `NB_target_buffer_LOCAL.ipynb`.
- CSVs: `modelos_local/metricas_baseline.csv`, `metricas_tuned.csv`, `metricas_balanceado_baseline.csv`, `metricas_tuned_umbral.csv`, `metricas_buffer_sinbal_baseline.csv`, `metricas_buffer_sinbal_tuned.csv`, `metricas_buffer_us_tuned.csv`, `barrido_buffer.csv`, `barrido_umbral.csv`, `metricas_clave.csv`.
- Documento base: `Documentacion/REGISTRO_EXPERIMENTOS_Clasificacion.md`.
</content>
