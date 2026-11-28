# Notebooks

Las tres fases del experimento, previstas para ejecutarse en orden:

| Archivo | Contenido |
|---|---|
| `01_corpus_y_motor_a.ipynb` | descarga del corpus, verdad de referencia, selección del corpus B, control metodológico del OCR y corrida del motor A |
| `02_motores_b_y_c.ipynb` | carga del modelo, prueba preliminar y escalera completa de los motores B y C |
| `03_ablacion_y_cierre.ipynb` | ablación del presupuesto de píxeles, corpus B y análisis final |

Todos importan el núcleo desde `src/`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd().parent / "src"))

import nucleo as N
```

Las corridas son reanudables: al relanzarlas consultan qué registros faltan en
la base y continúan desde ese punto. Ningún notebook elimina datos.
