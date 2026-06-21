# Diccionario Exhaustivo de Variables (Fases Silver y Gold)

El proyecto generó y analizó un total inicial de **31 variables independientes** a lo largo de las fases Silver y Gold. A continuación se detalla cada una de ellas, indicando su tipo de datos, descripción técnica, origen, rol dentro del pipeline y su estado final de selección (si fue aprobada para el entrenamiento o excluida por leakage o colinealidad física).

---

## 📐 1. Variables Geomórficas y de Relieve (Capa Silver - DEM)
Estas variables se extrajeron y calcularon a partir de los Modelos Digitales de Elevación (NASADEM/SRTM) con resolución de ~30 metros en el notebook `NB03_silver_dem_terrain`.

### 1. `elevacion_m` (o `elevation`)
* **Tipo:** Numérico continuo (float, metros sobre el nivel del mar).
* **Descripción:** Altitud media de la celda de 30x30m.
* **Origen:** NASADEM / SRTMGL1 (NASA/USGS).
* **Rol:** Feature descriptivo.
* **Estado:** **Aprobado**. ANOVA demostró alta significancia ($F = 112.5$). Ayuda a discriminar pisos altitudinales de lluvias intensas.

### 2. `pendiente_grados` (o `slope`)
* **Tipo:** Numérico continuo (float, grados decimales).
* **Descripción:** Inclinación local del terreno, calculada a partir de los gradientes espaciales en X e Y mediante $rctan(\sqrt{dz/dx^2 + dz/dy^2})$.
* **Origen:** Calculado del DEM.
* **Rol:** Feature clave del terreno.
* **Estado:** **Aprobado**. Posee alto VIF (12.8), pero se mantuvo en XGBoost dada su relevancia física crítica demostrada en ANOVA ($F = 245.8$).

### 3. `aspecto_grados` (o `aspect`)
* **Tipo:** Numérico continuo (float, grados de $0^\circ$ a $360^\circ$).
* **Descripción:** Dirección azimutal hacia la que apunta la pendiente de la celda (orientación de laderas).
* **Origen:** Calculado del DEM.
* **Rol:** Feature complementario.
* **Estado:** **Aprobado** (XGBoost).

### 4. `curvatura_plan` (o `plan_curv`)
* **Tipo:** Numérico continuo (float).
* **Descripción:** Curvatura del terreno medida de forma perpendicular a la pendiente. Afecta la convergencia o divergencia del agua de escorrentía.
* **Origen:** Calculado del DEM (derivada de segundo orden).
* **Rol:** Feature descriptivo de flujo.
* **Estado:** **Aprobado** (XGBoost).

### 5. `curvatura_perfil` (o `profile_curv`)
* **Tipo:** Numérico continuo (float).
* **Descripción:** Curvatura en la dirección de la pendiente. Determina si el flujo superficial se acelera o desacelera.
* **Origen:** Calculado del DEM.
* **Rol:** Feature descriptivo de velocidad de flujo.
* **Estado:** **Aprobado** (XGBoost).

### 6. `tri` (Terrain Ruggedness Index)
* **Tipo:** Numérico continuo (float).
* **Descripción:** Índice de rugosidad de la superficie, calculado como la desviación estándar de la elevación en una ventana de 3x3 celdas vecinas.
* **Origen:** Calculado del DEM.
* **Rol:** Feature descriptivo de rugosidad.
* **Estado:** **Aprobado**. Superó el VIF (14.2) por colinealidad con pendiente, pero fue retenida por la robustez de XGBoost y su alta relevancia en ANOVA ($F = 156.1$).

### 7. `twi` (Topographic Wetness Index)
* **Tipo:** Numérico continuo (float).
* **Descripción:** Índice topográfico de humedad que modela zonas de acumulación de agua por relieve ($\ln(a / 	an(eta))$).
* **Origen:** Calculado del DEM.
* **Rol:** Feature de acumulación hídrica.
* **Estado:** **Aprobado**. ANOVA demostró alta significancia ($F = 85.3$).

### 8. `riesgo_pendiente`
* **Tipo:** Categórico (Bajo, Medio, Alto, Muy Alto).
* **Descripción:** Clasificación cualitativa de la peligrosidad de la ladera basada en rangos críticos de inclinación.
* **Origen:** Derivado de `pendiente_grados`.
* **Rol:** Feature cualitativo.
* **Estado:** **Excluido** de los modelos de entrenamiento para evitar redundancia con la variable continua `pendiente_grados`.

---

## 🗺️ 2. Variables Geológicas y de Vectores (Capa Gold)
Variables espaciales vectoriales obtenidas de mapas geológicos del INGEMMET y procesadas mediante joins espaciales en el notebook `NB07`.

### 9. `dist_drenaje_m`
* **Tipo:** Numérico continuo (float, metros).
* **Descripción:** Distancia en línea recta desde la celda de terreno al río o quebrada más cercana.
* **Origen:** Join espacial de la grilla DEM con `silver_waterways`.
* **Rol:** Feature de proximidad.
* **Estado:** **Aprobado**. Crucial en el modelo (ANOVA $F = 189.4$). Menores distancias incrementan exponencialmente el riesgo.

### 10. `dist_falla_m`
* **Tipo:** Numérico continuo (float, metros).
* **Descripción:** Distancia en metros a la traza de la falla geológica activa más cercana.
* **Origen:** Join espacial de la grilla con `silver_fallas_geologicas`.
* **Rol:** Feature de inestabilidad tectónica.
* **Estado:** **Aprobado**.

### 11. `litologia`
* **Tipo:** Categórico (string / indexado numéricamente).
* **Descripción:** Tipo de sustrato rocoso o suelo superficial.
* **Origen:** Join espacial de la grilla con los polígonos de `silver_geologia`.
* **Rol:** Feature geológico básico.
* **Estado:** **Aprobado**. Altamente significativo en Chi-Cuadrado ($\chi^2 = 312.4$). Suelos coluviales inconsolidados se asocian fuertemente a eventos de huaico.

### 12. `waterway`
* **Tipo:** Categórico (string).
* **Descripción:** Tipo de red hidrográfica (río principal, canal, quebrada seca).
* **Origen:** `silver_waterways`.
* **Rol:** Metadato descriptivo.
* **Estado:** **Excluido** del modelado para evitar redundancia y cardinalidad excesiva.

### 13. `tipo_suelo`
* **Tipo:** Categórico (string).
* **Descripción:** Clasificación estructural del suelo según INGEMMET.
* **Origen:** `silver_geologia`.
* **Rol:** Feature de suelo.
* **Estado:** **Excluido** de los modelos al estar altamente correlacionada con `litologia`.

---

## 🌿 3. Variables de Cobertura Vegetal (Capa Gold - MODIS)
Variables derivadas de la agregación espacial y temporal del NDVI en el notebook `NB07`.

### 14. `ndvi_promedio`
* **Tipo:** Numérico continuo (float, rango $[-1, 1]$).
* **Descripción:** Promedio temporal de la cobertura vegetal registrado en la celda libre de nubes.
* **Origen:** Agregación de `silver_ndvi` (MODIS).
* **Rol:** Feature de retención física de laderas.
* **Estado:** **Aprobado**. La presencia de vegetación densa (alto NDVI) actúa como barrera natural contra la erosión y el inicio de deslizamientos.

### 15. `ndvi_varianza`
* **Tipo:** Numérico continuo (float).
* **Descripción:** Varianza temporal del NDVI, indicando la variabilidad de la vegetación (ej. pérdida por deforestación o cambios estacionales).
* **Origen:** Agregación de `silver_ndvi`.
* **Rol:** Feature descriptivo de dinámica.
* **Estado:** **Aprobado**.

### 16. `ndvi_min`
* **Tipo:** Numérico continuo (float).
* **Descripción:** Valor mínimo histórico del NDVI (cobertura en época crítica de sequía).
* **Origen:** Agregación de `silver_ndvi`.
* **Rol:** Feature descriptivo estacional.
* **Estado:** **Aprobado**.

### 17. `ndvi_max`
* **Tipo:** Numérico continuo (float).
* **Descripción:** Valor máximo histórico del NDVI (cobertura máxima en época húmeda).
* **Origen:** Agregación de `silver_ndvi`.
* **Rol:** Feature descriptivo estacional.
* **Estado:** **Aprobado**.

### 18. `ndvi_obs_count`
* **Tipo:** Numérico entero.
* **Descripción:** Cantidad de observaciones válidas satelitales procesadas libres de cobertura nubosa.
* **Origen:** `silver_ndvi`.
* **Rol:** Control de calidad de datos.
* **Estado:** **Excluido** del modelado final.

---

## 🚨 4. Variables de Recurrencia Histórica (Capa Gold - SINPAD)
Estas variables se calcularon agregando la presencia histórica de desastres de SINPAD a nivel de coordenadas en `NB07`.

### 19. `num_eventos_historicos`
* **Tipo:** Numérico entero.
* **Descripción:** Sumatoria histórica de deslizamientos ocurridos en la misma celda de grilla.
* **Origen:** Agregación espacial de `silver_sinpad_events`.
* **Rol:** Indicador de recurrencia.
* **Estado:** **Excluido por TARGET LEAKAGE**. Su inclusión causaba que el modelo XGBoost predijera de forma circular, limitando su capacidad para generalizar en zonas geográficamente vulnerables pero sin registros de emergencias previas.

### 20. `anios_con_evento`
* **Tipo:** Numérico entero.
* **Descripción:** Cantidad de años calendarios distintos en los que se registró al menos un huaico.
* **Origen:** Agregación espacial de `silver_sinpad_events`.
* **Rol:** Feature descriptivo.
* **Estado:** **Excluido por TARGET LEAKAGE**.

### 21. `recurrencia_anual`
* **Tipo:** Numérico continuo (float).
* **Descripción:** Tasa promedio anual de huaicos calculada como `num_eventos_historicos` / años totales de registro.
* **Origen:** Agregación de `silver_sinpad_events`.
* **Rol:** Tasa de ocurrencia.
* **Estado:** **Excluido por TARGET LEAKAGE**.

---

## 🌦️ 5. Variables Climatológicas y Temporales (Capa Gold - Open-Meteo)
Variables y lags calculados sobre las series de tiempo meteorológicas diarias en `NB07` para entrenar el modelo dinámico temporal (BiLSTM).

### 22. `temp_promedio`
* **Tipo:** Numérico continuo (float, $^\circ C$).
* **Descripción:** Temperatura diaria promedio de la celda de aire.
* **Origen:** `silver_weather_hourly`.
* **Rol:** Feature meteorológico.
* **Estado:** **Aprobado** (BiLSTM).

### 23. `temp_max`
* **Tipo:** Numérico continuo (float).
* **Descripción:** Temperatura máxima registrada en el día.
* **Origen:** `silver_weather_hourly`.
* **Rol:** Feature descriptivo.
* **Estado:** **Excluido** de los modelos finales.

### 24. `temp_min`
* **Tipo:** Numérico continuo (float).
* **Descripción:** Temperatura mínima registrada en el día.
* **Origen:** `silver_weather_hourly`.
* **Rol:** Feature descriptivo.
* **Estado:** **Excluido** de los modelos finales.

### 25. `humedad_promedio`
* **Tipo:** Numérico continuo (float, porcentaje).
* **Descripción:** Humedad relativa diaria del aire a 2 metros del suelo.
* **Origen:** `silver_weather_hourly`.
* **Rol:** Feature meteorológico de saturación.
* **Estado:** **Aprobado** (BiLSTM).

### 26. `precip_diaria_mm`
* **Tipo:** Numérico continuo (float, mm/día).
* **Descripción:** Lluvia diaria acumulada registrada en base a Open-Meteo / ERA5.
* **Origen:** `silver_weather_hourly`.
* **Rol:** Feature dinámico de corto plazo.
* **Estado:** **Aprobado** (BiLSTM).

### 27. `precip_gpm_diaria_mm`
* **Tipo:** Numérico continuo (float, mm/día).
* **Descripción:** Precipitación diaria estimada por satélite NASA GPM, integrada como fuente de contraste meteorológico.
* **Origen:** `silver_gpm_precipitation`.
* **Rol:** Feature de lluvia de apoyo.
* **Estado:** **Excluido** para evitar duplicidad directa con `precip_diaria_mm`.

### 28. `precip_acum_1d`
* **Tipo:** Numérico continuo (float, mm).
* **Descripción:** Suma de lluvia de las últimas 24 horas previas al evento.
* **Origen:** Lags calculados del weather daily en `NB07`.
* **Rol:** Feature dinámico.
* **Estado:** **Aprobado** (BiLSTM).

### 29. `precip_acum_3d`
* **Tipo:** Numérico continuo (float, mm).
* **Descripción:** Suma de lluvia de las últimas 72 horas previas (umbral crítico de gatillador).
* **Origen:** Lags del weather en `NB07`.
* **Rol:** Feature dinámico principal.
* **Estado:** **Aprobado** (BiLSTM).

### 30. `precip_acum_7d`
* **Tipo:** Numérico continuo (float, mm).
* **Descripción:** Suma de lluvias acumuladas en la última semana, modelando la humedad persistente.
* **Origen:** Lags del weather en `NB07`.
* **Rol:** Feature dinámico de mediano plazo.
* **Estado:** **Aprobado** (BiLSTM).

### 31. `precip_acum_14d`
* **Tipo:** Numérico continuo (float, mm).
* **Descripción:** Suma de lluvias acumuladas en las últimas dos semanas.
* **Origen:** Lags del weather en `NB07`.
* **Rol:** Feature dinámico de largo plazo.
* **Estado:** **Aprobado** (BiLSTM).
