"""
Consolida el diario de escritura de SQLite dentro del archivo principal.

SQLite en modo WAL escribe primero en `resultados.sqlite-wal` y traslada esas
páginas al archivo principal más tarde. Copiar o versionar el `.sqlite` sin
consolidar deja fuera lo último que se escribió, que es justo lo que falta
comprobar antes de publicar el repositorio.

Ejecútalo con la demostración y los notebooks cerrados:

    python scripts/consolidar_base.py
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BD = RAIZ / "datos" / "resultados.sqlite"

ESPERADO = {
    "verdad": 300,
    "ocr": 300 * 7 + 50,
    "extraccion": (300 * 7 + 50) * 3 + 40 * 7 * 2,
}


def main() -> int:
    if not BD.exists():
        print(f"No existe {BD}", file=sys.stderr)
        return 1

    antes = BD.stat().st_size
    con = sqlite3.connect(BD)
    modo, paginas, trasladadas = con.execute(
        "PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    con.execute("VACUUM")
    con.commit()

    print(f"checkpoint: modo={modo} páginas={paginas} trasladadas={trasladadas}")
    if modo != 0:
        print("  El checkpoint no pudo completarse. Cierra la demostración y "
              "los notebooks, y vuelve a intentarlo.", file=sys.stderr)

    print(f"\ntamaño: {antes/1e6:.1f} MB -> {BD.stat().st_size/1e6:.1f} MB")

    print("\nfilas por tabla:")
    faltan = False
    for tabla, esperado in ESPERADO.items():
        n = con.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]
        marca = "ok" if n == esperado else f"ATENCIÓN, se esperaban {esperado}"
        faltan |= n != esperado
        print(f"  {tabla:<12} {n:>6}   {marca}")

    print("\nescaneos del corpus B por motor:")
    for brazo, n in con.execute(
            "SELECT brazo, COUNT(*) FROM extraccion WHERE nivel=99 "
            "GROUP BY brazo ORDER BY brazo"):
        print(f"  {brazo:<4} {n:>4}" + ("" if n == 50 else "   ATENCIÓN, se esperaban 50"))

    con.close()
    for sufijo in ("-wal", "-shm"):
        aux = BD.with_name(BD.name + sufijo)
        if aux.exists():
            print(f"\n{aux.name}: {aux.stat().st_size/1e6:.2f} MB "
                  + ("(vacío, correcto)" if aux.stat().st_size == 0 else "(todavía con datos)"))

    return 1 if faltan else 0


if __name__ == "__main__":
    raise SystemExit(main())
