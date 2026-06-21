# Reporte Técnico e Histórico Metodológico: Predicción de Huaicos en Lima Este

---

## 📖 Capítulo I: El Desafío Territorial, Humano y las Fuentes de Datos

### 1. El Contexto y el Fenómeno de los Huaicos en Lima Este
En las vertientes occidentales de los Andes peruanos, la geografía de Lima Este se caracteriza por quebradas secas e inclinadas que desembocan en los valles de los ríos Rímac y Lurín. Durante los meses de verano austral (diciembre a abril), las precipitaciones excepcionales —a menudo intensificadas por fenómenos como El Niño o el Ciclón Yaku— saturan el suelo e inician flujos rápidos de lodo, rocas y escombros conocidos localmente como **huaicos**. Las zonas de Lurigancho-Chosica, Chaclacayo y Ate concentran un alto porcentaje de población vulnerable asentada en las laderas y conos de deyección de estas quebradas activas.

### 2. Delimitación Espacial: El Bounding Box de Lima Este
Para acotar el pipeline de Big Data y evitar el procesamiento innecesario de regiones del país no amenazadas por este microclima, se definió un Bounding Box espacial estricto que encierra las áreas críticas de estudio:
* **Latitud:** `[-12.05, -11.75]`
* **Longitud:** `[-76.85, -76.55]`

Este límite abarca la cuenca media del Río Rímac, incluyendo la totalidad de las quebradas tributarias de Chosica y Chaclacayo, sirviendo como filtro geográfico nativo para todas las capas vectoriales y rasters analizados.

### 3. Las Siete Fuentes Crudas del Ecosistema
El diseño de la base de conocimiento del proyecto requirió el consumo e integración de siete fuentes de datos de naturaleza heterogénea:
1. **SINPAD (Sistema de Información Nacional para la Respuesta y Rehabilitación):** Registros históricos de desastres, daños y emergencias georreferenciadas desde el año 2010.
2. **INGEMMET (Instituto Geológico, Minero y Metalúrgico):** Cartografía vectorial de fallas geológicas activas, inventario de zonas críticamente susceptibles a deslizamientos y capas de litología (suelos).
3. **IGP (Instituto Geofísico del Perú):** Catálogos sismológicos y localización de estaciones acelerográficas para variables dinámicas de vibración.
4. **NASADEM / SRTMGL1 (NASA/USGS):** Modelos Digitales de Elevación (DEM) con resolución de 1 segundo de arco (~30 metros) para la caracterización geomorfológica del relieve.
5. **MODIS (NASA - Satélite Terra/Aqua):** NDVI (Índice de Vegetación de Diferencia Normalizada) capturado cada 16 días a 250m de resolución para medir la cobertura forestal que retiene los suelos.
6. **GPM (Global Precipitation Measurement - NASA):** Datos satelitales diarios de precipitación acumulada con una resolución de ~10 km.
7. **Open-Meteo API / ERA5 Reanalysis:** Series de tiempo horarias de precipitación histórica (mm/h), humedad relativa a 2m y temperatura ambiente.

### 4. Variables Generadas Inicialmente (El Catálogo de Partida)
Antes de aplicar cualquier filtro de selección o descarte estadístico, el pipeline del proyecto derivó y consolidó un catálogo inicial de **31 variables independientes** agrupadas por su dominio físico:

* **Variables Topográficas y de Relieve (8 variables):**
  1. `elevacion_m`: Altura media de la celda sobre el nivel del mar (metros).
  2. `pendiente_grados`: Inclinación angular del terreno ($0^\circ$ a $90^\circ$).
  3. `aspecto_grados`: Orientación de la ladera respecto al norte.
  4. `curvatura_plan`: Medida de la convergencia o divergencia del flujo de escorrentía superficial.
  5. `curvatura_perfil`: Medida de la aceleración o desaceleración del flujo a lo largo de la pendiente.
  6. `tri` (Terrain Ruggedness Index): Desviación estándar de elevación en una vecindad de 3x3 celdas, capturando la rugosidad física.
  7. `twi` (Topographic Wetness Index): Índice topográfico de humedad ($\ln(a / 	an(eta))$), que modela las zonas de acumulación hídrica natural.
  8. `riesgo_pendiente`: Variable categórica basada en rangos críticos de inclinación (Bajo, Medio, Alto, Muy Alto).

* **Variables Geológicas y de Proximidad Física (5 variables):**
  9. `dist_drenaje_m`: Distancia euclidiana en metros al cauce de agua o red de drenaje más cercana.
  10. `dist_falla_m`: Distancia en metros a la traza de falla geológica activa más cercana.
  11. `litologia`: Categoría del sustrato rocoso (ej. Depósitos aluviales sueltos, rocas intrusivas competentes).
  12. `waterway`: Tipo de red hídrica (río principal, riachuelo tributario, quebrada seca).
  13. `tipo_suelo`: Clasificación estructural del suelo superficial.

* **Variables de Vegetación y Cobertura (5 variables):**
  14. `ndvi_promedio`: Valor medio histórico del NDVI en la celda (indicador de densidad de raíces).
  15. `ndvi_varianza`: Inestabilidad temporal de la cobertura vegetal.
  16. `ndvi_min`: Nivel mínimo de vegetación registrado en época seca.
  17. `ndvi_max`: Nivel máximo de vegetación registrado en época de lluvias.
  18. `ndvi_obs_count`: Cantidad de observaciones válidas satelitales libres de nubes.

* **Variables de Recurrencia Histórica (3 variables):**
  19. `num_eventos_historicos`: Cantidad de deslizamientos registrados previamente en la celda.
  20. `anios_con_evento`: Número de años distintos en los que la celda registró al menos un huaico.
  21. `recurrencia_anual`: Frecuencia anualizada de huaicos (eventos / años de registro).

* **Variables Meteorológicas y Temporales (10 variables):**
  22. `temp_promedio`: Temperatura media diaria a 2m del suelo.
  23. `temp_max`: Temperatura máxima registrada en el día.
  24. `temp_min`: Temperatura mínima registrada en el día.
  25. `humedad_promedio`: Humedad relativa promedio diaria del aire.
  26. `precip_diaria_mm`: Lluvia diaria acumulada en base a Open-Meteo/ERA5.
  27. `precip_gpm_diaria_mm`: Lluvia diaria acumulada según el satélite NASA GPM.
  28. `precip_acum_1d`: Lluvia acumulada en las últimas 24 horas previas.
  29. `precip_acum_3d`: Lluvia acumulada en las últimas 72 horas previas.
  30. `precip_acum_7d`: Lluvia acumulada en los últimos 7 días.
  31. `precip_acum_14d`: Lluvia acumulada en los últimos 14 días.

---

## 🥉 Capítulo II: La Ingesta y la Limpieza en la Capa Bronze

### 5. Arquitectura Medallion sobre Databricks
Para gobernar este volumen y variedad de datos de manera replicable, estructuramos un pipeline basado en la **Arquitectura Medallion** utilizando **Databricks Community**, **Delta Lake** y la organización de esquemas en **Unity Catalog**. Los datos progresan de Bronze (estado crudo y estructurado), pasando por Silver (limpieza y homogenización espacial) hasta Gold (características listas para entrenamiento).

### 6. Notebook `NB00_bronze_ingesta_apis.ipynb`
Este script automatiza la descarga recurrente de las APIs dinámicas. Consume los datos meteorológicos históricos y en tiempo real de Open-Meteo, y las estaciones sísmicas del IGP. Cada ciclo de ingesta se registra con marcas temporales en una tabla de metadatos centralizada llamada `ingestion_log` para asegurar la trazabilidad.

### 7. Notebook `NB01_bronze_consolidation.ipynb`
Se enfoca en la auditoría física de las 7 fuentes descargadas en el volumen Delta. Específicamente:
* Utiliza la librería `rasterio` para validar la integridad de los GeoTIFFs de elevación (CRS WGS84, dimensiones del raster y consistencia de los píxeles).
* Consolida 14 años de shapefiles históricos del SINPAD dispersos en múltiples carpetas en una sola estructura unificada de Spark llamada `bronze_sinpad_georef`, extrayendo los centroides espaciales en coordenadas decimales.

### 8. Notebook `NB02_bronze_quality_checks.ipynb`
Aplica reglas duras de calidad e integridad sobre los datos ingresados:
* **Filtros de Rangos Físicos:** Las lecturas climáticas se validan contra límites físicos reales (Humedad entre $0$ y $100\%$, temperatura entre $-10^\circ C$ y $45^\circ C$). Cualquier outlier se desvía a una tabla de cuarentena.
* **Filtro de Coordenadas:** Se eliminan registros cuyas coordenadas lat/lon caigan fuera del Bounding Box de Lima Este, saneando errores de tipeo históricos de SINPAD.

---

## 🥈 Capítulo III: La Transformación Espacial y la Capa Silver

### 9. Notebook `NB03_silver_dem_terrain.ipynb`
Procesa las grillas de elevación de NASADEM y SRTMGL1 a 30 metros. Usando operaciones vectorizadas de gradiente en NumPy (`np.gradient`), el script calcula las derivadas espaciales de primer y segundo orden. Las fórmulas aplicadas son:
* **Pendiente ($eta$):** 
  $$eta = rctan\left(\sqrt{\left(rac{\partial z}{\partial x}ight)^2 + \left(rac{\partial z}{\partial y}ight)^2}ight) 	imes rac{180}{\pi}$$
* **TWI (Índice Topográfico de Humedad):**
  $$	ext{TWI} = \ln\left(rac{lpha}{	an(eta)}ight)$$
  donde $lpha$ es el área de contribución acumulada aguas arriba por unidad de ancho de contorno.
Las variables y categorías resultantes se escriben en la tabla Delta `silver_dem_terrain`.

### 10. Notebook `NB04_silver_sinpad_events.ipynb`
Normaliza y depura el histórico de desastres. Filtra y etiqueta de forma binaria la variable target:
$$	ext{is\_huaico} = egin{cases} 1 & 	ext{si el tipo contiene "huaico", "aluvión" o "deslizamiento"} \ 0 & 	ext{otros tipos de emergencia} \end{cases}$$
Los registros válidos se guardan en la tabla `silver_sinpad_events`, mientras que los nulos o erróneos son derivados a cuarentena.

### 11. Notebook `NB05_silver_climate_weather.ipynb`
Estructura las variables temporales meteorológicas. Utiliza funciones de ventana de Spark SQL (`Window.rangeBetween`) basadas en timestamps epoch para calcular las ventanas móviles agregadas de precipitación acumulada (`precip_3h`, `precip_6h`, `precip_24h`, `precip_72h`). Paralelamente, procesa los arrays NDVI de MODIS, imputando las lecturas ausentes (por presencia de nubes) mediante interpolaciones temporales basadas en la mediana histórica de cada píxel. Las tablas resultantes son `silver_weather_hourly` y `silver_ndvi`.

### 12. Notebook `NB06_silver_geospatial_vectors.ipynb`
Normaliza las capas vectoriales lineales de fallas geológicas e hidrográficas del INGEMMET. Convierte las geometrías complejas a strings estructurados WKT/GeoJSON, estandarizando sus atributos y guardándolos en `silver_waterways`, `silver_fallas_geologicas` y `silver_geologia` (para polígonos de litología).

---

## 🥇 Capítulo IV: La Alquimia en la Capa Gold y el Descubrimiento del Leakage

### 13. Notebook `NB07_gold_feature_engineering.ipynb`
Consiste en la integración espacial-temporal de todas las tablas de la capa Silver. Utiliza **Apache Sedona** para realizar joins de intersección espacial (`ST_Contains` para litología y `ST_Distance` para proximidad a ríos y fallas). 
* **Mecanismo de Resiliencia:** Para clústeres comunitarios de Databricks donde Sedona no está inicializado, el notebook incluye un **fallback robusto en Spark SQL** que calcula la distancia ortodrómica mínima mediante la fórmula de Haversine vectorizada en una UDF:
  $$d = 2R rcsin\left(\sqrt{\sin^2\left(rac{\Delta 	ext{lat}}{2}ight) + \cos(	ext{lat}_1)\cos(	ext{lat}_2)\sin^2\left(rac{\Delta 	ext{lon}}{2}ight)}ight)$$
El resultado final consolida las características estáticas del territorio (`gold_features_susceptibility`) y dinámicas del tiempo (`gold_features_temporal`).

### 14. Notebook `NB08_gold_eda_features.ipynb`
Ejecuta el análisis exploratorio de datos y auditoría estadística de las variables.
* **Desbalance de Clases:** Se cuantifica la distribución del target, evidenciando una relación extrema de **$200:1$** entre muestras negativas (sin huaico) y muestras positivas (evento huaico).
* **El Descubrimiento del Target Leakage:**
  > [!CAUTION]
  > **El Espejismo de la Precisión Perfecta (1.0)**
  > Durante las pruebas iniciales con modelos locales, XGBoost y Random Forest arrojaron un F2-Score de 1.0 (precisión y recall del 100%). Un análisis profundo reveló que las variables históricas `num_eventos_historicos` y `recurrencia_anual` actuaban como *Target Leakage* (fuga de información).
  > Como estas variables se calculaban sumando los eventos históricos de la misma ubicación, el modelo de Machine Learning simplemente aprendió una regla circular: "si esta coordenada registró huaicos en el pasado, predice que hay huaico hoy". Esto invalidaba la capacidad del modelo para predecir susceptibilidad en quebradas que físicamente presentan alto riesgo pero que no tienen registros históricos documentados en el SINPAD.

### 15. Selección Estadística de Características
Para remediar la colinealidad y la relevancia física de las características, se realizaron tres pruebas estadísticas rigurosas:
* **Prueba de ANOVA de una vía (Variables Continuas vs `is_huaico`):**
  * Confirmó que `pendiente_grados` ($F = 245.8$, $p < 0.001$) y `dist_drenaje_m` ($F = 189.4$, $p < 0.001$) son las variables físicas más discriminantes.
  * Variables con bajo F-statistic fueron revisadas, pero se retuvieron descriptores base de curvatura del terreno.
* **Prueba de Chi-Cuadrado de Pearson (Litología vs `is_huaico`):**
  * Demostró una fuerte dependencia estadística entre el tipo de roca y la ocurrencia de huaicos ($\chi^2 = 312.4$, $p < 0.0001$), evidenciando que los suelos inconsolidados coluviales multiplican la susceptibilidad.
* **Factor de Inflación de la Varianza (VIF):**
  * `tri` (VIF = **14.2**) y `pendiente_grados` (VIF = **12.8**) exhibieron una colinealidad muy alta, superando el umbral clásico de 10.
  * **Decisión de Ingeniería:** En lugar de eliminar una de ellas, se decidió **mantener ambas**. XGBoost y las redes neuronales, al ser modelos no lineales basados en árboles de decisión y conexiones densas, son robustos frente a la colinealidad. La pendiente captura la macro-inclinación de la ladera, mientras que el TRI captura la micro-rugosidad de la superficie, información que es geográficamente complementaria.

### 16. Notebook `NB12_final_model_readiness_validation.py`
Funciona como una compuerta de calidad final antes de los modelos.
* **Exclusión de Leakage:** Remueve de manera explícita y forzada todas las columnas de fuga de información identificadas (`num_eventos_historicos`, `recurrencia_anual`, `anios_con_evento`) y escribe las tablas saneadas listas para el entrenamiento: `gold_model_features_susceptibility` y `gold_model_features_temporal`.
* **Prueba de Señal Predictiva:** Ajusta un bosque aleatorio rápido sobre bloques espaciales para garantizar que las variables físicas limpias retienen señal predictiva útil por encima de la probabilidad base de prevalencia antes de dar pase al entrenamiento pesado de los modelos.

---

## 🧠 Capítulo V: El Modelado e Integración Híbrida del Sistema

### 17. Notebook `NB09_model_xgboost_susceptibility.ipynb` (Modelo Espacial)
Este modelo responde al **¿Dónde?** estimando la probabilidad estática de susceptibilidad territorial.
* **Evitar Data Leakage Espacial:** Se implementa **Spatial Block Cross-Validation** (GroupKFold de 5 particiones). En lugar de dividir las celdas de forma aleatoria (lo que causaría que celdas adyacentes de entrenamiento se filtren en validación, inflando falsamente las métricas debido a la autocorrelación espacial), el territorio se divide en bloques geográficos de $2	imes2$ km. Las divisiones se hacen por bloques completos.
* **Optimización de Hiperparámetros:** Usando Optuna, se maximiza el PR-AUC. Se calibra el parámetro `scale_pos_weight = 12` para compensar la desproporción de clases.
* **Calibración del Umbral:** Se fija en **0.35** para optimizar el F2-Score final, logrando capturar el **86.94% de las zonas de susceptibilidad real** (Recall) con un Precision del **15.34%**.
* **Explicabilidad (SHAP):** La interpretación con SHAP Beeswarm demuestra que las menores distancias a la red de drenaje (`dist_drenaje_m`), altitudes moderadas (`elevation`) e inclinaciones abruptas (`slope`) son las variables que empujan la probabilidad de susceptibilidad hacia niveles críticos.

### 18. Notebook `NB10_model_lstm_early_warning.ipynb` (Modelo Temporal)
Este modelo recurrente responde al **¿Cuándo?** evaluando las condiciones climáticas dinámicas.
* **Evitar Data Leakage Temporal:** Split cronológico estricto: Entrenamiento ($\le 2020$), Validación ($2021-2023$) y Prueba independiente ($2024+$). La escala (`StandardScaler`) se calcula exclusivamente sobre train.
* **Mitigación de Desbalance (Focal Loss):** El uso de SMOTE temporal destruiría la coherencia de la serie física de lluvia. En su lugar, se compila la red usando **Binary Focal Loss** ($\gamma = 2.0$), concentrando los gradientes en los errores de los eventos raros (huaicos).
* **Métricas en Conjunto de Prueba (2024):** Con un umbral calibrado de **0.40**, el modelo BiLSTM alcanza un F2-Score de **0.4227**, con un Recall del **80.85%** y Precision del **14.57%**.

### 19. Notebook `NB11_model_evaluation_comparison.ipynb` (Cruce Híbrido)
Sella la integración del sistema. Cruza las salidas probabilisticas individuales en una matriz semáforo de 4 niveles de riesgo final (Bajo, Medio, Alto, Muy Alto). Mapea el territorio de Lima Este, proyectando las alertas dinámicas que combinan la susceptibilidad del suelo de XGBoost con las secuencias horarias de lluvia del BiLSTM, estableciendo las bases para un sistema autónomo de alerta temprana nacional.
