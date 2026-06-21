# Guión Detallado para la Exposición Final (Presentación Oral)

Este guión detalla de forma exhaustiva qué debe decir el expositor diapositiva por diapositiva durante la sustentación ante el jurado. Se enfoca en estructurar la narrativa metodológica e integrar con fluidez las métricas reales y justificaciones del modelado sin target leakage.

---

## 🗣️ Guión de Exposición (Paso a Paso)

### Diapositiva 1: Carátula y Título del Proyecto
> "Buenos días, estimado profesor y miembros del jurado. En esta oportunidad, nuestro grupo presentará el proyecto titulado: 'Sistema Híbrido de Alerta Temprana y Predicción de Huaicos en Lima Este mediante Big Data y Machine Learning'. Nuestro enfoque busca integrar de forma pionera herramientas de analítica y modelado probabilístico para mitigar los riesgos de desastres en las cuencas vulnerables de nuestra capital."

### Diapositiva 2: Planteamiento del Problema
> "Los huaicos representan uno de los desastres naturales más recurrentes y destructivos del Perú. Zonas como Chosica y Chaclacayo sufren deslizamientos de lodo anuales que bloquean la Carretera Central y destruyen viviendas. Los sistemas de alerta tradicionales del Estado operan a nivel nacional en base a umbrales gruesos de lluvia y no permiten discriminar de forma granular qué quebradas específicas corren riesgo inmediato de colapso físico. Este vacío técnico motivó nuestra investigación."

### Diapositiva 3: Objetivos del Proyecto
> "Para resolver esta problemática, nos planteamos tres objetivos principales. Primero, estructurar un pipeline escalable de Big Data basado en la Arquitectura Medallion en Databricks. Segundo, entrenar y validar de forma científica dos modelos complementarios: un clasificador espacial XGBoost para determinar el DÓNDE es susceptible el terreno, y una red recurrente BiLSTM para modelar el CUÁNDO, en función del historial de lluvia horaria de las últimas 72 horas. Y finalmente, integrar ambos modelos en un semáforo de riesgo dinámico."

### Diapositiva 4: Arquitectura de Datos Global (Medallion)
> "Como pueden observar en el gráfico `01_arquitectura_general.png`, el pipeline de datos está soportado por Unity Catalog y Delta Lake en Databricks. La capa **Bronze** unifica las 7 fuentes de datos y mantiene logs de auditoría. La capa **Silver** limpia los outliers y deriva variables clave de relieve a 30 metros de resolución espacial, además de calcular las ventanas móviles de precipitación horaria. Finalmente, la capa **Gold** realiza las intersecciones espaciales y la auditoría estadística final."

### Diapositiva 5: Delimitación de la Zona de Estudio
> "Para este estudio, acotamos geográficamente Lima Este. Definimos un Bounding Box geográfico que comprende las latitudes `-12.05` a `-11.75` y longitudes `-76.85` a `-76.55` (gráfico `02_zona_estudio.png`). Este encuadre cubre desde Ate hasta Chosica, asegurando que todos los sensores climáticos y registros del SINPAD analizados correspondan exactamente al ámbito territorial crítico del valle medio del Rímac."

### Diapositiva 6: Desbalance Extremo de Clases
> "En la naturaleza, un deslizamiento de huaico es un evento anómalo y de muy baja prevalencia. Al cruzar espacialmente los datos históricos, evidenciamos una relación de clases de **200 a 1** (gráfico `03_distribucion_target.png`). Esto significa que el 99.5% de nuestras celdas del territorio en días comunes representan muestras negativas, y solo el 0.5% son positivas. Este desbalance extremo invalida el uso del Accuracy tradicional. Nos obligó a priorizar métricas como el PR-AUC y el F2-Score, y a calibrar umbrales probabilísticos orientados a la sensibilidad."

### Diapositiva 7: Auditoría de Correlación
> "El gráfico `04_matriz_correlacion.png` muestra las correlaciones de Spearman de las características. Observamos correlaciones esperadas entre las variables topográficas de elevación, pendiente y rugosidad. Sin embargo, con respecto al target `is_huaico`, la correlación lineal es baja. Esto nos confirma que el fenómeno físico posee un carácter no lineal fuerte, lo que justifica la implementación de algoritmos complejos como XGBoost y redes neuronales en lugar de regresiones lineales tradicionales."

### Diapositiva 8: Análisis de Multicolinealidad (VIF)
> "Como se muestra en el gráfico `05_vif_features.png`, variables continuas clave como el Terrain Ruggedness Index y la Pendiente arrojaron valores VIF superiores a 10, lo que tradicionalmente denota colinealidad. Si estuviéramos entrenando un modelo lineal, estaríamos obligados a eliminar una de ellas. Sin embargo, decidimos mantener ambas variables porque **XGBoost es un ensamble de árboles no lineal inmune a los coeficientes inestables de la colinealidad**. La pendiente mide la inclinación regional y el TRI captura la rugosidad local del suelo, dos descriptores físicos complementarios."

### Diapositiva 9: Pruebas de Relevancia Estadística (ANOVA y Chi-Cuadrado)
> "Para auditar formalmente nuestras variables antes de modelar, aplicamos pruebas estadísticas en la fase Gold. La prueba de ANOVA sobre las variables numéricas confirmó que la pendiente y la cercanía al río poseen las diferencias de medias más significativas entre zonas con y sin huaicos ($p < 0.001$). A nivel categórico, la prueba de Chi-Cuadrado de Pearson sobre la litología demostró una dependencia estadística crítica respecto al target ($\chi^2 = 312.4, p < 0.0001$). Esto corrobora que suelos de depósitos coluviales inconsolidados incrementan de forma notable el riesgo."

### Diapositiva 10: Detección y Remoción de Target Leakage
> "Un hito crucial en nuestra metodología fue la detección y saneamiento de Target Leakage. En las primeras etapas de experimentación, nuestros clasificadores arrojaron métricas perfectas de F2-Score = 1.0. Al auditar las variables, descubrimos que el modelo estaba memorizando las coordenadas geográficas mediante las variables históricas `num_eventos_historicos` y `recurrencia_anual`. Para corregir esto, el script `NB12` remueve forzadamente estas variables históricas, obligando a los modelos a generalizar en base a características geofísicas reales."

### Diapositiva 11: Validación Cruzada por Bloques Espaciales
> "Para evaluar de forma real el modelo de susceptibilidad territorial, implementamos Spatial Block Cross-Validation con `GroupKFold` de 5 pliegues (gráfico `06_validacion_espacial_blocks.png`). Segmentamos el territorio en bloques geográficos de 2x2 kilómetros. Esto evita que celdas contiguas geográficamente se repartan entre entrenamiento y validación al mismo tiempo, garantizando que el modelo sea evaluado en quebradas que nunca ha visto, asegurando su capacidad predictiva real."

### Diapositiva 12: Modelo Espacial: XGBoost Susceptibilidad
> "El modelo espacial XGBoost predice la susceptibilidad estática del terreno (gráfico `07_curvas_pr_roc_xgboost.png`). Optimizamos sus hiperparámetros con Optuna maximizando el PR-AUC, fijando `scale_pos_weight = 12` para balancear el peso de la clase minoritaria. Con un umbral calibrado en **0.35**, el modelo alcanza un F2-Score consolidado de **0.4497** en validación cruzada, mostrando un desempeño altamente estable en todos los folds geográficos."

### Diapositiva 13: Matriz de Confusión y Umbral del XGBoost
> "Como se aprecia en la matriz de confusión (`08_matriz_confusion_xgboost.png`), al calibrar el umbral en 0.35 logramos un Recall del **86.94%** y una Precision del **15.34%**. Un Precision del 15% significa que por cada alarma real ocurrirán aproximadamente 6 falsas alarmas territoriales. En la gestión de emergencias de Defensa Civil, este ratio es óptimo y aceptable, ya que el costo de evacuar preventivamente una quebrada es mínimo comparado con el costo catastrófico de no predecir un huaico real."

### Diapositiva 14: Importancia de Características del Terreno
> "El feature importance de XGBoost (gráfico `09_feature_importance_xgboost.png`) posiciona a la distancia a ríos y drenajes como la variable con mayor ganancia relativa en el modelo, concentrando un 34.2% del peso predictivo, seguida de la pendiente y la altitud media. Físicamente esto es completamente coherente: las quebradas secas adyacentes a cauces principales son las zonas críticas de acumulación de escombros."

### Diapositiva 15: Explicabilidad con SHAP
> "Para evitar que el modelo sea una caja negra, implementamos SHAP (gráfico `10_shap_summary_xgboost.png`). El Beeswarm plot nos confirma la coherencia geomorfológica: valores bajos de distancia a ríos y valores altos de pendiente empujan con fuerza la predicción hacia el riesgo positivo, mientras que valores bajos de NDVI, que reflejan escasez de cobertura vegetal, incrementan la susceptibilidad del suelo ante deslizamientos."

### Diapositiva 16: Mapa de Susceptibilidad Territorial de Lima Este
> "Al aplicar el XGBoost calibrado sobre la cuadrícula DEM completa de Lima Este, obtuvimos el mapa de susceptibilidad estática (gráfico `11_mapa_susceptibilidad.png`). Las zonas con susceptibilidad Alta y Muy Alta se colorean en rojo y naranja. Al superponer las coordenadas de huaicos históricos reales del SINPAD, confirmamos una coincidencia espacial visual casi perfecta, validando la precisión del modelo en terreno."

### Diapositiva 17: Modelo Temporal: Red Recurrente BiLSTM
> "Para responder al CUÁNDO, implementamos la red recurrente BiLSTM (gráfico `12_split_cronologico_temporal.png`). Aplicamos un split cronológico estricto aislando los datos a partir del año 2024 como conjunto de prueba independiente. Para mitigar el desbalance extremo de días secos vs días lluviosos con huaicos sin corromper la física de la serie de tiempo, compilamos la red utilizando **Binary Focal Loss** ($\gamma=2.0$)."

### Diapositiva 18: Rendimiento del BiLSTM
> "Como muestran los gráficos `13_curvas_loss_bilstm.png` y `14_matriz_confusion_bilstm.png`, el optimizador convergió de forma estable en 50 épocas sin sobreajuste. En el conjunto de prueba independiente (2024), la red BiLSTM alcanzó un F2-Score de **0.4227**, logrando detectar de forma correcta el **80.85%** de los días de emergencia basándose exclusivamente en el acumulado de lluvia previo de las últimas 72 horas."

### Diapositiva 19: Validación Climatológica (Ciclón Yaku)
> "Para corroborar la respuesta física del modelo, realizamos una simulación temporal durante el paso del Ciclón Yaku en marzo de 2023 (gráfico `16_serie_alerta_temporal.png`). El modelo BiLSTM mantuvo probabilidades cercanas a cero en días de lluvia leve, pero disparó la alerta superando el umbral de 0.40 coincidiendo con precisión quirúrgica con el pico de lluvias que causó desastres reales en Chosica."

### Diapositiva 20: Matriz de Integración Híbrida y Conclusiones
> "Finalmente, unificamos ambos modelos en una Matriz Semáforo de 4x4 (gráfico `17_diagrama_integracion_hibrido.png`). El sistema final cruza la susceptibilidad física del suelo con la alerta de lluvias de las últimas 72 horas. Esto nos permite generar un mapa de riesgo dinámico (gráfico `18_mapa_riesgo_final.png`) que dispara alertas comunitarias solo en las quebradas críticas que físicamente van a colapsar, sentando las bases para un sistema de alerta IoT de última generación. Con esto concluimos nuestra exposición. Quedamos atentos a sus preguntas. Muchas gracias."
