# Limitaciones Identificadas y Hoja de Ruta Tecnológica (Trabajo Futuro)

Este documento detalla las restricciones científicas y técnicas identificadas en el pipeline actual de Big Data y propone una arquitectura para el despliegue del sistema híbrido en tiempo real mediante sensores de Internet de las Cosas (IoT).

---

## ⚠️ 1. Limitaciones Metodológicas y de Datos Acotadas

### A. Resolución del Modelo Digital de Elevación (DEM)
* **El Problema:** El proyecto utiliza rasters NASADEM/SRTM con una resolución espacial de 1 segundo de arco (~30x30 metros por celda).
* **El Impacto:** En las microcuencas de Chosica y Chaclacayo, existen canales de quebrada secas muy angostas (de entre 5 y 15 metros de ancho) que encauzan flujos destructivos. A una resolución de 30m, estas micro-quebradas pueden verse suavizadas o diluidas en la grilla del relieve, reduciendo el cálculo local de la pendiente y el TWI, lo que atenúa subestimando la probabilidad de susceptibilidad estática.

### B. Granularidad Espacial y Temporal de Precipitaciones
* **El Problema:** Las fuentes de precipitación provienen del satélite NASA GPM y del reanálisis ERA5. Su resolución espacial es gruesa (aproximadamente 10 km y 25 km por celda respectivamente).
* **El Impacto:** Las precipitaciones en la vertiente andina de Lima Este presentan un carácter orográfico marcado (microclimas). Es común que se desate una tormenta torrencial focalizada en las partes altas de una quebrada específica, mientras que a 8 km la estación o el satélite promedia la celda registrando lluvias leves. Esto introduce un margen de error (Falsos Negativos) en la red BiLSTM.

---

## 📡 2. Hoja de Ruta Tecnológica: Sensores IoT en Tiempo Real

Para superar las limitaciones climáticas y migrar el sistema hacia una solución de alerta en tiempo real, se plantea la integración de hardware de bajo costo y comunicación de largo alcance en las quebradas:

```
  ┌─────────────────────────────────────────────────────────────┐
  │                   MICROCUENCA ALTA (CHOSICA)                │
  └──────────────────────────────┬──────────────────────────────┘
                                 ▼
      ┌───────────────────────────────────────────────────┐
      │   Red de Pluviómetros y Humedad de Suelo (IoT)     │
      └──────────────────────────┬────────────────────────┘
                                 ▼ (Protocolo LoRaWAN)
      ┌───────────────────────────────────────────────────┐
      │         Gateway Base / Conexión Celular (4G)      │
      └──────────────────────────┬────────────────────────┘
                                 ▼ (Mensajería JSON)
  ┌─────────────────────────────────────────────────────────────┐
  │                   CAPA NUBE / STREAM PROCESSING             │
  └──────────────────────────────┬──────────────────────────────┘
                                 ▼
         ┌───────────────────────┴───────────────────────┐
         │              Apache Kafka Broker              │
         └───────────────────────┬───────────────────────┘
                                 ▼ (Estructura en Stream)
         ┌───────────────────────┴───────────────────────┐
         │        Databricks Structured Streaming        │
         └───────────────────────┬───────────────────────┘
                                 ▼
      ┌───────────────────────────────────────────────────┐
      │   Inferencia Híbrida: Alerta Roja en Segundos     │
      └───────────────────────────────────────────────────┘
```

### Componentes de Hardware Propuestos:
1. **Pluviómetros de balancín digital:** Instalados en las cabeceras de las 8 quebradas más peligrosas de Chosica (ej. Pedregal, Quirio, Carosio).
2. **Sensores capacitivos de humedad de suelo (in-situ):** Introducidos a 30cm y 60cm de profundidad en las laderas críticas para medir la saturación real de la arcilla.
3. **Módulos inalámbricos LoRaWAN:** Permiten enviar paquetes pequeños de datos a distancias de hasta 15 km a través de cerros sin requerir red celular en la quebrada alta, consumiendo baterías de larga duración (3 a 5 años).

---

## 💻 3. Integración en Databricks con Structured Streaming y Kafka

La ingesta de sensores IoT se procesará bajo la siguiente arquitectura de software de Big Data:
* **Broker Apache Kafka:** Recibe los payloads JSON emitidos por los gateways de los sensores IoT. Cada mensaje contiene el ID del sensor, timestamp, humedad de suelo (\%) y lluvia acumulada (mm).
* **Databricks Structured Streaming:** Ingiere el stream continuo desde Kafka directamente a la capa Delta Bronze. El código Spark procesa las ventanas temporales dinámicas en memoria:
  ```python
  # Simulación de lectura continua en Spark
  df_stream = (spark.readStream
               .format("kafka")
               .option("kafka.bootstrap.servers", "broker:9092")
               .option("subscribe", "sensor_clima_topics")
               .load()
               .selectExpr("CAST(value AS STRING) as json_payload"))
  ```
* **Inferencia Instantánea:** Cada 5 minutos, el motor de streaming cruza el acumulado de lluvia actual con la susceptibilidad estática pre-calculada por XGBoost para esa coordenada específica, disparando alertas de evacuación de forma automatizada en menos de 10 segundos desde el pico físico de la lluvia.
