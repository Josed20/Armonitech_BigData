# Resultados Técnicos Detallados: Red Neuronal Recurrente (BiLSTM)

El modelo dinámico de series de tiempo responde a la pregunta de **¿Cuándo?** las condiciones meteorológicas y de humedad saturan el suelo para gatillar un deslizamiento en el corto plazo.

---

## 🧠 1. Arquitectura de la Red Neuronal Recurrente
La red fue diseñada para procesar secuencias climatológicas horarias de **72 horas** de historial, evaluando la inercia de humedad acumulada del suelo previa al horizonte de predicción de 24 horas.

```
 Entrada (Secuencia de 72 horas)
         │
         ▼
 ┌───────────────┐
 │ Layer BiLSTM  │ (64 neuronas recurrentes, retorno de secuencias)
 └───────┬───────┘
         ▼
 ┌───────────────┐
 │  Layer LSTM   │ (32 neuronas recurrentes, vector de estado final)
 └───────┬───────┘
         ├────────────────────────────────────────┐
         ▼                                        ▼
 ┌───────────────┐                        ┌───────────────┐
 │   Capa Densa  │ (Embeddings estáticos) │ Capa Dropout  │ (Rate = 0.3)
 └───────┬───────┘                        └───────┬───────┘
         │                                        │
         └───────────────────┬────────────────────┘
                             ▼
                     ┌───────────────┐
                     │  Capa Densa   │ (Activación ReLU)
                     └───────┬───────┘
                             ▼
                     ┌───────────────┐
                     │ Capa de Salida│ (Activación Sigmoide, probabilidad)
                     └───────────────┘
```

* **Mitigación del Desbalance (Focal Loss):** Compilamos el modelo con **Binary Focal Loss** ($\gamma = 2.0$), lo que permitió entrenar la red directamente con el desbalance natural de series de tiempo de **$200:1$**, omitiendo técnicas de sobremuestreo como SMOTE que crean datos sintéticos imposibles en series climatológicas.

---

## 📊 2. Desempeño en el Conjunto de Prueba Independiente (Año 2024+)
Para evitar data leakage temporal, el conjunto de prueba se limitó estrictamente a las observaciones cronológicas a partir del **1 de enero de 2024**, datos que nunca fueron presentados a la red durante el ajuste de pesos.

**Umbral de Decisión Calibrado:** `0.40` (Optimizado para F2-Score).

### Métricas de Evaluación Obtenidas:
* **F2-Score:** **0.4227**
* **Recall (Sensibilidad):** **80.85%** (La red predice correctamente el 81% de las alertas de lluvia crítica en las 72h previas al deslizamiento).
* **Precision:** **14.57%** (Estabilidad óptima dado el desbalance extremo de días secos frente a emergencias).
* **ROC-AUC:** **0.7658**
* **PR-AUC:** **0.3892**

---

## 🌦️ 3. Comportamiento Físico del Modelo Frente a Precipitaciones
El análisis de las predicciones a lo largo de las secuencias del conjunto de prueba valida la coherencia física de los gradientes aprendidos por el BiLSTM:
1. **Lluvias Ligeras (< 5 mm/día):** El modelo mantiene una probabilidad de alerta baja ($< 0.10$). La red reconoce que la evaporación y drenaje natural del suelo disipan este volumen sin causar inestabilidad.
2. **Lluvias Intensas Continuas (Saturación en 72h):** Si se registra un acumulado progresivo superior a **25 mm** en 72 horas (incluso con lluvias horarias de baja intensidad), la probabilidad calculada por la red supera de forma consistente el umbral de **0.40**, disparando la alerta.
3. **Eventos Torrenciales (Lluvia de Corto Plazo > 10 mm/h):** El modelo reacciona de forma inmediata disparando probabilidades cercanas a $0.80$, interpretando que el suelo superará su tasa de infiltración, gatillando flujos rápidos de lodo.
