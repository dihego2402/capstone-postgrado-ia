# Lista de preparación antes de publicar el repositorio

Pasos en orden. Cada uno indica cómo comprobar que quedó correcto.

## 1. Copiar los archivos propios

```
capstone-postgrado-ia/
├── src/nucleo.py            sustituir por la versión vigente si difiere
├── notebooks/               copiar los tres notebooks con los nombres de notebooks/LEEME.md
└── datos/                   copiar la carpeta completa del proyecto
```

## 2. Consolidar la base de resultados

Con el demostrador y los notebooks cerrados:

```bash
python scripts/consolidar_base.py
```

Debe informar `extraccion` con 7 010 registros y 50 escaneos por motor en el
nivel 99. Si informa 36, el archivo auxiliar todavía contiene escrituras sin
consolidar y hay que repetir el paso con todos los procesos cerrados.

## 3. Copiar las tres páginas destacadas

El explorador debe funcionar en un clon recién obtenido. Las tres páginas que
figuran en `demo/app.py` bajo `DESTACADOS` están exceptuadas en `.gitignore` y
deben existir en `datos/pdf/`:

```
BOE-A-2025-10914.pdf
BOE-A-2025-10899.pdf
BOE-A-2025-11015.pdf
```

## 4. Ejecutar las pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Deben pasar las 88.

## 5. Comprobar el demostrador desde la nueva estructura

```bash
streamlit run demo/app.py
```

Verificar que el explorador muestra la imagen de los tres casos destacados.
Si la imagen no aparece, falta alguno de los PDF del paso 3.

## 6. Fijar las versiones de las dependencias

El archivo `requirements.txt` declara versiones mínimas. Para dejar constancia
de las versiones con que se obtuvieron los resultados:

```bash
pip freeze > requirements-lock.txt
```

## 7. Publicar

```bash
git init
git add .
git status          # revisar que no entren datos/pdf completos ni archivos -wal
git commit -m "Sistema extensible de evaluacion para extraccion documental"
git branch -M main
git remote add origin https://github.com/dihego2402/capstone-postgrado-ia.git
git push -u origin main
```

Antes del commit conviene revisar `git status` y confirmar que el tamaño total
ronda los 14 MB. Si supera los 100 MB, la carpeta `datos/pdf/` está entrando
completa y hay que revisar el `.gitignore`.

## 8. Comprobar la integración continua

Tras el primer envío, la pestaña Actions del repositorio debe mostrar el flujo
`tests` en verde para Python 3.11 y 3.12.

---

## Análisis por factor

Ejecutado el 27 de noviembre sobre 100 documentos y los seis factores, en 4.15
horas. Los resultados figuran en el informe y en el README; las inferencias en
crudo no se versionan con la base. Para reconstruirlas y volver a ver la tabla:

```bash
python scripts/analisis_por_factor.py
```

Escribe en los niveles 40 a 45 de la base, que no tocan la escalera principal.
Con los datos ya presentes, `--solo-tabla` muestra la tabla sin procesar nada, y
`--docs 200` amplía la submuestra sin repetir lo ya calculado.

## Figuras del informe

```bash
python scripts/figuras.py
```

Genera en `docs/figuras/` las cuatro figuras a partir de la base. Dos ya están
insertadas en el informe. Las otras dos necesitan datos que no estaban
disponibles al redactarlo:

| Figura | Estado |
|---|---|
| `curvas.png` | insertada como figura 1 |
| `factores.png` | insertada como figura 2 |
| `ablacion.png` | generada, pendiente de decidir si entra |
| `escalera.png` | requiere los PDF del corpus descargados |

## Estado posterior a la publicación

| Tarea | Aporta | Estado |
|---|---|---|
| Informe final en formato de artículo | hasta 10 puntos | entregado · `docs/Informe_Final_Proyecto.pdf` |
| Diapositivas de la defensa | criterio 6 de la rúbrica | entregadas · `docs/Presentacion_Capstone.pdf` |
| Despliegue en línea del explorador | hasta 5 puntos de bonificación | pendiente |

La única tarea abierta es el despliegue. El explorador no carga ningún modelo:
lee la base de resultados ya medidos, de modo que `requirements.txt` basta y la
vista de extracción en vivo se degrada sola cuando no hay PyTorch instalado.
