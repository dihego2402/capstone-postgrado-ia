"""
Análisis por factor de degradación.

Corresponde al escenario (ii) de la propuesta: cada factor de degradación
aislado a la intensidad del nivel L4, con el resto de factores en su valor de
L0. Permite atribuir la pérdida de exactitud a un factor concreto en lugar de
al nivel completo.

Los seis factores se almacenan en niveles sintéticos 40 a 45, que no colisionan
con la escalera principal (0 a 6) ni con el corpus B (99). La degradación
reutiliza la función del núcleo registrando un nivel temporal, de modo que no
se duplica la lógica.

Uso:

    python scripts/analisis_por_factor.py                  # 100 documentos
    python scripts/analisis_por_factor.py --docs 50        # corrida más corta
    python scripts/analisis_por_factor.py --solo-tabla     # solo el análisis

La corrida es reanudable y está indexada por documento, nivel y motor. Si se
interrumpe, al relanzarla continúa desde el último registro almacenado. El
script no elimina ningún dato en ningún caso.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import nucleo as N

# El núcleo define sus rutas relativas al directorio de trabajo; se anclan a la
# carpeta del proyecto para poder lanzar el script desde cualquier sitio.
_DATOS = RAIZ / "datos"
N.RAIZ = _DATOS
N.DIR_PDF = _DATOS / "pdf"
N.DIR_XML = _DATOS / "xml"
N.DIR_ESCANEOS = _DATOS / "escaneos"
N.BD = _DATOS / "resultados.sqlite"

# Nivel sintético asignado a cada factor. El número determina además la semilla,
# de modo que cada factor recibe una realización distinta pero reproducible.
NIVEL_FACTOR = {
    "dpi": 40,
    "jpeg": 41,
    "skew": 42,
    "ruido": 43,
    "blur": 44,
    "sombra": 45,
}
INTENSIDAD = 4          # nivel del que se toma la intensidad de cada factor
DOCS_POR_DEFECTO = 100
MOTORES = ("A", "B", "C")


def registrar_niveles():
    """Añade al núcleo un nivel por factor: ese factor en L4, el resto en L0."""
    base = dict(N.NIVELES[0])
    fuerte = N.NIVELES[INTENSIDAD]
    for factor, nivel in NIVEL_FACTOR.items():
        p = dict(base)
        p[factor] = fuerte[factor]
        N.NIVELES[nivel] = p
    return {n: N.NIVELES[n] for n in NIVEL_FACTOR.values()}


def seleccionar(con, cuantos):
    """Submuestra determinista del corpus, repartida a lo largo del orden."""
    docs = [r[0] for r in con.execute("SELECT doc FROM verdad ORDER BY doc")]
    if cuantos >= len(docs):
        return docs
    paso = len(docs) / cuantos
    return [docs[int(i * paso)] for i in range(cuantos)]


def pendientes(con, docs, niveles):
    """Trabajo que falta, agrupado por documento para rasterizar una sola vez."""
    hechos = {(d, n, b) for d, n, b in con.execute(
        "SELECT doc, nivel, brazo FROM extraccion WHERE nivel BETWEEN 40 AND 45")}
    falta = {}
    for d in docs:
        for n in niveles:
            motores = [m for m in MOTORES if (d, n, m) not in hechos]
            if motores:
                falta.setdefault(d, []).append((n, motores))
    return falta


def correr(args):
    import extractores as X
    from motor_qwen import MotorQwen

    registrar_niveles()
    con = N.abrir_bd(N.BD)
    docs = seleccionar(con, args.docs)
    niveles = sorted(NIVEL_FACTOR.values())
    falta = pendientes(con, docs, niveles)

    total = sum(len(v) for v in falta.values())
    print(f"documentos: {len(docs)}  ·  factores: {len(niveles)}  ·  "
          f"páginas pendientes: {total}")
    if not total:
        print("no hay nada pendiente")
        return con

    print(f"estimado: {total * 27 / 3600:.1f} h\n")
    print("cargando el modelo desde la caché local…")
    # Se construyen a mano para conservar la envoltura del OCR y poder
    # reutilizar la transcripción que ya calcularon los motores A y B.
    compartido = X.OCRUnaVez(N.LectorOCR(forzar_modo="limite_1600"))
    modelo = MotorQwen()
    modelo.precalentar()
    motores = {
        "A": X.ExtractorReglas(compartido),
        "B": X.ExtractorTexto(compartido, modelo),
        "C": X.ExtractorImagen(modelo),
    }

    t0, hechas = time.time(), 0
    for doc, trabajo in falta.items():
        try:
            base = N.rasterizar(N.DIR_PDF / f"{doc}.pdf")
        except Exception as e:
            print(f"  no se pudo rasterizar {doc}: {e}")
            continue

        for nivel, pendientes_motor in trabajo:
            try:
                img = N.degradar(base, nivel, N.semilla(doc, nivel))
                for clave in pendientes_motor:
                    lectura = motores[clave].extraer(img)
                    N.guardar_extraccion(con, doc, nivel, clave, lectura.campos,
                                         lectura.crudo, lectura.segundos,
                                         lectura.json_ok)
                if N.leer_ocr(con, doc, nivel) is None:
                    # La envoltura ya transcribió esta página si corrió A o B;
                    # aquí se reutiliza en lugar de volver a pasar el OCR.
                    N.guardar_ocr(con, doc, nivel, compartido(img), 0.0,
                                  compartido._ocr.modo)
            except Exception as e:
                for clave in pendientes_motor:
                    N.guardar_extraccion(con, doc, nivel, clave, None, None,
                                         None, False, str(e)[:300])
            hechas += 1

        con.commit()
        transcurrido = time.time() - t0
        resta = (total - hechas) * transcurrido / max(hechas, 1)
        print(f"  {hechas}/{total}  ·  faltan ~{resta/3600:.1f} h", end="\r")

    print(f"\nterminado en {(time.time()-t0)/3600:.2f} h")
    return con


def tabla(con):
    """Exactitud por factor y motor, y pérdida respecto de la condición base."""
    registrar_niveles()
    verdad = {d: json.loads(v) for d, v in con.execute(
        "SELECT doc, valores FROM verdad")}

    def exactitud(nivel, motor, docs):
        por_campo = {}
        for campo in N.CAMPOS:
            ok = tot = 0
            for doc in docs:
                real = verdad[doc].get(campo)
                if real in (None, ""):
                    continue
                r = con.execute("SELECT pred, crudo FROM extraccion "
                                "WHERE doc=? AND nivel=? AND brazo=?",
                                (doc, nivel, motor)).fetchone()
                if not r:
                    continue
                pred = json.loads(r[0]) if r[0] else (N.rescatar_json(r[1]) or {})
                tot += 1
                ok += N.exact_match(campo, pred.get(campo), real)
            por_campo[campo] = ok / tot if tot else float("nan")
        return por_campo

    docs = sorted({d for (d,) in con.execute(
        "SELECT DISTINCT doc FROM extraccion WHERE nivel BETWEEN 40 AND 45")})
    if not docs:
        print("todavía no hay resultados del análisis por factor")
        return

    print(f"\n{'='*78}")
    print(f"ANÁLISIS POR FACTOR · {len(docs)} documentos · "
          f"cada factor a intensidad de L{INTENSIDAD}")
    print("=" * 78)

    base = {m: exactitud(0, m, docs) for m in MOTORES}
    por_factor = {m: {f: exactitud(n, m, docs) for f, n in NIVEL_FACTOR.items()}
                  for m in MOTORES}

    def media(d):
        validos = [v for v in d.values() if v == v]
        return sum(validos) / len(validos) if validos else float("nan")

    medias = {m: {f: media(por_factor[m][f]) for f in NIVEL_FACTOR} for m in MOTORES}

    base_media = {m: media(base[m]) for m in MOTORES}

    print(f"\n{'factor':<12}{'intensidad':>26}   " +
          "".join(f"{m:>18}" for m in MOTORES))
    print(f"{'base (L0)':<12}{'sin degradar':>26}   " +
          "".join(f"{base_media[m]:>18.3f}" for m in MOTORES))
    for factor, nivel in NIVEL_FACTOR.items():
        p = N.NIVELES[nivel]
        desc = f"{factor}={p[factor]}"
        print(f"{factor:<12}{desc:>26}   " +
              "".join(f"{medias[m][factor]:>18.3f}" for m in MOTORES))

    print(f"\n{'='*78}")
    print("PÉRDIDA RESPECTO DE LA BASE (puntos porcentuales)")
    print("=" * 78)
    print(f"{'factor':<12}" + "".join(f"{m:>18}" for m in MOTORES))
    orden = sorted(NIVEL_FACTOR, key=lambda f: medias["C"][f])
    for factor in orden:
        print(f"{factor:<12}" +
              "".join(f"{(base_media[m]-medias[m][factor])*100:>18.1f}"
                      for m in MOTORES))

    print("\nDetalle por campo, motor C (imagen):")
    print(f"  {'campo':<22}{'base':>8}" +
          "".join(f"{f:>9}" for f in NIVEL_FACTOR))
    for campo in N.CAMPOS:
        fila = f"  {campo:<22}{base['C'][campo]:>8.3f}"
        for factor in NIVEL_FACTOR:
            fila += f"{por_factor['C'][factor][campo]:>9.3f}"
        print(fila)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--docs", type=int, default=DOCS_POR_DEFECTO,
                    help=f"documentos a procesar (por defecto {DOCS_POR_DEFECTO})")
    ap.add_argument("--solo-tabla", action="store_true",
                    help="no procesa nada; solo muestra el análisis")
    args = ap.parse_args()

    if not N.BD.exists():
        print(f"No existe {N.BD}. Ver README.md", file=sys.stderr)
        return 1

    con = N.abrir_bd(N.BD) if args.solo_tabla else correr(args)
    tabla(con)
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
