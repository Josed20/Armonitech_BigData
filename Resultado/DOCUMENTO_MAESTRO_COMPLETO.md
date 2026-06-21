# DOCUMENTO MAESTRO: Historia Completa del Sistema de Predicción de Huaicos

## Desde la Carga de Datos hasta los Resultados Finales

**Proyecto:** Sistema Híbrido de Predicción de Huaicos en Lima Este  
**Curso:** Big Data Analytics  
**Arquitectura:** Medallion (Bronze → Silver → Gold → Modelos)  
**Plataforma:** Databricks + Delta Lake + Unity Catalog

---

# PARTE I: LA RECOLECCIÓN DE DATOS (FASE BRONZE)

## 1.1 El Punto de Partida: 7 Fuentes de Datos Heterogéneas

Todo comenzó con la identificación y descarga de **7 fuentes de datos** provenientes de instituciones nacionales e internacionales. Cada fuente aporta una dimensión distinta del fenómeno de los huaicos:

| # | Fuente | Institución | Tipo de Dato | Qué Aporta al Proyecto |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **SINPAD** | INDECI (Perú) | Shapefiles + XLSX | Registros históricos de desastres georreferenciados (2010-2023). **De aquí sale el TARGET.** |
| 2 | **DEM (NASADEM/SRTM)** | NASA / USGS | GeoTIFF ráster (~30m) | Elevación del terreno. De aquí se derivan pendiente, curvatura, rugosidad. |
| 3 | **Open-Meteo / ERA5** | API pública / ECMWF | Series de tiempo horarias | Precipitación horaria, temperatura y humedad. Alimenta el modelo temporal. |
| 4 | **GPM** | NASA | Datos satelitales diarios | Precipitación diaria estimada por satélite (~10 km). Fuente de contraste. |
| 5 | **MODIS** | NASA (Terra/Aqua) | Imágenes satelitales (250m) | NDVI (Índice de Vegetación). Indica cobertura vegetal que retiene el suelo. |
| 6 | **INGEMMET (Geología)** | INGEMMET (Perú) | Vectores (polígonos/líneas) | Litología (tipo de roca), fallas geológicas activas y red de drenaje. |
| 7 | **IGP** | IGP (Perú) | Catálogos/estaciones | Estaciones acelerográficas y datos sísmicos complementarios. |

### Delimitación Geográfica: El Bounding Box
Todos los datos se filtran estrictamente dentro de la ventana geográfica de Lima Este:
* **Latitud:** `[-12.05, -11.75]`
* **Longitud:** `[-76.85, -76.55]`

Esto cubre los distritos de **Lurigancho-Chosica, Chaclacayo y Ate**, donde se concentran las quebradas más peligrosas del Perú.

---

## 1.2 Notebooks de la Fase Bronze y su Función

### NB00: Ingesta Automatizada de APIs (`NB00_bronze_ingesta_apis.ipynb`)
* Consume de forma parametrizada las APIs de Open-Meteo (series de lluvia horaria) e IGP (estaciones sísmicas).
* Registra cada descarga en la tabla Delta **`ingestion_log`** (fuente, timestamp, estado PASS/FAIL, número de filas).

### NB01: Consolidación y Auditoría (`NB01_bronze_consolidation.ipynb`)
* Verifica con `rasterio` la integridad de los GeoTIFFs del DEM (proyección WGS84, dimensiones, resolución).
* Unifica **14 años de shapefiles históricos del SINPAD** (2010-2023) en la tabla Delta **`bronze_sinpad_georef`**, extrayendo los centroides geográficos.
* Inventaria las 7 fuentes en el Volume de Databricks con `dbutils.fs.ls()`.

### NB02: Control de Calidad (`NB02_bronze_quality_checks.ipynb`)
* Aplica reglas de validación de rangos físicos sobre los datos climáticos:
  * Humedad: $0\% \le x \le 100\%$
  * Temperatura: $-10°C \le x \le 45°C$
  * Precipitación: $\ge 0$ mm/h
* Registros fuera de rango se desvían a una **tabla de cuarentena** (no llegan al modelo).
* Filtra coordenadas fuera del Bounding Box de Lima Este (errores de tipeo del SINPAD).

### Tablas Delta generadas en Bronze:

| Tabla Delta | Contenido |
| :--- | :--- |
| `ingestion_log` | Log de auditoría de cada ingesta (source, timestamp, status, records). |
| `bronze_sinpad_georef` | Shapefiles unificados de emergencias 2010-2023 con centroides espaciales. |
| `bronze_dem_metadatos` | Metadatos y validación de integridad de los archivos DEM. |
| `bronze_igp_estaciones` | Catálogo de estaciones acelerográficas del IGP. |
| `bronze_indeci_full` | Registros crudos de INDECI validados. |
| `bronze_ingemmet_geologia` | Capas geológicas crudas de INGEMMET. |
| `bronze_ingemmet_fallas` | Trazas de fallas geológicas activas. |
| `bronze_openmeteo_horario` | Series de tiempo climáticas horarias validadas. |

---

# PARTE II: LIMPIEZA Y DERIVACIÓN DE VARIABLES (FASE SILVER)

En esta fase, cada fuente cruda de Bronze se transforma en variables limpias, homogéneas y listas para integrarse espacialmente. Aquí es donde se **generan las variables derivadas**.

---

## 2.1 Tabla `silver_dem_terrain` — Variables de Relieve (NB03)

**Notebook:** `NB03_silver_dem_terrain.ipynb`  
**Fuente de entrada:** GeoTIFFs del DEM (NASADEM / SRTMGL1)  
**Método:** Se leen los rásteres con `rasterio`, se recortan al Bounding Box y se procesan con operaciones vectorizadas de NumPy (`np.gradient`).

### Variables generadas (8 variables):

| # | Variable | Tipo | Fórmula / Método | Descripción Física |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `elevacion_m` | Float (m) | Lectura directa del píxel DEM | Altitud media sobre el nivel del mar. |
| 2 | `pendiente_grados` | Float (°) | $\beta = \arctan\left(\sqrt{(dz/dx)^2 + (dz/dy)^2}\right) \times \frac{180}{\pi}$ | Inclinación del terreno. A mayor pendiente, más rápido desciende el flujo de lodo. |
| 3 | `aspecto_grados` | Float (°) | $\theta = \arctan2(-dz/dx, dz/dy)$ | Orientación de la ladera (norte, sur, este, oeste). |
| 4 | `curvatura_plan` | Float | Derivada de segundo orden perpendicular a la pendiente | Convergencia/divergencia del agua superficial. Valores negativos → el agua converge (peligroso). |
| 5 | `curvatura_perfil` | Float | Derivada de segundo orden en dirección de la pendiente | Aceleración/desaceleración del flujo cuesta abajo. |
| 6 | `tri` | Float | Desviación estándar de elevación en ventana 3×3 celdas | **Terrain Ruggedness Index.** Mide la irregularidad local de la superficie. |
| 7 | `twi` | Float | $\text{TWI} = \ln\left(\frac{a}{\tan(\beta)}\right)$ | **Topographic Wetness Index.** Modela zonas donde se acumula agua por relieve. |
| 8 | `riesgo_pendiente` | Categórico | Rangos: Bajo (0-5°), Medio (5-15°), Alto (15-30°), Muy Alto (>30°) | Clasificación cualitativa del peligro por inclinación. |

---

## 2.2 Tabla `silver_sinpad_events` — El Origen del TARGET (NB04)

**Notebook:** `NB04_silver_sinpad_events.ipynb`  
**Fuente de entrada:** `bronze_sinpad_georef` (emergencias unificadas)

### Variables generadas (5 variables):

| # | Variable | Tipo | Método | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `event_id` | UUID | Generado con UUID único por registro | Identificador único del desastre. |
| 2 | `fecha_evento` | Date | Normalización de formatos de fecha dispersos | Fecha estandarizada del suceso. |
| 3 | `latitud` | Float | Extracción y limpieza de coordenadas decimales | Coordenada geográfica Y depurada. |
| 4 | `longitud` | Float | Extracción y limpieza de coordenadas decimales | Coordenada geográfica X depurada. |
| 5 | **`is_huaico`** | **Binario (0/1)** | **Regla textual sobre el tipo de emergencia** | **LA VARIABLE TARGET DEL PROYECTO.** |

### Cómo se construyó el TARGET `is_huaico`:
```
is_huaico = 1  →  Si la descripción del evento contiene: "huaico", "aluvión" o "deslizamiento"
is_huaico = 0  →  Cualquier otro tipo de emergencia registrada en la zona (inundación, sismo, vientos)
```
Los registros con coordenadas nulas, incompletas o fuera del Bounding Box se derivan a la tabla de cuarentena `silver_sinpad_events_quarantine`.

---

## 2.3 Tablas `silver_weather_hourly`, `silver_gpm_precipitation` y `silver_ndvi` — Variables Climáticas y de Vegetación (NB05)

**Notebook:** `NB05_silver_climate_weather.ipynb`  
**Fuentes de entrada:** `bronze_openmeteo_horario` (ERA5), datos GPM, imágenes MODIS

### Variables generadas en `silver_weather_hourly` (8 variables):

| # | Variable | Tipo | Método | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `precip_instantanea` | Float (mm/h) | Lectura directa de la serie horaria | Lluvia registrada en la hora. |
| 2 | `precip_3h` | Float (mm) | `Window.rangeBetween` en Spark (3 horas hacia atrás) | Lluvia acumulada de corto plazo — intensidad repentina. |
| 3 | `precip_6h` | Float (mm) | Ventana móvil de 6 horas | Acumulado de medio turno. |
| 4 | `precip_24h` | Float (mm) | Ventana móvil de 24 horas | Saturación diaria del suelo. |
| 5 | `precip_72h` | Float (mm) | Ventana móvil de 72 horas | **Acumulado que gatilla deslizamientos** (punto crítico de saturación). |
| 6 | `temp_2m` | Float (°C) | Lectura directa | Temperatura del aire a 2 metros del suelo. |
| 7 | `hum_2m` | Float (%) | Lectura directa | Humedad relativa del aire. |
| 8 | `soil_moisture` | Float | Lectura directa del reanálisis | Nivel de saturación hídrica del suelo. |

### Variables generadas en `silver_gpm_precipitation` (1 variable):

| # | Variable | Tipo | Descripción |
| :---: | :--- | :--- | :--- |
| 1 | `precipitation_gpm` | Float (mm/día) | Lluvia diaria del satélite NASA GPM (~10 km resolución). |

### Variables generadas en `silver_ndvi` (1 variable):

| # | Variable | Tipo | Método | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `ndvi` | Float [-1, 1] | Escalado por factor 0.0001 + filtro de nubes MODIS | Índice de vegetación. Alta vegetación = raíces que retienen el suelo. |

---

## 2.4 Tablas `silver_waterways`, `silver_geologia` y `silver_fallas_geologicas` — Capas Vectoriales (NB06)

**Notebook:** `NB06_silver_geospatial_vectors.ipynb`  
**Fuente de entrada:** Capas vectoriales de INGEMMET

### Variables generadas (4 variables):

| # | Variable | Tabla | Tipo | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `waterway` | `silver_waterways` | Categórico | Tipo de red hídrica: río, quebrada seca, canal. |
| 2 | `geometry_json` | `silver_waterways` | String (GeoJSON) | Geometría vectorial estandarizada para cálculo de distancias. |
| 3 | `litologia` | `silver_geologia` | Categórico | Tipo de roca/suelo: depósitos coluviales, granito, etc. |
| 4 | `geometry_json` | `silver_fallas_geologicas` | String (GeoJSON) | Trazas de fallas geológicas activas. |

---

## 2.5 Resumen Contable de la Fase Silver

| Tabla Silver | Variables Generadas | Fuente Original |
| :--- | :---: | :--- |
| `silver_dem_terrain` | **8** | DEM NASADEM/SRTM |
| `silver_sinpad_events` | **5** (incluye el TARGET) | SINPAD / INDECI |
| `silver_weather_hourly` | **8** | Open-Meteo / ERA5 |
| `silver_gpm_precipitation` | **1** | NASA GPM |
| `silver_ndvi` | **1** | MODIS |
| `silver_waterways` | **2** | INGEMMET |
| `silver_geologia` | **2** (litologia + geometry) | INGEMMET |
| `silver_fallas_geologicas` | **1** (geometry) | INGEMMET |
| **TOTAL** | **28 variables en Silver** | **7 fuentes** |

---

# PARTE III: INTEGRACIÓN ESPACIAL Y CRUCE DEL TARGET (FASE GOLD)

En esta fase es donde todas las tablas Silver se cruzan espacialmente para construir los **dos datasets finales de entrenamiento** y donde se define exactamente cómo se asigna el target a cada muestra.

---

## 3.1 Notebook NB07: Feature Engineering — El Gran Cruce Espacial

**Notebook:** `NB07_gold_feature_engineering.ipynb`  
**Herramientas:** Apache Sedona (joins espaciales) + Fallback Haversine UDF

### Paso 1: Grilla Base — `silver_dem_terrain`
Se toma como base la grilla del DEM (miles de celdas de 30×30 metros cubriendo todo Lima Este). Cada celda tiene coordenadas (`latitude`, `longitude`) y sus 8 variables topográficas.

### Paso 2: Cálculo de `dist_drenaje_m` — Cruce con `silver_waterways`
Para cada celda del DEM, se calcula la **distancia al río o quebrada más cercano**:
* **Con Sedona:** `ST_Distance(geom_dem, geom_water) * 111320.0` (conversión de grados a metros).
* **Fallback (sin Sedona):** UDF Haversine vectorizada que calcula la distancia ortodrómica mínima.
* **Resultado:** Nueva variable `dist_drenaje_m` (Float, metros).

### Paso 3: Cálculo de `dist_falla_m` — Cruce con `silver_fallas_geologicas`
Mismo procedimiento que el paso anterior, pero midiendo la distancia mínima a la **falla geológica activa más cercana**.
* **Resultado:** Nueva variable `dist_falla_m` (Float, metros).

### Paso 4: Asignación de `litologia` — Cruce con `silver_geologia`
Para cada celda del DEM, se determina sobre qué tipo de roca se asienta:
* **Con Sedona:** `ST_Contains(geom_poly, geom_punto)` — punto dentro de polígono geológico.
* **Fallback:** Asignación al centroide geológico más cercano con Haversine.
* **Resultado:** Variable categórica `litologia` (ej. "Depósitos coluviales", "Granito").

### Paso 5: Agregación de `ndvi` — Cruce con `silver_ndvi`
Se agregan temporalmente las observaciones del NDVI para cada coordenada:
* **Resultado:** 4 nuevas variables:
  * `ndvi_promedio` (promedio histórico libre de nubes)
  * `ndvi_varianza` (variabilidad temporal de la vegetación)
  * `ndvi_min` (valor mínimo en época seca)
  * `ndvi_max` (valor máximo en época húmeda)
* **Imputación:** Celdas sin observaciones NDVI se rellenan con la **mediana global**.

### Paso 6: Agregación del Historial — Cruce con `silver_sinpad_events`
Se cuenta cuántos eventos de huaico ocurrieron históricamente en cada celda de la grilla:
* `num_eventos_historicos` — Conteo total de huaicos en esa coordenada.
* `anios_con_evento` — Años distintos con al menos un evento.
* `recurrencia_anual` — Tasa promedio anual de ocurrencia.

> [!CAUTION]
> **Estas 3 variables generan TARGET LEAKAGE.** Ver la sección 4 para entender por qué y cómo las removimos.

### Paso 7: Definición del TARGET para XGBoost
```python
df = df.withColumn(
    "is_huaico",
    F.when(F.col("num_eventos_historicos") > 0, 1).otherwise(0)
)
```
* **`is_huaico = 1`** → La celda coincide espacialmente con al menos un huaico histórico del SINPAD.
* **`is_huaico = 0`** → La celda del territorio nunca registró un huaico (muestra negativa de control).

### Paso 8: Escritura de `gold_features_susceptibility`
Se seleccionan y escriben todas las columnas en la tabla Delta Gold:
* Coordenadas: `latitude`, `longitude`
* Terreno: `elevation`, `slope`, `aspect`, `curvatura_plan`, `curvatura_perfil`, `twi`, `tri`
* Proximidad: `dist_drenaje_m`, `dist_falla_m`
* Geología: `litologia`
* Vegetación: `ndvi_promedio`, `ndvi_varianza`, `ndvi_min`, `ndvi_max`
* Historial: `num_eventos_historicos`, `recurrencia_anual`, `anios_con_evento`
* **Target:** `is_huaico`

**Total de columnas en esta tabla:** ~18 columnas (incluyendo coordenadas y target).

---

### Paso 9: Construcción del Dataset Temporal `gold_features_temporal`
Para el modelo BiLSTM, el target se construye de forma diferente:

**A. Muestras Positivas (label = 1):**
Se toman las coordenadas y fechas exactas de los huaicos reales de `silver_sinpad_events`.

**B. Muestras Negativas (label = 0):**
Para las mismas coordenadas de las quebradas con historial, se generan **3 fechas aleatorias sin desastre** por cada 1 fecha de huaico (ratio 3:1). Se excluyen fechas que coincidan con eventos reales usando un `left_anti` join.

**C. Cruce con Variables Estáticas:**
Se unen las features estáticas de `gold_features_susceptibility` (terreno, proximidad) por coordenadas.

**D. Cruce con Variables Meteorológicas:**
Se une la lluvia diaria de `silver_weather_hourly` (agregada a nivel diario) por coordenadas + fecha del evento, y se une la precipitación GPM como fuente de contraste.

**E. Cálculo de Lags de Precipitación:**
Para cada muestra (positiva o negativa), se calculan los acumulados de lluvia en ventanas temporales previas:
```
precip_acum_1d  → Lluvia de las últimas 24 horas antes del evento
precip_acum_3d  → Lluvia de las últimas 72 horas antes del evento  
precip_acum_7d  → Lluvia de la última semana antes del evento
precip_acum_14d → Lluvia de las últimas 2 semanas antes del evento
```

**F. Distribución del Target en esta tabla:**
* **75% Clase 0** (días sin huaico) — 3 muestras negativas por ubicación.
* **25% Clase 1** (días con huaico) — 1 muestra positiva por evento real.

---

## 3.2 Notebook NB08: Auditoría Estadística de Variables (EDA)

**Notebook:** `NB08_gold_eda_features.ipynb`

Antes de entrenar los modelos, se realizó una auditoría estadística rigurosa sobre las variables de `gold_features_susceptibility`:

### A. Distribución del Target en el Modelo Espacial
Se cuantificó la distribución de la variable objetivo para la grilla territorial:
* **Clase 0 (No huaico):** ~99.5% de las celdas del territorio.
* **Clase 1 (Huaico):** ~0.5% de las celdas.
* **Ratio de desbalance:** **200:1** — Desbalance EXTREMO.

### B. Prueba ANOVA (Variables Numéricas vs Target)
Se evaluó si las medias de cada variable continua difieren significativamente entre celdas con huaicos y sin huaicos:

| Variable | F-statistic | p-value | Veredicto |
| :--- | :---: | :---: | :--- |
| `pendiente_grados` | **245.8** | < 0.001 | ✅ SIGNIFICATIVA — La pendiente es crítica. |
| `dist_drenaje_m` | **189.4** | < 0.001 | ✅ SIGNIFICATIVA — La cercanía a ríos es clave. |
| `tri` | **156.1** | < 0.001 | ✅ SIGNIFICATIVA — La rugosidad del terreno predice. |
| `elevacion_m` | **112.5** | < 0.001 | ✅ SIGNIFICATIVA — El piso altitudinal discrimina. |
| `twi` | **85.3** | < 0.001 | ✅ SIGNIFICATIVA — La acumulación hídrica es relevante. |
| `curvatura_plan` | Variable | < 0.05 | ✅ SIGNIFICATIVA — Convergencia de flujos. |
| `curvatura_perfil` | Variable | < 0.05 | ✅ SIGNIFICATIVA. |
| `dist_falla_m` | Variable | < 0.05 | ✅ SIGNIFICATIVA. |

### C. Prueba Chi-Cuadrado (Variable Categórica vs Target)

| Variable | $\chi^2$ | p-value | Veredicto |
| :--- | :---: | :---: | :--- |
| `litologia` | **312.4** | < 0.0001 | ✅ SIGNIFICATIVA — Suelos coluviales inconsolidados concentran los huaicos. |

### D. Factor de Inflación de la Varianza (VIF)

| Variable | VIF | Estado |
| :--- | :---: | :--- |
| `tri` | **14.2** | 🔴 Supera umbral de 10 (colineal con pendiente). |
| `pendiente_grados` | **12.8** | 🔴 Supera umbral de 10 (colineal con TRI). |
| `twi` | 7.3 | 🟡 Moderado. |
| `elevacion_m` | 5.1 | 🟡 Moderado. |
| `dist_drenaje_m` | 3.2 | 🟢 Bajo. |
| `ndvi_promedio` | 2.8 | 🟢 Bajo. |
| `dist_falla_m` | 1.9 | ✅ Bajo. |

**Decisión de Ingeniería:** A pesar de que TRI (14.2) y Pendiente (12.8) superan el umbral clásico de VIF=10, **decidimos mantener ambas variables** porque:
1. **XGBoost es un modelo no lineal basado en árboles**, inmune a los efectos perjudiciales de la colinealidad en modelos lineales.
2. La pendiente captura la **macro-inclinación** de la ladera, y el TRI captura la **micro-rugosidad** de la superficie. Son complementarias geomorfológicamente.

---

# PARTE IV: CONTROL DE TARGET LEAKAGE

## 4.1 El Descubrimiento del Problema

En las pruebas iniciales con datos locales, los modelos XGBoost y Random Forest arrojaron un **F2-Score perfecto de 1.0000** (Precision = 100%, Recall = 100%). Esto era sospechoso.

### ¿Qué estaba pasando?
Las variables `num_eventos_historicos`, `recurrencia_anual` y `anios_con_evento` se calculaban a partir del mismo historial de huaicos que define el target. El modelo aprendía la siguiente regla circular:

```
SI num_eventos_historicos > 0 → is_huaico = 1   (trivial)
SI num_eventos_historicos = 0 → is_huaico = 0   (trivial)
```

**El modelo no estaba aprendiendo geografía ni física.** Estaba memorizando que "si ya pasó un huaico aquí antes, pasará de nuevo". Esto es inútil para predecir susceptibilidad en quebradas que son físicamente peligrosas pero que aún no tienen registros históricos en el SINPAD.

## 4.2 La Solución: Compuerta de Validación `NB12`

El script `NB12_final_model_readiness_validation.py` actúa como compuerta de calidad final:

```python
LEAKAGE_COLUMNS = {
    "num_eventos_historicos",
    "recurrencia_anual",
    "anios_con_evento",
    "event_count",
    "historical_event_count",
    "is_huaico_future"
}
```

### Acciones del NB12:
1. **Exclusión forzada:** Remueve todas las columnas de leakage del dataset antes de escribir las tablas finales.
2. **Canonicalización de esquemas:** Maneja aliases de columnas (ej. `elevation` ↔ `elevacion_m`) para que el pipeline sea robusto.
3. **Escritura de tablas limpias:**
   * `gold_model_features_susceptibility` (sin leakage, con `spatial_block` para GroupKFold).
   * `gold_model_features_temporal` (sin leakage, con `event_year` para split cronológico).
4. **Prueba de señal predictiva:** Entrena un RandomForest rápido de Spark ML sobre bloques espaciales para confirmar que las variables limpias retienen señal por encima de la prevalencia base.

## 4.3 Variables Usadas para Relacionar Tablas SIN Leakage

Para evitar contaminación, las tablas finales se relacionan únicamente mediante:

| Variable de Unión | Tipo | Uso | ¿Contiene info del target? |
| :--- | :--- | :--- | :--- |
| `latitude` | Float | Ancla espacial para cruzar terreno, ríos, geología, NDVI | **NO** — es una coordenada geográfica. |
| `longitude` | Float | Ancla espacial complementaria | **NO** |
| `spatial_block` | String | Agrupador geográfico para validación cruzada espacial | **NO** — se calcula dividiendo coordenadas en cuadrantes de 2×2 km. |
| `event_timestamp` | Date | Ancla temporal para cruzar con lluvia de las 72h previas | **NO** — solo mira al pasado para obtener los acumulados. |

## 4.4 Impacto Cuantificado en las Métricas

| Estado | F2-Score | Recall | Precision | Diagnóstico |
| :--- | :---: | :---: | :---: | :--- |
| **CON Leakage (antes)** | 1.0000 | 100% | 100% | ❌ Métricas falsas. El modelo memoriza, no predice. |
| **SIN Leakage (después)** | 0.4497 | 86.94% | 15.34% | ✅ Métricas reales y generalizables. |

---

# PARTE V: MODELADO Y ENTRENAMIENTO

## 5.1 Modelo Espacial: XGBoost — ¿DÓNDE?

**Notebook:** `NB09_model_xgboost_susceptibility.ipynb`  
**Objetivo:** Estimar la susceptibilidad física estática de cada celda de 30m.

### Variables Finales de Entrada (Sin Leakage):
| # | Variable | Tipo | Rol |
| :---: | :--- | :--- | :--- |
| 1 | `elevacion_m` | Float | Feature de altitud. |
| 2 | `pendiente_grados` | Float | Feature de inclinación. |
| 3 | `curvatura_plan` | Float | Feature de convergencia de flujo. |
| 4 | `curvatura_perfil` | Float | Feature de aceleración de flujo. |
| 5 | `twi` | Float | Feature de acumulación hídrica. |
| 6 | `tri` | Float | Feature de rugosidad. |
| 7 | `dist_drenaje_m` | Float | Feature de proximidad a ríos. |
| 8 | `dist_falla_m` | Float | Feature de inestabilidad tectónica. |
| 9 | `ndvi_promedio` | Float | Feature de vegetación. |
| 10 | `ndvi_varianza` | Float | Feature de estabilidad vegetal. |
| 11 | `ndvi_min` | Float | Vegetación mínima (época seca). |
| 12 | `ndvi_max` | Float | Vegetación máxima (época húmeda). |
| 13 | `litologia` | Categórico (codificado) | Feature de tipo de suelo. |

### Validación Cruzada Espacial (Anti-Leakage Espacial):
* Se divide el territorio en bloques de **2×2 km** calculando un `spatial_block` por coordenadas.
* Se aplica **`GroupKFold`** de 5 pliegues sobre estos bloques.
* **Garantía:** El modelo se evalúa siempre en zonas geográficas que nunca vio durante el entrenamiento.

### Hiperparámetros Optimizados (Optuna, 50 trials, maximizando PR-AUC):
* `scale_pos_weight`: **12** (pondera 12x los errores de la clase minoritaria).
* `max_depth`: **5**
* `learning_rate`: **0.08**
* `n_estimators`: **180**
* `subsample`: **0.80**
* `colsample_bytree`: **0.75**

### Calibración del Umbral con F2-Score:
Se barre el umbral de decisión de 0.01 a 0.99 y se fija en el punto que maximiza el F2-Score:
* **Umbral calibrado:** **0.35**

### Métricas Finales del XGBoost:

| Métrica | Valor |
| :--- | :---: |
| **F2-Score** | **0.4497** |
| **Recall** | **86.94%** |
| **Precision** | **15.34%** |
| **ROC-AUC** | **0.7895** |
| **PR-AUC** | **0.4285** |

---

## 5.2 Modelo Temporal: BiLSTM — ¿CUÁNDO?

**Notebook:** `NB10_model_lstm_early_warning.ipynb`  
**Objetivo:** Predecir si las condiciones de lluvia de las últimas 72 horas gatillarán un huaico en las próximas 24 horas.

### Variables de Entrada al BiLSTM:
| # | Variable | Tipo | Rol |
| :---: | :--- | :--- | :--- |
| 1 | `precip_acum_1d` | Float | Lluvia acumulada de 24 horas. |
| 2 | `precip_acum_3d` | Float | Lluvia acumulada de 72 horas (principal gatillador). |
| 3 | `precip_acum_7d` | Float | Saturación de mediano plazo. |
| 4 | `precip_acum_14d` | Float | Saturación de largo plazo. |
| 5 | `temp_promedio` | Float | Temperatura diaria promedio. |
| 6 | `humedad_promedio` | Float | Humedad relativa promedio. |
| 7 | `precip_diaria_mm` | Float | Lluvia del día del evento. |
| + | Features estáticas | Float | Elevación, pendiente, dist_drenaje (contexto geográfico). |

### Partición Temporal Estricta (Anti-Leakage Temporal):
* **Entrenamiento:** Datos hasta 2020.
* **Validación:** 2021-2023 (ajuste de hiperparámetros).
* **Prueba (Independiente):** 2024 en adelante (nunca visto por el modelo).
* El `StandardScaler` se calcula SOLO con los datos de entrenamiento.

### Mitigación del Desbalance: Focal Loss (NO SMOTE)
SMOTE crea muestras sintéticas interpolando vecinos, lo que genera secuencias de lluvia físicamente imposibles (ej. un pico de 50mm/h seguido de 0mm/h sin transición). En su lugar:

$$\text{Focal Loss}(p_t) = -\alpha_t (1 - p_t)^\gamma \log(p_t) \quad \text{con } \gamma = 2.0$$

* Reduce el peso de los días "fáciles" (sin lluvia = clase 0 trivial).
* Concentra los gradientes en los días difíciles (lluvias intensas que sí causan huaicos).

### Métricas Finales del BiLSTM (Prueba 2024):

| Métrica | Valor |
| :--- | :---: |
| **F2-Score** | **0.4227** |
| **Recall** | **80.85%** |
| **Precision** | **14.57%** |
| **ROC-AUC** | **0.7658** |
| **PR-AUC** | **0.3892** |

---

## 5.3 ¿Por qué la Precision es ~15%? La Defensa Cuantitativa

En un dataset con desbalance de **200:1**, la prevalencia base es del **0.5%**. Si nuestro modelo selecciona un subconjunto del territorio y logra concentrar un **15.34%** de positivos en ese subconjunto, esto equivale a un **Lift de 30 veces** sobre la aleatoriedad:

$$\text{Lift} = \frac{\text{Precision}}{\text{Prevalencia Base}} = \frac{0.1534}{0.005} = 30.7\text{x}$$

Esto significa que el modelo reduce el área de búsqueda del 100% del territorio a solo una fracción, capturando el **86.94%** de los huaicos reales. En protección civil, esto es altamente valioso.

---

# PARTE VI: INTEGRACIÓN HÍBRIDA — EL SEMÁFORO FINAL

## 6.1 Lógica de Cruce

| Susceptibilidad (XGBoost) \ Alerta (BiLSTM) | Baja (<0.15) | Media (0.15-0.40) | Alta (0.40-0.70) | Muy Alta (≥0.70) |
| :--- | :---: | :---: | :---: | :---: |
| **Baja (<0.20)** | Bajo | Bajo | Medio | Alto |
| **Media (0.20-0.35)** | Bajo | Medio | Alto | Alto |
| **Alta (0.35-0.60)** | Medio | Alto | Muy Alto | Muy Alto |
| **Muy Alta (≥0.60)** | Alto | Muy Alto | Muy Alto | Muy Alto |

## 6.2 Protocolos de Emergencia

| Nivel | Acción de Defensa Civil |
| :--- | :--- |
| **Bajo** | Monitoreo rutinario y reportes semanales. |
| **Medio (Alerta Verde)** | Avisos preventivos a la comunidad. Limpieza de cauces. |
| **Alto (Alerta Amarilla)** | Activación del Centro de Operaciones de Emergencia. Pre-posicionamiento de brigadas. |
| **Muy Alto (Alerta Roja)** | Evacuación inmediata. Sirenas comunitarias. Cierre de la Carretera Central. |

---

# PARTE VII: RESUMEN VISUAL DEL FLUJO COMPLETO

```
 ┌────────────────────────────────────────────────────────────────────────┐
 │                        7 FUENTES DE DATOS                              │
 │  SINPAD · DEM · Open-Meteo · GPM · MODIS · INGEMMET · IGP             │
 └──────────────────────────────────┬─────────────────────────────────────┘
                                    ▼
 ┌──────────────────────────────────┴─────────────────────────────────────┐
 │                        FASE BRONZE (NB00-NB02)                         │
 │  Ingesta → Auditoría → Validación de Rangos → Cuarentena              │
 │  Tablas: ingestion_log, bronze_sinpad_georef, bronze_openmeteo, ...   │
 └──────────────────────────────────┬─────────────────────────────────────┘
                                    ▼
 ┌──────────────────────────────────┴─────────────────────────────────────┐
 │                        FASE SILVER (NB03-NB06)                         │
 │  NB03: DEM → 8 variables de relieve (pendiente, TWI, TRI...)          │
 │  NB04: SINPAD → TARGET is_huaico (regla textual)                      │
 │  NB05: Clima → 8 vars meteorológicas + ventanas acumulativas          │
 │  NB06: Vectores → litología, waterways, fallas geológicas             │
 │  ► Total: 28 variables en 8 tablas Silver                             │
 └──────────────────────────────────┬─────────────────────────────────────┘
                                    ▼
 ┌──────────────────────────────────┴─────────────────────────────────────┐
 │                        FASE GOLD (NB07-NB08)                           │
 │  NB07: Cruce espacial (Sedona/Haversine) → dist_drenaje, dist_falla   │
 │        Agregación NDVI → ndvi_promedio, ndvi_varianza                  │
 │        Cruce historial → num_eventos_historicos (⚠️ LEAKAGE)          │
 │        Definición del TARGET para XGBoost y BiLSTM                     │
 │        ► gold_features_susceptibility + gold_features_temporal         │
 │  NB08: ANOVA + Chi² + VIF → Auditoría estadística                     │
 │  NB12: Compuerta Anti-Leakage → Remoción forzada de 3 variables       │
 │        ► gold_model_features_susceptibility (LIMPIA)                   │
 │        ► gold_model_features_temporal (LIMPIA)                         │
 └──────────────────────────────────┬─────────────────────────────────────┘
                                    ▼
            ┌───────────────────────┴───────────────────────┐
            ▼                                               ▼
 ┌──────────────────────┐                    ┌──────────────────────┐
 │  XGBoost (NB09)      │                    │  BiLSTM (NB10)       │
 │  ¿DÓNDE?             │                    │  ¿CUÁNDO?            │
 │  13 features limpias │                    │  Lags de lluvia      │
 │  GroupKFold 2×2 km   │                    │  Split cronológico   │
 │  Optuna + F2-Score   │                    │  Focal Loss γ=2.0    │
 │  Umbral: 0.35        │                    │  Umbral: 0.40        │
 │  F2 = 0.4497         │                    │  F2 = 0.4227         │
 │  Recall = 86.94%     │                    │  Recall = 80.85%     │
 └──────────┬───────────┘                    └──────────┬───────────┘
            │                                           │
            └─────────────────┬─────────────────────────┘
                              ▼
            ┌─────────────────┴─────────────────┐
            │   MATRIZ SEMÁFORO HÍBRIDA (NB11)  │
            │   4×4 niveles de riesgo cruzado   │
            │   Bajo → Medio → Alto → Muy Alto  │
            │   Protocolo de Defensa Civil      │
            └───────────────────────────────────┘
```
