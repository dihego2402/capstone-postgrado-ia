"""
Elige los documentos que se muestran en el explorador de la demostración.

Recorre la base del experimento, reproduce la votación entre los tres métodos en
los siete niveles y clasifica cada documento según lo que permite demostrar:

    limpio    el sistema sostiene los ocho campos hasta bien entrada la degradación
    rescate   un método se equivoca y la votación corrige el error
    quiebre   la lectura se rompe y el sistema lo declara en vez de inventar

Además cuenta los casos peligrosos: aquellos en que dos o tres métodos coinciden
en un valor equivocado. Un documento con esos casos no sirve para la demostración,
porque el semáforo diría «confiable» sobre un dato incorrecto.

    python elegir_documentos.py
"""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

_AQUI = Path(__file__).resolve().parent
_RAIZ = _AQUI
for _c in (_AQUI, _AQUI.parent / "proy", _AQUI.parent):
    if (_c / "nucleo.py").exists():
        sys.path.insert(0, str(_c))
        _RAIZ = _c
        break
else:
    sys.exit(f"No encuentro nucleo.py partiendo de {_AQUI}")
sys.path.insert(0, str(_AQUI))

import calibracion as CAL
import nucleo as N

# El núcleo define sus rutas relativas al directorio de trabajo. Se anclan a la
# carpeta del proyecto para poder correr este script desde donde sea.
_DATOS = _RAIZ / "datos"
if not _DATOS.exists() and (_AQUI / "datos").exists():
    _DATOS = _AQUI / "datos"
N.RAIZ = _DATOS
N.DIR_PDF = _DATOS / "pdf"
N.DIR_XML = _DATOS / "xml"
N.DIR_ESCANEOS = _DATOS / "escaneos"
N.BD = _DATOS / "resultados.sqlite"

if not N.BD.exists():
    sys.exit(f"No encuentro la base de resultados en:\n  {N.BD}\n"
             "Revisa que la carpeta datos/ esté junto a nucleo.py.")

BRAZOS = ("A", "B", "C")
FIABLES = ("acuerdo", "mayoria")


def resolver_doc(con: sqlite3.Connection, doc: str, nivel: int, real: dict):
    """Resuelve los ocho campos de un documento en un nivel, como hace la demo."""
    brutos_por_campo = defaultdict(dict)
    for brazo in BRAZOS:
        r = con.execute("SELECT pred, crudo FROM extraccion "
                        "WHERE doc=? AND nivel=? AND brazo=?",
                        (doc, nivel, brazo)).fetchone()
        pred = {}
        if r:
            pred = json.loads(r[0]) if r[0] else (N.rescatar_json(r[1]) or {})
        for c in CAL.CAMPOS:
            brutos_por_campo[c][brazo] = pred.get(c)

    dpi = CAL.DPI_NIVEL[nivel]
    filas = []
    for c in CAL.CAMPOS:
        brutos = brutos_por_campo[c]
        norm = {}
        for m, v in brutos.items():
            x = N.normalizar(c, v) if v else ""
            norm[m] = (N.sin_espacios(x) if N.CAMPOS[c] == "texto" else x) or None
        r = CAL.resolver(c, norm, dpi)
        entregado = next((brutos[m] for m in BRAZOS if m in r["fuente"] and brutos[m]), None)
        vr = real.get(c)
        acerto = None if vr in (None, "") else bool(N.exact_match(c, entregado, vr))

        disidentes = []
        if r["patron"] == "2/3":
            disidentes = [m for m in BRAZOS if m not in r["fuente"] and brutos.get(m)]

        filas.append({"campo": c, "patron": r["patron"], "estado": r["estado"],
                      "valor": entregado, "verdad": vr, "acerto": acerto,
                      "confianza": r["confianza"], "disidentes": disidentes})
    return filas


def perfil(con: sqlite3.Connection, doc: str, real: dict):
    """Resume qué permite demostrar un documento, nivel por nivel."""
    p = {"doc": doc, "correctos": [], "rescates": 0, "capturas": 0, "enganos": 0,
         "rescates_medios": 0, "enganos_bajos": 0, "detalle": {}}

    for nivel in range(7):
        filas = resolver_doc(con, doc, nivel, real)
        p["detalle"][nivel] = filas
        p["correctos"].append(sum(1 for f in filas if f["acerto"]))

        for f in filas:
            if f["acerto"] is None:
                continue
            # La votación corrigió a un método que leyó mal
            if f["patron"] == "2/3" and f["acerto"] and f["disidentes"]:
                p["rescates"] += 1
                if 3 <= nivel <= 5:
                    p["rescates_medios"] += 1
            # El sistema avisó, y tenía razón en avisar
            if f["estado"] not in FIABLES and not f["acerto"]:
                p["capturas"] += 1
            # Coincidieron en un valor equivocado: el caso que no queremos en pantalla
            if f["estado"] in FIABLES and not f["acerto"]:
                p["enganos"] += 1
                if nivel <= 4:
                    p["enganos_bajos"] += 1
    return p


def main():
    con = N.abrir_bd(N.BD)
    docs = [r[0] for r in con.execute(
        "SELECT doc FROM extraccion WHERE brazo IN ('A','B','C') AND nivel<=6 "
        "GROUP BY doc HAVING COUNT(DISTINCT brazo||'-'||nivel)=21 ORDER BY doc")]
    verdades = {r[0]: json.loads(r[1]) for r in con.execute("SELECT doc, valores FROM verdad")}
    print(f"documentos completos en la base: {len(docs)}\n")

    perfiles = []
    for i, doc in enumerate(docs, 1):
        if doc not in verdades:
            continue
        perfiles.append(perfil(con, doc, verdades[doc]))
        if i % 50 == 0:
            print(f"  procesados {i}/{len(docs)}")
    print()

    limpios = [p for p in perfiles if p["enganos"] == 0]
    print(f"sin ningún caso de acuerdo equivocado: {len(limpios)}/{len(perfiles)}\n")

    def mostrar(titulo, criterio, clave, n=6):
        print("=" * 78)
        print(titulo)
        print("=" * 78)
        cand = sorted([p for p in perfiles if criterio(p)], key=clave, reverse=True)[:n]
        if not cand:
            print("  ningún documento cumple el criterio\n")
            return []
        print(f"  {'documento':<22} {'correctos L0..L6':<26} {'resc':>5} {'capt':>5} {'engaño':>7}")
        for p in cand:
            serie = " ".join(f"{x}" for x in p["correctos"])
            print(f"  {p['doc']:<22} {serie:<26} {p['rescates']:>5} "
                  f"{p['capturas']:>5} {p['enganos']:>7}")
        print()
        return cand

    a = mostrar("1. LIMPIO — sostiene los ocho campos mientras se degrada",
                lambda p: p["enganos"] == 0 and p["correctos"][0] == 8,
                lambda p: (sum(p["correctos"][:5]), p["correctos"][5]))

    b = mostrar("2. RESCATE — la votación corrige a un método que leyó mal",
                lambda p: p["enganos"] == 0 and p["rescates_medios"] > 0,
                lambda p: (p["rescates_medios"], p["rescates"]))

    c = mostrar("3. QUIEBRE — se rompe y el sistema lo declara en vez de inventar",
                lambda p: p["enganos_bajos"] == 0 and p["correctos"][0] >= 7,
                lambda p: (p["capturas"], -p["correctos"][6]))

    for etiqueta, cand in (("LIMPIO", a), ("RESCATE", b), ("QUIEBRE", c)):
        if not cand:
            continue
        p = cand[0]
        print("-" * 78)
        print(f"{etiqueta}: {p['doc']} — qué se vería al mover el deslizador")
        print("-" * 78)
        for nivel in range(7):
            filas = p["detalle"][nivel]
            cuenta = defaultdict(int)
            for f in filas:
                cuenta[f["estado"]] += 1
            resumen = "  ".join(f"{k}:{v}" for k, v in sorted(cuenta.items()))
            print(f"  {CAL.DPI_NIVEL[nivel]:>4} DPI   aciertos {p['correctos'][nivel]}/8   {resumen}")
        print()
        interesantes = [(n, f) for n in range(7) for f in p["detalle"][n]
                        if (f["patron"] == "2/3" and f["acerto"] and f["disidentes"])
                        or (f["estado"] not in FIABLES and f["acerto"] is False)]
        if interesantes:
            print("  momentos que vale la pena señalar en voz alta:")
            for n, f in interesantes[:8]:
                quien = ("corrige a " + "/".join(CAL.METODOS[m] for m in f["disidentes"])
                         if f["disidentes"] else "manda a revisión")
                print(f"    {CAL.DPI_NIVEL[n]:>4} DPI  {CAL.ETIQUETAS[f['campo']]:<22} "
                      f"{f['patron']}  {quien}")
            print()

    # Una sola terna, sin repetir documentos: primero el criterio más exigente
    elegidos, usados = {}, set()
    for etiqueta, cand in (("rescate", b), ("quiebre", c), ("limpio", a)):
        for p in cand:
            if p["doc"] not in usados:
                elegidos[etiqueta] = p["doc"]
                usados.add(p["doc"])
                break

    print("=" * 78)
    print("TERNA RECOMENDADA")
    print("=" * 78)
    for etiqueta in ("limpio", "rescate", "quiebre"):
        print(f"  {etiqueta:<10} {elegidos.get(etiqueta, '— sin candidato —')}")
    print()
    print("Pégalo en app.py, justo después de la línea NOMBRE = ...:")
    print()
    print("DESTACADOS = {")
    for etiqueta in ("limpio", "rescate", "quiebre"):
        if etiqueta in elegidos:
            print(f'    "{etiqueta}": "{elegidos[etiqueta]}",')
    print("}")
    print("=" * 78)


if __name__ == "__main__":
    main()
