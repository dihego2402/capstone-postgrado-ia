# Eficiencia y uso de recursos

Universidad Galileo · Postgrado en Inteligencia Artificial
Proyecto final · Diego Fernando Alvarez Muñoz · carné 24003874

El experimento completo se ejecuta en un equipo personal con ocho gigabytes de
memoria de vídeo. Este documento recoge las decisiones que hicieron posible
ese ajuste.

## 1. Memoria de vídeo

| Configuración | Memoria |
|---|---|
| Modelo en 16 bits | ~15 GB, no cabe |
| Modelo en 4 bits NF4 con doble cuantización | 5.1 GB |
| Pico durante la inferencia | 6.66 GB |
| Disponible en el equipo | 8.0 GB |

Se emplea cuantización NF4 con doble cuantización y cómputo en float16. El
margen restante, de aproximadamente 1.3 gigabytes, es lo que permite seguir
utilizando el equipo mientras la corrida avanza.

Una única instancia del modelo atiende a los motores B y C. Cargar dos
instancias habría duplicado los 5.1 gigabytes y superado la capacidad
disponible.

## 2. Costo por página

| Motor | Segundos por página | Sobre 2 100 páginas |
|---|---|---|
| OCR + reglas | menos de 0.1 | minutos |
| OCR + modelo | 9.5 | 5.6 horas |
| Imagen + modelo | 13.1 | 7.6 horas |

La escalera principal supone unas trece horas de cómputo. Las dos decisiones
siguientes la hacen viable en un equipo de uso general.

## 3. Reanudación de corridas

La clave de almacenamiento es la terna documento, nivel y motor, y la
escritura es incremental, con SQLite en modo de registro anticipado. Antes de
cada corrida se consulta qué registros faltan y solo esos se procesan.

Esto permite repartir una corrida entre varias sesiones, limita el costo de
una interrupción a la página en curso y hace posible evaluar un motor nuevo
sin repetir los anteriores.

La contrapartida del modo de registro anticipado es que las últimas escrituras
permanecen en el archivo auxiliar hasta que se consolidan. El script
`scripts/consolidar_base.py` realiza esa consolidación y verifica el número de
registros, operación necesaria antes de publicar la base.

## 4. Almacenamiento de predicciones en crudo

Junto a la salida interpretada se conserva el texto literal generado por el
modelo, y las métricas se calculan posteriormente. Esto convierte en operación
inmediata lo que de otro modo exigiría repetir la inferencia: modificar la
normalización, corregir el analizador de JSON, añadir una métrica o desplazar
el umbral del punto de quiebre del 50 % al 80 %. Son segundos de recálculo
sobre 6 300 resultados frente a trece horas de cómputo.

## 5. Recuperación frente a reintento

Entre el 0.8 % y el 3.5 % de las generaciones se truncan al alcanzar el límite
de tokens. Un reintento costaría entre 9 y 13 segundos por caso. El analizador
de recuperación extrae los campos ya emitidos de la salida parcial, con costo
despreciable, sin repetir inferencias y sin pérdida de casos.

## 6. Transcripción compartida

Los motores A y B consumen la misma transcripción de la misma página. La
envoltura `OCRUnaVez` la calcula una vez y la reutiliza mientras la página no
cambie. En la extracción en vivo supone segundos perceptibles por el usuario;
en la escalera completa, horas de cómputo.

## 7. Resolución innecesaria

El modelo reescala toda imagen a su presupuesto interno de píxeles, de modo que
procesa cualquier página a unos 102 puntos por pulgada efectivos. Digitalizar a
300 puntos por pulgada genera archivos cuatro veces mayores que a 150 y entrega
al modelo exactamente la misma información.

Sobre un archivo de gran volumen esto representa espacio de almacenamiento y
tiempo de escaneo sin efecto alguno sobre la exactitud de la extracción. Es la
recomendación de eficiencia de mayor impacto obtenida en el estudio, y no
habría podido identificarse sin medir el eje de resolución por separado.

## 8. Separación entre explorador y extracción en vivo

El demostrador distingue dos modos de operación. El explorador consulta
resultados ya medidos en SQLite y responde de forma inmediata; la extracción en
vivo carga el modelo y procesa una página nueva.

De este modo la mayor parte del demostrador funciona en un equipo sin tarjeta
gráfica, con 12.9 megabytes de base de datos y las dependencias ligeras, y el
modelo solo se carga si se solicita procesar una página. El botón de carga
previa permite asumir ese costo antes de iniciar una demostración.
