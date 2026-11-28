"""
Reconstruye el corpus A desde la API abierta del Boletín Oficial del Estado.

Descarga el PDF y el XML de cada disposición publicada en las fechas del
experimento y deriva la verdad de referencia de los metadatos oficiales, sin
anotación humana. Las fechas están fijadas para que el corpus sea el mismo que
produjo los resultados publicados.

    python scripts/descargar_corpus.py

Tarda según la conexión; descarga unos cientos de megabytes. La base de
resultados ya incluida en el repositorio no se toca: este script solo repone
las páginas de origen, necesarias para volver a ejecutar los motores o para
ver cualquier documento del corpus en el explorador.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import nucleo as N

# Tres días hábiles consecutivos, diarios 132 a 134. Rinden algo más de 300
# disposiciones, de las que el muestreo estratificado conserva 300.
FECHAS = ["20250602", "20250603", "20250604"]
OBJETIVO = 300


def main() -> int:
    datos = RAIZ / "datos"
    N.RAIZ = datos
    N.DIR_PDF = datos / "pdf"
    N.DIR_XML = datos / "xml"
    N.DIR_ESCANEOS = datos / "escaneos"
    N.BD = datos / "resultados.sqlite"
    for carpeta in (N.DIR_PDF, N.DIR_XML):
        carpeta.mkdir(parents=True, exist_ok=True)

    print(f"Descargando hasta {OBJETIVO} disposiciones de {', '.join(FECHAS)}…")
    documentos = N.descargar_corpus(FECHAS, objetivo=OBJETIVO, verbose=True)

    print(f"\ndescargados: {len(documentos)}")
    print(f"PDF en {N.DIR_PDF}")
    print(f"XML en {N.DIR_XML}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
