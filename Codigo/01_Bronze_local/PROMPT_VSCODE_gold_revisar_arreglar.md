# Prompt para el agente — Revisar y arreglar la capa GOLD (local)

Pega este bloque en tu agente. Aquí se concentran los bugs más serios del proyecto original
(silent-drop, CV espacial roto, target leakage, distancias en grados). Mismo patrón: DIAGNÓSTICO → FIX.

---

```
CONTEXTO
Proyecto huaicos, 100% LOCAL (PySpark + Delta). Carpeta: C:\Users\marks\Documents\Piero\BigData\Codigo
Gold original en 03_Gold\ (NB07 feature engineering, NB08 EDA). Crea versiones locales en 03_Gold_local\.
Motor: from local_setup import spark, dbutils, CATALOG_NAME, SCHEMA_NAME, BRONZE_BASE (01_Bronze_local\local_setup.py)
Kernel: bigdata311. Tablas en proyectobigdata.<tabla>. Silver YA está listo (9 tablas silver_* canónicas).

REGLA DE ORO (esto causó los bugs): contrato de nombres + fallar fuerte. PROHIBIDO descartar columnas en
silencio ([c for c in cols if c in df.columns]). Si falta una columna esperada -> AssertionError claro.

SILVER DISPONIBLE (entrada de Gold):
  silver_dem_terrain   : latitude, longitude, elevacion_m, pendiente_grados, aspecto_grados,
                         curvatura_plan, curvatura_perfil, tri, twi   (1.76M celdas, 30 m)
  silver_sinpad_events : latitude, longitude, fecha, anio, dpto, prov, dist, emergencia, is_huaico, zona  (1047)
  silver_weather_hourly: latitude, longitude, datetime_hora, precipitation, temperature_2m,
                         relative_humidity_2m, wind_speed_10m, estacion, anio  (552k, 2003–2023)
  silver_ndvi          : latitude, longitude, ndvi_promedio, ndvi_min, ndvi_max, ndvi_std  (⚠️ 1 fila — ver nota)
  silver_geologia      : latitude, longitude, litologia, geometry_wkt  (155 polígonos)
  silver_fallas_geologicas: latitude, longitude, geometry_wkt  (33)
  silver_waterways     : latitude, longitude, geometry_wkt, tipo  (376)

═══════════════════════════════════════════════════════════
FASE A — DIAGNÓSTICO (NO escribas tablas; primero reporta)
═══════════════════════════════════════════════════════════
Revisa NB07 y NB08 originales y devuélveme:
  1. Qué silver lee y qué gold escribe cada uno; columnas que espera vs las canónicas reales.
  2. Lista de bugs confirmados (busca específicamente):
     a) Silent-drop de features (filtros [c for c if c in cols]).
     b) Distancias calculadas en GRADOS o con factor plano (ej. *111320) en vez de UTM 18S.
     c) Joins por igualdad exacta de float (lat==lat) que dejan casi todo nulo.
     d) Target leakage: ¿is_huaico se deriva del conteo de eventos? ¿se usan num_eventos_historicos /
        recurrencia_anual / anios_con_evento COMO features? (eso es leakage — deben excluirse).
     e) Spatial block CV que busca 'latitud'/'lat' y cae a bloques ALEATORIOS (np.random) por no
        encontrar las columnas (la tabla usa 'latitude').
     f) Métricas/estadísticos (F de ANOVA, χ², VIF) hardcodeados/narrados en vez de calculados.
  3. Mapa de las 2 tablas Gold objetivo y sus features.
Devuélveme tabla de hallazgos. NO corrijas aún; espera mi OK.

═══════════════════════════════════════════════════════════
FASE B — CORREGIR Y EJECUTAR (tras mi OK)
═══════════════════════════════════════════════════════════

TABLA 1 — gold_features_susceptibility  (modelo estático XGBoost)
  Una fila por celda (o por celda agregada — ver PERFORMANCE). Columnas:
    latitude, longitude,
    elevacion_m, pendiente_grados, aspecto_sin, aspecto_cos, curvatura_plan, curvatura_perfil, tri, twi,
    dist_drenaje_m, dist_falla_m, litologia, ndvi_promedio,
    is_huaico   (target)
  Construcción:
   - aspecto -> descomponer en aspecto_sin=sin(rad), aspecto_cos=cos(rad) (circular).
   - dist_drenaje_m / dist_falla_m: reproyectar celdas y geometrías a EPSG:32718 y calcular distancia
     punto->línea al MÁS CERCANO (en metros). Usa shapely STRtree/nearest o geopandas sjoin_nearest.
     NO uses grados ni *111320.
   - litologia: join espacial punto-en-polígono (celda dentro de polígono de silver_geologia, geometry_wkt).
     NO por igualdad de float.
   - ndvi_promedio: de silver_ndvi por vecino más cercano (ver NOTA NDVI).
   - is_huaico: 1 si la celda tiene/está cerca (<= ~150 m) de un evento de silver_sinpad_events; 0 si no.
     Asigna eventos a la celda DEM más cercana (KNN), NO por igualdad de float.
  PROHIBIDO como feature del modelo: num_eventos_historicos, recurrencia_anual, anios_con_evento
     (son leakage del target). Si los calculas, que sea solo descriptivo, fuera del set de entrenamiento.

TABLA 2 — gold_features_temporal  (modelo dinámico de alerta)
  Una fila por (ubicación de evento, fecha) para POSITIVOS y NEGATIVOS:
    latitude, longitude, fecha, + features estáticas de la celda (terreno, dist_*, litologia, ndvi) +
    precip_instantanea, precip_3h, precip_24h, precip_72h, temperatura, humedad, viento,
    label (0/1)
  Construcción:
   - Positivos: eventos de silver_sinpad_events (fecha real, 2003–2020).
   - Negativos: mismas ubicaciones, fechas SIN evento dentro de 2003–2020. Ratio ~3:1 (documenta el ratio real).
   - Lags de precipitación: window functions sobre silver_weather_hourly (suma móvil 3h/24h/72h),
     unidas por estación/ubicación más cercana y por timestamp.
   - El desbalance REAL del dataset construido debe coincidir con los pesos del modelo
     (scale_pos_weight / class_weight) — NO pongas 200:1 si construiste 3:1.

NB08 — EDA / selección estadística (CALCULADA, no narrada)
   - ANOVA o Kruskal-Wallis (recomendado por asimetría) de cada feature continua vs is_huaico.
   - Chi-cuadrado de litologia vs is_huaico (binniza continuas si las usas en chi2; verifica celdas esperadas >=5).
   - VIF y matriz de correlación (Spearman).
   - Guarda TODOS los resultados a CSV (proyectobigdata o /Resultado) con los valores REALES calculados.
   - Reporta tamaño de efecto (eta²/Cohen), no solo p-valores (con N grande casi todo sale significativo).

SPLIT y VALIDACIÓN (para que el modelado no se rompa después):
   - Bloques espaciales de ~2 km a partir de latitude/longitude REALES (assert que NO usa bloques aleatorios).
   - Split temporal DENTRO del rango de eventos: train 2003–2016, val 2017–2019, test 2020.
     Verifica que CADA partición tenga positivos (assert n_pos>0). (El bug original ponía test en 2024+ -> 0 positivos.)

ESCALADO/NORMALIZACIÓN:
   - XGBoost: NO escalar (árboles, invariantes a escala).
   - LSTM (después): escalar features temporales con scaler AJUSTADO SOLO EN TRAIN; precipitación con log1p
     por su asimetría. Guarda el scaler. (Documenta esto en Gold aunque el fit del modelo sea en NB10.)

PERFORMANCE (laptop, 1.76M celdas):
   - El join espacial de 1.76M celdas x geometrías puede ser pesado. Opciones: (a) agregar la grilla a ~300 m
     o (b) restringir al bbox fino de Lima Este antes del join. Propón una y dímelo; no lo dejes corriendo horas.
   - Considera el desbalance: con 1.76M celdas y ~1047 eventos el ratio es enorme. Usa scale_pos_weight o
     muestreo espacial de negativos; reporta el ratio resultante.

ADAPTACIÓN LOCAL (igual que Silver): importar local_setup; "workspace.proyectobigdata"->SCHEMA_NAME;
   /Volumes->BRONZE_BASE; sin dbutils/%pip/restartPython; leer spark.table(f"{SCHEMA_NAME}.silver_*"),
   escribir saveAsTable(f"{SCHEMA_NAME}.gold_*"). Select explícito + assert del contrato.

REPORTA AL FINAL
  1. Tabla de hallazgos (Fase A).
  2. gold_features_susceptibility y gold_features_temporal: count, printSchema, ratio de clases, % nulos.
  3. Confirmación de que NINGÚN feature de leakage entró al set de entrenamiento.
  4. Confirmación de que dist_* se calcularon en metros (UTM 18S) y los joins espaciales no quedaron nulos.
  5. Resultados REALES de ANOVA/Kruskal, Chi², VIF (CSV), con tamaño de efecto.
  6. Confirmación de que los bloques de CV son espaciales (no aleatorios) y cada split temporal tiene positivos.
No inventes datos ni hardcodees métricas; ante choque de nombres, renombra explícito y avísame.
```

---

### NOTA NDVI (decisión pendiente para Piero)
`silver_ndvi` tiene **1 fila** (Bronze MODIS promedió todo el bbox por escena). Así el NDVI sería CONSTANTE
en todas las celdas → inútil como feature espacial. Opciones:
- **(A, recomendado)** Reprocesar Bronze/Silver MODIS a **nivel de píxel** (MOD13A2 1 km → varios píxeles
  sobre Lima Este) y asignar a cada celda DEM el píxel más cercano. Así NDVI varía en el espacio.
- **(B)** Dejar NDVI como valor único (constante) y marcarlo como limitación / bajarle peso.
Dime cuál antes de cablear `ndvi_promedio` en Gold.

### Nota para Piero
Pide al agente **solo la Fase A (diagnóstico)** primero y me la pasas; con eso confirmo los fixes (sobre todo
leakage, distancias y CV espacial) antes de que escriba las tablas Gold.
