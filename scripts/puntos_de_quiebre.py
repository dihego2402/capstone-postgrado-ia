"""
Calcula el punto de quiebre operativo por motor y campo.

El punto de quiebre es la resolución a la que la coincidencia exacta cruza un
umbral. La propuesta lo fijó antes de las corridas en 80 %, de modo que ese es
el valor principal; el 50 % se reporta como referencia secundaria porque marca
el punto en que el campo deja de ser mayoritariamente correcto.

Cuando un motor no alcanza el umbral ya en L0, el campo se informa como no
operativo desde la condición base, tal como previó la propuesta.

    python scripts/puntos_de_quiebre.py
    python scripts/puntos_de_quiebre.py --csv docs/puntos_de_quiebre.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import nucleo as N

BD = RAIZ / "datos" / "resultados.sqlite"
DPI = [N.NIVELES[n]["dpi"] for n in range(7)]
UMBRALES = (0.80, 0.50)
MOTORES = ("A", "B", "C")


def cargar(con):
    verdad = {d: json.loads(v) for d, v in con.execute(
        "SELECT doc, valores FROM verdad")}
    pred = {}
    for doc, niv, brazo, p, crudo in con.execute(
            "SELECT doc,nivel,brazo,pred,crudo FROM extraccion "
            "WHERE nivel<=6 AND brazo IN ('A','B','C')"):
        pred[(doc, niv, brazo)] = json.loads(p) if p else (N.rescatar_json(crudo) or {})
    return verdad, pred


def curva(verdad, pred, brazo, campo):
    """Coincidencia exacta por nivel, solo sobre documentos que tienen el campo."""
    serie = []
    for niv in range(7):
        ok = tot = 0
        for doc, real in verdad.items():
            esperado = real.get(campo)
            if esperado in (None, ""):
                continue
            tot += 1
            ok += N.exact_match(campo, pred.get((doc, niv, brazo), {}).get(campo),
                                esperado)
        serie.append(ok / tot if tot else float("nan"))
    return serie


def quiebre(serie, umbral):
    """Primer cruce del umbral, con el DPI interpolado entre los dos niveles.

    Devuelve None si el motor ya está por debajo del umbral en L0, y el DPI
    más bajo medido si nunca lo cruza.
    """
    for i, valor in enumerate(serie):
        if valor >= umbral:
            continue
        if i == 0:
            return None
        anterior = serie[i - 1]
        if anterior == valor:
            return DPI[i]
        t = (anterior - umbral) / (anterior - valor)
        return round(DPI[i - 1] + t * (DPI[i] - DPI[i - 1]))
    return DPI[-1]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", type=Path, help="guarda el resultado en un CSV")
    args = ap.parse_args()

    if not BD.exists():
        print(f"No existe {BD}. Ver README.md", file=sys.stderr)
        return 1

    con = sqlite3.connect(BD)
    verdad, pred = cargar(con)
    con.close()

    filas = []
    for campo in N.CAMPOS:
        for brazo in MOTORES:
            serie = curva(verdad, pred, brazo, campo)
            fila = {"campo": campo, "motor": brazo}
            for u in UMBRALES:
                fila[f"quiebre_{int(u*100)}"] = quiebre(serie, u)
            fila.update({f"L{i}": round(v, 3) for i, v in enumerate(serie)})
            filas.append(fila)

    def celda(f, clave):
        v = f[clave]
        return "no llega al 80 %" if v is None else f"{v} DPI"

    for u in UMBRALES:
        clave = f"quiebre_{int(u*100)}"
        print(f"\n=== Punto de quiebre al {int(u*100)} % "
              f"{'(umbral preregistrado en la propuesta)' if u == 0.80 else ''}")
        print(f"  {'campo':<22} {'OCR + reglas':>14} {'OCR + modelo':>14} "
              f"{'Imagen + modelo':>16}")
        for campo in N.CAMPOS:
            v = {f["motor"]: f for f in filas if f["campo"] == campo}
            print(f"  {campo:<22} {celda(v['A'], clave):>14} "
                  f"{celda(v['B'], clave):>14} {celda(v['C'], clave):>16}")

    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0]))
            w.writeheader()
            w.writerows(filas)
        print(f"\nguardado en {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
