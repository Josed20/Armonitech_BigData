# Integración Lógica y Gobernanza del Sistema Híbrido de Riesgo

El objetivo principal de este módulo es unificar las dos dimensiones del riesgo evaluadas por nuestros modelos: el **Dónde** (Susceptibilidad Territorial espacial calculada por XGBoost) y el **Cuándo** (Alerta Meteorológica temporal calculada por BiLSTM). Esta integración lógica conforma un sistema robusto de toma de decisiones semáforo para Defensa Civil y las municipalidades de Lima Este.

---

## 🧭 1. Escalas Cualitativas de Probabilidad Individual

Para traducir las probabilidades continuas generadas por los estimadores de Machine Learning en categorías comprensibles por personal operativo, se establecieron dos escalas de clasificación cualitativa basadas en el análisis de curvas Precision-Recall e importancia histórica de desastres:

### A. Susceptibilidad Territorial ($P_{	ext{espacial}}$ - XGBoost)
Clasifica de forma estática la propensión del terreno según inclinación, relieve y distancias a ríos:
* **Baja:** $[0.00, 0.20[$
* **Media:** $[0.20, 0.35[$
* **Alta (Umbral Calibrado):** $[0.35, 0.60[$
* **Muy Alta:** $[0.60, 1.00]$

### B. Alerta Meteorológica ($P_{	ext{temporal}}$ - BiLSTM)
Clasifica de forma dinámica el peligro por saturación hídrica del suelo y precipitaciones:
* **Baja:** $[0.00, 0.15[$
* **Media:** $[0.15, 0.40[$
* **Alta (Umbral Calibrado):** $[0.40, 0.70[$
* **Muy Alta:** $[0.70, 1.00]$

---

## 🚦 2. Matriz de Decisión Híbrida de Riesgo Final
El cruce bidimensional de los niveles de susceptibilidad territorial y alerta de precipitación acumulada determina el nivel de **Riesgo Híbrido Final** en una celda geográfica específica de 30 metros para una fecha determinada:

| Susceptibilidad Territorial (XGBoost) \ Alerta Temporal (BiLSTM) | Baja ($<0.15$) | Media ($[0.15, 0.40[$) | Alta ($[0.40, 0.70[$) | Muy Alta ($\ge 0.70$) |
| :--- | :---: | :---: | :---: | :---: |
| **Baja ($<0.20$)** | Bajo | Bajo | Medio | Alto |
| **Media ($[0.20, 0.35[$)** | Bajo | Medio | Alto | Alto |
| **Alta ($[0.35, 0.60[$)** | Medio | Alto | Muy Alto | Muy Alto |
| **Muy Alta ($\ge 0.60$)** | Alto | Muy Alto | Muy Alto | Muy Alto |

---

## 🚨 3. Protocolos de Emergencia Asociados al Nivel de Riesgo
Cada estado del semáforo híbrido de riesgo final activa de manera automatizada acciones específicas del plan de respuesta a emergencias:

```
                  ┌───────────────────────────────┐
                  │      RIESGO HÍBRIDO FINAL     │
                  └───────────────┬───────────────┘
                                  │
         ┌──────────────┬─────────┴────────┬──────────────┐
         ▼              ▼                  ▼              ▼
     ┌───────┐      ┌───────┐          ┌───────┐      ┌───────┐
     │  BAJO │      │ MEDIO │          │  ALTO │      │  MUY  │
     │       │      │       │          │       │      │  ALTO │
     └───┬───┘      └───┬───┘          └───┬───┘      └───┬───┘
         │              │                  │              │
         ▼              ▼                  ▼              ▼
     ┌───────┐      ┌───────┐          ┌───────┐      ┌───────┐
     │Monito-│      │ALERTA │          │ALERTA │      │ALERTA │
     │ reo   │      │ VERDE │          │ AMARI-│      │ ROJA  │
     │Rutin- │      │       │          │ LLA   │      │       │
     │  ario │      │       │          │       │      │       │
     └───────┘      └───────┘          └───────┘      └───────┘
```

* **1. Bajo (Sin Alerta Activa):**
  * **Acciones:** Monitoreo climatológico de rutina y actualización diaria de modelos. Mantenimiento predictivo de diques y mallas de retención de rocas en las quebradas.
* **2. Medio (Alerta Verde - Alistamiento Preventivo):**
  * **Acciones:** Emisión de boletines informativos a comités comunitarios de Defensa Civil de Chosica y Chaclacayo. Limpieza preventiva de basura y escombros en los cauces de evacuación.
* **3. Alto (Alerta Amarilla - Alerta de Preparación):**
  * **Acciones:** Activación del Centro de Operaciones de Emergencia Regional (COER). Pre-posicionamiento de maquinaria pesada, víveres y brigadas médicas en zonas estratégicas. Monitoreo por drones y sensores in-situ del caudal de las quebradas críticas.
* **4. Muy Alto (Alerta Roja - Evacuación Inmediata):**
  * **Acciones:** Disparo autónomo de las sirenas comunitarias instaladas en las quebradas. Envío de mensajería móvil instantánea masiva de evacuación. Movilización de las brigadas de rescate, evacuación activa de la población hacia los albergues seguros designados y cierre inmediato de la Carretera Central en los tramos bajo amenaza.
