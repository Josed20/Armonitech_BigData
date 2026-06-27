# Etapa 2 — Capa Silver (limpieza + variables derivadas)

**Proyecto:** Sistema de predicción de huaicos · Big Data Analytics, ESAN
**Esquema de tablas:** `proyectobigdata.silver_*`

---

## 1. Qué hace Silver

Si Bronze solo **aterriza** el dato crudo, Silver lo **prepara**. Hace tres cosas:

1. **Estandariza:** nombres canónicos (`latitude`/`longitude`), tipos correctos, sin nulos en columnas clave, sin descartes silenciosos.
2. **Reproyecta a metros:** pasa de coordenadas geográficas (grados) a **UTM 18S (EPSG:32718)** cuando hay que medir (pendientes, distancias). Ver §4.
3. **Deriva las primeras variables:** del DEM nacen pendiente, aspecto, curvaturas, TWI, TRI; del MODIS, el NDVI por píxel; de los eventos, el target. Ver §5–§7.

> En Silver **todavía no se cruzan las fuentes** entre sí. Cada tabla mejora su propio dato. El cruce (distancias, asignar litología/NDVI a cada celda, lags de lluvia) ocurre en Gold.

---

## 2. Tablas Silver: registros y transformación

| Tabla silver | Registros | Origen (Bronze) | Transformación principal |
|---|---:|---|---|
| `silver_dem_terrain` | **1,759,872** | DEM `.tif` | reproyección a UTM 18S + derivación de 6 variables de terreno |
| `silver_weather_hourly` | **552,240** | `bronze_openmeteo_horario` | cast a numérico + rename canónico |
| `silver_ndvi` | **2,419** | `bronze_modis_ndvi` / `.tif` | NDVI **por píxel** (filtra capa NDVI, agrega en el tiempo) |
| `silver_sinpad_events` | **1,047** | `bronze_indeci_lima_huaicos` + `bronze_sinpad_georef` | filtro Lima Este + fecha + coordenadas + `is_huaico` |
| `silver_waterways` | **376** | `waterways_chosica.geojson` | extrae geometría + `tipo` de drenaje |
| `silver_geologia` | **155** | `bronze_ingemmet_geologia` | extrae `litologia` + centroide |
| `silver_gpm_precipitation` | **60** | `bronze_gpm_precipitation` | limpieza + rename `precipitacion_mm` |
| `silver_fallas_geologicas` | **33** | `bronze_ingemmet_fallas` | geometría + centroide |
| `silver_sinpad_events_quarantine` | **0** | (control) | eventos sin coordenada — ninguno |

> Por qué `silver_dem_terrain` tiene 1.76M filas: el DEM cubre Lima Este a **30 m por celda**; son ~1.76 millones de celdas, cada una con sus variables de terreno.

---

## 3. Variables nuevas generadas (con su tipo)

| Variable | Tabla | Tipo | Qué significa |
|---|---|---|---|
| `pendiente_grados` | dem_terrain | continua | inclinación de la ladera (0–90°) |
| `aspecto_grados` | dem_terrain | circular | orientación de la ladera (0–360°) |
| `curvatura_plan` | dem_terrain | continua | el agua converge (cóncavo) o diverge (convexo) |
| `curvatura_perfil` | dem_terrain | continua | el flujo se acelera o se frena |
| `tri` | dem_terrain | continua | rugosidad del terreno |
| `twi` | dem_terrain | continua | acumulación de humedad |
| `ndvi_promedio/min/max/std` | ndvi | continua | verdor de la vegetación (−1 a 1) |
| `litologia` | geologia | categórica | tipo de roca/suelo |
| `tipo` | waterways | categórica | clase de drenaje (río, quebrada) |
| `is_huaico` | sinpad_events | binaria (target) | ¿ocurrió huaico? 1/0 |

---

## 4. Deep-dive: de Geográfico (grados) a UTM 18S (metros)

### El problema
Las coordenadas geográficas (EPSG:4326) están en **grados** sobre una esfera/elipsoide. Un grado **no es un metro** y además **no mide igual en todas direcciones**: en Lima (~12° Sur), 1° de longitud ≈ **108 km** y 1° de latitud ≈ **111 km**. Si calculas pendiente o distancia directamente en grados, el resultado sale deformado.

### La solución: proyectar a un plano en metros
UTM (*Universal Transverse Mercator*) corta la Tierra en **60 husos** de 6° de longitud. Lima cae en el **huso 18**, hemisferio **Sur** → **UTM 18S**, código **EPSG:32718**. La proyección "apoya" un cilindro sobre el **meridiano central del huso (−75°)** y desenrolla la superficie en un plano. Resultado: dos números en **metros**:

- **Easting (E):** metros al este/oeste del meridiano central. Se le suma un "falso este" de **500.000 m** para que siempre sea positivo.
- **Northing (N):** metros desde el ecuador. En el hemisferio Sur se mide desde un "falso norte" de **10.000.000 m** hacia abajo.

### Ejemplo (Chosica)

| | Longitud / Easting | Latitud / Northing | Unidad |
|---|---|---|---|
| **Geográfico (EPSG:4326)** | −76.70 | −11.94 | grados |
| **UTM 18S (EPSG:32718)** | **314.600** | **8.679.400** | metros |

**Intuición del resultado:**
- Chosica está a `−76.70 − (−75.0) = −1.70°` del meridiano central → `1.70° × 108 km/° ≈ 185 km` al **oeste**. Entonces `E ≈ 500.000 − 185.000 ≈ 315.000 m`. ✓
- Chosica está a `11.94°` al sur del ecuador → `11.94° × 110.9 km/° ≈ 1.324 km`. Entonces `N ≈ 10.000.000 − 1.324.000 ≈ 8.676.000 m`. ✓

### Cómo se hace en código
No se calcula a mano (las fórmulas exactas usan series del elipsoide); lo hace la librería `pyproj`/`rasterio`:

```python
from pyproj import Transformer
t = Transformer.from_crs("EPSG:4326", "EPSG:32718", always_xy=True)
E, N = t.transform(-76.70, -11.94)   # (lon, lat en grados) -> (Easting, Northing en metros)
# E ≈ 314600 , N ≈ 8679400
```

Para el DEM, `rasterio.warp.reproject(...)` reproyecta el ráster completo a EPSG:32718, de modo que **el tamaño de celda queda en metros (~30 m)** y las derivadas salen correctas.

### Verificación
Lo importante: después de reproyectar, **restar dos puntos da metros**. Si dos celdas distan `ΔE=300, ΔN=400`, la distancia es `√(300²+400²)=500 m`. En grados esto no se podía hacer así.

---

## 5. Deep-dive: las derivadas del DEM (norte, sur, este, oeste)

El DEM es la **altura `z` en función de la posición** `z = f(x, y)`, con `x` = este y `y` = norte **en metros**. Para describir el relieve, se mira cada celda con su **vecindario 3×3** (8 vecinos) y se calcula **cuánto cambia la altura por metro** en cada dirección.

### El vecindario 3×3 con sus puntos cardinales

```
            Oeste     Centro     Este
 Norte      z_NO       z_N       z_NE
 Centro     z_O        z_C        z_E
 Sur        z_SO       z_S       z_SE
```

Las dos derivadas (componentes del gradiente):

```
dz/dx  (cambio hacia el ESTE)  = (z_E − z_O) / (2 · Δ)
dz/dy  (cambio hacia el NORTE) = (z_N − z_S) / (2 · Δ)
            Δ = tamaño de celda en metros = 30
```

- **`dz/dx`** usa el vecino **Este** menos el **Oeste** → cuánto sube/baja el terreno yendo al este.
- **`dz/dy`** usa el vecino **Norte** menos el **Sur** → cuánto sube/baja yendo al norte.

> (El método real, *Horn*, pondera también las esquinas (NE, NO, SE, SO), pero la idea es la misma: Este−Oeste y Norte−Sur.)

### Ejemplo numérico completo

Ventana de alturas (metros), celda = 30 m:

```
            Oeste   Centro   Este
 Norte      1000    1005    1010
 Centro     1002    1008    1015
 Sur        1004    1012    1020
```

**Paso 1 — gradientes:**
```
dz/dx = (z_E − z_O)/(2·30) = (1015 − 1002)/60 =  0.2167
dz/dy = (z_N − z_S)/(2·30) = (1005 − 1012)/60 = −0.1167
```

**Paso 2 — pendiente** (magnitud del gradiente):
```
pendiente = arctan( √(0.2167² + 0.1167²) )
          = arctan( √(0.0470 + 0.0136) )
          = arctan( 0.2461 ) ≈ 13.8°
```
→ ladera moderada. *Por qué physical:* `tan(pendiente)=subida/avance`; la gravedad empuja el material a lo largo de esa pendiente.

**Paso 3 — aspecto** (dirección a la que mira la ladera):
```
aspecto = atan2(dz/dy, dz/dx)  → se convierte a 0–360°
```
Aquí el terreno sube hacia el este y hacia el sur (z_S=1012 > z_N=1005), así que la ladera **desciende hacia el noroeste** → ese es su aspecto. *Por qué:* la orientación cambia la exposición al sol y a la lluvia.

**Paso 4 — TRI** (rugosidad = diferencia media de altura con los 8 vecinos):
```
|1000−1008|=8  |1005−1008|=3  |1010−1008|=2  |1002−1008|=6
|1015−1008|=7  |1004−1008|=4  |1012−1008|=4  |1020−1008|=12
TRI ≈ (8+3+2+6+7+4+4+12)/8 = 5.75 m
```
→ rugosidad moderada. *Por qué:* terreno más quebrado = más inestable.

**Paso 5 — TWI** (humedad topográfica = `ln(área / tan(pendiente))`):
```
tan(13.8°) = 0.246
TWI = ln( a / 0.246 )   (a = área que drena a la celda)
```
Si la celda es plana y recibe mucha agua, `a` grande y `tan` chico → **TWI alto** (se encharca). Empinada → **TWI bajo** (el agua escurre). *Por qué:* el suelo saturado dispara deslizamientos.

**Las curvaturas** son las **segundas** derivadas (`d²z/dx²`, `d²z/dy²`, `d²z/dxdy`): miden cómo cambia la propia pendiente — si el flujo converge/acelera (método Zevenbergen-Thorne).

---

## 6. Deep-dive: NDVI por píxel (MODIS)

**NDVI** = `(NIR − Rojo) / (NIR + Rojo)`, de −1 a 1. Ejemplo: NIR=0.40, Rojo=0.20 → `(0.40−0.20)/(0.40+0.20)=0.33` (vegetación moderada).
**Transformación:** se leyeron los 138 GeoTIFF de NDVI **por píxel** (1 km), se aplicó el factor de escala (×0.0001), se filtró a [−1,1] y se **agregó en el tiempo** por píxel → `ndvi_promedio/min/max/std`. Resultado: **2.419 píxeles** con valor propio (antes, agregado sobre todo el bbox, había 1 solo valor). *Por qué importa:* la vegetación sujeta el suelo; menos NDVI = más erosión.

---

## 7. Deep-dive: eventos → target

`silver_sinpad_events` (1.047 filas): se filtró INDECI a Lima Este y tipos huaico, la **fecha** limpia de INDECI (2003–2020), las **coordenadas** del centroide distrital (de SINPAD), y se creó **`is_huaico = 1`** (es la respuesta que el modelo aprenderá). Los **negativos** (no-evento) se generan en Gold, no aquí.

---

## 8. ¿Estas variables pasaron pruebas estadísticas en Silver?

**No.** En Silver solo se **fabrican y limpian**. Las pruebas (Kruskal-Wallis/ANOVA, Chi², VIF de multicolinealidad, Spearman) corren en **Gold (NB08)**, sobre la tabla de features ya ensamblada con `is_huaico` al lado. Resultados reales en `Resultado/gold_eda_*.csv`.

---

## 9. Resumen

- **9 tablas Silver** construidas desde el Bronze real, con contrato de nombres canónico y 0 nulos en claves.
- De **1 variable** (elevación) salieron **6** de terreno; el NDVI pasó de 1 valor a **2.419 píxeles**.
- Dos transformaciones clave: **reproyección Geográfico→UTM 18S** (medir en metros) y **derivadas del DEM** (norte/sur/este/oeste).
- Silver deja todo listo para que **Gold cruce las fuentes** y arme el vector de features por celda.
