# Plan de Demo y Contingencia para la Presentación

Este plan describe cómo realizar la demostración práctica del script de inferencia híbrida y qué acciones de contingencia tomar ante posibles fallos de conexión o problemas en Databricks durante la sustentación.

---

## 💻 1. Plan de Demostración Práctica (Demo)

El objetivo es demostrar al jurado que el sistema de decisión híbrida es funcional y modular mediante la ejecución del script `hybrid_risk_inference.py`.

### Pasos para la Demostración en Vivo:
1. **Abrir la terminal de comandos:** Abrir PowerShell o la consola del sistema con anticipación.
2. **Navegar al directorio de resultados:** Mostrar al jurado el archivo de datos sintéticos de entrada (`predicciones_sistema_hibrido.csv` inicial).
3. **Ejecutar el script con Python:**
   ```bash
   python "C:\Cursos\BIG DATA ANALYTICS\ProyectoBigData\Resultadoesultados\hybrid_risk_inference.py"
   ```
4. **Explicar la salida por consola:** Detallar al jurado cómo el script clasifica en tiempo real cada caso (por ejemplo, cómo discrimina que en `Quebrada_Libertad` hay susceptibilidad Muy Alta pero riesgo final Alto debido a la escasez de lluvia).
5. **Mostrar el archivo CSV de salida:** Abrir el archivo `predicciones_sistema_hibrido.csv` generado y mostrar las columnas que contienen la recomendación operativa de Defensa Civil.

---

## 🚨 2. Plan de Contingencia ante Fallos Técnicos

Durante una presentación académica en vivo, existe el riesgo de que fallen los servicios en la nube de Databricks, se pierda la conexión a Internet o el código en Spark demore en ejecutarse.

### Escenario A: Caída de la plataforma Databricks o pérdida de conexión
* **Acción de Contingencia:** No intente reiniciar el clúster o reconectarse repetidamente en vivo, ya que esto consume valioso tiempo de exposición.
* **Solución Preparada:** Utilice los archivos del expediente técnico que hemos consolidado en la carpeta local `Resultado/`. Presente al profesor las estructuras de datos y diagramas directamente desde los documentos locales y demuestre la funcionalidad del sistema corriendo el script de inferencia localmente en la terminal de Python, el cual es 100% independiente de Databricks y de la conexión a Internet.

### Escenario B: El jurado cuestiona la veracidad de los notebooks
* **Acción de Contingencia:** Mantenga la calma ante preguntas capciosas del jurado sobre si el código en Spark realmente funciona.
* **Solución Preparada:** Abra el documento local `Resultado/05_MATRIZ_EVIDENCIAS_HUAICOS.md`. Este archivo contiene la matriz de trazabilidad exacta del proyecto. Muestre al docente qué notebook y qué número de celda en el repositorio local ejecuta cada algoritmo (por ejemplo, el cálculo del TRI/TWI, el join de Sedona o la exclusión del leakage).

### Escenario C: El script de inferencia local no corre (error de entorno Python)
* **Acción de Contingencia:** Si la consola de Python de la máquina local tiene conflictos de librerías o dependencias.
* **Solución Preparada:** Abra el documento `Resultado/09_DEMO_SISTEMA_HIBRIDO.md` en un editor de Markdown o bloc de notas. Este archivo contiene la captura exacta de la consola de salida y la estructura del código en texto plano, lo que permite explicar paso a paso la lógica orientada a objetos de la demo sin requerir que la consola de comandos se ejecute.
