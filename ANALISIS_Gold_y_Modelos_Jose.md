# Análisis crítico de las capas Gold y Modelos (trabajo de Jose)

**Revisión técnica · Proyecto Predicción de Huaicos · Grupo 3 · Junio 2026**
Alcance: notebooks `02_Silver`, `03_Gold` (NB07, NB08), `04_Modelos` (NB09 XGBoost, NB10 BiLSTM, NB11 evaluación) y `00_Production` (pipeline + validación). Enfoque: Spark, feature engineering, normalización/estandarización, selección estadística (Chi², ANOVA, VIF) y modelado.

> Nota de método: reviso el **código tal como está escrito**. No tengo acceso a las tablas Delta ejecutadas en Databricks ni a las salidas reales de cada celda, así que los puntos marcados como **VERIFICAR** son riesgos de "falla silenciosa" que hay que confirmar imprimiendo los esquemas reales. No son acusaciones; son cosas que el código, como está, puede estar haciendo sin avisar.

---

## 1. Resumen ejecutivo

Lo que está **bien hecho** (y conviene defender en la sustentación):

- Arquitectura medallion limpia y ordenada (Bronze → Silver → Gold → Modelos → Producción), con notebooks numerados y un `NB00_run_all_pipeline` que orquesta todo.
- Conciencia del problema correcto: desbalance extremo. Se usan **PR-AUC, F2-score y MCC** en vez de accuracy, `scale_pos_weight` en XGBoost y **Focal Loss + class weights** en el BiLSTM. Eso es lo correcto metodológicamente.
- Intención de **CV por bloques espaciales** (GroupKFold ~2 km), **Optuna**, **SHAP**, **scaler ajustado solo en train** (LSTM), y exclusión declarada de variables con leakage. Todo esto es nivel correcto.

Lo que **se le pasó** (hallazgos críticos, ordenados por gravedad):

1. **Inconsistencia de nombres de columnas entre capas** → features clave del terreno (pendiente, elevación, TWI, TRI, curvaturas) probablemente **nunca llegan al modelo** y se descartan en silencio. *(Hallazgo transversal, sección 2.)*
2. **El CV "espacial" de XGBoost cae a bloques ALEATORIOS** por el mismo problema de nombres (`latitud` vs `latitude`) → la protección anti-fuga espacial, que es el argumento estrella del paper, no se está aplicando. *(Sección 6.)*
3. **El split temporal del BiLSTM deja el test sin positivos**: los eventos SINPAD llegan hasta 2020, pero test = año ≥ 2024. *(Sección 7.)*
4. **Las métricas reportadas del BiLSTM son sospechosamente idénticas al Random Forest** (Recall 0.8085, Precision 0.1457) → hay que confirmar que trazan a una corrida real y no a un placeholder. *(Sección 7.)*
5. **Las F de ANOVA y el χ² del diccionario no son trazables al código**: el código de NB08 referencia columnas que no existen en la tabla Gold. *(Sección 5.)*
6. **Posible leakage residual**: `num_eventos_historicos` y `recurrencia_anual` siguen listadas como features en NB09, pese a que el diccionario dice que se excluyeron y que el target `is_huaico` se deriva de ellas. *(Sección 6.)*

Ninguno invalida el proyecto, pero los puntos 1, 2 y 6 sí afectan la validez de los resultados reportados y son corregibles.

---

## 2. Hallazgo transversal: nombres de columnas inconsistentes entre capas

Este es el problema raíz que se propaga por todo el pipeline. Cada capa nombra las mismas variables distinto, y los notebooks usan filtros defensivos del tipo `features = [c for c in feature_cols if c in df.columns]` que **eliminan en silencio** lo que no coincide.

| Variable | Silver (NB03) | Gold NB07 (lo que selecciona) | Modelo NB09/NB10 (lo que pide) |
|---|---|---|---|
| Elevación | `elevacion_m` | `elevation` ❌ | `elevacion_m` |
| Pendiente | `pendiente_grados` | `slope` ❌ | `pendiente_grados` |
| Curvaturas / TWI / TRI | `plan_curv`, `profile_curv`, `twi`, `tri` | (no se seleccionan) ❌ | `curvatura_plan`, `curvatura_perfil`, `twi`, `tri` |
| Coordenadas | `latitude`, `longitude` | `latitude`, `longitude` | `latitud`/`lon` ❌ |

Consecuencia en cadena:

- En **NB07**, la lista `columnas_susceptibilidad` pide `"elevation","slope","aspect"`, pero Silver los llama `elevacion_m`/`pendiente_grados`. El filtro `columnas_disponibles` los descarta. **Resultado probable: `gold_features_susceptibility` no contiene pendiente, elevación, curvaturas, TWI ni TRI** — justo las variables físicas más importantes para susceptibilidad a huaicos.
- En **NB09**, `feature_cols` pide `elevacion_m, pendiente_grados, twi, tri, curvatura_*`. Como no llegaron a la tabla, `available_features` los vuelve a descartar. El XGBoost terminaría entrenando solo con `dist_drenaje_m, dist_falla_m, ndvi_*, num_eventos_historicos, recurrencia_anual` + dummies de litología.

**Cómo mejorar (acción inmediata):**

1. Adoptar un **contrato de esquema único** (un diccionario de nombres canónicos) y reutilizarlo en todas las capas. Sugerencia: español consistente (`elevacion_m`, `pendiente_grados`, `aspecto_grados`, `latitude`, `longitude`).
2. **Eliminar los filtros silenciosos.** Si una feature esperada no existe, el notebook debe **fallar fuerte** (`assert set(feature_cols).issubset(df.columns)`), no continuar. Hoy el pipeline "funciona" pero entrena con menos variables de las documentadas.
3. Antes de cada modelo, imprimir y guardar `df.columns` y la lista final `feature_cols` realmente usada, y compararla contra el diccionario de features.

---

## 3. Capa Silver — extracción geomorfológica (NB03)

Lo bueno: NB03 sí calcula un set rico de variables de terreno (pendiente con `arctan(√(dz/dx² + dz/dy²))`, curvaturas de planta y perfil con derivadas de segundo orden, TWI, TRI, clasificación de pendiente). Conceptualmente correcto y más completo de lo que el paper de Fase 1 sugería.

Qué revisar / mejorar:

- **Unidades del gradiente.** `np.gradient` sobre el DEM devuelve dz por píxel; para que pendiente y curvatura queden en unidades físicas correctas hay que dividir por el tamaño de celda **en metros** (~30 m), no en grados. A 12°S un grado de longitud ≈ 108,9 km y uno de latitud ≈ 110,9 km; si el DEM está en grados y no se reproyecta, el gradiente en X queda sesgado frente al de Y. **Recomendación:** reproyectar el DEM a UTM 18S (EPSG:32718) antes de derivar pendiente/curvaturas, o corregir el espaciado por eje.
- **TWI simplificado:** se usa `area_celda` como proxy del área de contribución. Es una aproximación válida para una primera versión, pero el TWI "real" necesita acumulación de flujo (flow accumulation). Documentarlo como limitación.
- **Aspecto:** el diccionario lo lista como "Aprobado", pero en NB03 el grep no encontró cálculo de `aspect`. Verificar que realmente se calcule (si se usa, conviene descomponerlo en `sin(aspecto)` y `cos(aspecto)` porque es circular: 359° y 1° están casi juntos).

---

## 4. Capa Gold — feature engineering (NB07)

### 4.1 Joins espaciales y distancias

- **Distancias en grados convertidas con factor plano:** se calcula `ST_Distance(...) * 111320.0`. Esto asume 111,320 m por grado en todas direcciones, lo que sobreestima la distancia en longitud (~2 % a 12°S) y mezcla ejes. Para distancias en metros correctas: reproyectar a UTM y usar distancia planar, o usar `ST_DistanceSphere`/Haversine sobre geometrías. A escala de Lima Este el error es pequeño pero sistemático.
- **Cauces y fallas reducidos a puntos:** se construyen con `ST_Point(longitude, latitude)`. Los `waterways` y las fallas son **líneas**; medir distancia al punto más cercano de una tabla de vértices no es lo mismo que la distancia al segmento más cercano. Mejor mantener las geometrías de línea/polígono originales y usar `ST_Distance` punto–línea.
- **`crossJoin` + `groupBy.min`:** funciona, pero es O(celdas × geometrías). Con `broadcast` de la tabla chica está mitigado; aun así, para escalar conviene un **spatial join indexado** de Sedona (`ST_Distance` con partición espacial / KNN join) en lugar del producto cartesiano.

### 4.2 Joins por coordenada exacta (NDVI, eventos)

NDVI y eventos se unen con `on=["latitude","longitude"]` (igualdad exacta de floats). Dos fuentes con grillas o redondeos distintos **casi nunca** coinciden exactamente, lo que produce muchos nulos (de hecho NB07 imputa NDVI con la mediana global, señal de que el join deja huecos). **Mejor:** unir por celda redondeada a la resolución del DEM (`round(lat, 3)`), o por join espacial de "celda contenedora", no por igualdad de float.

### 4.3 Construcción del target `is_huaico`

`is_huaico` se crea como binaria a partir del conteo de eventos por celda (presencia histórica de huaico). Dos implicaciones:

- Es un **mapa de "dónde ya ocurrió"**, no de susceptibilidad física pura. Es defendible, pero hay que enunciarlo así en el paper.
- Si el target = (`num_eventos_historicos` > 0) **y** esa misma variable se usa como feature, hay **leakage circular**. Ver sección 6.

### 4.4 Muestreo negativo del set temporal

- Los negativos se generan tomando las **mismas ubicaciones** de eventos con **fechas aleatorias** y ratio fijo **3:1**. Esto es razonable para un modelo temporal (positivos y negativos comparten terreno, así el modelo aprende del clima), pero:
  - El ratio real queda en **3:1**, no en el **~200:1** que afirman el paper y los class weights `{0:1, 1:200}` del BiLSTM. Hay una **inconsistencia** entre el desbalance construido y el compensado. Alinear ambos.
  - Las fechas aleatorias se generan en el rango global de eventos (2003–2020). Esto choca con el split temporal del modelo (sección 7).
- **Mejor práctica:** negativos no solo en las ubicaciones de eventos sino también en celdas sin historia (para que el mapa generalice a zonas vulnerables sin registro), y negativos temporales que sean fechas reales **sin lluvia significativa** en esa ubicación, no puramente aleatorias.

---

## 5. Capa Gold — EDA y selección estadística (NB08)

Aquí está lo que pediste explícitamente (Chi², ANOVA, VIF). El código existe y es correcto en su forma, pero tiene un problema de trazabilidad:

- **ANOVA (`scipy.stats.f_oneway`)** entre `is_huaico=0/1` para variables continuas: bien planteado. Pero el bucle recorre `['elevacion_m','pendiente_grados','curvatura_plan','curvatura_perfil','twi','tri',...]` con un guardia `if col in df.columns`. Como esas columnas **no existen** en `gold_features_susceptibility` (sección 2), **la ANOVA se salta esas variables**. Es decir, **las F que aparecen en el diccionario (F=245.8 pendiente, F=156.1 TRI, F=85.3 TWI, etc.) no pueden provenir de este código** sobre esa tabla. O vienen de otra corrida no incluida, o son narrativas. **Hay que regenerarlas con datos reales** antes de citarlas en el paper (es exactamente el tipo de "métrica especulativa" que ya cazaste antes).
- **Chi² (`chi2_contingency`)** sobre `litologia × is_huaico`: correcto. Solo cuidar que ninguna celda esperada sea < 5 (si las hay, agrupar categorías raras de litología o usar test exacto).
- **Supuestos de ANOVA:** lluvia, distancias y NDVI suelen ser muy asimétricos; la ANOVA asume normalidad y homocedasticidad. Con muestras grandes es robusta, pero conviene **complementar/su­stituir con Kruskal–Wallis o Mann–Whitney** (no paramétricos) y reportar tamaño de efecto (η² o d de Cohen), no solo el p-valor — con N grande casi todo sale "significativo".
- **VIF:** bien calculado sobre features estandarizadas. Buen detalle. Recordar que VIF alto entre pendiente/TRI/TWI es esperable (todas derivan del DEM); para árboles no es fatal, pero para la narrativa de "variables significativas" conviene decidir una y no las tres.
- **Selección multivariada:** Chi²/ANOVA son **univariados** (ignoran interacciones). Está bien para ranking, pero la decisión final de qué entra al modelo debería apoyarse también en importancia multivariada (SHAP, que ya tienen) y, si quieren formalizarlo, `SelectKBest`/RFE con CV.

---

## 6. Modelo de clasificación — XGBoost de susceptibilidad (NB09)

Lo bueno: Optuna (50 trials), `eval_metric=aucpr`, `scale_pos_weight` en el espacio de búsqueda, calibración de umbral por F2, SHAP, MLflow. Estructura profesional.

Problemas:

- **El CV espacial cae a aleatorio (crítico).** El bloque busca `df['latitud']`/`df['longitud']` o `df['lat']`/`df['lon']`. La tabla usa `latitude`/`longitude`. Como ninguno coincide, entra el `else` con el comentario *"No se encontraron columnas lat/lon. Usando bloques aleatorios"* y hace `np.random.randint(0,100)`. **Es decir, el GroupKFold agrupa por bloques aleatorios, no espaciales.** Toda la defensa contra fuga espacial — el diferencial metodológico del proyecto — queda anulada en silencio. **Fix de una línea:** usar los nombres correctos (`latitude`/`longitude`) y añadir un `assert` de que los bloques se crearon a partir de coordenadas reales.
- **Posible leakage residual (crítico).** `feature_cols` en NB09 incluye `num_eventos_historicos` y `recurrencia_anual`. El diccionario dice que se excluyeron por target leakage, y el target se deriva de la presencia de eventos. Si esto se ejecutó tal cual, el modelo está viendo (parcialmente) su propia respuesta → infla AUC/recall. **Verificar qué `feature_cols` se usó realmente** y, si están, quitarlas y re-entrenar. (Las métricas actuales —Recall 0.87, Precision 0.15, AUC 0.79— son creíbles para este problema; si bajan al quitar leakage, mejor saberlo ahora que en la sustentación.)
- **Features del terreno ausentes.** Por la sección 2, el modelo probablemente corre sin pendiente/elevación/curvaturas/TWI/TRI. Un modelo de susceptibilidad a huaicos **sin pendiente** es difícil de defender. Corregir el wiring y re-entrenar debería **subir** el desempeño legítimamente.
- **Estandarización:** correcto **no** estandarizar para XGBoost (los árboles son invariantes a escala monótona). Si en algún punto se escaló para el modelo de árbol, es innecesario (no daña, pero no aporta). Donde sí importa la escala es en VIF (ya lo hacen) y en regresión logística del baseline.

---

## 7. Modelo de serie de tiempo — BiLSTM de alerta temprana (NB10)

Lo bueno: arquitectura de dos ramas (BiLSTM temporal + Dense estática) bien construida, **Focal Loss**, **scaler ajustado solo en train** (evita fuga del escalado — muy bien), EarlyStopping/ReduceLROnPlateau sobre `val_pr_auc`, ventana de 72 h y horizonte de 24 h coherentes con el diseño. El modelo **sí está implementado de verdad**, no es solo código de relleno.

Problemas:

- **El test se queda sin positivos (crítico).** El split es `train: año ≤ 2020`, `val: 2021–2023`, `test: año ≥ 2024`. Pero los eventos SINPAD del target llegan **hasta 2020**. Entonces **todos los positivos caen en train** y val/test quedan (casi) solo con negativos. No se puede medir recall/precision en un test sin positivos. Esto contradice las métricas de test reportadas y es probablemente la causa de las anomalías del punto siguiente. **Fix:** o se consigue target hasta 2024+, o se hace el split **estratificado en el tiempo de forma que cada partición tenga positivos** (p. ej. split temporal por bloques con presencia de eventos), o se valida con CV temporal (walk-forward) sobre 2003–2020.
- **Métricas del BiLSTM idénticas al Random Forest (verificar).** `metricas_bilstm.csv` = Recall 0.8085, Precision 0.1457, F2 0.4227, AUC 0.766; el baseline `Random Forest (Corregido)` = Recall 0.8085, Precision 0.1457, F2 0.4227, AUC 0.758. Coincidencia a 4 decimales en recall y precision es estadísticamente improbable entre dos modelos distintos. Sumado al test sin positivos, sugiere que **el CSV de resultados del BiLSTM no proviene de la corrida real de NB10** (placeholder o copiado). Regenerar las métricas desde la corrida real y, si NB11 las toma de MLflow, confirmar que el run existe y tiene `test_recall`/`test_precision` poblados.
- **Construcción de secuencias:** `create_sequences` espera, por ubicación, una **serie horaria continua** ordenada en el tiempo para deslizar ventanas de 72 pasos. Pero `gold_features_temporal` tiene una fila por (ubicación, fecha de evento/negativo), no la serie horaria previa a cada evento. **Verificar** que la tabla temporal realmente contenga las 72 horas de meteorología que preceden a cada muestra; si no, `create_sequences` genera muy pocas (o ninguna) secuencia y el LSTM no tiene de dónde aprender la dinámica.
- **Features temporales declaradas vs existentes:** `precip_3h, precip_24h, precip_72h, humedad_suelo, viento`, etc. — confirmar que existan en `gold_model_features_temporal` (mismo riesgo de descarte silencioso de la sección 2). `humedad_suelo` "estimada" necesita documentar cómo se estima.
- **Desbalance:** class weights `{0:1, 1:200}` sobre un dataset construido a **3:1** sobrecompensa muchísimo. Alinear el peso con el ratio real (≈3) o reconstruir el dataset con el desbalance que se quiere modelar.

---

## 8. Evaluación y comparación (NB11) y producción (NB00/NB12)

- NB11 carga modelos desde MLflow Registry e infiere sobre el test. Hereda el problema del test sin positivos y el de las features faltantes. Una vez corregido lo anterior, la comparación XGBoost vs RF vs LogReg vs BiLSTM queda bien planteada (mismas métricas PR-AUC/F2/MCC/recall).
- El test de XGBoost en NB11 busca columna de fecha (`fecha`, `anio`, etc.) en la tabla de susceptibilidad, que es **estática y sin fecha** → cae al "último 15 %" por orden de filas, que no es un test temporal ni espacial significativo. Definir explícitamente el conjunto de test del modelo estático (idealmente por bloques espaciales held-out, no por orden de filas).
- `NB00_run_all_pipeline.py` y `NB12_final_model_readiness_validation.py`: muy buena práctica tener orquestación y un notebook de validación de "model readiness". Sugerencia: que NB12 incluya **asserts duros** sobre (a) presencia de todas las features del contrato, (b) que los bloques de CV sean espaciales, (c) que cada partición train/val/test tenga ≥ N positivos, (d) que no haya solapamiento de leakage. Eso convierte estos hallazgos en tests automáticos que fallan si alguien rompe el wiring.

---

## 9. Checklist priorizado de correcciones

**Bloqueantes (afectan validez de resultados):**

1. Unificar nombres de columnas con un contrato de esquema y quitar los filtros silenciosos (`assert` en su lugar). → arregla features del terreno ausentes.
2. Corregir el CV espacial de NB09 (`latitude`/`longitude`) para que no use bloques aleatorios.
3. Quitar `num_eventos_historicos` y `recurrencia_anual` de las features de NB09 (leakage) y re-entrenar.
4. Rehacer el split temporal del BiLSTM para que test tenga positivos; regenerar y verificar las métricas reales del BiLSTM (hoy ≈ Random Forest).

**Importantes (calidad y defensa del paper):**

5. Regenerar las F de ANOVA y el χ² sobre la tabla real; complementar con Kruskal–Wallis y tamaño de efecto.
6. Reproyectar a UTM 18S para distancias y derivadas del DEM; usar geometrías línea/polígono en los joins de distancia.
7. Unir NDVI/eventos por celda redondeada o join espacial, no por igualdad de float.
8. Alinear el desbalance construido (3:1) con los class weights / `scale_pos_weight`.

**Recomendables (robustez):**

9. Validar que `gold_features_temporal` contenga las secuencias horarias de 72 h reales.
10. Convertir los chequeos anteriores en asserts dentro de NB12.
11. Descomponer aspecto en seno/coseno si se usa; documentar TWI simplificado y `humedad_suelo` estimada.

---

## 10. Cómo enmarcarlo con Jose y en el paper

El trabajo de Jose tiene una **arquitectura y un instrumental correctos** (PR-AUC/F2/MCC, Optuna, Focal Loss, SHAP, scaler sin fuga, intención de CV espacial). Los problemas son sobre todo de **plomería entre capas** (nombres de columnas) que provocan que el pipeline corra con menos información de la documentada, más un split temporal que invalida el test del LSTM. Son corregibles en pocas horas y, al corregirlos, los resultados deberían volverse **más sólidos y defendibles**, no peores. Lo que no se puede llevar a la sustentación tal cual son las **F de ANOVA y las métricas del BiLSTM no trazables**: hay que regenerarlas desde corridas reales antes de citarlas.
