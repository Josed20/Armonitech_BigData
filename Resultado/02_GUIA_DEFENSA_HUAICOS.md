# Guía de Defensa de Proyecto: Predicción de Huaicos

## ⏱️ 1. Estructura y Distribución de Tiempos (Exposición de 20 Minutos)

```
  0-3 min      3-7 min        7-12 min       12-16 min      16-20 min
 ┌────────────┬──────────────┬──────────────┬──────────────┬─────────────┐
 │ Contexto y │ Ingesta y    │ Features,    │ Modelado     │ Híbrido,    │
 │ Problema   │ Calidad      │ Selección y  │ XGBoost y    │ Demo y      │
 │            │ (Bronze/Silv)│ Leakage      │ BiLSTM       │ Conclusión  │
 └────────────┴──────────────┴──────────────┴──────────────┴─────────────┘
```

* **Minuto 0 a 3: Contexto, Motivación y Objetivos**
  * Presentar la problemática de los deslizamientos en Lima Este (Chosica).
  * Explicar el enfoque híbrido: resolver el **¿Dónde?** (XGBoost) y el **¿Cuándo?** (BiLSTM).
* **Minuto 3 a 7: Ingesta de Datos y Arquitectura de Limpieza (Bronze y Silver)**
  * Detallar la Arquitectura Medallion en Databricks.
  * Explicar los controles de rango físico climáticos (cuarentena) y el recorte al Bounding Box.
* **Minuto 7 a 12: Ingeniería de Características, Selección y Remoción de Leakage**
  * Explicar el set inicial de **31 variables** y el join espacial usando Sedona/Haversine.
  * Revelar el descubrimiento del target leakage y cómo la exclusión de variables históricas salvó el proyecto de un sobreajuste artificial.
  * Explicar las pruebas de ANOVA, Chi-Cuadrado y el comportamiento del VIF frente a XGBoost.
* **Minuto 12 a 16: Modelado Predictivo e Hiperparámetros**
  * **XGBoost:** Explicar el Spatial Block Cross-Validation (2x2 km) y Optuna.
  * **BiLSTM:** Detallar el split cronológico y la implementación de Binary Focal Loss frente al desbalance natural de $200:1$.
* **Minuto 16 a 20: El Sistema Híbrido, Demo de Inferencia y Conclusión**
  * Mostrar el funcionamiento del script de inferencia híbrida y la matriz semáforo de 4x4.
  * Proponer el plan de despliegue con sensores IoT LoRaWAN y Kafka.

---

## ❓ 2. Banco de 40 Preguntas Técnicas y Respuestas Detalladas

### Categoría A: Arquitectura de Datos e Ingesta (Bronze/Silver)

#### P1: ¿Por qué decidieron utilizar una Arquitectura Medallion en Databricks para un volumen relativamente acotado de datos?
*R:* El valor de la Arquitectura Medallion no radica únicamente en procesar petabytes, sino en garantizar la **gobernanza, reproducibilidad y calidad** de los datos. En un proyecto de desastres naturales que integra 7 fuentes de datos disímiles (rasters, shapefiles vectoriales, APIs horarias y registros manuales del SINPAD), contar con capas claras de transformación (Bronze crudo, Silver homogenizado y Gold listo para ML) permite auditar la procedencia de cada variable y asegurar que los datos de entrenamiento estén libres de corrupción o nulos no controlados.

#### P2: ¿Cómo maneja el pipeline la ingesta de las APIs dinámicas como Open-Meteo?
*R:* En el notebook `NB00`, la ingesta se realiza mediante llamadas HTTP parametrizadas que recuperan series horarias. Para asegurar que no se re-procesen datos duplicados y llevar un control de fallos, implementamos la tabla Delta `ingestion_log`. Cada ejecución registra la fuente, el rango temporal descargado, el estado (PASS/FAIL) y el número de filas insertadas, actuando como un log de auditoría automatizado.

#### P3: ¿Qué es el Bounding Box de Lima Este y qué coordenadas exactas utiliza?
*R:* Es la ventana geográfica que acota nuestra zona de interés y filtra los datos irrelevantes del resto del país. Las coordenadas geográficas son: Latitud de `-12.05` a `-11.75` y Longitud de `-76.85` a `-76.55`. Cualquier punto geográfico que caiga fuera de este rectángulo durante la ingesta de SINPAD es descartado inmediatamente en la etapa `NB02`.

#### P4: ¿Cómo se limpiaron los shapefiles de emergencias del SINPAD de los últimos 14 años?
*R:* El notebook `NB0consolidation` lee los archivos vectoriales dispersos de SINPAD mediante GeoPandas y Spark, unifica sus esquemas y extrae los centroides geométricos. Posteriormente, en `NB02_quality_checks`, se eliminan registros duplicados y aquellos con coordenadas nulas, incompletas o ubicadas en el océano debido a errores manuales de georreferenciación.

#### P5: ¿Qué reglas específicas aplica el notebook de control de calidad sobre los datos de Open-Meteo?
*R:* Aplica validaciones lógicas de límites físicos: la humedad relativa debe estar estrictamente en el intervalo $[0\%, 100\%]$, la temperatura del aire entre $-10^\circ C$ y $45^\circ C$, y la precipitación acumulada por hora debe ser mayor o igual a $0$ mm. Registros anómalos (por ejemplo, humedad de $999\%$) son derivados a una tabla Delta de cuarentena para auditoría manual.

#### P6: ¿Cómo calcularon la pendiente en grados y cuál es la fórmula matemática del TWI en Silver?
*R:* A partir de las elevaciones del DEM en `NB03`, calculamos los gradientes espaciales con NumPy. La pendiente $eta$ en grados se obtiene con:
$$eta = rctan\left(\sqrt{\left(rac{\partial z}{\partial x}ight)^2 + \left(rac{\partial z}{\partial y}ight)^2}ight) 	imes rac{180}{\pi}$$
El TWI (Índice Topográfico de Humedad) se modela con:
$$	ext{TWI} = \ln\left(rac{a}{	an(eta)}ight)$$
donde $a$ es el área de contribución acumulada que fluye cuesta abajo.

#### P7: ¿Qué es el Terrain Ruggedness Index (TRI) y por qué es importante para predecir huaicos?
*R:* El TRI mide la rugosidad local del terreno. Se calcula en `NB03` tomando una ventana móvil de $3	imes3$ píxeles del DEM y calculando la raíz cuadrada de la suma de diferencias de elevación elevadas al cuadrado entre la celda central y sus 8 vecinas. Una celda con alto TRI denota cambios abruptos de relieve (barrancos, crestas), zonas propensas al desprendimiento de masas sueltas.

#### P8: ¿Cómo unificaron la resolución espacial de los datos ráster (DEM ~30m, NDVI ~250m) y vectoriales?
*R:* Mediante una grilla espacial homogeneizada en la fase Gold. Reproyectamos todas las variables raster a la resolución del DEM (~30m) utilizando interpolación bicúbica para la elevación y el vecino más cercano para NDVI. Las variables vectoriales (ríos, fallas) se transformaron calculando la distancia euclidiana desde el centroide de cada celda de 30m hacia los vectores.

#### P9: ¿Cómo se normalizó e imputó el NDVI satelital que presentaba nulos por nubes?
*R:* MODIS captura NDVI cada 16 días, pero las nubes suelen obstruir la visión satelital. En `NB05`, filtramos los píxeles con nubes usando la máscara de control de calidad de MODIS y luego imputamos los vacíos calculando la mediana histórica móvil de ese píxel específico durante el mismo mes en años anteriores, preservando la firma estacional de la vegetación.

#### P10: ¿Qué variables se derivaron a partir de la precipitación horaria para el modelo dinámico?
*R:* Calculamos acumulados móviles en ventanas lógicas que gatillan deslizamientos. Usando funciones analíticas de Spark sobre la serie horaria, generamos: `precip_3h` (lluvia de corto plazo de intensidad crítica), `precip_6h`, `precip_24h` (saturación diaria) y `precip_72h` (saturación acumulada del suelo).

---

### Categoría B: Ingeniería de Características y Selección Estadística (Gold)

#### P11: ¿Qué es Apache Sedona y cómo lo implementaron en la fase Gold?
*R:* Apache Sedona es una extensión para Spark optimizada para operaciones espaciales a gran escala. En `NB07`, lo utilizamos para realizar joins espaciales eficientes utilizando indexación R-Tree, calculando `dist_drenaje_m` (`ST_Distance` a waterways) y `dist_falla_m` (`ST_Distance` a fallas) para las millones de celdas de la grilla territorial.

#### P12: ¿En qué consiste el "Fallback" de distancia Haversine y cuándo se activa?
*R:* Si el script se ejecuta en un entorno sin Sedona (como clústeres comunitarios de Databricks), se activa automáticamente un fallback en Python/Spark SQL que calcula la distancia ortodrómica mínima a los ríos mediante una UDF que implementa la fórmula de Haversine vectorizada, garantizando que el pipeline nunca falle.

#### P13: ¿Cuántas variables independientes generaron inicialmente en total?
*R:* Generamos inicialmente **31 variables** que cubrían topografía del terreno (8), geología y cercanía (5), cobertura vegetal (5), recurrencia histórica (3) y meteorología/lags climáticos (10).

#### P14: Explique qué es el "Target Leakage" (Fuga de Información) detectado en este proyecto.
*R:* El target leakage ocurre cuando se entrenan modelos usando variables que contienen información del target que no estaría disponible en el momento de realizar una predicción en producción. En nuestro caso, las variables `num_eventos_historicos` y `recurrencia_anual` se calculaban a partir de la presencia histórica del target en esa celda. El modelo aprendía a predecir "1" basándose únicamente en que ya había ocurrido un evento ahí en el pasado.

#### P15: ¿Cuál fue el impacto de remover las variables de leakage en las métricas del modelo?
*R:* En las pruebas iniciales con leakage, el modelo XGBoost alcanzaba un F2-Score perfecto de **1.0000** (100% de efectividad). Al remover forzadamente estas variables en `NB12`, la métrica descendió a un valor real y generalizable de **0.4497**. Aunque numéricamente parece un retroceso, científicamente es una corrección crítica: ahora el modelo predice en base a la física y geografía, no repitiendo el historial.

#### P16: ¿Cómo funciona la prueba de ANOVA que aplicaron y qué resultados obtuvieron?
*R:* ANOVA evalúa si la diferencia entre las medias de una variable continua para dos grupos (Clase 0: No huaico, Clase 1: Huaico) es estadísticamente significativa. Obtuvimos F-statistics muy altos y p-values extremadamente pequeños ($p < 0.001$) para `pendiente_grados` ($F = 245.8$), `dist_drenaje_m` ($F = 189.4$) y `tri` ($F = 156.1$), confirmando que son excelentes predictores de susceptibilidad.

#### P17: ¿Por qué aplicaron la prueba de Chi-Cuadrado de Pearson sobre la variable litología?
*R:* Chi-Cuadrado evalúa la independencia estadística entre dos variables categóricas. Aplicada a `litologia` vs `is_huaico`, obtuvimos un $\chi^2$ de **312.4** ($p < 0.0001$). Esto rechaza la hipótesis de independencia, demostrando que la ocurrencia de huaicos está fuertemente condicionada por el tipo de sustrato rocoso o suelo.

#### P18: ¿Qué es el Factor de Inflación de la Varianza (VIF) y qué variables superaron el umbral aceptable?
*R:* El VIF mide el grado de multicolinealidad entre variables numéricas. `tri` (VIF = **14.2**) y `pendiente_grados` (VIF = **12.8**) superaron el umbral convencional de 10, lo que denota que están altamente correlacionadas linealmente (lo cual es lógico, pues a mayor pendiente suele haber mayor rugosidad).

#### P19: Si el VIF de la pendiente y el TRI superó 10, ¿por qué no eliminaron una de ellas?
*R:* En modelos lineales (como Regresión Logística), la colinealidad desestabiliza los coeficientes. Sin embargo, **XGBoost es un modelo no lineal basado en árboles de decisión**, los cuales son inmunes a los efectos perjudiciales de la colinealidad en términos de poder predictivo. Como ambas variables capturan dinámicas de relieve a distintas escalas (macro vs micro), decidimos mantenerlas para alimentar al estimador con toda la riqueza física disponible.

#### P20: ¿En qué consiste el notebook `NB12` de "Model Readiness Validation" y qué rol juega en el pipeline?
*R:* Funciona como una compuerta automática de calidad y prevención de leakage. Antes de pasar los datos a los modelos, `NB12` valida contratos de esquema, remueve forzadamente las columnas de leakage, crea las tablas finales `gold_model_*` y realiza una prueba de señal predictiva con RandomForest de Spark ML para asegurar que las variables limpias poseen suficiente poder de predicción.

---

### Categoría C: Modelado, Algoritmos y Mitigación del Desbalance

#### P21: ¿Por qué un simple K-Fold aleatorio es inapropiado para validar el modelo XGBoost espacial?
*R:* Debido a la **autocorrelación espacial**. Celdas de terreno que están contiguas geográficamente comparten casi la misma elevación, pendiente y geología. Si hacemos un split aleatorio, celdas vecinas de una misma quebrada irán a entrenamiento y test simultáneamente, causando que el modelo memorice la zona y arroje métricas de validación infladas artificialmente que fallarán al predecir en quebradas completamente nuevas.

#### P22: Explique cómo implementaron la validación cruzada por bloques espaciales (Spatial Block Cross-Validation).
*R:* En `NB09`, dividimos la grilla del territorio en bloques geográficos discretos de $2	imes2$ kilómetros calculando un identificador de bloque a partir de la latitud y longitud. Luego, usamos `GroupKFold` de 5 folds sobre estos identificadores. De esta forma, en cada iteración, el modelo se entrena en unas regiones y se evalúa en bloques geográficos completamente aislados, modelando de manera real la capacidad de generalización espacial.

#### P23: ¿Qué hiperparámetros optimizaron en XGBoost usando Optuna y por qué?
*R:* Optimizamos:
* `scale_pos_weight` (rango $10$ a $200$, ajustado finalmente en **12** para contrapesar la clase minoritaria).
* `max_depth` (rango $3$ a $10$, óptimo en **5** para evitar sobreajuste en las hojas).
* `learning_rate` (óptimo en **0.08**).
* `subsample` y `colsample_bytree` para introducir aleatoriedad y robustez.
Maximizamos el área bajo la curva Precision-Recall (PR-AUC) debido al desbalance extremo.

#### P24: ¿Por qué decidieron utilizar el F2-Score como métrica de optimización y calibración de umbrales?
*R:* En la predicción de huaicos, los costos de los errores son asimétricos. Un **Falso Negativo** (no predecir un huaico que sí ocurre) es catastrófico, con pérdida de vidas y hogares. Un **Falso Positivo** (alerta que resulta ser falsa alarma) tiene un costo de movilización marginal. El $F_2$-Score pondera el Recall cuatro veces más alto que la Precision, guiando la calibración hacia la seguridad humana:
$$F_2 = 5 	imes rac{	ext{Precision} 	imes 	ext{Recall}}{4 	imes 	ext{Precision} + 	ext{Recall}}$$

#### P25: ¿Cuál es la interpretación de las métricas obtenidas por XGBoost (Precision 15%, Recall 87%)?
*R:* Significa que el modelo es altamente sensible: **logra detectar el 86.94% de las celdas físicamente susceptibles a huaicos**. La precisión del 15% indica que de cada 100 celdas que el modelo clasifica como de alta susceptibilidad, solo 15 registran deslizamientos históricos. En gestión de emergencias, este ratio es óptimo porque permite enfocar los recursos de prevención (muros de contención, reubicación) en el 15% del territorio que realmente concentra los desastres.

#### P26: ¿Qué es SHAP y qué nos dice el Beeswarm plot sobre la susceptibilidad a huaicos en Lima Este?
*R:* SHAP es un framework basado en teoría de juegos cooperativos que calcula la contribución marginal de cada variable en la predicción final. El Beeswarm plot de XGBoost revela que la cercanía a la red de drenaje (`dist_drenaje_m`) es el principal desencadenante (a menor distancia, mayor riesgo), seguida de la pendiente y la altitud media. También muestra que valores bajos de NDVI (poca vegetación) incrementan notablemente el riesgo de deslizamientos.

#### P27: Explique la arquitectura y pre-procesamiento del modelo temporal BiLSTM.
*R:* El modelo BiLSTM (`NB10`) recibe secuencias temporales de datos climáticos de **72 horas** para predecir si ocurrirá un huaico en las siguientes **24 horas**. La red consta de una capa LSTM Bidireccional (64 celdas) seguida de otra capa LSTM unidireccional (32 celdas), una capa de regularización Dropout (0.3) y capas densas que se conectan con descriptores físicos estáticos del terreno, unificando espacio y tiempo en la predicción.

#### P28: ¿Cómo evitaron el Data Leakage Temporal en el modelo BiLSTM?
*R:* Implementamos una división cronológica estricta: los datos anteriores o iguales al año 2020 se usaron para entrenamiento, el periodo 2021-2023 para validación y ajuste, y los datos del año 2024 en adelante se mantuvieron aislados como el conjunto de prueba final. Adicionalmente, el escalado de variables (`StandardScaler`) se calculó únicamente con los datos de entrenamiento para evitar filtraciones estadísticas de la distribución futura.

#### P29: ¿Por qué se utilizó Focal Loss en el entrenamiento de la red BiLSTM en lugar de técnicas como SMOTE?
*R:* SMOTE genera muestras sintéticas interpolando linealmente los vecinos más cercanos en el espacio de características. Aplicado a series de tiempo climáticas, SMOTE genera secuencias físicamente imposibles (por ejemplo, picos de lluvia incoherentes con la física del microclima). **Focal Loss** resuelve el desbalance modificando la función de pérdida directamente en el gradiente de retropropagación:
$$	ext{FL}(p_t) = -lpha_t (1 - p_t)^\gamma \log(p_t)$$
Añade un factor modulador $(1 - p_t)^\gamma$ que reduce el peso del error de los ejemplos fáciles (clase 0, días secos) y obliga a la red a enfocarse en los ejemplos difíciles y minoritarios (clase 1, huaicos).

#### P30: ¿Cómo justifican las métricas obtenidas en el modelo BiLSTM en el conjunto de prueba 2024?
*R:* En el conjunto de prueba independiente (2024), el modelo BiLSTM obtuvo un Recall del **80.85%** y una Precision del **14.57%**. Esto confirma que el modelo mantiene su capacidad de detección en años futuros no vistos en el entrenamiento, logrando predecir el 80% de los eventos gatillados por lluvia con un ratio controlado de alertas preventivas.

---

### Categoría D: Integración Híbrida y Matriz de Decisión

#### P31: ¿Cuál es el rol de cada modelo en el sistema híbrido de decisión final?
*R:* El sistema opera bajo un enfoque complementario:
* **XGBoost (Modelo Espacial):** Estima la susceptibilidad física estructural del territorio (¿Dónde es físicamente viable que se forme un huaico?). Es estático.
* **BiLSTM (Modelo Temporal):** Estima la alerta meteorológica a corto plazo en función de las lluvias y humedad (¿Cuándo las condiciones atmosféricas gatillarán el evento?). Es dinámico.

#### P32: Explique el funcionamiento de la Matriz de Decisión Híbrida de 4x4.
*R:* Cruza los niveles cualitativos de salida de ambos modelos. Por ejemplo, si XGBoost indica que una celda tiene susceptibilidad "Muy Alta" pero BiLSTM indica que la alerta de lluvia es "Baja", el riesgo final se clasifica como **Alto** (se sabe que la zona es muy peligrosa, pero no está lloviendo). El riesgo **Muy Alto** (que activa la Alerta Roja y evacuación) solo se alcanza cuando confluyen simultáneamente susceptibilidad Alta/Muy Alta y Alerta Temporal Alta/Muy Alta.

#### P33: ¿Qué acciones operativas corresponden a cada nivel de riesgo final del sistema?
*R:*
* **Bajo:** Monitoreo rutinario y reportes semanales.
* **Medio (Alerta Verde):** Avisos preventivos y limpieza de escombros de los cauces.
* **Alto (Alerta Amarilla):** Alistamiento de brigadas de rescate y pre-posicionamiento de ayuda humanitaria en los distritos.
* **Muy Alto (Alerta Roja):** Disparo de sirenas de evacuación comunitaria inmediata y cierre de vías de comunicación críticas (Carretera Central).

#### P34: ¿Cómo está estructurado el script `hybrid_risk_inference.py` provisto en el entregable?
*R:* Es una clase modular en Python que expone métodos para clasificar de manera cualitativa las probabilidades numéricas espaciales y temporales, evaluar las reglas lógicas de la matriz de decisión semáforo y emitir el nivel de riesgo final junto a la acción recomendada de Defensa Civil para un DataFrame de entrada.

#### P35: ¿Qué formato de entrada requiere el script de inferencia híbrida y qué genera como salida?
*R:* Requiere un DataFrame que contenga el identificador de la celda, las probabilidades individuales predichas por ambos modelos (`p_xgboost` y `p_bilstm`) y variables espaciales opcionales. Genera como salida un DataFrame enriquecido con las clasificaciones cualitativas, el nivel de riesgo final y la recomendación de acción, guardándolo de forma automatizada en un archivo CSV.

---

### Categoría E: Limitaciones, Trabajo Futuro e Impacto Académico/Social

#### P36: ¿Qué limitaciones de resolución espacial identificaron en el Modelo Digital de Elevación (DEM)?
*R:* Usamos NASADEM/SRTM con resolución de 30x30m por píxel. Aunque es excelente para caracterizar la macro-topografía de laderas en Lima Este, algunas quebradas muy estrechas (de menos de 10 o 15 metros de ancho) pueden verse sub-representadas o suavizadas en la grilla, lo que podría atenuar el cálculo local de la pendiente y el TWI.

#### P37: ¿Qué limitaciones presentan los datos climáticos satelitales (ERA5/GPM) en este tipo de modelado?
*R:* La resolución de los datos de reanálisis ERA5 y satélite GPM es gruesa (entre 11 km y 25 km por celda). El microclima andino de Lima Este se caracteriza por lluvias focalizadas u orográficas (llueve intensamente en una microcuenca alta mientras que a 5 km no cae una sola gota). El satélite promedia esta lluvia en su celda gigante, pudiendo subestimar picos de tormentas locales críticas.

#### P38: ¿Cómo propone que el sistema predictivo evolucione utilizando tecnología IoT (Internet of Things)?
*R:* Proponemos instalar una red local de pluviómetros de bajo costo en las partes altas de las microcuencas de Chosica, conectados de forma inalámbrica mediante protocolo LoRaWAN hacia una estación base con conexión celular. Estas estaciones transmitirían las mediciones de lluvia acumulada minuto a minuto, reemplazando la estimación satelital y alimentando la serie de tiempo del BiLSTM en tiempo real.

#### P39: ¿Cómo se integraría esta transmisión de datos IoT en tiempo real en la arquitectura Databricks?
*R:* Los datos de los sensores LoRaWAN se enviarían a una cola de mensajería como **Apache Kafka** en la nube. A través de **Databricks Structured Streaming**, el pipeline de producción consumiría esta cola de mensajes en tiempo real, recalculando las ventanas dinámicas de 3h, 6h y 24h directamente sobre la tabla Delta Silver y disparando alertas híbridas automáticas en cuestión de segundos.

#### P40: ¿Cuál es el principal valor metodológico de este proyecto dentro del curso de Big Data Analytics?
*R:* Demuestra la aplicación integral del ciclo de vida de un proyecto de Big Data sobre un problema de alto impacto social: desde la ingesta estructurada de fuentes diversas (Medallion en Databricks) hasta la resolución de problemas científicos reales de machine learning (mitigación de target leakage, validación espacial por bloques geográficos e implementación de Focal Loss en series temporales desbalanceadas), culminando en un producto de software útil para la toma de decisiones preventivas.
