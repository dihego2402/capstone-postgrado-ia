> **Versión maquetada:** `docs/Informe_Final_Proyecto.docx` y su exportación a PDF.
> Este archivo conserva el contenido en texto plano para editarlo con control de versiones.

# Sistema extensible de evaluación para extracción documental

## Robustez y calidad mínima operativa bajo degradación controlada

Universidad Galileo · Facultad de Ingeniería de Sistemas, Informática y
Ciencias de la Computación · Postgrado en Inteligencia Artificial
Curso: IA para Aplicaciones del Mundo Real
Diego Fernando Alvarez Muñoz · carné 24003874
Ciudad de Guatemala, diciembre de 2026

---

## Resumen

La extracción automática de campos sobre documentos escaneados es sensible a la
calidad de la digitalización, pero rara vez se dispone de una medida de a partir
de qué calidad un método deja de ser confiable. Obtener esa medida exige verdad
de referencia sobre cientos de páginas y conocer el deterioro de cada imagen,
dos condiciones que un archivo real no cumple.

Este trabajo presenta un sistema de evaluación que las construye. Parte de
documentos nativos digitales con metadatos oficiales, deriva la verdad de
referencia sin anotación humana, y genera siete niveles de degradación
reproducible sobre los que ejecuta tres motores de extracción bajo una interfaz
común. Sobre 300 disposiciones del Boletín Oficial del Estado se realizaron
6 300 inferencias y 15 029 comparaciones campo a campo.

Los resultados muestran que la resolución a la que un campo deja de ser
confiable varía en un factor de 1.4 entre campos de la misma página; que dos
motores que comparten modelo y consigna y difieren solo en el canal de entrada
se separan 42 puntos porcentuales a favor del canal visual; que el modelo
visión-lenguaje reescala internamente toda imagen a unos 102 puntos por pulgada
efectivos, de modo que la resolución de digitalización por encima de ese valor
no aporta exactitud; y que el acuerdo entre los tres motores permite declarar
una confianza calibrada, con 59.6 % de los campos resueltos con acierto
observado de 1.000. Los resultados se validaron sobre 50 páginas impresas y
escaneadas físicamente, que conservan el orden de mérito entre motores en los
ocho campos.

**Palabras clave:** extracción de información documental, robustez,
degradación controlada, modelos visión-lenguaje, calibración de confianza.

---

## 1. Problema y motivación

Una parte sustancial de la información administrativa y legal existe únicamente
como imagen escaneada. Convertirla en campos estructurados habilita búsquedas,
agregaciones y cruces posteriores, y es por tanto el primer paso de cualquier
tratamiento automatizado de un archivo documental.

La dificultad operativa no reside en extraer, para lo que existen hoy múltiples
herramientas, sino en saber cuándo creerles. Dos preguntas quedan habitualmente
sin respuesta en el momento de desplegar un sistema de extracción. La primera es
con qué calidad mínima de escaneo cada método sigue siendo confiable, dato
necesario para dimensionar un proceso de digitalización. La segunda es qué
confianza merece cada valor extraído en tiempo de ejecución, cuando ya no existe
verdad de referencia contra la que comparar.

Ambas preguntas requieren medición, y la medición tropieza con dos obstáculos.
Evaluar sobre escaneos reales exige cientos de páginas con sus campos anotados
manualmente, lo que resulta costoso. Y aunque se dispusiera de esas
anotaciones, en un archivo real no se conoce con precisión cuánto deterioro
contiene cada imagen, de modo que no es posible atribuir una caída de exactitud
a una causa concreta.

Existe además un problema menos visible pero de mayor consecuencia práctica.
Cuando un modelo generativo no puede leer un campo, con frecuencia no lo
advierte: devuelve un valor plausible con la misma seguridad que uno correcto.
Sobre miles de páginas, el resultado es una base de datos que aparenta estar
completa y contiene errores que nadie detecta. Las herramientas comerciales
acompañan sus salidas de un grado de confianza derivado de la propia red, cuya
sobreestimación sistemática está documentada y que, en consecuencia, no resuelve
el problema.

Este trabajo construye las condiciones de medición que faltan y las usa para
responder ambas preguntas sobre un corpus concreto.

## 2. Trabajo relacionado

La evaluación de robustez mediante corrupciones sintéticas controladas es una
práctica consolidada en visión por computadora. El planteamiento consiste en
aplicar a un conjunto de prueba un catálogo de degradaciones de severidad
creciente y reportar el desempeño como una curva en lugar de como un valor
único, lo que permite comparar métodos por su tolerancia al deterioro y no solo
por su exactitud en condiciones ideales. Este trabajo traslada ese planteamiento
a la extracción de campos sobre documentos, donde la unidad de evaluación no es
la clase predicha para una imagen sino el valor de cada campo.

En extracción de información documental conviven dos familias. La primera
combina reconocimiento óptico con reglas o modelos entrenados sobre el texto
reconocido; es exacta con documentos de plantilla estable y hereda los errores
del reconocimiento. La segunda emplea modelos multimodales que operan sobre la
imagen sin reconocimiento previo; tolera mejor el deterioro y presenta un modo
de falla distinto, la generación de valores no presentes en la página.

La comparación entre ambas familias suele realizarse sobre conjuntos de prueba
de calidad homogénea, lo que impide observar el cruce entre ellas. El diseño que
aquí se presenta mantiene constante el modelo y la consigna entre dos de los
tres motores, y varía únicamente el canal de entrada, de modo que la diferencia
observada se atribuye a la modalidad y no a la capacidad del modelo.

En cuanto a la verdad de referencia, la anotación manual es el procedimiento
habitual. Este trabajo la deriva de los metadatos estructurados que la fuente
publica junto a cada documento, un procedimiento aplicable a cualquier corpus
que exista simultáneamente en forma estructurada y en forma impresa.

## 3. Metodología

### 3.1 Corpus y verdad de referencia

El corpus procede de la API abierta del Boletín Oficial del Estado, que publica
cada disposición en PDF nativo y en XML con metadatos oficiales. Se
seleccionaron 300 disposiciones de los diarios 132 a 134, correspondientes al 2,
3 y 4 de junio de 2025, con muestreo estratificado por fecha y organismo
emisor. El corpus resultante abarca 32 organismos distintos.

La verdad de referencia se deriva del XML de cada disposición. No hay anotación
humana en ningún punto del proceso, lo que elimina tanto el costo como la
variabilidad entre anotadores.

Se evalúan ocho campos, elegidos para cubrir tipos y comportamientos distintos:

| Campo | Ubicación | Tipo | Función en la evaluación |
|---|---|---|---|
| identificador | margen lateral | identificador rígido | exactitud estricta |
| numero_disposicion | encabeza el texto | numérico | exactitud estricta |
| fecha_publicacion | cabecera | fecha | normalización |
| diario_numero | cabecera | numérico corto | cotejo posicional |
| pagina_inicial | cabecera | numérico corto | cotejo posicional |
| departamento | cabecera | texto medio | robustez de texto breve |
| titulo | cuerpo | texto largo | métrica continua |
| numero_oficial | cuerpo | opcional, ausente en 84.3 % | abstención y alucinación |

### 3.2 Generador de degradación

Cada página se rasteriza a 300 puntos por pulgada y se somete a siete niveles de
degradación de severidad creciente, que combinan seis factores: reducción de
resolución, compresión JPEG, inclinación, ruido gaussiano, desenfoque y sombra
lateral.

| Nivel | DPI | JPEG | Inclinación | Ruido σ | Desenfoque | Sombra |
|---|---|---|---|---|---|---|
| L0 | 300 | 95 | 0.0° | 0 | 0 | 0.00 |
| L1 | 200 | 75 | 1.0° | 8 | 3 | 0.10 |
| L2 | 170 | 60 | 1.8° | 14 | 3 | 0.18 |
| L3 | 150 | 50 | 2.5° | 18 | 5 | 0.24 |
| L4 | 135 | 42 | 3.0° | 22 | 5 | 0.28 |
| L5 | 120 | 35 | 3.5° | 26 | 5 | 0.32 |
| L6 | 105 | 30 | 4.0° | 30 | 7 | 0.36 |

Los parámetros se congelaron antes de las corridas definitivas. La semilla
aleatoria deriva del identificador del documento y del nivel mediante una suma
de comprobación estable entre procesos, de modo que cada imagen recibe una
realización distinta pero repetible; una corrida reanudada en otra sesión
produce exactamente las mismas imágenes.

### 3.3 Los tres motores

Los motores se integran bajo una interfaz común: reciben una página y devuelven
los ocho campos, el tiempo de inferencia y un indicador de si la salida resultó
interpretable. Añadir un motor no requiere modificar el generador de
degradación, las métricas ni el almacenamiento.

| Motor | Canal de entrada | Implementación | Modo de falla |
|---|---|---|---|
| A | texto del OCR | expresiones regulares | omisión |
| B | texto del OCR | Qwen2.5-VL-7B a 4 bits | herencia del OCR |
| C | la imagen | Qwen2.5-VL-7B a 4 bits | invención |

Los motores B y C comparten modelo y consigna. La única diferencia entre ambos
es el canal de entrada, lo que convierte su comparación en una medición del
aporte de la modalidad visual. El motor A es independiente de los otros dos, y
esa independencia es la que vuelve informativo el acuerdo entre ellos: un motor
basado en reglas y uno generativo fallan de maneras distintas, de modo que
coincidir constituye evidencia.

No se entrena ningún modelo. El modelo visión-lenguaje se emplea preentrenado,
cuantizado a cuatro bits, con temperatura cero.

### 3.4 Métricas

La métrica principal es la coincidencia exacta por campo tras normalización
canónica, congelada antes de medir y específica por tipo: identificadores en
igualdad exacta, numéricos sin separadores ni ceros a la izquierda, fechas
convertidas a formato ISO, y texto en minúsculas sin diacríticos.

La comparación de campos de texto se realiza sin espacios. El motor de
reconocimiento óptico omite los espacios de forma irregular al degradarse la
imagen, produciendo transcripciones como `CONSEJOGENERALDELPODERJUDICIAL` en que
el contenido es correcto y lo que se pierde es la separación; penalizarlas
mediría la segmentación del reconocimiento y no la extracción del campo.

Se descartó la tasa de error de caracteres sobre la página completa, que
permaneció en 0.241 a lo largo de tres niveles consecutivos de degradación pese
a que la extracción sí se deterioraba. La causa es que promedia el cuerpo del
documento, de miles de caracteres, con la cabecera, de unos doscientos, que es
donde residen los campos.

Como métricas complementarias se emplean el recall de palabras y la distancia de
edición normalizada para texto largo, la tasa de fallo operativo, el tiempo por
página, y la abstención.

La abstención se reporta en dos cifras separadas. El campo opcional está ausente
en el 84.3 % de los documentos, de modo que una tasa agregada asignaría 0.843 a
un método que callara siempre sin leer nada, y además aumentaría al degradar la
imagen precisamente porque el método deja de encontrar el campo. Se reportan
`calla_bien`, calculada solo sobre los documentos sin el campo, y
`produce_bien`, solo sobre los que lo tienen.

El punto de quiebre operativo es la resolución a la que la coincidencia exacta
cruza un umbral, fijado en 80 % con anterioridad a las corridas. Cuando un motor
no alcanza el umbral ya en L0, el campo se informa como no operativo desde la
condición base.

## 4. Diseño experimental

Se definieron cuatro escenarios.

**Escalera principal.** Los tres motores sobre los siete niveles de los 300
documentos: 2 100 imágenes por motor, 6 300 inferencias, 15 029 comparaciones
campo a campo sobre los campos presentes en cada documento.

**Análisis por factor.** Cada uno de los seis factores de degradación aislado a
la intensidad del nivel L4, con los cinco restantes en su valor de L0, sobre los
tres motores y una submuestra de 100 documentos.

**Ablación del presupuesto de píxeles.** El motor C repetido con el presupuesto
interno de píxeles del procesador reducido al 50 % y al 25 %, sobre una
submuestra de 40 documentos y los siete niveles.

**Validación física.** Cincuenta páginas del corpus impresas y escaneadas con
equipo doméstico, procesadas por los tres motores. Incorpora artefactos que la
degradación sintética no modela, como sombra de cama, polvo de sensor y muaré.
Las hojas se emparejan con su documento por tres señales leídas de la propia
página, con pesos distintos según su poder discriminante.

Toda la experimentación se ejecutó en un equipo personal con una tarjeta gráfica
de ocho gigabytes de memoria de vídeo. El modelo ocupa 5.91 gigabytes tras la
carga, con un pico observado de 7.23 gigabytes durante la inferencia. Las
predicciones se almacenan en crudo y las métricas se calculan en la fase de
análisis, de modo que una revisión de la normalización o del analizador de
salida no obliga a repetir ninguna inferencia.

## 5. Resultados

### 5.1 Exactitud por motor, campo y nivel

La tabla siguiente recoge la coincidencia exacta en la condición base y en el
nivel más degradado, para los tres motores.

| Campo | A (L0) | A (L6) | B (L0) | B (L6) | C (L0) | C (L6) |
|---|---|---|---|---|---|---|
| identificador | 0.993 | 0.000 | 1.000 | 0.367 | 0.997 | 0.487 |
| numero_disposicion | 0.993 | 0.000 | 1.000 | 0.380 | 1.000 | 0.853 |
| fecha_publicacion | 1.000 | 0.000 | 0.997 | 0.217 | 0.997 | 0.850 |
| diario_numero | 1.000 | 0.000 | 1.000 | 0.130 | 1.000 | 0.720 |
| pagina_inicial | 1.000 | 0.000 | 1.000 | 0.007 | 1.000 | 0.580 |
| departamento | 0.987 | 0.370 | 0.873 | 0.690 | 0.743 | 0.720 |
| titulo | 0.677 | 0.000 | 0.653 | 0.003 | 0.930 | 0.197 |
| numero_oficial | 0.809 | 0.000 | 0.021 | 0.000 | 0.128 | 0.000 |

El motor A es el más exacto en la condición base y el que se derrumba con mayor
rapidez: a 105 puntos por pulgada pierde siete de los ocho campos por completo.
El motor C sostiene cinco campos por encima de 0.58 en esa misma condición.

### 5.2 Punto de quiebre: la fragilidad depende del campo

| Campo | A | B | C |
|---|---|---|---|
| identificador | 166 DPI | 158 DPI | 126 DPI |
| numero_disposicion | 156 DPI | 156 DPI | 105 DPI |
| diario_numero | 134 DPI | 118 DPI | 109 DPI |
| fecha_publicacion | 127 DPI | 118 DPI | 105 DPI |
| pagina_inicial | 117 DPI | 117 DPI | 113 DPI |
| departamento | 115 DPI | 112 DPI | no operativo |
| titulo | no operativo | no operativo | 117 DPI |
| numero_oficial | 290 DPI | no operativo | no operativo |

Entre el campo más frágil y el más robusto del motor A, excluyendo el campo
opcional, median 51 puntos por pulgada, un factor de 1.4 sobre la misma imagen.
Referirse a la precisión de un sistema de extracción como un valor único oculta
esa diferencia, que es la que determina si un flujo de digitalización concreto
resulta suficiente.

La previsión de la propuesta sobre motores no operativos desde la condición base
se activa en cuatro casos, y su distribución es informativa: el motor de imagen
es el único operativo para el título y el único no operativo para el organismo
emisor. La complementariedad entre motores no es gradual sino categórica.

### 5.3 Aporte del canal visual

Los motores B y C comparten modelo, cuantización, consigna y temperatura. A 120
puntos por pulgada, la coincidencia exacta en el identificador es de 0.287
leyendo la transcripción del reconocimiento óptico y de 0.707 leyendo la imagen,
una diferencia de 42 puntos porcentuales atribuible únicamente al canal de
entrada.

La ventaja no es uniforme. En el campo de organismo emisor la relación se
invierte: 0.937 para el canal de texto frente a 0.733 para el visual, de forma
estable en todos los niveles. El reconocimiento óptico transcribe correctamente
ese bloque en mayúsculas, mientras que el modelo que lee la imagen confunde con
frecuencia el organismo con el membrete del boletín.

### 5.4 El presupuesto interno de píxeles

Las curvas del motor C resultaron sensiblemente más planas frente a la
resolución de lo que cabe esperar de un método que lee la imagen. La causa es
que el procesador del modelo reescala toda entrada a un presupuesto fijo de
píxeles: una página A4 llega al modelo con 842 × 1 191 píxeles cualquiera que sea
su resolución de origen, equivalentes a unos 102 puntos por pulgada efectivos.
Los siete niveles de la escalera llegan al modelo con la misma cantidad de
información visual.

La ablación lo confirma. En el identificador, nivel L0, sobre 40 documentos:

| Presupuesto | DPI efectivos | identificador | titulo |
|---|---|---|---|
| completo | 102 | 1.000 | 0.925 |
| 50 % | 72 | 0.525 | 0.775 |
| 25 % | 51 | 0.050 | 0.175 |

El eje de resolución sí produce efecto sobre el modelo; lo que ocurría es que el
reescalado lo neutralizaba antes de que llegara a percibirlo. La consecuencia
práctica es que, para este modelo y este hardware, digitalizar a 300 puntos por
pulgada en lugar de 150 multiplica por cuatro el tamaño de los archivos y
entrega al modelo exactamente la misma información.

### 5.5 Abstención: el efecto del diseño de la consigna

La evidencia preliminar recogida en la propuesta era desfavorable: en una sonda
sobre diez documentos, el modelo no devolvió valor nulo en ninguna evaluación y,
en las ocho en que el campo opcional estaba ausente, generó un valor.

Tras rediseñar la consigna, que pasó de enumerar los nombres de los campos a
describir cada uno con su ubicación y un ejemplo, incluyendo la instrucción
explícita de devolver nulo cuando el campo no aparezca, el comportamiento cambió
por completo. Sobre 1 771 oportunidades de callar correctamente:

| Motor | calla_bien | produce_bien |
|---|---|---|
| A | 1.000 | 0.517 |
| B | 0.997 | 0.015 |
| C | 1.000 | 0.149 |

La invención quedó prácticamente eliminada en los dos motores generativos. El
costo aparece en la otra cara: cuando el campo sí está presente, los motores con
modelo lo producen en el 1.5 % y el 14.9 % de los casos respectivamente, frente
al 51.7 % del motor de reglas. Los modelos se volvieron fiables al abstenerse a
costa de abstenerse en exceso.

Este resultado tiene dos lecturas. La primera es que la alucinación en
extracción documental es, al menos en este caso, un problema de diseño de la
consigna más que una propiedad inevitable del modelo. La segunda es que el
remedio desplaza el error en lugar de eliminarlo, y que reportar una sola cifra
de abstención habría ocultado ese desplazamiento por completo.

### 5.6 Análisis por factor de degradación

Cada uno de los seis factores se aisló a la intensidad del nivel L4, con los
cinco restantes en su valor de L0, sobre 100 documentos y los tres motores.
La tabla recoge la pérdida en puntos porcentuales respecto de la condición base,
como media de las ocho medias por campo.

| Factor | Intensidad | A | B | C |
|---|---|---|---|---|
| inclinación | 3.0° | **6.3** | 2.3 | −1.7 |
| resolución | 135 DPI | **5.6** | **5.4** | −1.1 |
| ruido | σ = 22 | 3.7 | 2.5 | −1.5 |
| sombra | 0.28 | 1.2 | 1.4 | −1.1 |
| compresión | JPEG 42 | −1.0 | −0.5 | −0.2 |
| desenfoque | 5 px | −1.4 | 0.6 | −0.1 |

Los valores negativos indican que el motor obtuvo un resultado ligeramente
superior con la imagen degradada que sin degradar, lo que a esta escala
corresponde a variación muestral y no a un efecto real.

**El motor de imagen es insensible a los seis factores por separado.** Ninguno
produce una pérdida distinguible del ruido. El examen por campo acota el
resultado: la inclinación es el único factor que mueve algo, y solo en los dos
campos de identificador rígido, donde el identificador cae de 0.990 a 0.900 y el
número de disposición de 1.000 a 0.940. Los demás campos no se alteran.

Este resultado extiende el hallazgo del apartado 5.4. El reescalado interno no
solo neutraliza el eje de resolución: al reducir una página de 2 480 × 3 509 a
842 × 1 191 píxeles promedia unos nueve píxeles de entrada por cada píxel de
salida, lo que atenúa el ruido gaussiano en un factor cercano a tres, absorbe un
desenfoque de cinco píxeles en menos de dos y suaviza el bloqueo de la
compresión. Cinco de los seis factores son perturbaciones de alta frecuencia y
el remuestreo actúa sobre ellas como un filtro de paso bajo. La inclinación es
una transformación geométrica, sobrevive al remuestreo, y es en efecto la única
que deja huella.

**Los factores que más dañan a los motores de texto no son los mismos.** El
motor A y el B comparten el reconocimiento óptico y, sin embargo, la inclinación
cuesta 6.3 puntos al primero y 2.3 al segundo. Sobre la misma transcripción
deteriorada, las expresiones regulares fallan donde el modelo todavía
comprende: la inclinación altera el orden de lectura y la segmentación en
líneas, de lo que las reglas dependen de forma estricta.

**Los factores no se suman: interactúan.** Sobre los mismos 100 documentos, el
nivel L4 completo, que combina los seis factores a esa intensidad, produce
pérdidas muy superiores a la suma de los seis efectos aislados.

| Motor | Suma de los factores aislados | L4 compuesto | Razón |
|---|---|---|---|
| A | 14.4 pp | 30.9 pp | 2.1× |
| B | 11.5 pp | 17.0 pp | 1.5× |
| C | −5.7 pp | −0.4 pp | sin efecto |

El motor A pierde el doble de lo que anticiparía un modelo aditivo. La
interpretación más directa es de umbral: cada factor por separado deja margen
suficiente para que el reconocimiento óptico resuelva el carácter, y la
combinación cruza el umbral de legibilidad que ninguno alcanzaba solo.

La consecuencia metodológica es que **un diseño puramente factorial habría
subestimado la fragilidad de los métodos basados en reglas por un factor de
dos**. La escalera compuesta y el análisis por factor no son alternativas: la
primera mide lo que ocurre en un escaneo real, donde los deterioros aparecen
juntos, y el segundo explica a qué se debe. Ninguno de los dos basta por sí
solo.

### 5.7 Confianza declarada por acuerdo entre motores

El acuerdo entre motores independientes permite declarar una confianza
calibrada, es decir, un número que coincide con la frecuencia observada de
acierto. Sobre las 15 029 comparaciones:

| Patrón | Cobertura | Acierto observado |
|---|---|---|
| Los tres coinciden | 59.6 % | 1.000 |
| Dos de tres coinciden | 17.6 % | 0.902 |
| Ninguno coincide | 22.8 % | sin mayoría |

El acierto del acuerdo total se mantiene en 1.000 en todo el rango de
degradación. El de la mayoría de dos oscila entre 0.794 y 0.941 según el nivel,
con los valores más bajos en los extremos, donde las discrepancias son escasas y
atípicas.

En conjunto, el 77.2 % de los campos se entregan con una confianza respaldada por
medición, con un acierto ponderado de 0.978, y el 22.8 % restante se deriva a
revisión humana. La diferencia con un sistema que declarara correctos todos los
campos es que ese 22.8 % quedaría mezclado con el resto sin ninguna señal.

### 5.8 Validación sobre escaneo físico

Cincuenta páginas impresas y escaneadas, a unos 188 puntos por pulgada
efectivos:

| Campo | A | B | C |
|---|---|---|---|
| identificador | 1.00 | 1.00 | 0.98 |
| numero_disposicion | 1.00 | 1.00 | 0.98 |
| fecha_publicacion | 1.00 | 1.00 | 1.00 |
| diario_numero | 1.00 | 1.00 | 1.00 |
| pagina_inicial | 1.00 | 1.00 | 1.00 |
| departamento | 1.00 | 0.94 | 0.86 |
| titulo | 0.44 | 0.56 | 0.98 |
| numero_oficial | 0.71 | 0.00 | 0.14 |

El orden de mérito entre motores se conserva en los ocho campos. En varios de
ellos las magnitudes coinciden además con las de la degradación sintética en el
nivel equivalente: en el campo opcional, 0.714 frente a 0.723 para el motor A y
0.143 frente a 0.149 para el motor C. La escalera sintética predice el
comportamiento sobre escaneo real, que es la condición que vuelve utilizables
las curvas fuera del laboratorio.

### 5.9 Fallos operativos y costo

| Motor | Salidas no interpretables | Segundos por página |
|---|---|---|
| A | 0.00 % | menos de 0.1 |
| B | 0.84 % | 9.54 |
| C | 3.58 % | 13.13 |

La totalidad de las salidas no interpretables corresponde a generaciones
truncadas al alcanzar el límite de tokens. Un analizador de recuperación extrae
los pares ya emitidos de la salida parcial, de modo que ningún caso se perdió y
no se repitió ninguna inferencia. La validez estricta se sigue reportando como
fallo operativo, dado que una salida truncada lo es aunque sus campos
aprovechables se recuperen.

## 6. Discusión

**La precisión de un sistema de extracción no es un número.** Los ocho campos de
la misma página cruzan el umbral de confiabilidad a resoluciones que difieren en
un factor de 1.4. Un informe que resuma el desempeño en una sola cifra es
inservible para decidir si una digitalización concreta basta, que es la decisión
que el responsable de un archivo necesita tomar.

**La complementariedad entre motores es categórica y por eso explotable.** No se
trata de que un motor sea algo mejor que otro, sino de que cada uno es el único
operativo en campos distintos. Esa estructura es la que hace que el acuerdo
entre ellos signifique algo, y la que convierte una desventaja aparente, mantener
tres implementaciones, en el mecanismo que produce la confianza declarada.

**La confianza calibrada es alcanzable sin acceso al interior del modelo.** El
0.902 de la mayoría de dos no procede de ninguna probabilidad interna sino de
contar aciertos sobre verdad conocida. Esto es relevante para el despliegue local
de modelos de terceros, donde las probabilidades internas no son accesibles o no
son comparables entre motores.

**La alucinación respondió al diseño de la consigna.** Pasó de ocho casos de ocho
en la sonda preliminar a prácticamente cero sobre 1 771 oportunidades. El
hallazgo no debe sobreinterpretarse: el remedio desplazó el error hacia la
abstención excesiva, y solo se observa porque la métrica estaba partida en sus
dos caras. Una tasa agregada habría mostrado una mejora limpia donde hubo un
intercambio.

**Los deterioros de un escaneo real no son separables.** El análisis por factor
y la escalera compuesta discrepan por un factor de dos en el motor de reglas.
Medir un factor cada vez es necesario para explicar la causa, pero insuficiente
para predecir el comportamiento en producción, donde los deterioros llegan
juntos. Un benchmark de robustez que solo varíe un eje a la vez describe un
escenario que no ocurre.

**Las restricciones del hardware pueden invalidar un eje experimental sin
avisar.** El reescalado interno del procesador comprimió los siete niveles de
resolución a un solo punto efectivo. El efecto no era visible en ninguna
documentación ni en los resultados agregados; apareció al comparar la planitud
de una curva con lo que cabía esperar, y se confirmó con una ablación. Un
experimento sobre modelos multimodales que no verifique qué entrada reciben
efectivamente corre el riesgo de medir algo distinto de lo que declara.

**Limitaciones.** El estudio abarca una familia documental, un idioma y una
plantilla de página. Los valores de la tabla de calibración corresponden al
Boletín Oficial del Estado y no se transfieren; lo que se transfiere es el
procedimiento para obtenerlos. La verdad de referencia derivada de metadatos
requiere un corpus que exista simultáneamente en forma estructurada e impresa.
El motor de reglas está escrito a la medida de la cabecera del Boletín. Y el
22.8 % de los campos sin consenso es una proporción considerable que el sistema
deriva a revisión humana sin resolver.

## 7. Conclusiones y trabajo futuro

Se construyó un sistema de evaluación que mide la robustez de métodos de
extracción documental bajo degradación controlada, con verdad de referencia
derivada automáticamente y sin anotación humana, y se aplicó a tres motores
sobre 300 documentos en siete niveles.

Los resultados principales son cinco. La resolución a la que un campo deja de
ser confiable varía en un factor de 1.4 entre campos de la misma página. El
canal visual aporta 42 puntos porcentuales frente al canal de texto con modelo y
consigna idénticos, pero pierde en el campo de texto en mayúsculas. El modelo
reescala internamente toda imagen a unos 102 puntos por pulgada efectivos, de
modo que digitalizar por encima de ese valor no aporta exactitud. El acuerdo
entre los tres motores permite declarar una confianza calibrada que cubre el
77.2 % de los campos con un acierto ponderado de 0.978. Y los seis factores de
degradación interactúan de forma supraaditiva: el nivel compuesto daña al motor
de reglas el doble de lo que suman sus factores por separado.

El criterio de éxito planteado en la propuesta se cumple: los tres motores se
integran y evalúan mediante una interfaz común, los escenarios se ejecutan de
forma reproducible y las métricas resultan comparables por campo, con
independencia de qué motor obtenga el mejor desempeño.

Como trabajo futuro se identifican cuatro líneas. Extender el método a otra
familia documental, para separar lo que es propio del corpus de lo que es
propio del método. Incorporar motores adicionales a través de la interfaz, que
es el caso de uso para el que se diseñó. Investigar si la abstención excesiva de
los motores generativos en el campo opcional responde al diseño de la consigna,
igual que respondió la invención. Y evaluar si la confianza declarada por
acuerdo mantiene su calibración cuando los motores dejan de ser independientes,
por ejemplo al sustituir el motor de reglas por un segundo modelo.

---

## Referencias

Pendiente de completar. Se citarán los trabajos sobre evaluación de robustez
mediante corrupciones sintéticas, sobre calibración de confianza en redes
neuronales profundas, y la documentación técnica del modelo visión-lenguaje y
del motor de reconocimiento óptico empleados.

## Disponibilidad

Código, base de resultados y procedimiento de reproducción en el repositorio del
proyecto. La base incluye las 6 300 inferencias en crudo, de modo que cualquier
métrica de este informe puede recalcularse sin repetir cómputo.
