# Arquitectura

Universidad Galileo · Postgrado en Inteligencia Artificial
Proyecto final · Diego Fernando Alvarez Muñoz · carné 24003874

## 1. Principio de separación

El sistema mantiene separadas tres responsabilidades que suelen aparecer
mezcladas: generar las condiciones de prueba, ejecutar un método de extracción
y medir el resultado. Mientras permanezcan separadas, incorporar un método
nuevo no obliga a modificar el generador ni las métricas, y revisar una métrica
no obliga a repetir ninguna inferencia.

```
  API del BOE
      |
      +-- PDF --> rasterizar --> degradar(nivel, semilla) --+
      |                                                      |
      +-- XML --> verdad de referencia                       |
                        |                                    v
                        |                          +------------------+
                        |                          |    Extractor     |
                        |                          | (interfaz comun) |
                        |                          +------------------+
                        |                            |       |      |
                        |                        reglas    texto  imagen
                        |                            +-------+------+
                        |                                    v
                        |                               Lectura
                        |                        (8 campos, segundos, json_ok)
                        |                                    |
                        v                                    v
                  normalizacion  <--------------------  SQLite (crudo)
                        |
                        v
              metricas por campo --> curvas, punto de quiebre, votacion
```

## 2. Componentes

### 2.1 Núcleo (`src/nucleo.py`)

Agrupa en nueve secciones delimitadas la configuración del experimento y las
operaciones que no dependen del motor evaluado.

| Sección | Contenido |
|---|---|
| Configuración congelada | niveles de degradación, campos, rutas |
| Normalización | un normalizador por tipo de campo |
| Métricas | coincidencia exacta, recall, distancia, abstención |
| Corpus | descarga desde la API y verdad derivada del XML |
| Degradación | rasterizado, semilla determinista y los seis factores |
| Lector OCR | clase `LectorOCR` con control de resolución |
| Motor A | expresiones regulares sobre el texto |
| Consignas | las dos consignas y los analizadores de salida |
| Persistencia | SQLite con escritura incremental y reanudación |

La configuración se sitúa al principio del archivo y está congelada de forma
deliberada. Una modificación en los niveles de degradación o en la
normalización invalidaría las métricas ya publicadas, por lo que conviene que
sea visible y que existan pruebas que la fijen, en `tests/test_degradacion.py`
y `tests/test_normalizacion.py`.

### 2.2 Interfaz de extractores (`src/extractores.py`)

Define el contrato común. Un extractor recibe una página y devuelve una
`Lectura` compuesta por los ocho campos, el tiempo de inferencia y un
indicador de si la salida resultó interpretable.

| Clave | Nombre | Modalidad | Depende de |
|---|---|---|---|
| A | OCR + reglas | texto | OCR |
| B | OCR + modelo | texto | OCR y modelo |
| C | Imagen + modelo | imagen | modelo |

El motor de OCR y el modelo se reciben en el constructor en lugar de crearse
dentro del extractor. Esta inversión permite tres cosas: que los motores B y C
compartan una única instancia del modelo en memoria de vídeo, que la envoltura
`OCRUnaVez` transcriba cada página una sola vez aunque la consuman dos
motores, y que las pruebas sustituyan ambos componentes por dobles y se
ejecuten sin tarjeta gráfica en menos de un segundo.

Incorporar un motor consiste en heredar de `Extractor`, implementar el método
`extraer` y registrarlo con el decorador `registrar`. El generador de
degradación, las métricas y la capa de almacenamiento no requieren cambio
alguno.

### 2.3 Modelo generativo (`src/motor_qwen.py`)

Implementación concreta sobre Qwen2.5-VL de siete mil millones de parámetros
cuantizado a cuatro bits. Cumple el protocolo `MotorGenerativo`, que exige un
único método, `generar(consigna, imagen)`.

Las dependencias pesadas se importan dentro de los métodos y no en la cabecera
del archivo, de modo que el módulo puede importarse en entornos sin PyTorch,
como el de las pruebas o el del explorador de la demostración, y solo falla,
con un mensaje que indica qué instalar, si se solicita efectivamente una
generación.

### 2.4 Calibración (`demo/calibracion.py`)

Contiene la tabla de exactitud medida y la regla de resolución. Es la pieza
que convierte tres lecturas en un valor acompañado de una confianza
respaldada: cuenta cuántos motores coinciden y consulta la frecuencia
observada para ese patrón a esa resolución. Los valores de la tabla son datos
del experimento y no parámetros ajustables.

### 2.5 Demostrador (`demo/app.py`)

Consume la interfaz de extractores para la extracción en vivo y la base de
resultados para el explorador. No contiene lógica de extracción ni de
medición.

## 3. Flujo de datos

Las predicciones se almacenan en crudo. La salida literal del modelo se guarda
junto a la interpretada y las métricas se calculan con posterioridad, en la
fase de análisis. En consecuencia, una modificación en la normalización, en el
analizador de JSON o en una métrica supone segundos de recálculo en lugar de
horas de inferencia. Durante el proyecto esta propiedad se aprovechó en varias
ocasiones: la normalización de fechas se corrigió después de las corridas, el
umbral del punto de quiebre se recalculó al final y el motor A se reescribió
cuatro veces contra el mismo texto almacenado.

La escritura es incremental y la clave de almacenamiento es la terna
documento, nivel y motor. Una corrida interrumpida se reanuda consultando qué
registros faltan. Las corridas del motor C se extienden varias horas, por lo
que sin esta propiedad una interrupción costaría la sesión completa.

La semilla de degradación deriva del documento y del nivel mediante
`zlib.crc32` y no mediante la función `hash` de Python, por las razones
expuestas en el apartado 8 de `decisiones-tecnicas.md`.

## 4. Elementos excluidos de forma deliberada

No se incorpora orquestador ni cola de trabajos. El procesamiento es de una
página a la vez, en flujo, dado que la restricción del sistema es la memoria
de vídeo disponible y no el grado de paralelismo.

No se incorpora capa de configuración externa. Los parámetros del experimento
residen en el código y están congelados, que es la condición que corresponde a
un experimento cuyos resultados se publican.
