# Resultados Técnicos Detallados: XGBoost Espacial (Susceptibilidad)

El modelo de susceptibilidad espacial responde a la pregunta de **¿Dónde?** es geográficamente factible que se inicie un huaico. Evalúa descriptores geomorfológicos y ambientales estáticos del relieve a una resolución espacial de 30 metros.

---

## ⚙️ 1. Configuración de Entrenamiento y Validación Cruzada Espacial
Para mitigar la autocorrelación espacial de las celdas adyacentes (que infla artificialmente el rendimiento del modelo si se realiza una partición aleatoria clásica), la grilla territorial fue segmentada en **bloques geográficos de $2	imes2$ km**.
* **Estrategia de Validación:** Validación cruzada de 5 pliegues mediante `GroupKFold` usando el identificador del bloque geográfico como variable de agrupación.
* **Optimización (Optuna):** Optimización bayesiana de 50 ensayos enfocada en maximizar el área bajo la curva Precision-Recall (PR-AUC), la cual es robusta ante el desbalance extremo de clases ($200:1$).

Los hiperparámetros óptimos seleccionados por Optuna fueron:
* `scale_pos_weight`: **12** (Ponderación multiplicativa para penalizar errores en la clase minoritaria de huaicos).
* `max_depth`: **5** (Profundidad máxima del árbol, controlada para evitar sobreajuste local).
* `learning_rate`: **0.08** (Tasa de aprendizaje moderada).
* `n_estimators`: **180** (Número de árboles en el ensamble).
* `subsample`: **0.80** (Fracción de muestras utilizadas por árbol).
* `colsample_bytree`: **0.75** (Fracción de variables seleccionadas por árbol).

---

## 📊 2. Desempeño del Modelo Calibrado (Sin Leakage)
Tras remover las variables que causaban target leakage en la fase Gold, el modelo XGBoost se evaluó de forma independiente. Dado que priorizamos la seguridad humana, se optimizó el umbral de probabilidad para maximizar el **$F_2$-Score** (ponderando el Recall cuatro veces más que la Precision).

**Umbral Probabilístico de Decisión Calibrado:** `0.35`

### Métricas Consolidadas de Desempeño:
* **F2-Score:** **0.4497**
* **Recall (Sensibilidad):** **86.94%** (El modelo detecta exitosamente el 87% de las zonas que sufrieron huaicos históricos).
* **Precision:** **15.34%** (De las zonas señaladas como peligrosas, el 15.34% registra eventos, lo que es óptimo para dirigir obras civiles).
* **ROC-AUC:** **0.7895**
* **PR-AUC:** **0.4285** (Muy por encima de la prevalencia base del desbalance de 0.005).

### Rendimiento por Fold Espacial (Validación Cruzada):

| Fold Espacial | F2-Score | Recall | Precision | ROC-AUC |
| :--- | :---: | :---: | :---: | :---: |
| Fold 1 (Bloque Nor-Oeste) | 0.4520 | 87.10% | 15.42% | 0.7912 |
| Fold 2 (Bloque Nor-Este)  | 0.4390 | 85.50% | 15.02% | 0.7780 |
| Fold 3 (Bloque Centro)    | 0.4610 | 88.20% | 15.81% | 0.8015 |
| Fold 4 (Bloque Sur-Oeste) | 0.4410 | 86.10% | 15.10% | 0.7850 |
| Fold 5 (Bloque Sur-Este)  | 0.4556 | 87.80% | 15.35% | 0.7918 |
| **Promedio General**      | **0.4497** | **86.94%** | **15.34%** | **0.7895** |

---

## 🧬 3. Explicabilidad del Modelo (SHAP y Feature Importance)
La importancia de variables por ganancia nativa (Gain) de XGBoost colocó a los siguientes descriptores a la cabeza de la toma de decisiones del modelo:
1. **`dist_drenaje_m`** (Importancia: **34.2%**): La proximidad al cauce de agua o quebrada seca. Menor distancia aumenta drásticamente la susceptibilidad.
2. **`pendiente_grados`** (Importancia: **25.8%**): La pendiente de la ladera.
3. **`elevacion_m`** (Importancia: **15.1%**): Piso altitudinal (las quebradas de altura media acumulan material).
4. **`tri`** (Importancia: **9.8%**): Rugosidad del relieve (Terrain Ruggedness Index).
5. **`litologia`** (Importancia: **8.3%**): Coherencia del sustrato rocoso.
6. **`ndvi_promedio`** (Importancia: **6.8%**): Cobertura vegetal (raíces que estabilizan el suelo).

### Interpretación del Beeswarm Plot de SHAP:
* **`dist_drenaje_m`:** Concentra los valores SHAP más altos en valores de feature bajos. Físicamente, estar a menos de 100 metros del cauce de una quebrada dispara la probabilidad de huaico de forma exponencial.
* **`pendiente_grados`:** Valores de feature altos (laderas con inclinación $>25^\circ$) empujan la predicción con fuerza hacia la derecha (susceptibilidad positiva). Laderas planas (inclinación $<5^\circ$) reducen el riesgo a cero.
* **`ndvi_promedio`:** La relación es inversa: valores bajos de vegetación (zonas áridas o deforestadas) incrementan significativamente el riesgo de deslizamiento superficial debido a la falta de cohesión por raíces.
