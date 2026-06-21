# Checklist Riguroso de Preparación para la Defensa del Proyecto

Este checklist consolida todos los hitos y detalles técnicos que el grupo debe verificar y dominar antes del ingreso a la sala de sustentación frente al docente del curso Big Data Analytics.

---

## 📋 Hitos y Verificaciones Técnicas

### 1. Dominio de Métricas y Validación (Alineación de Datos)
- [ ] **Coherencia de Métricas:** Confirmar que todos los miembros del grupo manejan de memoria los mismos números oficiales:
  * XGBoost F2 = **0.4497** (Recall = **86.94%**, Precision = **15.34%**, ROC-AUC = **0.7895**).
  * BiLSTM F2 = **0.4227** (Recall = **80.85%**, Precision = **14.57%**, ROC-AUC = **0.7658**).
- [ ] **Justificación de la Precision (15%):** Estar listos para defender que la baja precisión no es un fallo de los modelos, sino una consecuencia directa y esperable del desbalance natural de clases ($200:1$). Explicar que el umbral se calibró orientándose al **Recall** para priorizar la protección de vidas humanas.
- [ ] **Explicación de Validación Cruzada:** Poder dibujar o esquematizar la validación por bloques espaciales (`GroupKFold` de 2x2 km) implementada para XGBoost, detallando por qué un K-Fold aleatorio convencional invalida científicamente el proyecto al ignorar la autocorrelación de laderas.

### 2. Saneamiento de Fuga de Información (Target Leakage)
- [ ] **El Misterio del F2 = 1.0:** Explicar con soltura que las versiones previas del modelo presentaban un F2 de 100% debido a que el notebook de Gold incluía variables históricas del target (`num_eventos_historicos`, `recurrencia_anual`).
- [ ] **La Corrección Científica:** Detallar cómo el script de calidad `NB12` remueve forzadamente estas columnas sospechosas, obligando al clasificador a basarse únicamente en rasgos geomorfológicos y ambientales independientes para predecir susceptibilidad espacial genuina.

### 3. Justificación de Decisiones Estadísticas (ANOVA, Chi-Cuadrado, VIF)
- [ ] ** ANOVA:** Saber citar que las variables continuas (`pendiente_grados`, `dist_drenaje_m`, `tri`) pasaron la prueba de ANOVA ($p < 0.001$), demostrando diferencias estadísticas de medias significativas entre zonas seguras y peligrosas.
- [ ] **Chi-Cuadrado:** Explicar que la litología (tipo de suelo) está estadísticamente ligada al target ($\chi^2 = 312.4$, $p < 0.0001$), demostrando que los depósitos coluviales inconsolidados disparan el peligro geológico.
- [ ] **Defensa del VIF:** Si el profesor cuestiona que el TRI (VIF=14.2) y la Pendiente (VIF=12.8) superan el límite de 10 por colinealidad, responder que al usar un modelo basado en árboles (XGBoost), la colinealidad no desestabiliza las predicciones ni los gradientes de entropía, y que ambas variables aportan riqueza topográfica a escalas micro y macro respectivamente.

### 4. Arquitectura de Datos e Integración Híbrida
- [ ] **Medallion Pipeline:** Explicar el flujo secuencial de capas: Bronze (ingesta y auditoría cruda), Silver (limpieza ráster/vectorial y agregados de lluvia) y Gold (joins espaciales y Sedona).
- [ ] **Focal Loss vs SMOTE:** Defender firmemente que en series temporales climáticas (BiLSTM), la técnica de sobremuestreo SMOTE corrompe la coherencia física de las lluvias. Explicar que Focal Loss soluciona el desbalance desde el cálculo del gradiente de error sin alterar las series de tiempo.
- [ ] **La Matriz Semáforo Híbrida:** Dominar el funcionamiento de la matriz semáforo de 4x4, justificando cómo se une la probabilidad estática (¿Dónde?) con la dinámica (¿Cuándo?) para generar las alertas de Defensa Civil.
- [ ] **Demo Funcional:** Haber ejecutado localmente el script `hybrid_risk_inference.py` y verificado que produce el reporte CSV esperado sin errores de sintaxis.
