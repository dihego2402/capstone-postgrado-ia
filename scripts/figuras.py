"""
Genera las figuras del informe a partir de la base de resultados.

Produce archivos PNG en docs/figuras/, listos para insertar en el documento.
Las figuras se calculan desde las predicciones almacenadas, de modo que
reflejan siempre el estado actual de la base.

    python scripts/figuras.py
    python scripts/figuras.py --solo curvas

Figuras:

    curvas      exactitud por campo, motor y resolución (ocho paneles)
    factores    pérdida por factor de degradación aislado
    ablacion    efecto del presupuesto interno de píxeles
    escalera    la misma página en cuatro niveles de degradación
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import nucleo as N

_DATOS = RAIZ / "datos"
N.RAIZ = _DATOS
N.DIR_PDF = _DATOS / "pdf"
N.DIR_XML = _DATOS / "xml"
N.DIR_ESCANEOS = _DATOS / "escaneos"
N.BD = _DATOS / "resultados.sqlite"

SALIDA = RAIZ / "docs" / "figuras"

# Paleta categórica de los tres motores, en orden fijo. Verificada para
# deficiencia de color: la separación mínima entre pares adyacentes es de
# 14.9 en protanopía, por encima del umbral de 8.
COLOR = {"A": "#00908D", "B": "#C2610B", "C": "#4A5FB5"}
MARCA = {"A": "o", "B": "s", "C": "^"}
NOMBRE = {"A": "OCR + reglas", "B": "OCR + modelo", "C": "Imagen + modelo"}

# Rampa secuencial de un solo tono para la ablación, que mide magnitud.
RAMPA = ["#00514F", "#00908D", "#5FBFBC"]

TINTA = "#1F3B43"
TENUE = "#6B7679"
REJILLA = "#D8E2E2"

ETIQUETAS = {
    "identificador": "Identificador", "numero_disposicion": "N.º de disposición",
    "fecha_publicacion": "Fecha", "diario_numero": "N.º de diario",
    "pagina_inicial": "Página inicial", "departamento": "Organismo",
    "titulo": "Título", "numero_oficial": "Código oficial",
}
DPI_NIVEL = [N.NIVELES[n]["dpi"] for n in range(7)]
NIVEL_FACTOR = {"dpi": 40, "jpeg": 41, "skew": 42, "ruido": 43, "blur": 44, "sombra": 45}
ROTULO_FACTOR = {"skew": "Inclinación", "dpi": "Resolución", "ruido": "Ruido",
                 "sombra": "Sombra", "jpeg": "Compresión", "blur": "Desenfoque"}


def estilo():
    plt.rcParams.update({
        "font.family": "Carlito" if "Carlito" in {f.name for f in
            matplotlib.font_manager.fontManager.ttflist} else "DejaVu Sans",
        "font.size": 7.2,
        "axes.edgecolor": REJILLA, "axes.labelcolor": TINTA, "axes.titlecolor": TINTA,
        "axes.linewidth": 0.8, "axes.grid": True, "axes.axisbelow": True,
        "grid.color": REJILLA, "grid.linewidth": 0.6,
        "xtick.color": TENUE, "ytick.color": TENUE,
        "xtick.labelsize": 7, "ytick.labelsize": 7,
        "legend.frameon": False, "figure.dpi": 200, "savefig.dpi": 200,
        "savefig.bbox": "tight", "savefig.facecolor": "white",
    })


def sin_marco(ax):
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)


# --------------------------------------------------------------------------- #
# Lectura de la base
# --------------------------------------------------------------------------- #

def cargar(con, brazos, niveles):
    verdad = {d: json.loads(v) for d, v in con.execute("SELECT doc, valores FROM verdad")}
    marcas = ",".join("?" * len(brazos))
    pred = {}
    q = (f"SELECT doc, nivel, brazo, pred, crudo FROM extraccion "
         f"WHERE brazo IN ({marcas}) AND nivel IN ({','.join('?'*len(niveles))})")
    for doc, niv, brazo, p, crudo in con.execute(q, (*brazos, *niveles)):
        pred[(doc, niv, brazo)] = json.loads(p) if p else (N.rescatar_json(crudo) or {})
    return verdad, pred


def exactitud(verdad, pred, brazo, campo, nivel, docs=None):
    ok = tot = 0
    for doc, real in verdad.items():
        if docs is not None and doc not in docs:
            continue
        esperado = real.get(campo)
        if esperado in (None, ""):
            continue
        p = pred.get((doc, nivel, brazo))
        if p is None:
            continue
        tot += 1
        ok += N.exact_match(campo, p.get(campo), esperado)
    return ok / tot if tot else float("nan")


# --------------------------------------------------------------------------- #
# Figuras
# --------------------------------------------------------------------------- #

def fig_curvas(con):
    verdad, pred = cargar(con, ("A", "B", "C"), tuple(range(7)))
    fig, ejes = plt.subplots(2, 4, figsize=(6.5, 3.6), sharex=True, sharey=True)

    for ax, campo in zip(ejes.ravel(), ETIQUETAS):
        for brazo in ("A", "B", "C"):
            y = [exactitud(verdad, pred, brazo, campo, n) for n in range(7)]
            ax.plot(DPI_NIVEL, y, marker=MARCA[brazo], markersize=3.4, linewidth=1.6,
                    color=COLOR[brazo], label=NOMBRE[brazo], clip_on=False,
                    markeredgecolor="white", markeredgewidth=0.6)
        ax.set_title(ETIQUETAS[campo], fontsize=7.6, pad=4)
        ax.set_ylim(-0.04, 1.04)
        ax.set_xlim(305, 100)          # la degradación avanza hacia la derecha
        ax.set_xticks([300, 200, 150, 105])
        ax.set_yticks([0, 0.5, 1.0])
        sin_marco(ax)

    fig.supxlabel("resolución de la imagen (DPI)", fontsize=7.4, color=TINTA, y=0.01)
    fig.supylabel("coincidencia exacta", fontsize=7.4, color=TINTA, x=0.012)
    manejos, rotulos = ejes[0][0].get_legend_handles_labels()
    fig.legend(manejos, rotulos, loc="upper center", ncol=3, fontsize=7.8,
               bbox_to_anchor=(0.5, 1.05), labelcolor=TINTA)
    fig.tight_layout(rect=[0.02, 0.03, 1, 0.98])
    fig.savefig(SALIDA / "curvas.png")
    plt.close(fig)
    return "curvas.png"


def fig_factores(con):
    verdad, pred = cargar(con, ("A", "B", "C"), (0, *NIVEL_FACTOR.values()))
    docs = {d for (d, n, b) in pred if n in NIVEL_FACTOR.values()}
    if not docs:
        return None

    def media(brazo, nivel):
        v = [exactitud(verdad, pred, brazo, c, nivel, docs) for c in ETIQUETAS]
        v = [x for x in v if x == x]
        return sum(v) / len(v)

    base = {b: media(b, 0) for b in ("A", "B", "C")}
    perdida = {b: {f: (base[b] - media(b, n)) * 100 for f, n in NIVEL_FACTOR.items()}
               for b in ("A", "B", "C")}
    orden = sorted(NIVEL_FACTOR, key=lambda f: -perdida["A"][f])

    fig, ax = plt.subplots(figsize=(6.3, 2.6))
    y = np.arange(len(orden))
    alto = 0.26
    for i, brazo in enumerate(("A", "B", "C")):
        ax.barh(y + (1 - i) * alto, [perdida[brazo][f] for f in orden], height=alto - 0.03,
                color=COLOR[brazo], label=NOMBRE[brazo], zorder=3)
    ax.set_yticks(y, [ROTULO_FACTOR[f] for f in orden])
    ax.axvline(0, color=TENUE, linewidth=0.9, zorder=4)
    ax.set_xlabel("pérdida de exactitud respecto de la condición base (puntos porcentuales)",
                  fontsize=8)
    ax.grid(axis="y", visible=False)
    ax.invert_yaxis()
    sin_marco(ax)
    ax.legend(loc="lower right", fontsize=8, labelcolor=TINTA)
    fig.tight_layout()
    fig.savefig(SALIDA / "factores.png")
    plt.close(fig)
    return "factores.png"


def fig_ablacion(con):
    verdad, pred = cargar(con, ("C", "C50", "C25"), tuple(range(7)))
    docs = {d for (d, n, b) in pred if b == "C25"}
    if not docs:
        return None

    fig, ejes = plt.subplots(1, 2, figsize=(6.3, 2.5), sharey=True)
    rotulos = {"C": "presupuesto completo", "C50": "reducido al 50 %", "C25": "reducido al 25 %"}
    for ax, campo in zip(ejes, ("identificador", "titulo")):
        for color, brazo in zip(RAMPA, ("C", "C50", "C25")):
            y = [exactitud(verdad, pred, brazo, campo, n, docs) for n in range(7)]
            ax.plot(DPI_NIVEL, y, marker="o", markersize=3.4, linewidth=1.8, color=color,
                    label=rotulos[brazo], clip_on=False,
                    markeredgecolor="white", markeredgewidth=0.6)
        ax.set_title(ETIQUETAS[campo], fontsize=8.5, pad=6)
        ax.set_ylim(-0.04, 1.04)
        ax.set_xlim(305, 100)
        ax.set_xticks([300, 200, 150, 105])
        ax.set_yticks([0, 0.5, 1.0])
        sin_marco(ax)
    ejes[0].set_ylabel("coincidencia exacta", fontsize=8, color=TINTA)
    fig.supxlabel("resolución de la imagen (DPI)", fontsize=8, color=TINTA, y=0.02)
    manejos, rot = ejes[0].get_legend_handles_labels()
    fig.legend(manejos, rot, loc="upper center", ncol=3, fontsize=8,
               bbox_to_anchor=(0.5, 1.08), labelcolor=TINTA)
    fig.tight_layout(rect=[0, 0.04, 1, 0.97])
    fig.savefig(SALIDA / "ablacion.png")
    plt.close(fig)
    return "ablacion.png"


def fig_escalera(con, doc=None):
    """La misma cabecera en cuatro niveles, para mostrar qué significa degradar."""
    doc = doc or con.execute("SELECT doc FROM verdad ORDER BY doc").fetchone()[0]
    pdf = N.DIR_PDF / f"{doc}.pdf"
    if not pdf.exists():
        return None

    base = N.rasterizar(pdf)
    niveles = [0, 2, 4, 6]
    fig, ejes = plt.subplots(1, 4, figsize=(6.5, 1.8))
    for ax, n in zip(ejes, niveles):
        img = N.degradar(base, n, N.semilla(doc, n))
        alto = img.shape[0]
        recorte = img[int(alto * 0.045):int(alto * 0.115), :, ::-1]   # la cabecera
        ax.imshow(recorte)
        ax.set_title(f"L{n} · {N.NIVELES[n]['dpi']} DPI", fontsize=8.5, color=TINTA, pad=5)
        ax.set_xticks([]); ax.set_yticks([])
        ax.grid(False)
        for s in ax.spines.values():
            s.set_edgecolor(REJILLA)
    fig.tight_layout()
    fig.savefig(SALIDA / "escalera.png")
    plt.close(fig)
    return "escalera.png"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--solo", choices=["curvas", "factores", "ablacion", "escalera"],
                    help="genera una sola figura")
    args = ap.parse_args()

    if not N.BD.exists():
        print(f"No existe {N.BD}", file=sys.stderr)
        return 1

    estilo()
    SALIDA.mkdir(parents=True, exist_ok=True)
    con = N.abrir_bd(N.BD)

    tareas = {"curvas": fig_curvas, "factores": fig_factores,
              "ablacion": fig_ablacion, "escalera": fig_escalera}
    for nombre, fn in tareas.items():
        if args.solo and nombre != args.solo:
            continue
        salida = fn(con)
        print(f"  {nombre:<10} {'→ ' + salida if salida else 'sin datos, omitida'}")

    con.close()
    print(f"\nfiguras en {SALIDA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
