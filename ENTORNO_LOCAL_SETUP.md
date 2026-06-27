# Configuración del entorno local — ProyectoBigData (capa Bronze)

**Fecha:** 25 jun 2026 · **Máquina:** Windows 11 Pro · **Objetivo:** poder ejecutar localmente los notebooks de la capa Bronze (`Codigo/01_Bronze/`) que originalmente fueron escritos para **Databricks**.

---

## 1. Por qué hacemos esto

Los notebooks `NB00`, `NB01` y `NB02` de la capa Bronze están escritos para **Databricks** (usan Spark, Delta Lake, `dbutils`, Unity Catalog y Volúmenes `/Volumes/workspace/proyectobigdata/...`). Para correrlos en esta PC **sin Databricks**, necesitamos reproducir localmente las piezas del motor:

| Pieza | Para qué sirve |
|-------|----------------|
| **Java (JDK 17)** | Spark corre sobre la JVM; sin Java no arranca |
| **Hadoop / winutils** | En Windows, Spark necesita `winutils.exe` + `hadoop.dll` para el acceso a disco (HDFS local / file system) |
| **PySpark 3.5.1** | El motor Spark + API de Python para ejecutar el código de los notebooks |

> ⚠️ Esto habilita el **motor**. Algunas partes de los notebooks (rutas `/Volumes/...`, `dbutils`, `saveAsTable` a Unity Catalog) todavía deberán **adaptarse** para apuntar a carpetas locales. Eso es el siguiente paso, después de validar el entorno.

---

## 2. Qué instalamos y dónde

Todo el entorno vive en una carpeta dedicada: **`C:\Users\marks\BigDataEnv\`**

| Componente | Versión | Ruta |
|------------|---------|------|
| **JDK** | 17.0.12 LTS | `C:\Users\marks\BigDataEnv\jdk-17.0.12` |
| **Hadoop (winutils)** | 3.3.6 | `C:\Users\marks\BigDataEnv\hadoop-3.3.6` |
| **PySpark** | 3.5.1 | paquete pip de Python |

**Archivos fuente usados (ZIP):**
- `jdk-17.0.12_windows-x64_bin.zip`
- `winutils-20260625.zip` (contenía un repo con muchas versiones de Hadoop; usamos **hadoop-3.3.6** por compatibilidad con PySpark 3.5)

---

## 3. Variables de entorno configuradas (persistentes, nivel Usuario)

```
JAVA_HOME    = C:\Users\marks\BigDataEnv\jdk-17.0.12
HADOOP_HOME  = C:\Users\marks\BigDataEnv\hadoop-3.3.6
```

Y se agregaron al **PATH** del usuario:

```
%JAVA_HOME%\bin
%HADOOP_HOME%\bin
```

> Estas variables son **persistentes**: quedan guardadas a nivel de usuario de Windows, así que sobreviven al reinicio. Una terminal nueva ya las tendrá disponibles.

---

## 4. Verificación

| Check | Resultado |
|-------|-----------|
| `java -version` | ✅ `java version "17.0.12" 2024-07-16 LTS` |
| `winutils.exe systeminfo` | ✅ responde (el aviso de contadores de red es inofensivo) |
| `winutils.exe` presente | ✅ `C:\Users\marks\BigDataEnv\hadoop-3.3.6\bin\winutils.exe` |
| `hadoop.dll` presente | ✅ `C:\Users\marks\BigDataEnv\hadoop-3.3.6\bin\hadoop.dll` |
| PySpark 3.5.1 | ⏳ instalándose vía `pip install pyspark==3.5.1` |

---

## 5. Cómo usar el entorno (en una terminal nueva)

```powershell
# Verificar Java
java -version

# Verificar PySpark
python -c "import pyspark; print(pyspark.__version__)"

# Probar un SparkSession local
python -c "from pyspark.sql import SparkSession; s=SparkSession.builder.master('local[*]').appName('test').getOrCreate(); print(s.range(5).count()); s.stop()"
```

---

## 6. Próximos pasos (pendientes)

1. ⏳ Confirmar instalación de **PySpark 3.5.1** y que arranca un `SparkSession` local.
2. ⬜ Instalar **Delta Lake** para Spark (`delta-spark` compatible con Spark 3.5) — los notebooks escriben tablas Delta.
3. ⬜ Instalar librerías de datos que usan los notebooks: `pandas`, `openpyxl`, `requests`, `h5py`, `rasterio`, `geopandas`.
4. ⬜ **Adaptar los notebooks** para entorno local:
   - Reemplazar/stubbear `dbutils`.
   - Redirigir rutas `/Volumes/workspace/proyectobigdata/bronze/` → carpeta local (`data_bronze_upload/`).
   - Cambiar `saveAsTable("workspace.proyectobigdata.*")` (Unity Catalog) por tablas Delta locales en un *warehouse* local.
5. ⬜ Datos faltantes a resolver: faltan localmente `gpm/` y `modis/` (solo tenemos `dem/` y `sinpad/`). NB00 además ingiere desde APIs (Open-Meteo, INGEMMET, IGP) → requiere internet.
6. ⬜ Ejecutar en orden: `NB00` → `NB01` → `NB02`.

---

## 7. Notas

- Si en una terminal **ya abierta** no se ven las variables, ciérrala y abre una nueva (las variables se leen al iniciar el proceso).
- El motor quedó aislado en `C:\Users\marks\BigDataEnv\`, así que desinstalar es tan simple como borrar esa carpeta y quitar las variables de entorno.
