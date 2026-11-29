"""
Demo Capstone IA — extracción documental local con confianza declarada.

Tres vistas. El explorador reproduce resultados ya medidos sobre la base del
experimento, de forma instantánea. La extracción en vivo procesa una página
nueva en el equipo. La calibración muestra de dónde salen los números.

    streamlit run app.py
"""

from __future__ import annotations

import json
import importlib.util
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image

APP = "Demo Capstone IA"
TITULO = "Demo Capstone IA"
SUBTITULO = "Extracción documental con IA local y confianza declarada"

# Documentos destacados del explorador, elegidos con elegir_documentos.py por lo
# que cada uno permite mostrar. El resto del corpus sigue disponible en la lista.
DESTACADOS = {
    "limpio": "BOE-A-2025-10914",
    "rescate": "BOE-A-2025-10899",
    "quiebre": "BOE-A-2025-11015",
}
ROTULO = {
    "limpio": "Sostiene la degradación",
    "rescate": "La votación corrige un error",
    "quiebre": "Se rompe y lo declara",
}
GUION = {
    "limpio": "Los ocho campos se mantienen mientras la imagen empeora. Baje la "
              "calidad del escaneo y observe que el semáforo no cambia.",
    "rescate": "A cierta resolución uno de los métodos lee mal. Los otros dos "
               "coinciden, el sistema entrega el valor correcto y muestra en qué "
               "se equivocó el tercero.",
    "quiebre": "Al final de la escala la lectura deja de ser fiable. El sistema no "
               "inventa: marca los campos como no confiables y los manda a revisión.",
}
OTRO = "Otro documento del corpus"

# Equivalencia de cada nivel con una situación reconocible, para que la escala
# signifique algo para quien no trabaja en digitalización.
CONDICION = {
    300: "Escaneo de archivo",
    200: "Escaneo estándar",
    170: "Escaneo rápido",
    150: "Copia de una copia",
    135: "Fotocopia gastada",
    120: "Documento por fax",
    105: "Fax degradado",
}

_AQUI = Path(__file__).resolve().parent
_RAIZ = _AQUI
for _c in (_AQUI.parent / "src", _AQUI, _AQUI.parent / "proy", _AQUI.parent):
    if (_c / "nucleo.py").exists():
        sys.path.insert(0, str(_c))
        _RAIZ = _c.parent if _c.name == "src" else _c
        break
sys.path.insert(0, str(_AQUI))

import calibracion as CAL
import estilo as E
import extractores as X
from motor_qwen import FaltaPyTorch, MotorQwen

# En un despliegue en línea no hay memoria de vídeo, de modo que los dos motores
# que usan el modelo no pueden ejecutarse. La aplicación lo detecta por la
# ausencia de PyTorch y sirve las lecturas ya medidas en lugar de fallar.
HAY_MODELO = importlib.util.find_spec("torch") is not None

st.set_page_config(page_title=APP, page_icon="◆", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown(E.HOJA, unsafe_allow_html=True)

ALTO_A4_PULGADAS = 11.69

FIABLES = ("acuerdo", "mayoria")
RESUELTOS = ("discrepancia", "unico")
A_REVISAR = ("revisar", "ausente")


# --------------------------------------------------------------------------- #
# Recursos
# --------------------------------------------------------------------------- #

@st.cache_resource(show_spinner=False)
def nucleo():
    """Importa el núcleo y ancla sus rutas de datos a la carpeta del proyecto.

    El núcleo las define relativas al directorio de trabajo, lo que funciona al
    correr los notebooks desde la raíz pero no al lanzar la demostración desde
    esta carpeta.
    """
    import nucleo as N
    d = _RAIZ / "datos"
    if not d.exists() and (_AQUI / "datos").exists():
        d = _AQUI / "datos"
    N.RAIZ = d
    N.DIR_PDF = d / "pdf"
    N.DIR_XML = d / "xml"
    N.DIR_ESCANEOS = d / "escaneos"
    N.BD = d / "resultados.sqlite"
    return N


@st.cache_resource(show_spinner=False)
def base():
    for c in (_RAIZ / "datos" / "resultados.sqlite",
              _AQUI / "datos" / "resultados.sqlite"):
        if c.exists():
            return sqlite3.connect(str(c), check_same_thread=False)
    return None


@st.cache_resource(show_spinner=False)
def motor_ocr():
    return nucleo().LectorOCR(forzar_modo="limite_1600")


@st.cache_resource(show_spinner=False)
def modelo_generativo():
    """Una sola instancia del modelo, compartida por los motores B y C."""
    return MotorQwen()


@st.cache_resource(show_spinner=False)
def motores():
    """Los tres extractores detrás de la interfaz común de `extractores`."""
    return X.construir(motor_ocr(), modelo_generativo())


# --------------------------------------------------------------------------- #
# Consultas y comparación
# --------------------------------------------------------------------------- #

@st.cache_data(show_spinner=False)
def documentos_completos() -> list[str]:
    con = base()
    if con is None:
        return []
    q = """SELECT doc FROM extraccion WHERE brazo IN ('A','B','C') AND nivel<=6
           GROUP BY doc HAVING COUNT(DISTINCT brazo||'-'||nivel)=21 ORDER BY doc"""
    return [r[0] for r in con.execute(q)]


@st.cache_data(show_spinner=False)
def documentos_con_pagina() -> list[str]:
    """Los documentos cuyo PDF está disponible para rasterizar la página.

    La base trae los resultados de los 300 documentos del experimento, pero el
    repositorio solo publica las páginas de los tres casos destacados. Sin el
    PDF no hay imagen que degradar, de modo que el explorador ofrece únicamente
    los documentos que sí puede dibujar. Con el corpus completo descargado
    (`scripts/descargar_corpus.py`) la lista vuelve a ser la de los 300.
    """
    N = nucleo()
    if N is None:
        return []
    return [d for d in documentos_completos() if (N.DIR_PDF / f"{d}.pdf").exists()]


@st.cache_data(show_spinner=False)
def predicciones(doc: str, nivel: int):
    con = base()
    N = nucleo()
    salida = {}
    for brazo in ("A", "B", "C"):
        r = con.execute("SELECT pred, crudo FROM extraccion "
                        "WHERE doc=? AND nivel=? AND brazo=?",
                        (doc, nivel, brazo)).fetchone()
        if not r:
            salida[brazo] = {}
        else:
            salida[brazo] = json.loads(r[0]) if r[0] else (N.rescatar_json(r[1]) or {})
    v = con.execute("SELECT valores FROM verdad WHERE doc=?", (doc,)).fetchone()
    salida["real"] = json.loads(v[0]) if v else {}
    return salida


@st.cache_data(show_spinner=False)
def imagen_degradada(doc: str, nivel: int):
    import cv2
    N = nucleo()
    pdf = N.DIR_PDF / f"{doc}.pdf"
    if not pdf.exists():
        return None
    img = N.degradar(N.rasterizar(pdf), nivel, N.semilla(doc, nivel))
    esc = 900 / img.shape[0]
    return cv2.resize(img, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA)


def comparar(preds: dict, dpi: float, real: dict | None = None):
    """
    Resuelve los ocho campos a partir de las lecturas de los tres métodos.

    `preds` es {"A": {...}, "B": {...}, "C": {...}}. Si se pasa la verdad de
    referencia, cada campo queda anotado con si el valor entregado era correcto.
    """
    N = nucleo()
    filas = []
    for c in CAL.CAMPOS:
        brutos = {m: (preds.get(m) or {}).get(c) for m in ("A", "B", "C")}
        norm = {}
        for m, v in brutos.items():
            x = N.normalizar(c, v) if v else ""
            norm[m] = (N.sin_espacios(x) if N.CAMPOS[c] == "texto" else x) or None
        r = CAL.resolver(c, norm, dpi)
        bruto = next((brutos[m] for m in ("A", "B", "C")
                      if m in r["fuente"] and brutos[m]), None)
        fila = {**r, "campo": c, "valor": bruto if bruto else r["valor"],
                "lecturas": brutos}
        if real is not None:
            vr = real.get(c)
            fila["verdad"] = vr
            fila["acerto"] = (None if vr in (None, "")
                              else bool(N.exact_match(c, bruto, vr)))
        filas.append(fila)
    return filas


def panel_resultados(filas, mostrar_verdad=False):
    """Indicadores, leyenda y las ocho tarjetas de campo."""
    conteo = {
        "acuerdo": sum(1 for f in filas if f["estado"] == "acuerdo"),
        "mayoria": sum(1 for f in filas if f["estado"] == "mayoria"),
        "resuelto": sum(1 for f in filas if f["estado"] in RESUELTOS),
        "revision": sum(1 for f in filas if f["estado"] in A_REVISAR),
    }
    st.markdown(E.kpis([
        ("Acuerdo total", conteo["acuerdo"], E.COLOR["acuerdo"]),
        ("Mayoría de dos", conteo["mayoria"], E.COLOR["mayoria"]),
        ("Por calibración", conteo["resuelto"], E.COLOR["discrepancia"]),
        ("A revisión", conteo["revision"], E.COLOR["revisar"]),
    ]), unsafe_allow_html=True)

    if mostrar_verdad:
        ok = sum(1 for f in filas if f.get("acerto"))
        fi = [f for f in filas if f["estado"] in FIABLES and f.get("acerto") is not None]
        fi_ok = sum(1 for f in fi if f["acerto"])
        st.markdown(E.pie(
            f"Correctos: <b>{ok}/8</b> &nbsp;·&nbsp; de los entregados con respaldo "
            f"de mayoría, acertaron <b>{fi_ok}/{len(fi)}</b>."), unsafe_allow_html=True)

    st.markdown(E.metodos(CAL.METODOS, CAL.QUE_HACE), unsafe_allow_html=True)
    st.markdown(E.leyenda(), unsafe_allow_html=True)
    for f in filas:
        marca = ""
        if mostrar_verdad and f.get("acerto") is not None:
            marca = "  ✓" if f["acerto"] else "  ✗"
        st.markdown(E.campo(f, CAL.ETIQUETAS[f["campo"]], CAL.METODOS, marca),
                    unsafe_allow_html=True)
        if mostrar_verdad and f.get("verdad") and not f.get("acerto"):
            st.caption(f"Valor verdadero: {f['verdad']}")

    rev = [f for f in filas if f["estado"] in A_REVISAR]
    if rev:
        st.markdown(E.aviso(
            "<b>A revisión humana:</b> "
            + ", ".join(CAL.ETIQUETAS[f["campo"]] for f in rev),
            E.COLOR["revisar"]), unsafe_allow_html=True)


def selector(opciones: list[str], clave: str) -> str:
    """Control segmentado donde esté disponible; si no, botones de opción."""
    if hasattr(st, "segmented_control"):
        v = st.segmented_control("caso", opciones, default=opciones[0], key=clave,
                                 label_visibility="collapsed")
        return v or opciones[0]
    return st.radio("caso", opciones, horizontal=True, key=clave,
                    label_visibility="collapsed")


# --------------------------------------------------------------------------- #
# Interfaz
# --------------------------------------------------------------------------- #

st.markdown(E.cabecera(TITULO, SUBTITULO, [
    ("Procesamiento local", ""),
    ("GPU", "8 GB"),
    ("Modelo", "Qwen2.5-VL 7B · 4 bits"),
    ("Calibrado sobre", "15 029 comparaciones"),
]), unsafe_allow_html=True)

tabs = st.tabs(["Explorador de calidad", "Extracción en vivo",
                "De dónde salen los números"])

# ---------------------------- 1. Explorador -------------------------------- #
with tabs[0]:
    docs = documentos_completos()
    if not docs:
        st.error("No se encontró `datos/resultados.sqlite`. El explorador necesita "
                 "los resultados del experimento.")
    else:
        presentes = [k for k, v in DESTACADOS.items() if v in docs]
        # «Otro documento» solo tiene sentido si hay páginas más allá de las
        # tres destacadas; sin el corpus descargado no habría nada que mostrar.
        otros = [d for d in documentos_con_pagina()
                 if d not in DESTACADOS.values()]
        etiquetas = [ROTULO[k] for k in presentes] + ([OTRO] if otros else [])
        elegida = selector(etiquetas, "caso_explorador")
        papel = next((k for k in presentes if ROTULO[k] == elegida), None)
        if papel is None and not otros:
            papel = presentes[0] if presentes else None

        c1, c2, c3 = st.columns([2.1, 2.4, 1], gap="medium")
        with c1:
            if papel:
                doc = DESTACADOS[papel]
                st.markdown(f"**{doc}**")
            else:
                doc = st.selectbox("Documento", otros, index=0,
                                   label_visibility="collapsed")
        with c2:
            dpi = st.select_slider(
                "Calidad del escaneo", options=CAL.DPI_NIVEL, value=CAL.DPI_NIVEL[0],
                format_func=lambda d: f"{d} DPI", label_visibility="collapsed")
            st.caption(f"{CONDICION[dpi]} · {dpi} DPI")
        with c3:
            ver_verdad = st.toggle("Verificar", value=False,
                                   help="Compara cada valor entregado contra la "
                                        "verdad de referencia y lo marca ✓ o ✗.")

        if papel:
            st.markdown(E.pie(GUION[papel]), unsafe_allow_html=True)

        nivel = CAL.DPI_NIVEL.index(dpi)
        p = predicciones(doc, nivel)
        filas = comparar(p, dpi, p["real"] if ver_verdad else None)

        izq, der = st.columns([1, 1.45], gap="large")
        with izq:
            img = imagen_degradada(doc, nivel)
            if img is not None:
                st.image(Image.fromarray(img[:, :, ::-1]), use_container_width=True)
            else:
                st.markdown(E.aviso(
                    f"No hay página para <code>{doc}</code>: el repositorio "
                    "publica solo los tres casos destacados. Las lecturas de la "
                    "derecha son las medidas en el experimento. Para ver la "
                    "imagen, descargue el corpus con "
                    "<code>scripts/descargar_corpus.py</code>.",
                    E.COLOR["ausente"]), unsafe_allow_html=True)
            bajo = [c for c in CAL.CAMPOS if CAL.QUIEBRE[c] > dpi]
            if bajo:
                st.markdown(E.aviso(
                    f"<b>{len(bajo)} de 8 campos</b> están por debajo de su punto "
                    f"de quiebre medido a esta calidad.", E.COLOR["discrepancia"]),
                    unsafe_allow_html=True)
            else:
                st.markdown(E.aviso(
                    "Los ocho campos están por encima de su punto de quiebre.",
                    E.COLOR["acuerdo"]), unsafe_allow_html=True)
        with der:
            panel_resultados(filas, mostrar_verdad=ver_verdad)

# ---------------------------- 2. En vivo ----------------------------------- #
with tabs[1]:
    if HAY_MODELO:
        st.markdown(E.pie(
            "Procesa una página nueva en este equipo con los tres métodos. El "
            "modelo tarda uno o dos minutos la primera vez; después, unos 30 "
            "segundos por página. Conviene cargarlo antes de empezar."),
            unsafe_allow_html=True)

        cargado = modelo_generativo().listo
        cal1, cal2 = st.columns([1, 4])
        with cal1:
            if st.button("Cargar el modelo", disabled=cargado,
                         use_container_width=True):
                try:
                    with st.spinner("Cargando el modelo en la GPU…"):
                        modelo_generativo().precalentar()
                except FaltaPyTorch as e:
                    st.error(str(e))
                else:
                    st.rerun()
        with cal2:
            st.markdown(E.aviso(
                "Modelo en memoria. La extracción tardará unos 30 segundos."
                if cargado else
                "El modelo aún no está en memoria. La primera extracción "
                "incluirá la carga.",
                E.COLOR["acuerdo"] if cargado else E.COLOR["discrepancia"]),
                unsafe_allow_html=True)
    else:
        st.markdown(E.pie(
            "Esta copia corre en un servidor sin memoria de vídeo, de modo que "
            "los dos motores que usan el modelo no pueden ejecutarse aquí. El "
            "proyecto está pensado para documentos que no deben salir del "
            "equipo donde se procesan: la extracción se ejecuta en local y esta "
            "versión en línea sirve las lecturas ya medidas."),
            unsafe_allow_html=True)
        st.markdown(E.aviso(
            "Suba uno de los tres documentos de muestra que el repositorio "
            "publica en <code>datos/pdf</code> y elija la resolución: se "
            "mostrarán las lecturas reales de los tres motores a esa calidad, "
            "tomadas del experimento.", E.COLOR["mayoria"]),
            unsafe_allow_html=True)

    col_a, col_b = st.columns([1, 1.45], gap="large")
    with col_a:
        archivo = st.file_uploader("Página escaneada",
                                   type=["pdf", "jpg", "jpeg", "png", "tif", "tiff"])
        if HAY_MODELO:
            respaldo = st.checkbox(
                "Usar resultado guardado en vez de procesar", value=False,
                help="Para páginas del experimento. Se indica en pantalla.")
        else:
            respaldo = True
        img_v = None
        dpi_v = 300
        if archivo:
            import cv2
            datos = archivo.read()
            if archivo.name.lower().endswith(".pdf"):
                import pymupdf as fitz
                with fitz.open(stream=datos, filetype="pdf") as d:
                    pix = d[0].get_pixmap(dpi=300)
                    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                        pix.height, pix.width, pix.n)
                img_v = cv2.cvtColor(a[:, :, :3], cv2.COLOR_RGB2BGR)
            else:
                img_v = cv2.imdecode(np.frombuffer(datos, dtype=np.uint8),
                                     cv2.IMREAD_COLOR)
            if img_v is None:
                st.error("No se pudo leer el archivo.")
            else:
                est = round(img_v.shape[0] / ALTO_A4_PULGADAS)
                dpi_v = st.slider("Resolución efectiva (DPI)", 60, 320, int(est), 5)
                st.image(Image.fromarray(img_v[:, :, ::-1]), use_container_width=True)

    with col_b:
        if archivo is None:
            st.markdown(E.aviso("Suba una página para comenzar.", E.PALETA["borde"]),
                        unsafe_allow_html=True)
        elif img_v is not None:
            if st.button("Extraer los ocho campos", type="primary",
                         use_container_width=True):
                N = nucleo()
                filas, tiempo = None, 0.0
                if respaldo:
                    nombre = Path(archivo.name).stem
                    cand = [d for d in documentos_completos()
                            if nombre in d or d in nombre]
                    if not cand:
                        st.error("No hay resultado guardado para esta página.")
                    else:
                        p = predicciones(cand[0], CAL.indice_nivel(dpi_v))
                        filas = comparar(p, dpi_v)
                        st.markdown(E.aviso(
                            "Mostrando un <b>resultado guardado</b>, no procesado ahora.",
                            E.COLOR["discrepancia"]), unsafe_allow_html=True)
                else:
                    try:
                        with st.status("Procesando en este equipo…",
                                       expanded=True) as estado:
                            t0 = time.time()
                            lecturas = {}
                            for clave, motor in motores().items():
                                st.write(f"{motor.nombre}…")
                                lecturas[clave] = motor.extraer(img_v)
                            tiempo = time.time() - t0
                            estado.update(label=f"Listo en {tiempo:.0f} s",
                                          state="complete", expanded=False)
                    except FaltaPyTorch as e:
                        st.error(str(e))
                    else:
                        filas = comparar({k: l.campos for k, l in lecturas.items()},
                                         dpi_v)
                        rescatados = [motores()[k].nombre
                                      for k, l in lecturas.items() if not l.json_ok]
                        if rescatados:
                            st.markdown(E.aviso(
                                "Salida truncada en " + ", ".join(rescatados)
                                + "; los campos se recuperaron sin repetir la "
                                  "inferencia.", E.COLOR["discrepancia"]),
                                unsafe_allow_html=True)

                if filas:
                    if tiempo:
                        st.markdown(E.pie(
                            f"Procesado localmente en <b>{tiempo:.0f} segundos</b>. "
                            "Ningún dato salió de este equipo."), unsafe_allow_html=True)
                    panel_resultados(filas)

# ---------------------------- 3. Calibración ------------------------------- #
with tabs[2]:
    st.subheader("Exactitud medida por campo y resolución")
    st.markdown(E.pie(
        "Coincidencia exacta observada sobre 300 documentos degradados en siete "
        "niveles: 2 100 páginas por método, 6 300 inferencias. No son estimaciones."),
        unsafe_allow_html=True)
    etiqueta = selector(list(CAL.METODOS.values()), "metodo_calibracion")
    clave = next(k for k, v in CAL.METODOS.items() if v == etiqueta)
    t = pd.DataFrame(CAL.EXACTITUD[clave],
                     index=[f"{d} DPI" for d in CAL.DPI_NIVEL]).T
    t.index = [CAL.ETIQUETAS[c] for c in t.index]
    st.dataframe(t.style.format("{:.3f}")
                 .background_gradient(cmap="RdYlGn", vmin=0, vmax=1),
                 use_container_width=True)

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.subheader("Punto de quiebre por campo")
        st.markdown(E.pie(
            "Resolución a la que el método de reglas cae por debajo de 0.5. Factor "
            "de 1.54 entre el campo más frágil y el más robusto, sobre la misma "
            "imagen: la fragilidad depende del campo, no solo de la calidad."),
            unsafe_allow_html=True)
        q = pd.DataFrame({"Campo": [CAL.ETIQUETAS[c] for c in CAL.QUIEBRE],
                          "DPI": list(CAL.QUIEBRE.values())}).sort_values("DPI")
        st.bar_chart(q.set_index("Campo"), horizontal=True, height=300,
                     color=E.PALETA["acento"])
    with c2:
        st.subheader("Acierto de la votación por nivel")
        st.markdown(E.pie(
            "Cuando los tres coinciden el acierto es total en todo el rango. La "
            "mayoría de dos se mantiene por encima del 90 % salvo en los extremos, "
            "donde las discrepancias son raras y atípicas."), unsafe_allow_html=True)
        st.line_chart(pd.DataFrame({"Los tres coinciden": CAL.ACIERTO_3DE3,
                                    "Mayoría de dos": CAL.ACIERTO_2DE3},
                                   index=CAL.DPI_NIVEL), height=300)

    st.subheader("Votación entre los tres métodos")
    v = pd.DataFrame({
        "Cobertura": [CAL.COBERTURA["3/3"], CAL.COBERTURA["2/3"], CAL.COBERTURA["0/3"]],
        "Acierto": [CAL.ACIERTO_GLOBAL["3/3"], CAL.ACIERTO_GLOBAL["2/3"], float("nan")],
    }, index=["Los tres coinciden", "Mayoría de dos", "Sin consenso"])
    st.dataframe(v.style.format({"Cobertura": "{:.1%}", "Acierto": "{:.1%}"},
                                na_rep="—"), use_container_width=True)
    st.markdown(E.pie(
        "Sobre 15 029 comparaciones campo a campo. Cuando no hay consenso el sistema "
        "no vota: resuelve con la tabla de exactitud o manda a revisión humana."),
        unsafe_allow_html=True)

    st.subheader("Validación sobre escaneos reales")
    st.markdown(E.pie(
        "50 páginas impresas y escaneadas de verdad, a unos 188 DPI efectivos. El "
        "orden entre métodos se conserva en los ocho campos, y en varios las "
        "magnitudes coinciden con las de la degradación sintética a 200 DPI. Es la "
        "prueba de que la escalera simulada predice el comportamiento real."),
        unsafe_allow_html=True)
    cr = pd.DataFrame(CAL.CORPUS_REAL).T
    cr.index = [CAL.ETIQUETAS[c] for c in cr.index]
    cr.columns = [CAL.METODOS[c] for c in cr.columns]
    st.dataframe(cr.style.format("{:.2f}")
                 .background_gradient(cmap="RdYlGn", vmin=0, vmax=1),
                 use_container_width=True)
