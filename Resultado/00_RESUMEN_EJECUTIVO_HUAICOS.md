# Resumen Ejecutivo: La Crónica del Sistema Híbrido de Predicción de Huaicos

## 🌟 1. Introducción y Propósito
El proyecto **"Sistema de Predicción de Huaicos en Zonas Críticas del Perú mediante Big Data, Stream Processing y Machine Learning"** representa una respuesta tecnológica y científica ante el riesgo recurrente que enfrentan las poblaciones de Lima Este (Lurigancho-Chosica, Chaclacayo y Ate) debido a los deslizamientos de tierra y flujos de lodo (huaicos). 

El objetivo primordial del proyecto es proporcionar a las autoridades de Defensa Civil y tomadores de decisiones un **sistema híbrido predictivo** capaz de resolver las dos interrogantes fundamentales ante una emergencia:
1. **¿Dónde ocurrirá el desastre?** (Determinación de la susceptibilidad territorial mediante variables geográficas estáticas).
2. **¿Cuándo ocurrirá el desastre?** (Disparo de alertas tempranas dinámicas en función de acumulaciones climáticas de lluvia en tiempo real).

Este resumen ejecutivo narra de forma concisa el viaje desde los datos crudos dispersos en múltiples plataformas nacionales e internacionales, pasando por un riguroso proceso de saneamiento e ingeniería de características, hasta la integración de dos modelos predictivos de última generación (XGBoost y BiLSTM).

```
  ┌─────────────────────────────────────────────────────────────┐
  │                   ORQUESTACIÓN EN DATABRICKS                 │
  └──────────────────────────────┬──────────────────────────────┘
                                 ▼
  ┌──────────────────────────────┴──────────────────────────────┐
  │                      FUENTES DE DATOS                       │
  │  (SINPAD, INGEMMET, IGP, NASADEM/SRTM, MODIS, ERA5, GPM)   │
  └──────────────────────────────┬──────────────────────────────┘
                                 ▼
                 ┌───────────────┴───────────────┐
                 │       MEDALLION PIPELINE      │
                 │   Bronze ───► Silver ───► Gold│
                 └───────────────┬───────────────┘
                                 ▼
                     ┌───────────┴───────────┐
                     │   SISTEMA HÍBRIDO     │
                     ├───────────────────────┤
                     │ 🧠 ESPACIAL: XGBoost  │◄── ¿Dónde?
                     │ 🧠 TEMPORAL: BiLSTM   │◄── ¿Cuándo?
                     └───────────┬───────────┘
                                 ▼
  ┌──────────────────────────────┴──────────────────────────────┐
  │          DECISIÓN HÍBRIDA: MATRIZ SEMÁFORO DE RIESGO         │
  │    (Bajo ───► Alerta Verde ───► Alerta Amarilla ───► Roja)  │
  └─────────────────────────────────────────────────────────────┘
```

---

## 📊 2. Desempeño Científico del Sistema
A diferencia de versiones preliminares del modelo que presentaban métricas perfectas sesgadas por fuga de información (*target leakage*), este sistema final fue validado bajo los estándares más estrictos de generalización espacial (mediante validación cruzada por bloques geográficos `GroupKFold`) y temporal (partición cronológica estricta en el conjunto de prueba para el año 2024).

Las métricas oficiales de desempeño son las siguientes:

| Modelo | Dimensión Analizada | F2-Score | Recall (Sensibilidad) | Precision | ROC-AUC | Umbral Calibrado |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **XGBoost Susceptibilidad** | Espacial (¿Dónde?) | **0.4497** | **86.94%** | 15.34% | 0.7895 | 0.35 |
| **BiLSTM Alerta Temprana** | Temporal (¿Cuándo?) | **0.4227** | **80.85%** | 14.57% | 0.7658 | 0.40 |

> [!IMPORTANT]
> **Prioridad de Protección Civil (Recall vs Precision)**
> En un problema de desastres naturales, la precisión tradicional (que mide cuántas alertas emitidas corresponden a huaicos reales) se ve penalizada por la rareza estadística del evento (un desbalance extremo de **$200:1$** en la naturaleza). 
> Un Precision del **15%** implica que por cada alerta real ocurrirán aproximadamente 6 falsas alarmas. En términos de protección comunitaria, esto es altamente aceptable: **el costo de evacuar preventivamente una quebrada es marginal frente al costo catastrófico de no predecir un huaico que cobrará vidas humanas (Falsos Negativos)**. Por esta razón, calibramos los umbrales maximizando el **$F_2$-Score**, el cual pondera el Recall (Sensibilidad) 4 veces más que la Precision.

---

## ⚙️ 3. El Flujo de la Inferencia Híbrida
Las salidas probabilísticas de ambos modelos se cruzan en tiempo real mediante una **Matriz de Decisión Semáforo**. Un riesgo **Muy Alto** se dispara únicamente cuando una zona de alta susceptibilidad territorial coincide con acumulados climáticos que superan los límites históricos de saturación.
* **XGBoost** evalúa el terreno a una resolución espacial fina de **30 metros**.
* **BiLSTM** procesa secuencias móviles de lluvia acumulada de las últimas **72 horas**.
* El resultado final activa de forma autónoma los protocolos de emergencia del SINPAD: desde el monitoreo rutinario hasta la orden de **evacuación comunitaria inmediata**.
