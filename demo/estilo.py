"""
Capa de presentación: hoja de estilos y componentes de la interfaz.

Se mantiene aparte de la lógica para que app.py conserve únicamente el flujo de
la demostración. Los colores siguen una escala de confianza de cinco pasos que
va del acuerdo total a la ausencia de lectura.
"""

from __future__ import annotations

import difflib
import html
import re

PALETA = {
    "fondo": "#0d1117",
    "superficie": "#161b22",
    "alta": "#1c2128",
    "borde": "#30363d",
    "texto": "#e6edf3",
    "tenue": "#8b949e",
    "acento": "#2f81f7",
}

# Escala de confianza. El orden importa: va de mayor a menor respaldo.
COLOR = {
    "acuerdo": "#3fb950",
    "mayoria": "#39c5cf",
    "discrepancia": "#d29922",
    "unico": "#d29922",
    "revisar": "#f85149",
    "ausente": "#6e7681",
}
LEYENDA = {
    "acuerdo": "Los tres coinciden",
    "mayoria": "Mayoría de dos",
    "discrepancia": "Sin consenso, resuelto por calibración",
    "unico": "Un solo método leyó el campo",
    "revisar": "Requiere revisión humana",
    "ausente": "Ningún método pudo leer",
}

HOJA = """
<style>
header[data-testid="stHeader"] { background: transparent; height: 0; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1480px; }

.stTabs [data-baseweb="tab-list"] {
    gap: 0; border-bottom: 1px solid #30363d; margin-bottom: 1.6rem;
}
.stTabs [data-baseweb="tab"] {
    height: 42px; padding: 0 20px; background: transparent;
    font-size: 0.93rem; font-weight: 500; color: #8b949e;
}
.stTabs [aria-selected="true"] { color: #e6edf3; }
.stTabs [data-baseweb="tab-highlight"] { background-color: #2f81f7; height: 2px; }

/* Cabecera de producto */
.hu-barra {
    display: flex; align-items: flex-end; justify-content: space-between;
    flex-wrap: wrap; gap: 1rem; padding-bottom: 1.1rem;
    border-bottom: 1px solid #30363d; margin-bottom: 0.4rem;
}
.hu-marca { display: flex; align-items: baseline; gap: 0.7rem; }
.hu-titulo {
    font-size: 1.55rem; font-weight: 650; letter-spacing: -0.02em;
    color: #e6edf3; line-height: 1.1;
}
.hu-sub { font-size: 0.9rem; color: #8b949e; }
.hu-fichas { display: flex; gap: 0.45rem; flex-wrap: wrap; }
.hu-ficha {
    display: inline-flex; align-items: center; gap: 0.4rem;
    padding: 0.28rem 0.66rem; border: 1px solid #30363d; border-radius: 999px;
    background: #161b22; font-size: 0.76rem; color: #8b949e; white-space: nowrap;
}
.hu-ficha b { color: #e6edf3; font-weight: 550; }
.hu-punto {
    width: 7px; height: 7px; border-radius: 50%; background: #3fb950;
    box-shadow: 0 0 0 3px rgba(63,185,80,0.16);
}

/* Indicadores */
.hu-kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.7rem; }
.hu-kpi {
    background: #161b22; border: 1px solid #30363d; border-radius: 10px;
    padding: 0.8rem 0.9rem; border-top: 2px solid var(--c, #30363d);
}
.hu-kpi .n {
    font-size: 1.85rem; font-weight: 650; line-height: 1;
    color: var(--c, #e6edf3); font-variant-numeric: tabular-nums;
}
.hu-kpi .t {
    font-size: 0.73rem; color: #8b949e; margin-top: 0.35rem;
    text-transform: uppercase; letter-spacing: 0.04em;
}

/* Campo extraído */
.hu-campo {
    background: #161b22; border: 1px solid #30363d; border-left: 3px solid var(--c);
    border-radius: 8px; padding: 0.7rem 0.9rem; margin-bottom: 0.5rem;
}
.hu-campo-cab {
    display: flex; align-items: center; justify-content: space-between; gap: 0.6rem;
}
.hu-campo-nom {
    font-size: 0.74rem; font-weight: 600; color: #8b949e;
    text-transform: uppercase; letter-spacing: 0.07em;
}
.hu-insignia {
    display: inline-flex; align-items: center; gap: 0.4rem;
    font-size: 0.73rem; font-weight: 600; color: var(--c);
    font-variant-numeric: tabular-nums; white-space: nowrap;
}
.hu-insignia .p {
    padding: 0.08rem 0.4rem; border-radius: 4px;
    background: color-mix(in srgb, var(--c) 16%, transparent);
}
.hu-valor {
    font-family: "Cascadia Mono", Consolas, ui-monospace, "SF Mono", monospace;
    font-feature-settings: "zero" 1;
    font-size: 1.12rem; color: #e6edf3; margin: 0.32rem 0 0.18rem;
    word-break: break-word; line-height: 1.35;
}
.hu-valor.vacio { color: #6e7681; font-style: italic; }
.hu-nota { font-size: 0.78rem; color: #8b949e; line-height: 1.45; }

/* Lecturas por método */
.hu-lecturas {
    margin-top: 0.55rem; padding-top: 0.5rem; border-top: 1px dashed #30363d;
    display: grid; gap: 0.16rem;
}
.hu-lectura {
    display: grid; grid-template-columns: 112px 1fr; gap: 0.7rem;
    font-family: "Cascadia Mono", Consolas, ui-monospace, "SF Mono", monospace;
    font-feature-settings: "zero" 1;
    font-size: 0.82rem; align-items: baseline;
}
.hu-lectura .m {
    color: #8b949e; font-size: 0.7rem; letter-spacing: 0.01em;
    font-family: "Segoe UI", system-ui, sans-serif; text-align: right;
}
.hu-lectura .v { color: #e6edf3; word-break: break-word; }
.hu-lectura.fuera .v { color: #9aa4ae; }
.hu-lectura.nada .v { color: #6e7681; font-style: italic; }
.hu-dif {
    background: rgba(248,81,73,0.22); color: #ffa198; border-radius: 3px;
    padding: 0 1px; box-shadow: inset 0 -1px 0 rgba(248,81,73,0.75);
}

/* Avisos y leyenda */
.hu-aviso {
    border-radius: 8px; padding: 0.6rem 0.85rem; font-size: 0.85rem;
    border: 1px solid var(--c); background: color-mix(in srgb, var(--c) 10%, transparent);
    color: #e6edf3;
}
.hu-leyenda {
    display: flex; gap: 1rem; flex-wrap: wrap; font-size: 0.74rem;
    color: #8b949e; padding: 0.55rem 0; margin-bottom: 0.2rem;
}
.hu-leyenda span { display: inline-flex; align-items: center; gap: 0.32rem; }
.hu-leyenda i {
    width: 9px; height: 9px; border-radius: 2px; display: inline-block;
}
.hu-metodos {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.5rem;
    margin: 0.1rem 0 0.75rem;
}
.hu-metodo {
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 0.5rem 0.7rem; font-size: 0.74rem; color: #8b949e; line-height: 1.4;
}
.hu-metodo b {
    display: block; color: #e6edf3; font-size: 0.79rem; font-weight: 600;
    margin-bottom: 0.12rem;
}

.hu-pie {
    font-size: 0.78rem; color: #8b949e; line-height: 1.5;
    border-left: 2px solid #30363d; padding-left: 0.7rem; margin: 0.2rem 0 0.9rem;
}
</style>
"""


_COLA = re.compile(r"\s*(Los otros leyeron|El tercero leyó)\b.*$", re.S)


def _e(x) -> str:
    return html.escape(str(x)) if x is not None else ""


def _resaltar(texto: str, referencia: str | None) -> str:
    """Marca los caracteres en que una lectura difiere de la entregada.

    Sin esto, un cero leído como la letra O resulta invisible en pantalla, que es
    precisamente el tipo de error que el sistema existe para detectar.
    """
    if not referencia or not texto:
        return _e(texto)
    piezas = []
    sm = difflib.SequenceMatcher(None, referencia, texto, autojunk=False)
    for tag, _, _, j1, j2 in sm.get_opcodes():
        frag = _e(texto[j1:j2])
        if not frag:
            continue
        piezas.append(frag if tag == "equal" else f'<mark class="hu-dif">{frag}</mark>')
    return "".join(piezas)


def _nota(texto: str, con_lecturas: bool) -> str:
    """Recorta de la nota la enumeración de lecturas cuando ya se muestran debajo."""
    if not con_lecturas:
        return texto
    t = _COLA.sub("", texto).rstrip(" ;,")
    if t.endswith(".") or not t:
        return t or texto
    return t + "."


def cabecera(titulo: str, subtitulo: str, fichas: list[tuple[str, str]]) -> str:
    """Barra superior con el nombre de la herramienta y su estado operativo."""
    f = "".join(
        f'<span class="hu-ficha">{"<i class=hu-punto></i>" if i == 0 else ""}'
        f'{_e(k)} <b>{_e(v)}</b></span>' if v else
        f'<span class="hu-ficha">{"<i class=hu-punto></i>" if i == 0 else ""}{_e(k)}</span>'
        for i, (k, v) in enumerate(fichas))
    return (f'<div class="hu-barra"><div class="hu-marca">'
            f'<span class="hu-titulo">{_e(titulo)}</span>'
            f'<span class="hu-sub">{_e(subtitulo)}</span></div>'
            f'<div class="hu-fichas">{f}</div></div>')


def kpis(items: list[tuple[str, int | str, str]]) -> str:
    c = "".join(f'<div class="hu-kpi" style="--c:{col}"><div class="n">{_e(n)}</div>'
                f'<div class="t">{_e(t)}</div></div>' for t, n, col in items)
    return f'<div class="hu-kpis">{c}</div>'


def leyenda(estados=("acuerdo", "mayoria", "discrepancia", "revisar", "ausente")) -> str:
    s = "".join(f'<span><i style="background:{COLOR[e]}"></i>{_e(LEYENDA[e])}</span>'
                for e in estados)
    return f'<div class="hu-leyenda">{s}</div>'


def metodos(canales: dict, descripciones: dict) -> str:
    """Explica una vez las tres lecturas que después aparecen campo por campo."""
    c = "".join(f'<div class="hu-metodo"><b>{_e(canales[m])}</b>'
                f'{_e(descripciones[m])}</div>' for m in ("A", "B", "C"))
    return f'<div class="hu-metodos">{c}</div>'


def campo(f: dict, etiqueta: str, cortos: dict, marca: str = "") -> str:
    """Tarjeta de un campo extraído, con las tres lecturas si hubo desacuerdo."""
    col = COLOR[f["estado"]]
    valor = f.get("valor")
    v_html = (f'<div class="hu-valor">{_e(valor)}</div>' if valor
              else '<div class="hu-valor vacio">sin lectura</div>')

    lecturas = ""
    if f.get("lecturas") and f.get("patron") != "3/3":
        filas = []
        for m in ("A", "B", "C"):
            leido = f["lecturas"].get(m)
            if not leido:
                filas.append(f'<div class="hu-lectura nada"><span class="m">'
                             f'{_e(cortos[m])}</span><span class="v">vacío</span></div>')
            else:
                dentro = m in f.get("fuente", "")
                v = _e(leido) if dentro else _resaltar(leido, valor)
                filas.append(f'<div class="hu-lectura{"" if dentro else " fuera"}">'
                             f'<span class="m">{_e(cortos[m])}</span>'
                             f'<span class="v">{v}</span></div>')
        lecturas = f'<div class="hu-lecturas">{"".join(filas)}</div>'

    nota = _nota(f["nota"], bool(lecturas))
    return (f'<div class="hu-campo" style="--c:{col}">'
            f'<div class="hu-campo-cab">'
            f'<span class="hu-campo-nom">{_e(etiqueta)}{_e(marca)}</span>'
            f'<span class="hu-insignia"><span class="p">{_e(f["patron"])}</span>'
            f'{f["confianza"]:.0%}</span></div>'
            f'{v_html}<div class="hu-nota">{_e(nota)}</div>{lecturas}</div>')


def aviso(texto: str, color: str) -> str:
    return f'<div class="hu-aviso" style="--c:{color}">{texto}</div>'


def pie(texto: str) -> str:
    return f'<div class="hu-pie">{texto}</div>'
