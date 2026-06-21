# 📋 Reporte Técnico de Arquitectura y Pipeline de Machine Learning

**Proyecto:** Modelo Predictivo de Susceptibilidad y Alerta Temprana de Huaicos en Lima Este (Perú)  
**Curso:** Big Data Analytics  
**Fase del Proyecto:** Diseño e Implementación del Pipeline Medallion Completo (Bronze → Silver → Gold → Modelos)  
**Objetivo del Documento:** Consolidar el trabajo realizado para su presentación al docente, detallando las etapas del pipeline, los notebooks generados, las variables creadas y las decisiones metodológicas de ingeniería de datos y modelado.

---

## 🏗️ 1. Arquitectura de Datos Global (Medallion Architecture)

Para asegurar la escalabilidad, reproducibilidad y gobernanza del proyecto de Big Data, se estructuró un pipeline basado en la **Arquitectura Medallion** utilizando **Databricks**, **Delta Lake** y **Unity Catalog Volumes**. Esta arquitectura limpia y refina los datos progresivamente desde su estado crudo hasta los conjuntos de características optimizados para el entrenamiento de modelos predictivos.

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
    NB01 --> T_Bronze[Tablas Delta Bronze: bronze_sinpad_georef, bronze_dem_metadatos, bronze_igp_estaciones, bronze_indeci_full, bronze_openmeteo_horario...]:::bronze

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
    T_Gold_Static & T_Gold_Temporal --> NB08[NB08: EDA Avanzado]:::gold

    %% Fase Modelos
    T_Gold_Static --> NB09[NB09: XGBoost Susceptibilidad]:::model
    T_Gold_Temporal --> NB10[NB10: LSTM Alerta Temprana]:::model
    NB09 & NB10 --> NB11[NB11: Evaluación y Comparación]:::model

    %% Validación Final
    NB11 --> NB12[NB12: Validación Model Readiness]:::prod
    NB12 --> Final[Modelos Finales Validados]:::prod
```

---

## 🥉 2. Fase Bronze: Ingesta, Auditoría e Integridad

Esta etapa se enfoca en verificar la validez técnica de la ingesta de las 7 fuentes de datos del equipo (DEM, GPM, IGP, INGEMMET, MODIS, Openmeteo y SINPAD) y unificar los históricos geoespaciales.

### Notebooks Implementados
1. **`NB00_bronze_ingesta_apis.ipynb` (Ingesta de APIs Dinámicas):**
   - Automatiza el consumo periódico y estructurado de las APIs climáticas (Open-Meteo) y sismológicas/geofísicas de sensores en tiempo real (IGP-CENDEHUA).
   - Registra de forma centralizada los registros procesados en la tabla Delta `ingestion_log`.
2. **`NB01_bronze_consolidation.ipynb` (Auditoría y Consolidación):**
   - Verifica el estado de la tabla `ingestion_log` asegurando la correcta ingesta de las 7 fuentes.
   - Realiza un inventario físico en el Volume (`dbutils.fs.ls()`).
   - Valida la integridad física de los GeoTIFFs de elevación con `rasterio` (CRS WGS84, dimensiones, resolución).
   - **Consolidación SINPAD:** Utiliza `geopandas` en Spark para unificar los shapefiles de emergencias georreferenciadas de 14 años (2010-2023) en una sola tabla estructurada.
3. **`NB02_bronze_quality_checks.ipynb` (Control de Calidad):**
   - Aplica reglas de completitud y valores nulos sobre `bronze_indeci_full`.
   - Implementa validación de rangos físicos y cuarentena automática para variables horarias de `bronze_openmeteo_horario` (humedad: $0\%\le x\le 100\%$, temperatura: $-10^\circ C\le x\le 45^\circ C$, precipitación $\ge 0$).
   - Valida la georreferenciación asegurando que los eventos estén ubicados dentro del Bounding Box de Lima Este: latitud `[-12.05, -11.75]` y longitud `[-76.85, -76.55]`.

### Tablas Delta Generadas en Bronze
* **`ingestion_log`:** Registro de ejecución de ingestas (source, timestamp, size, status, records).
* **`bronze_sinpad_georef`:** Shapefiles unificados (2010-2023) con metadatos de archivo de origen, año y centroides espaciales calculados.
* **Tablas Crudas Validadas:** `bronze_dem_metadatos`, `bronze_igp_estaciones`, `bronze_indeci_full`, `bronze_ingemmet_geologia`, `bronze_ingemmet_fallas`, `bronze_openmeteo_horario`.

---

## 🥈 3. Fase Silver: Limpieza, Clasificación y Variables Derivadas

Aquí los datos se transforman y se derivan variables ambientales, geomorfológicas y climáticas de resolución espacial homogénea.

### Notebooks y Variables Creadas

#### 3. NB03_silver_dem_terrain.ipynb — Procesamiento de Terreno (DEM)
Procesa los archivos GeoTIFF elevacionales de NASADEM y SRTMGL1 (resolución ~30m), calculando variables derivadas del relieve mediante gradientes de NumPy y álgebra de celdas.

* **Variables Calculadas:**
  - `elevacion_m`: Altitud media en metros.
  - `pendiente_grados`: Pendiente local del terreno medida en grados decimales ($0^\circ$ a $90^\circ$).
  - `curvatura_plan`: Curvatura del terreno perpendicular a la dirección de la pendiente (afecta la convergencia/divergencia de flujos de agua).
  - `curvatura_perfil`: Curvatura en dirección de la pendiente (afecta la aceleración del flujo).
  - `tri` (Terrain Ruggedness Index): Rugosidad local, calculada como la desviación estándar de la elevación en una ventana de celdas vecinas de $3\times3$.
  - `twi` (Topographic Wetness Index): Índice topográfico de humedad que modela la acumulación potencial de agua en función del área de contribución acumulada y la pendiente ($\ln(a / \tan(\beta))$).
  - `clase_pendiente` / `riesgo_pendiente`: Categorización del peligro por inclinación:
    - **Bajo:** $0^\circ - 5^\circ$
    - **Medio:** $5^\circ - 15^\circ$
    - **Alto:** $15^\circ - 30^\circ$
    - **Muy Alto:** $>30^\circ$
* **Tabla de Salida:** `silver_dem_terrain`

#### 4. NB04_silver_sinpad_events.ipynb — Procesamiento de Eventos (VARIABLE TARGET)
Normaliza y unifica el histórico consolidado para dar forma a la variable predictiva objetivo.

* **Variables Calculadas:**
  - `event_id`: Identificador único (UUID) del desastre.
  - `is_huaico`: **Variable Target** (1 si el tipo de evento registrado contiene "huaico", "aluvión" o "deslizamiento"; 0 si es otro evento de emergencia).
  - `fecha_evento`: Timestamp normalizado a formato estándar.
  - `longitud` / `latitud`: Coordenadas geográficas limpias de los eventos.
* **Tabla de Salida:** `silver_sinpad_events` (y `silver_sinpad_events_quarantine` para registros inválidos).

#### 5. NB05_silver_climate_weather.ipynb — Datos Climáticos y Precipitación
Procesa las series de reanálisis ERA5 y la precipitación satelital de NASA GPM, calculando las ventanas acumulativas de precipitaciones que gatillan los eventos.

* **Variables Calculadas:**
  - `precip_instantanea`: Lluvia en la hora registrada (mm/h).
  - `precip_3h`, `precip_6h`, `precip_24h`, `precip_72h`: Precipitaciones acumuladas en ventanas móviles de 3, 6, 24 y 72 horas previas, calculadas mediante Spark Windows (`rangeBetween` con epoch seconds).
  - `ndvi`: Índice de Vegetación de Diferencia Normalizada de MODIS, escalado por factor $0.0001$ y con filtro de nubes aplicado.
* **Tablas de Salida:** `silver_weather_hourly` (ERA5), `silver_gpm_precipitation` (NASA GPM) y `silver_ndvi` (MODIS).

#### 6. NB06_silver_geospatial_vectors.ipynb — Capas Vectoriales Geoespaciales
Estructura y normaliza elementos lineales y poligonales geoespaciales como soporte estático del territorio.

* **Variables Calculadas:**
  - `geometry_json`: Geometría vectorial estandarizada a GeoJSON string para total portabilidad.
  - `waterway`: Tipo de red hídrica (río, quebrada, canal).
  - `litologia` / `tipo_suelo`: Categoría geológica del suelo extraída de las capas de INGEMMET.
* **Tablas de Salida:** `silver_waterways`, `silver_fallas_geologicas`, `silver_geologia`.

---

## 🥇 4. Fase Gold: Integración Espacial Avanzada y EDA

Esta fase consolida las características (features) en un set unificado espacial y temporalmente, aplicando técnicas avanzadas de Big Data.

### Procesamiento y Features en Gold

#### 7. NB07_gold_feature_engineering.ipynb — Feature Engineering
Cruce espacial optimizado de los datos dinámicos y estáticos.
* **Apache Sedona & Fallback:** Integra Sedona para realizar joins espaciales eficientes (`ST_Within`, `ST_Distance`). Implementa un **fallback robusto** que calcula distancias ortodrómicas mediante una fórmula de Haversine vectorizada en Spark UDF en caso de ejecutarse en clústeres comunitarios sin Sedona inicializado.
* **Variables Calculadas:**
  - `dist_drenaje_m`: Distancia euclidiana/ortodrómica en metros desde el punto del DEM al río o quebrada más cercano (vía waterways).
  - `dist_falla_m`: Distancia en metros a la falla geológica activa más cercana.
  - `ndvi_promedio` / `ndvi_varianza`: Agregación espacial de la vegetación histórica para caracterizar la retención de agua por raíces.
  - `num_eventos_historicos` / `recurrencia_anual`: Cantidad de huaicos ocurridos en la misma celda de terreno históricamente.
* **Construcción del Dataset Dinámico:** Unión espacial-temporal que incluye muestras positivas (fechas y ubicaciones de eventos reales) y muestras negativas (ubicaciones con susceptibilidad donde no ocurrieron eventos en las mismas fechas), garantizando el balance temporal estricto del target.
* **Tablas de Salida:** 
  - `gold_features_susceptibility` (Dataset estático del territorio).
  - `gold_features_temporal` (Dataset dinámico temporal).

#### 8. NB08_gold_eda_features.ipynb — EDA Avanzado
Análisis de consistencia estadística antes del entrenamiento.
* **Análisis de Colinealidad (VIF):** Filtra variables altamente correlacionadas linealmente calculando el Factor de Inflación de la Varianza (VIF), descartando variables con $VIF > 10$ para evitar redundancia.
* **Cuantificación de Desbalance:** Mapeo de la distribución de clases, evidenciando el desbalance extremo aproximado de **$200:1$** (No-Huaico vs. Huaico).

---

## 🧠 5. Fase Modelos: Entrenamiento, Calibración y Evaluación

En la etapa de modelado se implementan dos aproximaciones complementarias enfocadas en mitigar el data leakage espacial/temporal y el desbalance extremo de clases.

### Estrategias de Modelado e Implementación

```
      ENTRENAMIENTO (70%)             VALIDACIÓN (15%)              TEST (15%)
┌──────────────────────────────┐┌───────────────────────────┐┌─────────────────────┐
│      Datos hasta 2020        ││    Años 2021 - 2023       ││    Años 2024+       │
│                              ││                           ││                     │
│  ┌───┐ ┌───┐ ┌───┐ ┌───┐     ││  ┌───┐ ┌───┐ ┌───┐        ││  ┌───┐ ┌───┐ ┌───┐  │
│  │B1 │ │B2 │ │B3 │ │B4 │     ││  │B5 │ │B6 │ │B7 │        ││  │B8 │ │B9 │ │B10│  │
│  └───┘ └───┘ └───┘ └───┘     ││  └───┘ └───┘ └───┘        ││  └───┘ └───┘ └───┘  │
│  Spatial Block CV (5 Folds)  ││  Ajuste Hiperparámetros   ││  Evaluación Final  │
│  sobre bloques geográficos   ││  Calibración Umbral (F2)  ││  Métricas: PR-AUC   │
└──────────────────────────────┘└───────────────────────────┘└─────────────────────┘
```

#### 9. NB09_model_xgboost_susceptibility.ipynb — Clasificador Estático (XGBoost)
Predice qué tan propensa es una celda del territorio a sufrir deslizamientos basándose exclusivamente en sus descriptores físicos y geomorfológicos.

* **Evitar Data Leakage Espacial:** Utiliza **Spatial Block Cross-Validation** agrupando la cuadrícula del DEM en bloques espaciales de $2\times2$ km. La partición de Cross-Validation (5 Folds con GroupKFold) separa los bloques, garantizando que el modelo no valide con celdas adyacentes a las de entrenamiento.
* **Optimización e Hiperparámetros (Optuna):** Optimización bayesiana de 50 trials enfocada en maximizar el área bajo la curva Precision-Recall (PR-AUC). Búsqueda sobre:
  - `scale_pos_weight` ($10$ a $200$ para contrapesar la clase minoritaria).
  - `learning_rate` ($0.01$ a $0.3$), `max_depth` ($3$ a $10$), `subsample` y `colsample_bytree`.
* **Calibración de Umbral probabilístico:** Se descarta el umbral estándar de $0.5$ debido al desbalance. Se encuentra el umbral que maximiza el **F2-Score** (pondera el Recall 4 veces más que la Precisión), priorizando detectar todas las quebradas peligrosas a costa de falsas alarmas controlables.
* **Explicabilidad (SHAP):** Incorpora `shap.TreeExplainer` para generar visualizaciones Beeswarm e importancia de variables basadas en contribución marginal, asegurando que el modelo tome decisiones basadas en lógica geomorfológica real (ej. mayor pendiente y cercanía a ríos aumentan el riesgo).

#### 10. NB10_model_lstm_early_warning.ipynb — Alerta Temprana Dinámica (LSTM)
Red neuronal temporal recurrente que evalúa acumulaciones horarias para disparar alertas a corto plazo.

* **Secuencias Temporales:** Crea ventanas deslizantes de **72 horas** de características dinámicas de lluvia y humedad para predecir la ocurrencia en un horizonte de **24 horas**.
* **Evitar Data Leakage Temporal:** Split cronológico estricto: Entrenamiento ($\le 2020$), Validación ($2021-2023$) y Prueba ($2024+$). La normalización `StandardScaler` ajusta su escala exclusivamente con los datos de entrenamiento y la aplica a validación y test.
* **Arquitectura de Red:** Red BiLSTM (LSTM Bidireccional) que procesa la secuencia temporal, combinada en una rama densa con los features estáticos de terreno (`elevacion`, `pendiente`, `dist_drenaje`) y unificada en capas de salida densas con Dropout ($0.3$).
* **Mitigación de desbalance (Focal Loss):** Compilación usando **Binary Focal Loss** (parámetro $\gamma = 2.0$) para enfocar el gradiente del modelo exclusivamente en los ejemplos difíciles y minoritarios (huaicos) sin requerir remuestreos sintéticos (como SMOTE directo), los cuales destruyen las correlaciones de la serie temporal física.

#### 11. NB11_model_evaluation_comparison.ipynb — Evaluación y Mapeo Final
* **Métricas de Evaluación Reportadas en Test (Independiente):**
  - **PR-AUC (Área bajo la curva Precision-Recall):** La métrica primaria (sensible a la clase minoritaria).
  - **F2-Score:** Métrica optimizada para el impacto geográfico (prioriza Recall).
  - **MCC (Matthews Correlation Coefficient):** Balance real del clasificador sobre desbalance extremo.
  - **Recall** (Exhaustividad) y **Precision** (Precisión).
* **Mapeo y Validación Cualitativa:** Aplica el XGBoost calibrado sobre la cuadrícula del DEM completo y proyecta el mapa final de susceptibilidad en Lima Este clasificado en riesgo **Bajo, Medio y Alto**, superponiendo los desastres reales del histórico para calcular el porcentaje de acierto en zonas de alta susceptibilidad.

---

## 🛠️ 6. Orquestación y Validación en Producción (Model Readiness)

Para asegurar la reproducibilidad, automatización y gobernanza científica en el clúster de Databricks, se incorporaron componentes de orquestación y validación final de datos libres de fuga de información (*leakage*):

* **`NB00_run_all_pipeline.py` (Orquestador Central):**
  - Controla la ejecución parametrizada y consecutiva de los 11 notebooks mediante scripts de automatización.
  - Genera y actualiza la tabla Delta `pipeline_execution_report` para registrar el estado (PASS/FAIL) y el tiempo total de ejecución por notebook.
* **`NB12_final_model_readiness_validation.py` (Compuerta Model Readiness):**
  - **Validación de Contratos de Esquema:** Asegura que los campos de las tablas Gold cumplan con los formatos y nombres requeridos, gestionando de forma tolerante la nomenclatura de coordenadas espaciales.
  - **Control Anti-Leakage:** Remueve explícitamente variables redundantes de recurrencia histórica que causan fuga directa de información sobre la variable objetivo (`num_eventos_historicos`, `recurrencia_anual`, `anios_con_evento`) antes de escribir en las tablas listas para entrenamiento (`gold_model_features_susceptibility` y `gold_model_features_temporal`).
  - **Prueba de Señal Predictiva:** Ejecuta un entrenamiento rápido de RandomForest sobre bloques espaciales con Spark ML para comprobar si las variables generadas tienen señal útil por encima de la prevalencia base, registrando el veredicto final en la tabla `final_model_readiness_report`.

---

## 📊 7. Tabla Resumen de Variables por Fase y Destino

| Fase | Tabla Delta Destino | Variables Clave Incluidas | Rol en el Proyecto / ML |
| :--- | :--- | :--- | :--- |
| **Bronze** | `bronze_sinpad_georef` | `anio`, `archivo_origen`, `latitud`, `longitud`, `geometry_wkt` | Consolidado histórico geoespacial |
| **Silver** | `silver_dem_terrain` | `elevacion_m`, `pendiente_grados`, `curvatura_plan`, `curvatura_perfil`, `twi`, `tri`, `riesgo_pendiente` | Descriptores estáticos geomorfológicos |
| **Silver** | `silver_sinpad_events` | `event_id`, `fecha_evento`, `distrito`, `is_huaico` | Variable Objetivo (Target) |
| **Silver** | `silver_weather_hourly` | `precip_instantanea`, `precip_3h`, `precip_6h`, `precip_24h`, `precip_72h`, `temp_2m`, `hum_2m`, `soil_moisture` | Predictores meteorológicos dinámicos |
| **Silver** | `silver_ndvi` | `ndvi` (filtrado de nubes MODIS) | Cobertura y retención vegetal |
| **Silver** | `silver_waterways` | `waterway` (río, quebrada), `name`, `geometry_json` | Red hidrográfica estática |
| **Gold** | `gold_features_susceptibility`| `elevacion_m`, `pendiente_grados`, `curvatura_plan`, `twi`, `tri`, `dist_drenaje_m`, `dist_falla_m`, `litologia`, `ndvi_promedio`, `num_eventos_historicos`, `is_huaico` | Dataset de entrenamiento del modelo estático (XGBoost) |
| **Gold** | `gold_features_temporal` | Secuencia horaria de lluvias acumuladas ($t$ a $t-72$), ndvi, variables estáticas del terreno, `is_huaico` | Dataset de entrenamiento del modelo temporal (BiLSTM) |

---

## 🧪 8. Resultados de Experimentación y Modelado Local

Para validar la consistencia de los datos base disponibles y la viabilidad del modelado, se corrió una fase de experimentación local sobre un dataset consolidado de **7,670 registros** (con **7.7%** de prevalencia de la clase huaico `is_huaico = 1`).

### Métricas de Clasificación en el Conjunto de Prueba
Se evaluaron tres modelos con los datos locales, obteniendo el siguiente comparativo:

| Modelo | F2-Score | F1-Score | Precision | Recall | AUC-ROC | Avg Precision |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **XGBoost** | **1.0000** | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **Random Forest** | **1.0000** | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **Regresión Logística** | **0.9051** | 0.8195 | 0.7079 | 0.9728 | 0.9969 | 0.9690 |

### Importancia de las Características (Feature Importance)
El análisis del modelo Random Forest evidenció que las variables climáticas de precipitación acumulada concentran el mayor peso predictivo, lo cual valida la física del fenómeno:
1. **`precipitation_sum`** (Importancia: 55.91%)
2. **`prec_acum_3d`** (Importancia: 23.43%)
3. **`prec_acum_7d`** (Importancia: 9.57%)
4. **`prec_intensidad`** (Importancia: 4.07%)
5. **`prec_acum_15d`** (Importancia: 2.37%)

*Nota de Precaución:* Las métricas perfectas ($1.0$) en los modelos basados en árboles confirman la existencia de una alta autocorrelación espacial y potencial leakage si no se aíslan bloques territoriales. Esto justifica por qué el pipeline definitivo en Databricks implementa la compuerta de validación espacial GroupKFold (`NB12`) y remueve las variables históricas sospechosas de leakage.

---

## 💡 9. Puntos Clave para Destacar y Discutir con el Profesor

Para enriquecer el feedback del profesor, sugerimos centrar la discusión en las siguientes decisiones críticas de ingeniería y ciencia de datos que hemos implementado:

> [!IMPORTANT]
> **1. Spatial Block Cross-Validation (Evitar Data Leakage Espacial):**
> Explicar que un simple K-Fold aleatorio provocaría sobreajuste y métricas infladas artificialmente, debido a la alta correlación espacial de celdas vecinas en el DEM. Al agrupar en bloques de $2\times2$ km con `GroupKFold`, garantizamos que el modelo sea evaluado en zonas geográficamente aisladas de las de entrenamiento, modelando correctamente la capacidad de generalización espacial.

> [!TIP]
> **2. Binary Focal Loss vs. SMOTE temporal (Desbalance Extremo):**
> Destacar que al tener un desbalance extremo de $200:1$, aplicar algoritmos de sobremuestreo sintético (SMOTE) directamente sobre series de tiempo destruye la coherencia física de los acumulados meteorológicos. El uso de **Focal Loss** en la red neuronal LSTM y el ajuste de **`scale_pos_weight`** en XGBoost guían los gradientes del modelo para dar más peso al error en la clase huaico de forma natural y matemáticamente limpia.

> [!WARNING]
> **3. Calibración del Umbral con F2-Score:**
> Discutir que en problemas de alerta de desastres humanos y materiales, la precisión tradicional es secundaria. Una "falsa alarma" (falso positivo) tiene un costo operativo marginal comparado con una quebrada no detectada (falso negativo), el cual resulta catastrófico. La calibración del umbral maximizando el $F_2\text{-Score}$ asegura priorizar el Recall sin sacrificar la estabilidad del modelo.

> [!NOTE]
> **4. Integración y Gobernanza en MLflow:**
> Explicar que todo el ciclo de vida del modelo (hiperparámetros de Optuna, curvas Precision-Recall generadas, matrices de confusión y artefactos SHAP) se registra dinámicamente en experimentos compartidos en MLflow, facilitando la auditoría de los modelos entrenados y su posterior puesta en producción (Model Registry).
