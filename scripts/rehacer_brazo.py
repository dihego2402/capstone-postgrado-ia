"""
Reprocesa un motor sobre el corpus ya transcrito, eliminando sus resultados
anteriores.

Es la única pieza del proyecto que borra datos, y vive fuera de los notebooks
de forma deliberada: ninguna celda elimina registros, de modo que reejecutar un
cuaderno nunca destruye una corrida. El borrado exige confirmación escrita.

El motor A se reprocesa en segundos porque solo depende del texto ya
almacenado. Los motores B y C requieren el modelo y varias horas.

    python scripts/rehacer_brazo.py A
    python scripts/rehacer_brazo.py B --si
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import nucleo as N

_DATOS = RAIZ / "datos"
N.RAIZ = _DATOS
N.DIR_PDF = _DATOS / "pdf"
N.DIR_XML = _DATOS / "xml"
N.DIR_ESCANEOS = _DATOS / "escaneos"
N.BD = _DATOS / "resultados.sqlite"


def rehacer_a(con, docs, niveles):
    """Reaplica las reglas sobre el texto almacenado. No usa el modelo."""
    hechos = 0
    for d, n in N.pendientes_brazo(con, docs, niveles, "A"):
        texto = N.leer_ocr(con, d, n)
        if texto is None:
            N.guardar_extraccion(con, d, n, "A", None, None, None, False,
                                 "sin texto OCR")
            continue
        t0 = time.perf_counter()
        N.guardar_extraccion(con, d, n, "A", N.extraer_brazo_a(texto), None,
                             time.perf_counter() - t0, True)
        hechos += 1
        if hechos % 200 == 0:
            con.commit()
    con.commit()
    return hechos


def rehacer_modelo(con, docs, niveles, clave):
    """Reprocesa un motor con modelo. Requiere requirements-modelos.txt."""
    import extractores as X
    from motor_qwen import MotorQwen

    compartido = X.OCRUnaVez(N.LectorOCR(forzar_modo="limite_1600"))
    modelo = MotorQwen()
    modelo.precalentar()
    motor = (X.ExtractorTexto(compartido, modelo) if clave == "B"
             else X.ExtractorImagen(modelo))

    pend = N.pendientes_brazo(con, docs, niveles, clave)
    por_doc: dict[str, list[int]] = {}
    for d, n in pend:
        por_doc.setdefault(d, []).append(n)

    t0, hechos = time.time(), 0
    for doc, nivs in por_doc.items():
        base = N.rasterizar(N.DIR_PDF / f"{doc}.pdf")
        for n in nivs:
            img = N.degradar(base, n, N.semilla(doc, n))
            lectura = motor.extraer(img)
            N.guardar_extraccion(con, doc, n, clave, lectura.campos,
                                 lectura.crudo, lectura.segundos, lectura.json_ok)
            hechos += 1
        con.commit()
        resta = (len(pend) - hechos) * (time.time() - t0) / max(hechos, 1)
        print(f"  {hechos}/{len(pend)}  ·  faltan ~{resta/3600:.1f} h", end="\r")
    print()
    return hechos


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("motor", choices=["A", "B", "C"])
    ap.add_argument("--si", action="store_true", help="omite la confirmación")
    args = ap.parse_args()

    if not N.BD.exists():
        print(f"No existe {N.BD}", file=sys.stderr)
        return 1

    con = N.abrir_bd(N.BD)
    docs = [r[0] for r in con.execute("SELECT doc FROM verdad ORDER BY doc")]
    niveles = list(range(7))
    n = con.execute("SELECT COUNT(*) FROM extraccion WHERE brazo=? AND nivel<=6",
                    (args.motor,)).fetchone()[0]

    print(f"Se eliminarán {n} registros del motor {args.motor} "
          f"(niveles 0 a 6) y se reprocesarán {len(docs)*7}.")
    if args.motor in ("B", "C"):
        print(f"Requiere el modelo y unas "
              f"{len(docs)*7*(9.5 if args.motor=='B' else 13.1)/3600:.1f} horas.")
    print("El corpus B (nivel 99) y la ablación no se tocan.")

    if not args.si:
        if input('\nEscriba "rehacer" para continuar: ').strip().lower() != "rehacer":
            print("cancelado, no se borró nada")
            return 1

    con.execute("DELETE FROM extraccion WHERE brazo=? AND nivel<=6", (args.motor,))
    con.commit()
    print(f"\neliminados {n} registros; reprocesando…")

    hechos = (rehacer_a(con, docs, niveles) if args.motor == "A"
              else rehacer_modelo(con, docs, niveles, args.motor))
    print(f"motor {args.motor}: {hechos} páginas reprocesadas")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
