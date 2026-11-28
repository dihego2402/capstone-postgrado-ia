# Decisiones técnicas

Universidad Galileo · Postgrado en Inteligencia Artificial
Proyecto final · Diego Fernando Alvarez Muñoz · carné 24003874

Las decisiones que se describen a continuación se tomaron contrastando
alternativas sobre el corpus, no por criterio previo. De cada una se registra
qué se comparó, qué resultado se obtuvo y qué se descartó, dado que la opción
descartada suele explicar mejor el diseño final que la adoptada.

## 1. Métrica principal: coincidencia exacta por campo

La métrica habitual en reconocimiento óptico es la tasa de error de caracteres
calculada sobre la página completa. Se descartó tras comprobar que permanecía
en 0.241 a lo largo de tres niveles consecutivos de degradación, pese a que la
extracción de campos sí se deterioraba de forma visible. La causa es que esa
tasa promedia el cuerpo del documento, de varios miles de caracteres, con la
cabecera, de unos doscientos, que es donde se encuentran los campos de interés.
Un deterioro severo en seis campos cortos apenas desplaza una media calculada
sobre el conjunto.

Se adoptó la coincidencia exacta por campo, posterior a la normalización
canónica. Es una métrica más severa y permite distinguir campos cuya
resolución de quiebre difiere en un factor de 1.4 sobre la misma imagen.

## 2. Estrategia de lectura del motor de OCR

Se compararon cinco modos de lectura sobre el mismo subconjunto de documentos:
el modo por defecto, dos límites de lado mayor (1 600 y 2 400 píxeles) y dos
troceados en mosaico (4×1 y 3×2).

Medidos por recall de tokens, los modos en mosaico obtuvieron los mejores
valores. Medidos por extracción de campos, que es la métrica principal del
estudio, el mejor fue el límite de 1 600 píxeles. La discrepancia se explica
porque el mosaico recupera más texto del cuerpo del documento, irrelevante para
los ocho campos, y al dividir la página introduce cortes en la cabecera.

La selección se había apoyado inicialmente en el recall de tokens por comodidad
de cálculo. Al contrastarla con la métrica final se comprobó que ordenaba los
modos en sentido inverso, por lo que se repitió la comparación usando la
extracción de campos como criterio.

## 3. Ventana de texto del motor B

La ventana de texto entregada al modelo se había fijado en 1 600 caracteres.
Con ese recorte, el código de la disposición aparecía dentro de la ventana
únicamente en 111 de los 300 documentos.

El examen de las salidas mostró que el motor no estaba fallando sino
reconstruyendo el identificador a partir del número de disposición y del año,
es decir, produciendo un valor correcto que no había leído. Esto no constituye
extracción y habría hecho injusta la comparación con el motor C, que sí
dispone de la página completa.

La ventana se amplió a 12 000 caracteres, con la que el código aparece en los
300 documentos, y la corrida del motor B se repitió en su totalidad.

## 4. Presupuesto interno de píxeles del modelo

Las curvas del motor C resultaron sensiblemente más planas frente a la
resolución de lo que cabía esperar de un método que lee la imagen. Al revisar
el procesador del modelo se encontró que reescala toda entrada a un
presupuesto fijo de píxeles: con el valor por defecto, una página A4 llega al
modelo con 842 × 1 191 píxeles cualquiera que sea su resolución de origen, lo
que equivale a unos 102 puntos por pulgada efectivos. Los siete niveles de la
escalera llegan al modelo con la misma cantidad de información.

Para comprobarlo se repitió el motor C con el presupuesto recortado al 50 % y
al 25 %. En el identificador, nivel L0, la coincidencia exacta pasó de 1.000
con el presupuesto completo a 0.525 con la mitad y a 0.050 con la cuarta
parte. El eje de resolución sí produce efecto; lo que ocurría es que el
reescalado lo neutralizaba antes de que el modelo lo percibiera.

La consecuencia operativa es que, para este modelo, digitalizar a 300 puntos
por pulgada en lugar de 150 no aporta exactitud y sí multiplica por cuatro el
tamaño de los archivos.

## 5. Modelo compartido entre los motores B y C

La propuesta contemplaba un modelo de solo texto para el motor B y un modelo
visión-lenguaje para el C. Se optó por emplear el mismo modelo visión-lenguaje
en ambos, alimentado únicamente con texto en el caso del motor B.

Con dos modelos distintos, cualquier diferencia observada entre los motores
podría atribuirse al canal de entrada o a la capacidad del modelo, sin
posibilidad de separar ambas causas. Compartiendo modelo y consigna, la única
variable es la modalidad, de modo que la diferencia medida, 42 puntos
porcentuales en el identificador a 120 puntos por pulgada, se atribuye al canal
visual. Adicionalmente, una sola instancia ocupa la memoria de vídeo una vez.

## 6. Diseño de la consigna

La primera versión de la consigna enumeraba los nombres de los campos
solicitados. El modelo devolvía JSON válido pero con los valores asignados a
campos equivocados: el número del diario en el campo de número de disposición
y el membrete del boletín en el de organismo emisor.

La versión definitiva describe cada campo, indica su ubicación en la página y
proporciona un ejemplo. Con ello el modelo deja de inferir a qué se refiere
cada nombre.

## 7. Recuperación de salidas truncadas

Entre el 0.8 % y el 3.5 % de las generaciones se interrumpen al alcanzar el
límite de tokens y dejan un objeto JSON sin cerrar. Repetir la inferencia
costaría entre 9 y 13 segundos por caso.

Se implementó un analizador de recuperación que recorre la salida parcial y
extrae los pares ya emitidos. Los campos completos se conservan y el campo
interrumpido se registra como ausente. Ningún caso se perdió y no se repitió
ninguna inferencia.

## 8. Semilla de degradación estable entre procesos

La semilla de degradación deriva del identificador del documento y del nivel.
La implementación inicial empleaba la función `hash` de Python, cuyo valor para
cadenas se aleatoriza en cada proceso por motivos de seguridad. Una corrida
reanudada en otra sesión habría degradado las mismas páginas de forma distinta
a la corrida original, y los resultados de ambas no serían comparables.

Se sustituyó por `zlib.crc32`, que es estable entre procesos. La prueba
correspondiente lanza un intérprete independiente y compara las semillas
generadas, de modo que la regresión no pueda reintroducirse.

## 9. Comparación de texto insensible a espacios

Al degradarse la imagen, el motor de OCR deja de reconocer los espacios y une
las palabras. Son frecuentes transcripciones como `Lunes2dejuniode2025` o
`CONSEJOGENERALDELPODERJUDICIAL`, en las que el contenido está correctamente
leído y lo que se pierde es la separación.

Penalizar esas transcripciones mediría la segmentación del OCR y no la
extracción del campo. Para los campos de tipo texto, la comparación elimina los
espacios en ambos términos. Por la misma razón, las expresiones regulares del
motor A emplean `\s*` en lugar de `\s+`.

## 10. Abstención reportada en dos caras

El campo `numero_oficial` está ausente en el 84 % de los documentos. Una tasa
de abstención agregada asignaría 0.84 a un método que no leyera nada y callara
siempre, y además aumentaría al degradar la imagen, precisamente porque el
método deja de encontrar el campo.

Se reportan dos cifras separadas: `calla_bien`, calculada solo sobre los
documentos en que el campo está ausente, y `produce_bien`, calculada solo sobre
aquellos en que está presente. Cada documento contribuye a una sola de las dos.

## 11. Umbral del punto de quiebre

La propuesta fijó el umbral en 80 % con anterioridad a las corridas. Se
conserva ese valor como principal, dado que un umbral elegido después de
observar los datos no mide lo mismo. El 50 % se reporta como referencia
secundaria, por señalar el punto en que el campo deja de ser mayoritariamente
correcto.

El script `scripts/puntos_de_quiebre.py` calcula ambos sobre los resultados
almacenados, sin repetir inferencias.
