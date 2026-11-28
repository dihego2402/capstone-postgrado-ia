# Sistema extensible de evaluación para extracción documental

*Robustez y calidad mínima operativa bajo degradación controlada*


Universidad Galileo · Facultad de Ingeniería de Sistemas, Informática y
Ciencias de la Computación · Postgrado en Inteligencia Artificial
Curso: IA para Aplicaciones del Mundo Real
Diego Fernando Alvarez Muñoz · carné 24003874

**Explorador en línea:** https://capstone-postgrado-ia-kb9moksbfctwyogadxp2zx.streamlit.app/

La extracción se ejecuta en el equipo local, nunca en un servidor: el problema
que aborda el proyecto son documentos que no deben salir de donde se procesan.
Por eso la copia en línea no carga el modelo. Sirve el explorador sobre las
6 300 inferencias ya medidas y, en la vista de extracción, devuelve las lecturas
reales de los tres motores para los tres documentos de muestra que publica
`datos/pdf`. Para procesar una página nueva hace falta la instalación local de
la sección 4.

---

**Tipo de proyecto: multimodal.** No se entrena ningún modelo y no se emplean
recuperación aumentada ni agentes. El eje del diseño es la evaluación por
modalidad: dos de los tres motores comparten modelo y consigna y se
diferencian únicamente en si reciben texto o imagen, lo que permite medir el
aporte del canal visual de forma aislada. Un tercer mecanismo integra ambas
modalidades mediante votación.

---

## 1. Problema

Buena parte de la información administrativa y legal existe únicamente como
imagen escaneada. Convertirla en campos estructurados habilita búsquedas,
agregaciones y cruces posteriores, pero la extracción es sensible a la calidad
irregular de los escaneos.

El reto operativo no consiste solo en extraer información, sino en determinar
con qué calidad mínima de escaneo un método sigue siendo confiable. Medirlo
sobre escaneos reales exigiría cientos de páginas con campos anotados a mano
y, además, en un archivo real no se conoce con precisión cuánto deterioro
contiene cada imagen.

Existe un segundo problema, menos visible. Cuando un modelo no puede leer, con
frecuencia no lo advierte: devuelve un valor plausible con la misma seguridad
que uno correcto. Sobre miles de páginas esto produce una base de datos que
aparenta estar completa y contiene errores que nadie detecta.

## 2. Solución

El sistema parte de documentos nativos digitales con metadatos oficiales,
deriva la verdad de referencia de forma automática, rasteriza las páginas y
genera degradaciones controladas y reproducibles. A continuación ejecuta tres
motores de extracción sobre las mismas imágenes y compara sus salidas contra
la referencia.

| Motor | Entrada | Modo de falla característico |
|---|---|---|
| OCR + reglas | texto del OCR | omisión: si no encuentra, deja el campo vacío |
| OCR + modelo | transcripción del OCR | hereda los errores del OCR |
| Imagen + modelo | la página, sin OCR | invención ante baja legibilidad |

Los dos últimos emplean el mismo modelo con la misma consigna. La
independencia entre el motor de reglas y los motores con modelo es lo que
vuelve informativo el acuerdo entre ellos: fallan de maneras distintas, de
modo que coincidir constituye evidencia. Dos motores con el mismo modo de
falla coincidirían también en sus errores.

## 3. Resultados

Corpus de 300 disposiciones del Boletín Oficial del Estado degradadas en siete
niveles: 2 100 páginas por motor, 6 300 inferencias y 15 029 comparaciones
campo a campo.

### 3.1 Confianza declarada

| Patrón | Cobertura | Acierto observado |
|---|---|---|
| Los tres motores coinciden | 59.6 % | 1.000 |
| Dos de tres coinciden | 17.6 % | 0.902 |
| Ninguno coincide | 22.8 % | sin mayoría |

De cada cien campos, setenta y siete se entregan con confianza medida y
veintitrés se derivan a revisión humana. Un sistema que declarara correctos
los cien estaría equivocándose en veintitrés sin advertirlo.

### 3.2 Punto de quiebre por campo

Umbral del 80 %, fijado en la propuesta con anterioridad a las corridas. «No
alcanza el 80 %» significa que el motor ya está por debajo del umbral en la
condición base, de modo que no existe una resolución de quiebre que reportar:
no es que se degrade pronto, es que nunca llega a la calidad exigida para ese
campo por buena que sea la digitalización.

| Campo | OCR + reglas | OCR + modelo | Imagen + modelo |
|---|---|---|---|
| identificador | 166 DPI | 158 DPI | 126 DPI |
| numero_disposicion | 156 DPI | 156 DPI | 105 DPI |
| diario_numero | 134 DPI | 118 DPI | 109 DPI |
| fecha_publicacion | 127 DPI | 118 DPI | 105 DPI |
| pagina_inicial | 117 DPI | 117 DPI | 113 DPI |
| departamento | 115 DPI | 112 DPI | no alcanza el 80 % |
| titulo | no alcanza el 80 % | no alcanza el 80 % | 117 DPI |
| numero_oficial | 290 DPI | no alcanza el 80 % | no alcanza el 80 % |

Referirse a la precisión del sistema como un valor único oculta un factor de
1.4 entre campos medidos sobre la misma imagen. La complementariedad entre
motores resulta además categórica: el motor de imagen es el único operativo
para el título y el único no operativo para el organismo emisor.

### 3.3 Aporte del canal visual

Con el mismo modelo y la misma consigna, la única diferencia es el canal de
entrada. A 120 puntos por pulgada, en el campo identificador, la coincidencia
exacta es de 0.287 leyendo la transcripción del OCR y de 0.707 leyendo la
imagen.

### 3.4 Presupuesto interno de píxeles

El modelo visión-lenguaje reescala toda imagen a un presupuesto fijo, de modo
que procesa cualquier página a unos 102 puntos por pulgada efectivos.
Digitalizar a 300 y a 150 produce la misma entrada. Se comprobó recortando el
presupuesto: el identificador en el nivel L0 desciende de 1.000 a 0.050 al
reducirlo a la cuarta parte.

### 3.5 Los factores de degradación interactúan

Cada factor aislado a la intensidad del nivel L4, sobre una submuestra de 100
documentos, con pérdida en puntos porcentuales respecto de la condición base.
Las inferencias de este escenario no se versionan con la base; se reconstruyen
con `scripts/analisis_por_factor.py`:

| Factor | A | B | C |
|---|---|---|---|
| inclinación 3.0° | 6.3 | 2.3 | sin efecto |
| resolución 135 DPI | 5.6 | 5.4 | sin efecto |
| ruido σ = 22 | 3.7 | 2.5 | sin efecto |
| sombra 0.28 | 1.2 | 1.4 | sin efecto |
| compresión JPEG 42 | sin efecto | sin efecto | sin efecto |
| desenfoque 5 px | sin efecto | sin efecto | sin efecto |

El motor de imagen resiste los seis por separado, porque el remuestreo interno
filtra las cinco perturbaciones de alta frecuencia antes de que el modelo las
vea; la inclinación, que es geométrica, es la única que deja huella, y solo en
los dos campos de identificador rígido.

Sobre los mismos documentos, el nivel L4 completo cuesta al motor de reglas
30.9 puntos frente a los 14.4 que suman sus factores aislados, una razón de
2.1. Los deterioros de un escaneo real no son separables, y un diseño
puramente factorial habría subestimado la fragilidad de las reglas a la mitad.

### 3.6 Validación sobre escaneo físico

Cincuenta páginas impresas y escaneadas, a unos 188 puntos por pulgada
efectivos. El orden entre motores se conserva en los ocho campos y en varios
las magnitudes coinciden con las del nivel sintético equivalente.

### 3.7 Fallos operativos y costo

| Motor | Salidas no interpretables | Segundos por página |
|---|---|---|
| OCR + reglas | 0.00 % | menos de 0.1 |
| OCR + modelo | 0.83 % | 9.5 |
| Imagen + modelo | 3.55 % | 13.1 |

Todas las salidas no interpretables se recuperan mediante un analizador que
extrae los campos de una generación truncada, sin repetir la inferencia.

## 4. Instalación

Requiere Python 3.11 o 3.12.

### 4.1 Demostrador y pruebas

El explorador del demostrador consulta resultados ya medidos y no carga ningún
modelo, por lo que bastan las dependencias base.

```bash
git clone https://github.com/dihego2402/capstone-postgrado-ia.git
cd capstone-postgrado-ia
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run demo/app.py
```

### 4.2 Reproducción del experimento

Requiere además una tarjeta gráfica con ocho gigabytes de memoria de vídeo.
PyTorch con soporte CUDA no se instala desde PyPI, por lo que debe obtenerse
primero la variante correspondiente al controlador instalado.

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu121
pip install -r requirements-modelos.txt
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

A continuación se repone el corpus de origen:

```bash
python scripts/descargar_corpus.py
```

Los notebooks de `notebooks/` se ejecutan en orden. Las corridas son
reanudables: si se interrumpen, al relanzarlas continúan desde el último
registro almacenado.

## 5. Uso

### 5.1 Demostrador

```bash
streamlit run demo/app.py
```

Consta de tres vistas. El explorador de calidad presenta tres casos
preseleccionados y el corpus completo; al reducir la calidad del escaneo
muestra simultáneamente la imagen degradándose y el estado de los ocho campos,
de forma inmediata, por consultar la base. La extracción en vivo procesa una
página nueva con los tres motores en el equipo local y requiere las
dependencias de `requirements-modelos.txt`. La tercera vista contiene las
tablas de calibración, los puntos de quiebre y la validación sobre escaneo
físico.

Un clon recién obtenido incluye la base de resultados y las tres páginas
destacadas, de modo que el explorador funciona sin descargar nada. Para
consultar cualquier otro documento del corpus debe ejecutarse previamente
`scripts/descargar_corpus.py`.

### 5.2 Scripts

```bash
python scripts/consolidar_base.py                  # consolida y verifica la base
python scripts/puntos_de_quiebre.py                # recalcula los puntos de quiebre
python scripts/puntos_de_quiebre.py --csv out.csv  # y los exporta
python demo/elegir_documentos.py                   # selecciona los casos del explorador
```

### 5.3 Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Ochenta y ocho pruebas sobre la normalización canónica, las métricas, la
reproducibilidad del generador de degradación, el motor de reglas y la
votación. No requieren tarjeta gráfica ni descargar el corpus.

## 6. Estructura

```
capstone-postgrado-ia/
├── src/
│   ├── nucleo.py              configuración congelada, degradación, OCR,
│   │                          normalización, métricas, motor A, persistencia
│   ├── extractores.py         interfaz común y los tres motores iniciales
│   └── motor_qwen.py          Qwen2.5-VL cuantizado a cuatro bits
├── demo/
│   ├── app.py                 aplicación Streamlit
│   ├── calibracion.py         tabla de exactitud medida y votación
│   ├── estilo.py              presentación
│   └── elegir_documentos.py   selección de casos para el explorador
├── notebooks/                 las tres fases del experimento, en orden
├── scripts/                   utilidades de línea de comandos
├── tests/                     88 pruebas; los insumos son salidas reales del OCR
├── datos/
│   ├── resultados.sqlite      resultados del experimento
│   └── pdf/                   corpus; solo se versionan las páginas destacadas
└── docs/                      arquitectura, decisiones y desviaciones
```

Documentación extendida en `docs/`:

| Documento | Contenido |
|---|---|
| `arquitectura.md` | organización interna y flujo de datos |
| `decisiones-tecnicas.md` | las once decisiones que se tomaron midiendo |
| `eficiencia.md` | cuantización, reanudación y presupuesto de píxeles |
| `desviaciones-propuesta.md` | diferencias respecto de la propuesta de septiembre |
| `Informe_Final_Proyecto.pdf` | informe final en formato de artículo, 10 páginas |

## 7. Cumplimiento de los objetivos de la propuesta

| Objetivo específico | Estado | Evidencia |
|---|---|---|
| Corpus evaluable y generador de degradación parametrizado con semilla determinista | cumplido | `src/nucleo.py`, `tests/test_degradacion.py` |
| Interfaz común de extractores e integración de tres motores | cumplido | `src/extractores.py`, `tests/test_extractores.py` |
| Normalización y métricas por campo: exactitud, robustez, alucinación, abstención, fallo operativo, tiempo y punto de quiebre | cumplido | `src/nucleo.py`, `scripts/puntos_de_quiebre.py` |
| Validación sobre escaneo físico y demostrador web | cumplido, con 50 páginas en lugar de 30 | `demo/app.py` |

El criterio de éxito establecido en la propuesta era disponer de la capacidad
de integrar y evaluar los tres motores mediante una interfaz común, ejecutar
de forma reproducible los escenarios definidos y generar métricas comparables
por campo, sin exigir que un motor determinado resultara ganador.

## 8. Limitaciones

El estudio abarca una sola familia documental, un idioma y una plantilla de
página. Los valores de la tabla de calibración corresponden al Boletín Oficial
del Estado; aplicar el método a otro tipo de documento exige repetir la
medición, y el procedimiento para hacerlo es precisamente lo que este
repositorio describe.

La verdad de referencia derivada de metadatos no se transfiere por sí sola.
Requiere un corpus que exista simultáneamente en forma estructurada y en forma
impresa.

El motor de reglas está escrito a la medida de la cabecera del Boletín. Los
dos motores con modelo requieren únicamente una consigna nueva.

El 22.8 % de los campos no alcanza consenso entre los tres motores. En esos
casos el sistema no resuelve por votación: selecciona según la tabla de
exactitud o deriva a revisión humana.

## 9. Licencia

MIT. Ver `LICENSE`.

El corpus procede de la API abierta del Boletín Oficial del Estado y conserva
sus propias condiciones de uso.
