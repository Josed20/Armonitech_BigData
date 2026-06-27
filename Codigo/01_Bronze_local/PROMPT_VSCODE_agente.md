# Prompt para el agente de VS Code — Ejecutar la capa Bronze en local

Copia y pega el bloque de abajo en tu agente de VS Code (Copilot Chat / Cline / Continue).
Está pensado para Windows, con el motor local ya instalado (JDK 17 + winutils + PySpark).

---

```
CONTEXTO
Estoy desarrollando un sistema de predicción de huaicos (proyecto Big Data, ESAN).
El pipeline sigue arquitectura medallion (Bronze → Silver → Gold → Modelos).
Originalmente se escribió para Databricks; lo estoy migrando para correr 100% en LOCAL
(Windows) con PySpark + Delta Lake, SIN Databricks.

Trabaja SIEMPRE en la carpeta:
  C:\Users\marks\Documents\Piero\BigData\Codigo\01_Bronze_local

Ahí están:
  - local_setup.py          -> motor local (SparkSession + Delta + shim de dbutils + rutas)
  - NB00_bronze_ingesta_apis_LOCAL.ipynb
  - NB01_bronze_consolidation_LOCAL.ipynb
  - NB02_bronze_quality_checks_LOCAL.ipynb
  - README_LOCAL.md         -> detalles del entorno

OBJETIVO
Ejecutar los 3 notebooks Bronze EN ORDEN (NB00 → NB01 → NB02), dejar las tablas Delta
creadas en el warehouse local, y reportarme el estado. NO cambies la lógica de negocio
de los notebooks; si encuentras un bug, avísame antes de modificarlo.

PASO 0 — Verificar entorno (en terminal PowerShell)
  1. Confirma variables: `echo $env:JAVA_HOME` y `echo $env:HADOOP_HOME` (deben existir).
  2. Verifica Java: `java -version` (debe ser 17).
  3. Verifica/instala dependencias de Python (una sola vez):
     pip install pyspark==3.5.1 delta-spark==3.2.0 pandas openpyxl requests h5py rasterio geopandas fiona pyproj shapely
  4. Confirma que existe la carpeta de datos:
     C:\Users\marks\Documents\Piero\BigData\data_bronze_upload\  (con dem\ y sinpad\).

PASO 1 — Prueba de humo del motor local
  Ejecuta desde la carpeta 01_Bronze_local:
     python -c "import local_setup as s; print(s.spark.version); s.spark.sql('SHOW DATABASES').show()"
  Debe imprimir la versión de Spark y listar la base `proyectobigdata`.
  (La PRIMERA vez descarga los JAR de Delta desde Maven → requiere internet.)
  Si falla por memoria, no cambies nada y muéstrame el error completo.

PASO 2 — Ejecutar los notebooks EN ORDEN
  Ejecuta uno por uno y NO sigas al siguiente si el anterior falló.
  Usa nbconvert (ejecuta en el directorio del notebook):

     cd "C:\Users\marks\Documents\Piero\BigData\Codigo\01_Bronze_local"
     jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1800 NB00_bronze_ingesta_apis_LOCAL.ipynb
     jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1800 NB01_bronze_consolidation_LOCAL.ipynb
     jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1800 NB02_bronze_quality_checks_LOCAL.ipynb

  (Alternativa: abre cada .ipynb en VS Code y usa "Run All", seleccionando el mismo
  intérprete de Python donde instalaste pyspark.)

PASO 3 — Validar resultados
  Tras NB02, ejecuta este chequeo y pégame la salida:

     python -c "import local_setup as s; df=s.spark.sql('SHOW TABLES IN proyectobigdata'); df.show(50, truncate=False); [print(t.tableName, s.spark.table(f'proyectobigdata.{t.tableName}').count()) for t in df.collect()]"

  Y muéstrame la auditoría de ingesta:

     python -c "import local_setup as s; s.spark.table('proyectobigdata.bronze_ingestion_log').select('tabla','fuente','filas','estado','segundos').orderBy('tabla').show(50, truncate=False)"

QUÉ REPORTARME AL FINAL
  1. Qué notebooks corrieron OK y cuáles fallaron (con el traceback completo si hubo error).
  2. La lista de tablas `bronze_*` creadas con su nº de filas.
  3. La tabla `bronze_ingestion_log` (estado por fuente).
  4. El esquema (columnas) de estas tablas clave:
       proyectobigdata.bronze_indeci_lima_huaicos
       proyectobigdata.bronze_openmeteo_horario
       proyectobigdata.bronze_sinpad_georef
     usando: s.spark.table('proyectobigdata.<tabla>').printSchema()
  5. Cualquier WARNING o columna con muchos nulos que veas en NB02.

REGLAS
  - No modifiques la lógica de negocio ni los nombres de columnas sin avisarme primero.
  - Si una fuente que usa internet (Open-Meteo, INGEMMET, IGP) falla, continúa con el resto
    y repórtame cuáles fallaron (no abortes todo el notebook).
  - Faltan localmente las carpetas gpm\ y modis\: es esperado, NB00 usa su fallback.
  - Si algo no corre, dame el error textual; no inventes datos ni hardcodees resultados.
```

---

## Notas para ti (Piero), fuera del prompt

- El agente trabaja en **tu** máquina, así que él sí puede ejecutar (yo no puedo).
- Cuando tengas las salidas del PASO 3 y 4, pásamelas y con eso entramos a **Silver**
  con los nombres de columnas reales (ahí está la raíz del desorden `latitud/latitude`).
- Si tu agente usa otro intérprete de Python, asegúrate de que sea el mismo donde
  instalaste `pyspark` (en VS Code: "Python: Select Interpreter").
