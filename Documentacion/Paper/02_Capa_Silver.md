# Capítulo 2 — Capa Silver (limpieza, estandarización y variables derivadas)

**Proyecto:** Sistema de alerta temprana de huaicos · Lima Este, Perú
**Curso:** Big Data Analytics · ESAN
**Arquitectura:** Medallion (Bronze → **Silver** → Gold → Modelos) · **100% local** (PySpark 3.5.1 + Delta Lake 3.2.0)
**Esquema de tablas:** `proyectobigdata.silver_*`

> Todas las columnas, fórmulas y conteos de este documento se extrajeron **del código real de los notebooks** (`NB03`–`NB06`) y del esquema de las tablas Delta, no de memoria.

---

## 1. Qué hace Silver

Si Bronze **aterriza** el dato crudo, Silver lo **prepara**, con tres tareas:

1. **Estandariza:** nombres canónicos (`latitude`/`longitude`), tipos correctos (`cast`), selección **explícita** de columnas (sin descartes silenciosos), *asserts* de contrato y verificación de **0 nulos** en columnas clave.
2. **Reproyecta a metros:** de geográfico (EPSG:4326, grados) a **UTM 18S (EPSG:32718, metros)** donde haya que medir (DEM).
3. **Deriva las primeras variables:** del DEM nacen pendiente, aspecto, curvaturas, TWI, TRI; del MODIS, el NDVI por píxel; de los eventos, el target `is_huaico`.

**Regla clave:** en Silver **todavía NO se cruzan las fuentes** entre sí. Cada tabla mejora su propio dato. El cruce (distancias, asignar litología/NDVI a cada celda, lags de lluvia) ocurre en **Gold**.

---

## 2. Variables que quedan POR FUENTE (lo esencial)

Esta es la parte central: **con cuántas columnas queda cada tabla Silver y cuáles son nuevas** (creadas en esta capa, no existían en Bronze).

### 2.1 DEM → `silver_dem_terrain` — 1,759,872 filas · **10 columnas**

Del DEM, la **única variable original es la elevación** (`z`). Todo lo demás se **crea en Silver**.

| Columna final | ¿Nueva? | Origen / cómo se obtiene |
|---|---|---|
| `latitude` | derivada | centro del píxel reproyectado a 4326 |
| `longitude` | derivada | centro del píxel reproyectado a 4326 |
| `elevacion_m` | original | valor del ráster DEM (NASADEM 30 m) |
| `pendiente_grados` | **NUEVA** | `arctan(√(dz_dx²+dz_dy²))` |
| `aspecto_grados` | **NUEVA** | `atan2(dz_dy, −dz_dx)` → 0–360° |
| `curvatura_plan` | **NUEVA** | Zevenbergen-Thorne (2ª derivada) |
| `curvatura_perfil` | **NUEVA** | Zevenbergen-Thorne (2ª derivada) |
| `tri` | **NUEVA** | RMS de diferencias con 8 vecinos |
| `twi` | **NUEVA** | `ln(área_celda / tan(pendiente))` |
| `fuente_dem` | metadato | `"nasadem_30m"` |

→ **6 variables nuevas de terreno** creadas a partir de 1 (la elevación).

### 2.2 Open-Meteo → `silver_weather_hourly` — 552,240 filas · **9 columnas**

Aquí **NO se crea ninguna variable nueva**: solo *cast* a numérico y **rename canónico**.

| Columna final | ¿Nueva? | Origen (Bronze) |
|---|---|---|
| `latitude` | renombrada | `latitud` |
| `longitude` | renombrada | `longitud` |
| `datetime_hora` | cast | `to_timestamp(datetime_hora)` |
| `precipitation` | cast | `precipitation` (double) |
| `temperature_2m` | cast | `temperature_2m` (double) |
| `relative_humidity_2m` | cast | `relative_humidity_2m` (double) |
| `wind_speed_10m` | cast | `wind_speed_10m` (double) |
| `estacion` | igual | `estacion` |
| `anio` | cast | `anio` (int) |

→ **0 variables nuevas.** Solo estandarización (las features de lluvia con *lags* se crean en Gold).

### 2.3 GPM → `silver_gpm_precipitation` — 60 filas · **4 columnas**

| Columna final | ¿Nueva? | Origen (Bronze) |
|---|---|---|
| `latitude` | renombrada | `latitud` |
| `longitude` | renombrada | `longitud` |
| `fecha` | cast string | `fecha` |
| `precipitacion_mm` | **renombrada** | `precipitacion_mm_hr` → `precipitacion_mm` |

→ **0 variables nuevas** (solo limpieza + rename).

### 2.4 MODIS → `silver_ndvi` — 2,419 filas (píxeles) · **6 columnas**

Se **agrega el NDVI por píxel a lo largo del tiempo** (`groupBy(lat,lon)` sobre `ndvi_media`). Las 4 estadísticas son **nuevas**.

| Columna final | ¿Nueva? | Cómo se obtiene |
|---|---|---|
| `latitude` | derivada | `latitud_centro` del píxel |
| `longitude` | derivada | `longitud_centro` del píxel |
| `ndvi_promedio` | **NUEVA** | `avg(ndvi_media)` por píxel |
| `ndvi_min` | **NUEVA** | `min(ndvi_media)` por píxel |
| `ndvi_max` | **NUEVA** | `max(ndvi_media)` por píxel |
| `ndvi_std` | **NUEVA** | `stddev(ndvi_media)` por píxel |

→ **4 variables nuevas.** El salto: de **1 valor** agregado a todo el bbox → **2,419 píxeles** con NDVI propio.

### 2.5 INDECI + SINPAD → `silver_sinpad_events` — 1,047 filas · **10 columnas**

Aquí nace **el target del proyecto**.

| Columna final | ¿Nueva? | Cómo se obtiene |
|---|---|---|
| `latitude` | **NUEVA** | centroide distrital (avg lat de SINPAD por ubigeo/nombre) |
| `longitude` | **NUEVA** | centroide distrital (avg lon de SINPAD) |
| `fecha` | cast | `to_date(to_timestamp(fecha__de_la_emer))` |
| `anio` | cast | `año` → int |
| `dpto` | limpia | `trim(dpto.)` |
| `prov` | limpia | `trim(prov.)` |
| `dist` | limpia | `trim(dist.)` |
| `emergencia` | limpia | `upper(trim(emergencia))` |
| `is_huaico` | **NUEVA (target)** | `1` si `emergencia rlike "HUAYCO\|DESLIZAMIENTO\|DERRUMBE"`, si no `0` |
| `zona` | igual | `zona` |

→ **3 variables nuevas** (`latitude`, `longitude` por centroide, e `is_huaico`). Los **negativos** (no-evento) NO se crean aquí; se generan en Gold.

### 2.6 INGEMMET geología → `silver_geologia` — 155 filas · **4 columnas**

| Columna final | ¿Nueva? | Cómo se obtiene |
|---|---|---|
| `latitude` | derivada | `lat_centroide` |
| `longitude` | derivada | `lon_centroide` |
| `litologia` | **NUEVA** | `coalesce(DESCRIP, UNIDAD)` |
| `geometry_wkt` | igual | polígono geológico (WKT) |

→ **1 variable nueva** (`litologia`, con respaldo si `DESCRIP` viene vacío).

### 2.7 INGEMMET fallas → `silver_fallas_geologicas` — 33 filas · **3 columnas**

| Columna final | ¿Nueva? | Cómo se obtiene |
|---|---|---|
| `latitude` | derivada | `lat_centroide` |
| `longitude` | derivada | `lon_centroide` |
| `geometry_wkt` | igual | geometría de la falla (WKT) |

→ **0 variables nuevas** (solo geometría + centroide para medir distancia en Gold).

### 2.8 Waterways → `silver_waterways` — 376 filas · **4 columnas**

| Columna final | ¿Nueva? | Cómo se obtiene |
|---|---|---|
| `latitude` | derivada | centroide de la geometría |
| `longitude` | derivada | centroide de la geometría |
| `geometry_wkt` | igual | línea de drenaje (WKT) |
| `tipo` | **NUEVA** | campo `waterway` (río/quebrada/…), `unknown` si falta |

→ **1 variable nueva** (`tipo` de drenaje).

### 2.9 `silver_sinpad_events_quarantine` — 0 filas

Tabla de control (patrón cuarentena): eventos sin coordenada. Quedó **vacía** = todos los eventos se georreferenciaron.

### 2.10 Resumen de variables nuevas por fuente

| Tabla Silver | Cols finales | Variables NUEVAS creadas |
|---|---:|---|
| `silver_dem_terrain` | 10 | **6**: pendiente, aspecto, curv_plan, curv_perfil, tri, twi |
| `silver_ndvi` | 6 | **4**: ndvi_promedio/min/max/std |
| `silver_sinpad_events` | 10 | **3**: latitude, longitude (centroide), **is_huaico (target)** |
| `silver_geologia` | 4 | **1**: litologia |
| `silver_waterways` | 4 | **1**: tipo |
| `silver_weather_hourly` | 9 | 0 (solo estandarización) |
| `silver_gpm_precipitation` | 4 | 0 (solo limpieza/rename) |
| `silver_fallas_geologicas` | 3 | 0 (geometría + centroide) |

> En total Silver **crea 15 variables nuevas** (6 de terreno + 4 de NDVI + 3 de eventos + litología + tipo de drenaje). El resto es estandarización.

---

## 3. Fórmulas reales del DEM (`silver_dem_terrain`)

El DEM se reproyecta a UTM 18S (remuestreo **bilinear**) para que el tamaño de celda quede en **metros** (`res_x`, `res_y` ≈ 30 m). Luego, con el vecindario 3×3:

**Gradientes** (diferencias centrales, `np.gradient`):
```
dz_dy, dz_dx = np.gradient(elev, res_y, res_x)   # cambio al norte / al este, por metro
```

**Pendiente:**
```
pendiente_rad    = arctan( sqrt(dz_dx² + dz_dy²) )
pendiente_grados = degrees(pendiente_rad)
```

**Aspecto** (0–360°, 0 = Norte, horario):
```
aspecto = degrees( atan2(dz_dy, −dz_dx) ) ; + 360 si negativo
```

**Curvaturas (Zevenbergen & Thorne)** — segundas derivadas (`dz_dx2`, `dz_dy2`, `dz_dxy`):
```
p = dz_dx² + dz_dy² ;  q = p + 1
curvatura_perfil = −2·(dz_dx2·dz_dx² + 2·dz_dxy·dz_dx·dz_dy + dz_dy2·dz_dy²) / (p · q^1.5)
curvatura_plan   =  2·(dz_dx2·dz_dy² − 2·dz_dxy·dz_dx·dz_dy + dz_dy2·dz_dx²) / (p^1.5)
```

**TWI** (humedad topográfica):
```
TWI = ln( (res_x · res_y) / tan(pendiente) )      # tan acotada a ≥ 1e-4
```

**TRI** (rugosidad, **RMS** con 8 vecinos — fórmula que realmente corre en el código):
```
TRI = sqrt( (1/8) · Σ (z_centro − z_vecino)² )
```

> Aclaración: el ejemplo de TRI del `ETAPA2_Silver.md` usaba diferencia media absoluta; el código real usa la **RMS** de arriba.

---

## 4. Reproyección Geográfico → UTM 18S

Las coordenadas geográficas (EPSG:4326) están en **grados**, y 1° no es 1 metro ni mide igual en todas direcciones. Para medir pendientes y distancias se proyecta a **UTM 18S (EPSG:32718)**, que da metros:

```python
from pyproj import Transformer
t = Transformer.from_crs("EPSG:4326", "EPSG:32718", always_xy=True)
E, N = t.transform(-76.70, -11.94)   # (lon, lat) -> (Easting, Northing) en metros
```

Para el DEM, `rasterio.warp.reproject(...)` reproyecta el ráster completo, de modo que el tamaño de celda queda en ~30 m y las derivadas salen correctas. Tras reproyectar, **restar dos puntos da metros** (ej. `ΔE=300, ΔN=400 → 500 m`).

---

## 5. Estandarizaciones transversales (patrón en todas las tablas)

- **Nombres canónicos** `latitude`/`longitude` — arregla el bug raíz `latitud` vs `latitude` que rompía el cableado entre capas.
- **Casts explícitos** de tipo (`double`, `int`, `to_date`/`to_timestamp`).
- **Selección explícita** de columnas (`select(...)`), nunca descartes en silencio.
- **Asserts de contrato** (lista `CONTRATO`/`C_*` de columnas obligatorias) + verificación de **0 nulos** en claves antes de guardar.
- **Patrón cuarentena** para aislar filas malas sin perderlas (`silver_sinpad_events_quarantine`).

---

## 6. Salvedades honestas (para la sustentación)

- **`is_huaico` agrupa 3 tipos** de movimiento de masa: HUAYCO, DESLIZAMIENTO y DERRUMBE (no solo huayco puro). Conviene aclararlo al definir qué cuenta como "positivo".
- **Coordenadas de eventos = centroide distrital**, no el punto exacto del huaico (INDECI no da la coordenada fina). Es una aproximación a nivel de distrito.
- **Silver no hace pruebas estadísticas** (Kruskal-Wallis/ANOVA, Chi², VIF, Spearman): esas corren en **Gold (NB08)** sobre el vector de features ya ensamblado.
- Silver **aún no une fuentes**: cada tabla mejora su propio dato; el cruce es en Gold.

---

## 7. Resumen ejecutivo

- **9 tablas Silver** construidas desde el Bronze real, con contrato de nombres canónico y 0 nulos en claves.
- **15 variables nuevas creadas** en total: 6 de terreno (DEM), 4 de NDVI, 3 de eventos (lat/lon centroide + `is_huaico`), litología y tipo de drenaje.
- Dos transformaciones clave: **reproyección Geográfico→UTM 18S** (medir en metros) y **derivadas del DEM** (norte/sur/este/oeste con el vecindario 3×3).
- Silver deja todo listo para que **Gold cruce las fuentes** y arme el vector de features por celda.

---

### Archivos de referencia
- Notebooks: `Codigo/02_Silver_local/NB03_silver_dem_terrain_LOCAL.ipynb`, `NB04_silver_sinpad_events_LOCAL.ipynb`, `NB05_silver_climate_weather_LOCAL.ipynb`, `NB06_silver_geospatial_vectors_LOCAL.ipynb`.
- Tablas Delta: `spark_warehouse/proyectobigdata.db/silver_*`.
- Documento base: `Documentacion/ETAPA2_Silver.md`.
</content>
