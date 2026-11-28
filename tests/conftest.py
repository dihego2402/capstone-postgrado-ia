"""Configuración común: pone `src/` y `demo/` en la ruta de importación."""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
for carpeta in ("src", "demo"):
    ruta = str(RAIZ / carpeta)
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
