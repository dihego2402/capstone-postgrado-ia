# Desviaciones respecto de la propuesta

Universidad Galileo · Postgrado en Inteligencia Artificial
Proyecto final · Diego Fernando Alvarez Muñoz · carné 24003874

La propuesta se presentó en septiembre de 2026. Este documento registra los
puntos en que la implementación se apartó de ella y las razones, de manera que
la comparación entre lo planteado y lo entregado pueda realizarse sin
reconstruirla.

## 1. Elementos mantenidos sin variación

La escalera de degradación está implementada con los mismos valores que la
tabla de la propuesta: siete niveles, resolución de 300 a 105 puntos por
pulgada, calidad JPEG de 95 a 30, inclinación de 0.0 a 4.0 grados, ruido de
desviación 0 a 30, desenfoque de 0 a 7 y sombra de 0.00 a 0.36. Los parámetros
se congelaron antes de las corridas definitivas, conforme a lo previsto, y las
pruebas automatizadas los fijan.

Se mantuvieron igualmente los ocho campos y su tipificación, el corpus A de
300 páginas con verdad de referencia derivada de los metadatos XML, la semilla
determinista por documento y nivel, el almacenamiento incremental reanudable
en SQLite, la temperatura cero en los modelos generativos, el procesamiento en
flujo de una página a la vez y la ausencia de entrenamiento de modelos.

## 2. Modelo del motor B

La propuesta indicaba `Qwen2.5-7B-Instruct`, un modelo de solo texto. Se
implementó con `Qwen2.5-VL-7B-Instruct` alimentado únicamente con texto.

Con dos modelos distintos, una diferencia observada entre los motores B y C
podría atribuirse al canal de entrada o a la capacidad del modelo, sin
posibilidad de separar ambas causas. Al compartir modelo y consigna, la única
variable es la modalidad, y la diferencia medida de 42 puntos porcentuales en
el identificador a 120 puntos por pulgada corresponde al aporte del canal
visual.

La modificación refuerza el objetivo planteado en lugar de reducirlo: la
comparación entre modalidades pasa de ser indicativa a ser concluyente.

## 3. Tamaño del corpus B

La propuesta contemplaba 30 páginas impresas y escaneadas. Se procesaron 50.

La ampliación obedece a la necesidad de incluir un número suficiente de
documentos con el campo opcional presente, que es el que permite medir
abstención y alucinación. Con 30 páginas la submuestra con `numero_oficial`
habría resultado insuficiente para extraer conclusiones.

## 4. Análisis por factor de degradación

El escenario (ii) de la propuesta contemplaba aislar cada factor de degradación
a intensidad equivalente al nivel L4, con 6 × 3 = 18 configuraciones. **Se
ejecutó**, sobre 100 documentos en lugar de los 300 del corpus completo, lo que
supone 600 páginas y 1 800 inferencias.

El orden se alteró respecto del plan. El análisis por factor presupone que los
siete niveles llegan al modelo como imágenes distintas, y al medir la escalera
principal se comprobó que no ocurre así: el procesador reescala toda entrada a
un presupuesto fijo de píxeles. Por ello se realizó primero la ablación de ese
presupuesto, que explica la causa, y después el análisis por factor, que mide su
alcance.

La reducción a 100 documentos responde al tiempo disponible: la corrida completa
tomó 4.15 horas y con los 300 habría superado las doce. La submuestra es
determinista y está repartida a lo largo del corpus ordenado.

El resultado justifica el cambio de orden. El análisis por factor muestra que
el motor de imagen es insensible a los seis factores por separado, no solo a la
resolución, porque el remuestreo interno actúa como filtro de paso bajo sobre
las cinco perturbaciones de alta frecuencia. La inclinación, que es geométrica
y sobrevive al remuestreo, es la única que deja huella. Las dos pruebas
sostienen la misma conclusión por vías independientes.

Se obtuvo además un resultado no previsto en la propuesta: los factores
interactúan de forma supraaditiva, y el nivel compuesto daña al motor de reglas
2.1 veces más de lo que suman sus factores aislados.

## 5. Umbral del punto de quiebre

La propuesta fijó el umbral en 80 % con anterioridad a las corridas. La
implementación inicial empleó 50 %.

Se recuperó el umbral preregistrado. El script `scripts/puntos_de_quiebre.py`
calcula ambos valores sobre los resultados almacenados, y el 80 % figura como
principal en el README y en el informe. El 50 % se conserva como referencia
secundaria por señalar el punto en que el campo deja de ser mayoritariamente
correcto.

Al 80 % se activa una previsión explícita de la propuesta, según la cual un
motor que no alcance el umbral en el nivel L0 se reporta como no operativo
para ese campo desde la condición base. La situación se presenta en cuatro
casos: el título para los dos motores de texto, el organismo para el motor de
imagen y el código oficial para los dos motores con modelo. El resultado es
informativo, dado que muestra que la complementariedad entre motores no es
gradual sino categórica.

## 6. Votación por mayoría y confianza declarada

Esta capa no figura en la propuesta y se construyó sobre los resultados
obtenidos.

La propuesta entrega curvas de desempeño y puntos de quiebre, es decir,
información para seleccionar un motor con anterioridad al despliegue. La
votación emplea esa misma información para determinar, campo por campo y en
tiempo de ejecución, qué confianza corresponde a cada valor. No sustituye
ninguno de los entregables comprometidos y el criterio de éxito de la
propuesta se evalúa con independencia de ella.
