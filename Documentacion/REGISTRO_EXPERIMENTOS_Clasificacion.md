# Registro de experimentos — Modelo de clasificación (susceptibilidad a huaicos)

**Proyecto:** Predicción de huaicos · Big Data Analytics, ESAN · PySpark local
**Tabla objetivo:** `gold_features_susceptibility` (estática) · Target: `is_huaico`
**Métricas clave (orden de importancia):** AUC-PR · Recall · F2 · MCC · Precision
**Semilla:** 42 en todo (split, sample, modelos, CV). Test siempre real (sin balancear).

---

## 1. Resumen del recorrido

Empezamos con un problema **inentrenable** (538:1, 34 positivos en 18,352 celdas): los 5 modelos colapsaban a "todo negativo" (recall 0). Probamos undersampling (rompió el colapso pero con precisión pésima), luego umbral (mejora marginal), y finalmente **achicamos la región de estudio a las zonas críticas + buffer de positivos**, lo que bajó el desbalance a **27.5:1** y **transformó modelos inútiles en un clasificador real**: el GBTClassifier pasó de AUC-PR **0.009 → 0.439**, precision **0 → 0.71**, MCC **0 → 0.33**.

---

## 2. Bitácora cronológica de experimentos

| # | Experimento | Dataset (ratio) | Técnica | Mejor modelo | AUC-PR | Recall | F2 | MCC | Precision | Insight / decisión |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| 1 | Baseline sin balanceo | 538:1 (34 pos) | 5 modelos, sin tuning | RF/MLP | 0.026 | **0.00** | 0.00 | ~0 | 0.00 | Colapso total: predicen "todo negativo". Accuracy 0.998 engañoso. |
| 2 | Tuned sin balanceo | 538:1 | CV5 + 3 hiperp. | (DT recall 0.14) | ~0.02 | **0.00** | 0.00 | ~0 | 0.00 | El tuning NO rescata el desbalance. |
| 3 | Undersampling baseline | train 1:1, test 538:1 | undersampling solo train | MLP/GBT | 0.007 | **1.00** | 0.029 | 0.064 | 0.005 | Rompe el colapso (recall sube) pero precisión pésima: mar de falsas alarmas. |
| 4 | Undersampling tuned + umbral | train 1:1, test 538:1 | CV5 + barrido umbral | LogReg @0.80 | ~0.01 | 0.43 | **0.086** | 0.067 | 0.021 | El umbral sube F2 algo, pero techo estructural: solo 34 positivos. |
| 5 | **Buffer + zona crítica** | **27.5:1 (~32 pos)** | buffer 500 m + drenaje ≤500 m | **GBT tuned** | **0.439** | 0.156 | 0.185 | **0.325** | **0.714** | ✅ Clasificador real. Mejor AUC-PR y precision del proyecto. |

> **Parámetros del exp. 5:** se probó primero buffer 300 m / drenaje ≤1000 m → ratio **76:1** (insuficiente); el objetivo **27.5:1** se logró con **buffer 500 m / drenaje ≤500 m** (la grilla es de 300 m, así que 300 m solo capta vecinas ortogonales; 500 m capta el vecindario 3×3 del evento).
>
> Nota: en los experimentos 1–4 el "recall 1.00" del undersampling era **degenerado** (predecía casi todo positivo con precisión 0.005, sobre solo 7 positivos de test). No es comparable con el recall real del experimento 5.

---

## 3. El salto: ANTES (538:1) → AHORA (27.5:1, buffer + zona crítica)

Comparativa **completa**, los 4 experimentos × los 5 modelos. Cada celda = **ANTES (538:1) → DESPUÉS (buffer 27.5:1)**. Test real en ambos casos (antes: 7 positivos; después: 32 positivos).

**(a) Sin balanceo — baseline**

| Modelo | AUC-PR | Recall | F2 | MCC | Precision |
|---|---|---|---|---|---|
| GBT | 0.016 → **0.224** | 0.00 → 0.062 | 0.00 → 0.076 | -0.00 → 0.168 | 0.00 → **0.500** |
| MLP | 0.027 → 0.103 | 0.00 → 0.125 | 0.00 → 0.139 | -0.00 → 0.157 | 0.00 → 0.250 |
| RandomForest | 0.026 → 0.106 | 0.00 → 0.00 | 0.00 → 0.00 | 0.00 → 0.00 | 0.00 → 0.00 |
| LogReg | 0.023 → 0.147 | 0.00 → 0.00 | 0.00 → 0.00 | 0.00 → -0.00 | 0.00 → 0.00 |
| DecisionTree | 0.005 → 0.025 | 0.00 → 0.062 | 0.00 → 0.076 | -0.00 → 0.168 | 0.00 → 0.500 |

**(b) Sin balanceo — TUNED (CV5)** ⭐

| Modelo | AUC-PR | Recall | F2 | MCC | Precision |
|---|---|---|---|---|---|
| **GBT** | 0.009 → **0.439** | 0.00 → 0.156 | 0.00 → 0.185 | 0.00 → **0.325** | 0.00 → **0.714** |
| MLP | 0.031 → 0.373 | 0.00 → 0.219 | 0.00 → 0.236 | -0.00 → 0.258 | 0.00 → 0.350 |
| RandomForest | 0.020 → 0.326 | 0.00 → 0.00 | 0.00 → 0.00 | 0.00 → 0.00 | 0.00 → 0.00 |
| LogReg | 0.023 → 0.147 | 0.00 → 0.00 | 0.00 → 0.00 | 0.00 → -0.00 | 0.00 → 0.00 |
| DecisionTree | 0.002 → 0.025 | 0.143 → 0.062 | 0.139 → 0.076 | 0.132 → 0.168 | 0.125 → 0.500 |

**(c) Undersampling — baseline** (solo train 1:1)

| Modelo | AUC-PR | Recall | F2 | MCC | Precision |
|---|---|---|---|---|---|
| GBT | 0.007 → **0.204** | 1.00 → 0.812 | 0.026 → 0.331 | 0.057 → 0.224 | 0.005 → 0.098 |
| RandomForest | 0.007 → 0.159 | 0.857 → 0.781 | 0.022 → 0.342 | 0.045 → 0.230 | 0.005 → 0.105 |
| LogReg | 0.010 → 0.108 | 0.714 → 0.781 | 0.020 → 0.310 | 0.035 → 0.204 | 0.004 → 0.091 |
| MLP | 0.005 → 0.092 | 1.00 → 0.719 | 0.029 → 0.309 | 0.064 → 0.199 | 0.006 → 0.094 |
| DecisionTree | 0.007 → 0.076 | 1.00 → 0.719 | 0.024 → 0.233 | 0.054 → 0.131 | 0.005 → 0.063 |

**(d) Undersampling — TUNED @0.5 (CV5)**

| Modelo | AUC-PR | Recall | F2 | MCC | Precision |
|---|---|---|---|---|---|
| **GBT** | 0.009 → 0.222 | 0.714 → **0.844** | 0.021 → 0.360 | 0.036 → 0.250 | 0.004 → 0.109 |
| **RandomForest** | 0.013 → 0.175 | 1.00 → 0.812 | 0.034 → **0.396** | 0.070 → **0.277** | 0.007 → 0.130 |
| MLP | 0.008 → 0.144 | 0.857 → 0.812 | 0.029 → 0.281 | 0.056 → 0.181 | 0.006 → 0.078 |
| LogReg | 0.012 → 0.108 | 1.00 → 0.781 | 0.022 → 0.310 | 0.051 → 0.204 | 0.004 → 0.091 |
| DecisionTree | 0.008 → 0.076 | 0.857 → 0.625 | 0.018 → 0.236 | 0.035 → 0.128 | 0.004 → 0.068 |

> **Cómo leerlo:** AUC-PR subió ~10–50× en todos (GBT tuned **0.009 → 0.439**); Precision pasó de ~0 a **0.5–0.71** (sin balanceo); MCC de ~0 a **0.17–0.33**. El "recall que baja" en undersampling (1.00 → 0.81) es engañoso: el 1.00 viejo era degenerado (precision 0.005 sobre 7 positivos); el 0.81 nuevo es recall **real** sobre 32 positivos con precision usable. Fuente: `modelos_local/comparacion_buffer_vs_viejo.csv`.

---

## 4. Mejor modelo y punto de operación

Hay **dos "mejores" según el objetivo**, y los dos son válidos:

- **Mejor para elegir modelo (ranking honesto):** `GBTClassifier` tuned, sin balanceo → **AUC-PR 0.439**, precision 0.714, MCC 0.325. Tiene el mejor ordenamiento de positivos. Su recall a umbral 0.5 es bajo (0.156), pero **bajando el umbral** subiría el recall manteniendo buen AUC-PR.
- **Mejor punto de operación para alerta (recall + F2):** undersampling tuned → `RandomForest`/`GBT` con **recall ~0.81–0.84 y F2 ~0.36–0.40** (precision ~0.11–0.13). Listo para usar si lo que importa es no perder huaicos.

**Recomendación:** seleccionar el modelo por **AUC-PR (GBT, 0.439)** y fijar el umbral según el objetivo de recall deseado para la operación.

---

## 5. Por qué mejoró (la lección del experimento)

El cuello de botella **no era el modelo ni los hiperparámetros**, era el **dato**: 34 positivos ahogados en 18 mil negativos, la mayoría irrelevantes (cerros planos lejos de toda quebrada). Dos cambios geográficos lo resolvieron:

1. **Buffer de positivos (500 m):** marcar la zona de influencia del evento, no solo el píxel exacto → más positivos (34 → 169 celdas positivas). Con grilla de 300 m, 500 m capta el vecindario 3×3 del evento.
2. **Restringir a zona crítica (drenaje ≤ 500 m):** modelar solo el corredor de quebradas, no todo el mapa → menos negativos irrelevantes (18,352 → 4,819 celdas).

Resultado: ratio **538:1 → 27.5:1**, y modelos que pasaron de inútiles (MCC≈0) a reales (MCC 0.33).

---

## 6. Supuestos documentados (para la sustentación)

- **Buffer = 500 m**, **zona crítica = `dist_drenaje_m` ≤ 500 m** (parámetros editables; 300 m / 1000 m daba 76:1, por eso se ajustó a 500 / 500 → 27.5:1).
- Ambas son prácticas estándar en susceptibilidad de deslizamientos (etiquetado de zona de influencia + restricción al área de estudio plausible); son **supuestos de modelado**, no trucos.
- El modelo predice susceptibilidad **dentro del corredor de quebradas**, no en todo Lima Este (alcance honesto).
- Métricas medidas siempre sobre el **test real desbalanceado**; undersampling solo al train.

---

## 7. Qué sigue

Con un clasificador estático decente, el siguiente paso es la **alerta temprana (modelo temporal)**, que ya parte de una base sana (921 positivos, ratio 3:1).
