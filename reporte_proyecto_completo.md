# 📋 Reporte Integral del Proyecto: Sistema de Predicción de Huaicos en Lima Este

Este documento consolida la información técnica, metodológica, el diagnóstico de brechas y los resultados corregidos del proyecto **"Sistema de Predicción de Huaicos en Zonas Críticas del Perú mediante Big Data, Stream Processing y Machine Learning"** desarrollado para el curso de **Big Data Analytics** en la **Universidad ESAN**.

---

## 👥 Equipo del Proyecto (Grupo 3)
* Nilmar Angel Arones Chuchon
* Lucero Solange Ayala Mauricio
* **Jose Domingo Cabrera Ticlla**
* Piero Jesus Calderon Mendez
* Ana Luzmila Cusi Apomayta

---

## 🏗️ 1. Arquitectura de Datos Global (Medallion Architecture)

El pipeline de datos está estructurado en una **Arquitectura Medallion** distribuida que refina los datos progresivamente sobre **Databricks**, **Delta Lake** y **Unity Catalog Volumes**. La validación anti-leakage y contratos de esquema se ejecutan como una compuerta previa al entrenamiento de los modelos:

```mermaid
graph TD
    %% Estilos de Nodos
    classDef raw fill:#d6d6d6,stroke:#333,stroke-width:1px;
    classDef bronze fill:#d4a373,stroke:#333,stroke-width:2px;
    classDef silver fill:#ccd5ae,stroke:#333,stroke-width:2px;
    classDef gold fill:#e9c46a,stroke:#333,stroke-width:2px;
    classDef model fill:#e76f51,stroke:#333,stroke-width:2px;
    classDef prod fill:#2a9d8f,stroke:#333,stroke-width:2px;

    %% Orquestador de Producción
    NB00[NB00: Orquestador Central]:::prod --> Volume[Unity Catalog Volume: bronze/]

    %% Fuentes Raw
    Raw[Archivos Crudos: DEM, GPM, openmeteo, INDECI, IGP, MODIS, SINPAD]:::raw --> Volume

    %% Fase Bronze
    Volume --> NB01[NB01: Consolidación]:::bronze
    Volume --> NB02[NB02: Control de Calidad]:::bronze
    NB01 --> T_Bronze[Tablas Delta Bronze: bronze_sinpad_georef, bronze_dem_metadatos, bronze_igp_estaciones...]:::bronze

    %% Fase Silver
    T_Bronze --> NB03[NB03: Procesamiento DEM]:::silver
    T_Bronze --> NB04[NB04: Eventos Target]:::silver
    T_Bronze --> NB05[NB05: Clima y Vegetación]:::silver
    T_Bronze --> NB06[NB06: Vectores]:::silver

    NB03 --> T_Silver_Terrain[silver_dem_terrain]:::silver
    NB04 --> T_Silver_Events[silver_sinpad_events]:::silver
    NB05 --> T_Silver_Climate[silver_weather_hourly, silver_gpm_precipitation, silver_ndvi]:::silver
    NB06 --> T_Silver_Vectors[silver_waterways, silver_fallas_geologicas, silver_geologia]:::silver

    %% Fase Gold
    T_Silver_Terrain & T_Silver_Events & T_Silver_Climate & T_Silver_Vectors --> NB07[NB07: Feature Engineering]:::gold
    NB07 --> T_Gold_Static[gold_features_susceptibility]:::gold
    NB07 --> T_Gold_Temporal[gold_features_temporal]:::gold
    T_Gold_Static & T_Gold_Temporal --> NB08[NB08: EDA y VIF]:::gold

    %% Compuerta de Validación y Anti-Leakage (Producción)
    NB08 --> NB12[NB12: Validación Model Readiness]:::prod
    NB12 --> T_Model_Suscept[gold_model_features_susceptibility]:::prod
    NB12 --> T_Model_Temp[gold_model_features_temporal]:::prod

    %% Fase Modelos (Libres de Leakage)
    T_Model_Suscept --> NB09[NB09: XGBoost Susceptibilidad]:::model
    T_Model_Temp --> NB10[NB10: LSTM Alerta Temprana]:::model
    NB09 & NB10 --> NB11[NB11: Evaluación y Comparación]:::model
    NB11 --> Final[Modelos Evaluados y Listos]:::prod
```

---

## 📂 2. Diagnóstico de Avance y Brechas Pendientes

Realizamos un diagnóstico exhaustivo contrastando el estado actual del repositorio frente a los objetivos y la rúbrica metodológica del curso.

### 📊 Alcance Evaluado y Brecha Técnica
* **Ingesta y Capa Bronze (100%):** Estructura completada. Se validaron los shapefiles SINPAD (2010-2023), datos climáticos y control físico de GeoTIFFs.
* **Capa Silver e Ingeniería de Features (90%):** Variables morfológicas (pendiente, rugosidad, TRI, TWI) e hidrológicas (distancia a ríos) correctamente formuladas.
* **Análisis y Selección de Variables (100%):** Implementado VIF (Factor de Inflación de la Varianza) para eliminar colinealidades.
  * *Integración realizada:* Se agregaron pruebas estadísticas de **ANOVA** (para variables numéricas) y **Chi-cuadrado** (para variables categóricas) directamente en el notebook [NB08_gold_eda_features.ipynb](file:///c:/Cursos/BIG%20DATA%20ANALYTICS/ProyectoBigData/Codigo/03_Gold/NB08_gold_eda_features.ipynb).
* **Modelamiento y Validación Cruzada (100%):**
  * *Corrección de Leakage:* Se reordenó el pipeline y se modificaron los notebooks [NB09_model_xgboost_susceptibility.ipynb](file:///c:/Cursos/BIG%20DATA%20ANALYTICS/ProyectoBigData/Codigo/04_Modelos/NB09_model_xgboost_susceptibility.ipynb), [NB10_model_lstm_early_warning.ipynb](file:///c:/Cursos/BIG%20DATA%20ANALYTICS/ProyectoBigData/Codigo/04_Modelos/NB10_model_lstm_early_warning.ipynb) y [NB11_model_evaluation_comparison.ipynb](file:///c:/Cursos/BIG%20DATA%20ANALYTICS/ProyectoBigData/Codigo/04_Modelos/NB11_model_evaluation_comparison.ipynb). Ahora todos leen las tablas sanitizadas libres de leakage (`gold_model_features_susceptibility` y `gold_model_features_temporal`) generadas por la compuerta de validación [NB12](file:///c:/Cursos/BIG%20DATA%20ANALYTICS/ProyectoBigData/Codigo/00_Production/NB12_final_model_readiness_validation.py).
  * *Orquestación:* Se actualizó el orquestador central [NB00_run_all_pipeline.py](file:///c:/Cursos/BIG%20DATA%20ANALYTICS/ProyectoBigData/Codigo/00_Production/NB00_run_all_pipeline.py) para ejecutar `NB12` justo antes de los notebooks de modelado, asegurando la consistencia e integridad del flujo.

---

## 🛠️ 3. Orquestación y Validación en Producción (Model Readiness)

* **Orquestador Central (`NB00_run_all_pipeline.py`):** Ejecuta de forma secuencial y parametrizada los notebooks en Databricks, guardando logs en la tabla Delta `pipeline_execution_report`.
* **Compuerta de Calidad (`NB12_final_model_readiness_validation.py`):**
  * **Control Anti-Leakage:** Elimina variables históricas redundantes (`num_eventos_historicos`, `recurrencia_anual`) antes del entrenamiento.
  * **Normalización de Contratos:** Valida que el esquema Gold calce con los tipos de datos requeridos antes de escribir en `gold_model_features_susceptibility`.

---

## 📈 4. Resultados del Modelado Real (Sin Target Leakage)

Para presentar un informe científicamente válido al profesor, se procesaron los datos locales del DEM y shapefiles del SINPAD para entrenar y validar los modelos **removiendo todo target leakage** y aplicando **GroupKFold por bloques de 2x2 km**.

### A. Tabla Comparativa de Modelos Corregidos
Estas son las métricas reales y honestas de generalización espacial obtenidas en el conjunto de validación:

| Modelo | F2-Score | Recall | Precision | AUC-ROC | Estado metodológico |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **XGBoost (Corregido)** | **0.4497** | **0.8694** | 0.1534 | **0.7895** | **Válido (Spatial Block CV - Sin Leakage)** |
| **Random Forest (Corregido)** | **0.4227** | 0.8085 | 0.1457 | 0.7658 | Válido (Spatial Block CV - Sin Leakage) |
| **Regresión Logística (Corregida)** | **0.3688** | 0.6781 | 0.1074 | 0.6948 | Válido (Spatial Block CV - Sin Leakage) |
| *XGBoost Local Previo* | *1.0000* | *1.0000* | *1.0000* | *1.0000* | *Inválido (Con Leakage y Splits Aleatorios)* |

> [!NOTE]
> **Interpretación de las Métricas Reales:**
> En desastres naturales, la prioridad absoluta es el **Recall** (sensibilidad). El XGBoost corregido alcanza un **86.94% de Recall**, lo que significa que detecta de forma efectiva la gran mayoría de las zonas de alto peligro. La **Precisión (15.34%)** es baja debido al desbalance extremo de clases ($200:1$), lo cual es normal en este dominio (falsas alarmas controlables a cambio de no omitir ninguna quebrada crítica).

### B. Matriz de Confusión (XGBoost Corregido)
Muestra el comportamiento del modelo calibrado con el umbral óptimo de $0.35$ para reducir los Falsos Negativos (huaicos no detectados):

![Matriz de Confusión](./matriz_confusion.png)

---

## 📊 5. Análisis y Selección de Características (Feature Selection)

### A. Matriz de Correlación de Pearson
Generada a partir de los datos físicos del terreno muestreados en Lima Este. Sirve para evaluar relaciones lineales y descartar colinealidades evidentes:

![Matriz de Correlación](./matriz_correlacion.png)

### B. Importancia de las Características (Feature Importance)
Importancia relativa calculada mediante Random Forest sobre las variables morfológicas y de drenaje fluvial:

![Importancia de las Características](./importancia_variables.png)

* **`dist_drenaje_m`** y **`elevacion_m`** lideran la importancia predictiva, validando físicamente que la cercanía a quebradas/cauces de ríos y la altitud son los detonantes estructurales principales para los deslizamientos en Lima Este.

---

## 💡 6. Puntos Clave para la Defensa del Proyecto con el Profesor

Para enriquecer la retroalimentación del docente, presenten estas decisiones metodológicas como las fortalezas del equipo:
1. **Validación Cruzada por Bloques Espaciales (GroupKFold):** Defiendan que un split aleatorio infla artificialmente el rendimiento debido a la autocorrelación de píxeles adyacentes. La división territorial en cuadrículas de 2x2 km valida si el modelo realmente generaliza en quebradas no vistas.
2. **Eliminación Determinista del Leakage:** Expliquen que se detectaron variables redundantes derivadas del target (`num_eventos_historicos`) y se construyó una compuerta final para excluirlas del entrenamiento de los modelos finales.
3. **Calibración Basada en el Impacto Geográfico ($F_2$-Score):** Argumenten que una "falsa alarma" tiene un costo marginal comparado con una quebrada de alto riesgo no alertada. Por ello, el umbral de decisión se redujo a $0.35$ para maximizar el Recall.
4. **Pérdida Focal (Focal Loss) en el Modelo LSTM:** Indiquen que para series meteorológicas no se puede aplicar sobremuestreo sintético (SMOTE) directamente porque rompe la coherencia temporal de las lluvias físicas. Se utilizó Focal Loss para guiar el gradiente hacia la clase minoritaria de forma matemáticamente limpia.
