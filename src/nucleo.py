"""
Núcleo del proyecto: extracción de campos sobre documentos degradados.

Contiene la configuración congelada del experimento, el generador de degradación,
la normalización canónica por tipo de campo, el lector OCR con control de
resolución, el brazo A y la capa de persistencia con reanudación.

Las predicciones se almacenan en crudo. Las métricas se calculan en el análisis,
de modo que un cambio en la normalización no obliga a repetir ninguna inferencia.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
import unicodedata
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from urllib.parse import urljoin

import cv2
import numpy as np
import pymupdf as fitz
import requests
from rapidfuzz.distance import Levenshtein

# --------------------------------------------------------------------------- #
# Configuración congelada
# --------------------------------------------------------------------------- #

RAIZ = Path("datos")
DIR_PDF = RAIZ / "pdf"
DIR_XML = RAIZ / "xml"
DIR_ESCANEOS = RAIZ / "escaneos"
BD = RAIZ / "resultados.sqlite"

BASE_BOE = "https://www.boe.es"
SEED = 42
DPI_BASE = 300

NIVELES = {
    0: dict(dpi=300, jpeg=95, skew=0.0, ruido=0,  blur=0, sombra=0.00),
    1: dict(dpi=200, jpeg=75, skew=1.0, ruido=8,  blur=3, sombra=0.10),
    2: dict(dpi=170, jpeg=60, skew=1.8, ruido=14, blur=3, sombra=0.18),
    3: dict(dpi=150, jpeg=50, skew=2.5, ruido=18, blur=5, sombra=0.24),
    4: dict(dpi=135, jpeg=42, skew=3.0, ruido=22, blur=5, sombra=0.28),
    5: dict(dpi=120, jpeg=35, skew=3.5, ruido=26, blur=5, sombra=0.32),
    6: dict(dpi=105, jpeg=30, skew=4.0, ruido=30, blur=7, sombra=0.36),
}

NIVEL_ESCANEO = 99  # reservado para el corpus B

CAMPOS = {
    "identificador":      "id",
    "numero_disposicion": "numero",
    "fecha_publicacion":  "fecha",
    "diario_numero":      "numero",
    "pagina_inicial":     "numero",
    "departamento":       "texto",
    "titulo":             "texto",
    "numero_oficial":     "codigo",
}

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio",
         "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


# --------------------------------------------------------------------------- #
# Normalización canónica por tipo de campo
# --------------------------------------------------------------------------- #

def _sin_tildes(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c))


def norm_texto(valor) -> str:
    """Minúsculas, sin tildes, solo alfanuméricos separados por un espacio."""
    if valor is None:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", _sin_tildes(valor).lower()).strip()


def norm_id(valor) -> str:
    """Identificadores: mayúsculas, se conservan los guiones."""
    if valor is None:
        return ""
    s = _sin_tildes(valor).upper()
    return re.sub(r"[^A-Z0-9\-]+", "", s)


def norm_numero(valor) -> str:
    """Numéricos: solo dígitos, sin separadores ni ceros a la izquierda."""
    if valor is None:
        return ""
    d = re.sub(r"\D+", "", str(valor))
    return str(int(d)) if d else ""


def norm_codigo(valor) -> str:
    """Códigos tipo HAC/563/2025: mayúsculas, se conservan las barras."""
    if valor is None:
        return ""
    s = _sin_tildes(valor).upper()
    return re.sub(r"[^A-Z0-9/]+", "", s)


def norm_fecha(valor) -> str:
    """Fechas a ISO. Acepta AAAAMMDD, d/m/aaaa y '2 de junio de 2025'."""
    if valor is None:
        return ""
    s = _sin_tildes(valor).lower().strip()

    m = re.search(r"\b(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(\d{4})\b", s)
    if m and m.group(2) in MESES:
        return f"{int(m.group(3)):04d}-{MESES.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}"

    m = re.search(r"\b(\d{1,2})\s*[/-]\s*(\d{1,2})\s*[/-]\s*(\d{4})\b", s)
    if m:
        return f"{int(m.group(3)):04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"

    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", re.sub(r"\D", "", s))
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    return ""


NORMALIZADORES = {
    "id": norm_id,
    "numero": norm_numero,
    "fecha": norm_fecha,
    "texto": norm_texto,
    "codigo": norm_codigo,
}


def normalizar(campo: str, valor) -> str:
    return NORMALIZADORES[CAMPOS[campo]](valor)


def sin_espacios(s: str) -> str:
    """Forma canónica para comparar texto libre.

    El motor de OCR omite espacios de forma irregular: la misma página produce
    «CONSEJO GENERAL DELPODER JUDICIAL» y «CONSEJOGENERALDELPODERJUDICIAL». Son
    lecturas correctas del mismo nombre, y contarlas como fallo mediría la
    segmentación del motor en lugar de la robustez del método. La comparación de
    campos de texto se hace por tanto sin espacios, en ambos lados por igual."""
    return re.sub(r"\s+", "", s)


# --------------------------------------------------------------------------- #
# Métricas (se calculan en el análisis, nunca en la corrida)
# --------------------------------------------------------------------------- #

def exact_match(campo: str, pred, real) -> float:
    p, r = normalizar(campo, pred), normalizar(campo, real)
    if CAMPOS[campo] == "texto":
        p, r = sin_espacios(p), sin_espacios(r)
    return float(bool(r) and p == r)


def recall_tokens(campo: str, pred, real) -> float:
    """Fracción de las palabras del valor verdadero presentes en la predicción."""
    p, r = normalizar(campo, pred), normalizar(campo, real)
    toks = [t for t in r.split() if len(t) > 2]
    if not toks:
        return float("nan")
    hallados = sum(1 for t in toks if t in p)
    return hallados / len(toks)


def distancia_norm(campo: str, pred, real) -> float:
    """Distancia de edición normalizada por la longitud del valor verdadero."""
    p, r = normalizar(campo, pred), normalizar(campo, real)
    if not r:
        return float("nan")
    return Levenshtein.distance(p, r) / len(r)


def abstencion_ok(pred, real) -> float:
    """Acierta si el método calla cuando el campo no existe, y habla cuando existe."""
    dio = pred not in (None, "", "null", "None")
    hay = real not in (None, "", "null", "None")
    return float(dio == hay)


def abstencion_partida(pred, real) -> dict:
    """
    Abstención separada en sus dos caras.

    Agregarlas en una sola cifra la vuelve ilegible: como el campo falta en el
    84 % de los documentos, un método que callara siempre obtendría 0.84 sin
    leer nada, y la cifra sube al degradar precisamente porque el método deja de
    encontrar. Se reportan por separado: `calla_bien` solo sobre los documentos
    sin el campo, `produce_bien` solo sobre los que sí lo tienen.
    """
    dio = pred not in (None, "", "null", "None")
    hay = real not in (None, "", "null", "None")
    if hay:
        return {"produce_bien": float(dio)}
    return {"calla_bien": float(not dio)}


# --------------------------------------------------------------------------- #
# Corpus: descarga y verdad de referencia
# --------------------------------------------------------------------------- #

def _sesion() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": "proyecto-capstone-galileo/1.0"})
    return s


def _url_de(v) -> str:
    if isinstance(v, dict):
        return v.get("texto") or v.get("#text") or ""
    return v or ""


def _abs_url(u: str) -> str:
    return u if u.startswith("http") else urljoin(BASE_BOE, u)


def _recolectar(nodo, acc):
    if isinstance(nodo, dict):
        if "identificador" in nodo and "url_pdf" in nodo:
            acc.append(nodo)
        else:
            for v in nodo.values():
                _recolectar(v, acc)
    elif isinstance(nodo, list):
        for v in nodo:
            _recolectar(v, acc)
    return acc


def descargar_corpus(fechas, objetivo=200, verbose=True):
    """Descarga disposiciones BOE-A- (PDF + XML). Reanuda: no repite lo que ya existe."""
    DIR_PDF.mkdir(parents=True, exist_ok=True)
    DIR_XML.mkdir(parents=True, exist_ok=True)
    s = _sesion()

    ya = sorted(p.stem for p in DIR_PDF.glob("BOE-A-*.pdf")
                if (DIR_XML / f"{p.stem}.xml").exists())
    if len(ya) >= objetivo:
        if verbose:
            print(f"corpus completo en disco: {len(ya)} documentos")
        return ya[:objetivo]

    items = []
    for f in fechas:
        r = s.get(f"{BASE_BOE}/datosabiertos/api/boe/sumario/{f}",
                  headers={"Accept": "application/json"}, timeout=30)
        if r.status_code == 200:
            items += _recolectar(r.json(), [])
        elif verbose:
            print(f"  sumario {f}: HTTP {r.status_code}")
        time.sleep(1)

    vistos, cola = set(ya), []
    for it in items:
        ident = it["identificador"]
        if ident.startswith("BOE-A-") and ident not in vistos:
            vistos.add(ident)
            cola.append(it)

    descargados = list(ya)
    for it in cola:
        if len(descargados) >= objetivo:
            break
        ident = it["identificador"]
        p_pdf, p_xml = DIR_PDF / f"{ident}.pdf", DIR_XML / f"{ident}.xml"
        try:
            if not p_pdf.exists():
                p_pdf.write_bytes(s.get(_abs_url(_url_de(it.get("url_pdf"))), timeout=60).content)
            if not p_xml.exists():
                u = _url_de(it.get("url_xml")) or f"/diario_boe/xml.php?id={ident}"
                p_xml.write_bytes(s.get(_abs_url(u), timeout=60).content)
            descargados.append(ident)
            time.sleep(0.4)
        except Exception as e:
            if verbose:
                print(f"  fallo {ident}: {e}")
        if verbose and len(descargados) % 25 == 0:
            print(f"  {len(descargados)}/{objetivo}", end="\r")

    if verbose:
        print(f"corpus: {len(descargados)} documentos")
    return descargados[:objetivo]


def verdad_de_referencia(ident: str) -> dict:
    """Valores verdaderos de los 8 campos, derivados de los metadatos oficiales."""
    raiz = ET.parse(DIR_XML / f"{ident}.xml").getroot()
    md_nodo = raiz.find(".//metadatos")
    md = {h.tag: (h.text or "").strip() for h in md_nodo} if md_nodo is not None else {}

    v = {c: md.get(c) or None for c in CAMPOS}
    if md.get("identificador"):
        partes = md["identificador"].rsplit("-", 1)
        v["numero_disposicion"] = partes[-1] if len(partes) == 2 else None
    return v


def seleccionar_corpus_b(verdades: dict, n=50, prop_codigo=0.2) -> list[str]:
    """
    Elige las páginas que irán a imprimirse y escanearse.

    La selección se estratifica por dos criterios. Primero por presencia de
    `numero_oficial`: si todas las páginas elegidas carecieran de él, la abstención
    no podría medirse sobre escaneos reales, que es donde más importa. Segundo por
    organismo, repartiendo en turnos para no concentrar la muestra en un ministerio.
    """
    con_cod = [d for d, v in verdades.items() if v.get("numero_oficial")]
    sin_cod = [d for d, v in verdades.items() if not v.get("numero_oficial")]

    def por_organismo(candidatos, cuantos):
        grupos: dict[str, list[str]] = {}
        for d in sorted(candidatos):
            grupos.setdefault(norm_texto(verdades[d].get("departamento")) or "sin", []).append(d)
        rng = np.random.default_rng(SEED)
        for g in grupos.values():
            rng.shuffle(g)
        elegidos, turno = [], 0
        while len(elegidos) < cuantos and any(grupos.values()):
            for clave in sorted(grupos):
                if len(grupos[clave]) > turno:
                    elegidos.append(grupos[clave][turno])
                    if len(elegidos) >= cuantos:
                        break
            turno += 1
        return elegidos

    objetivo_cod = min(len(con_cod), round(n * prop_codigo))
    sel = por_organismo(con_cod, objetivo_cod)
    sel += por_organismo(sin_cod, n - len(sel))
    return sel[:n]


def preparar_impresion(seleccion: list[str], salida="corpus_b_para_imprimir.pdf",
                       manifiesto="corpus_b_manifiesto.csv"):
    """
    Genera el PDF a imprimir y el manifiesto que lo descifra.

    Cada hoja lleva un correlativo discreto en el margen inferior. El sello NO
    incluye el identificador del documento: imprimirlo haría que el campo más
    frágil del experimento apareciera dos veces en la página y contaminaría su
    medición. La correspondencia entre correlativo y documento vive solo en el
    manifiesto.
    """
    out = fitz.open()
    filas = []
    for i, ident in enumerate(seleccion, 1):
        codigo = f"C-{i:02d}"
        with fitz.open(DIR_PDF / f"{ident}.pdf") as src:
            out.insert_pdf(src, from_page=0, to_page=0)
        pagina = out[-1]
        r = pagina.rect
        pagina.insert_text((r.width - 90, r.height - 22), codigo,
                           fontsize=7, color=(0.45, 0.45, 0.45))
        filas.append({"codigo": codigo, "documento": ident})
    out.save(salida)
    out.close()

    with open(manifiesto, "w", encoding="utf-8") as fh:
        fh.write("codigo,documento\n")
        for f in filas:
            fh.write(f"{f['codigo']},{f['documento']}\n")
    return salida, manifiesto, filas


def texto_nativo(pdf_path, pagina=0) -> str:
    """Capa de texto del PDF en orden geométrico de lectura."""
    with fitz.open(pdf_path) as doc:
        p = doc[pagina]
        alto = p.rect.height
        palabras = [w for w in p.get_text("words") if w[4].strip()]
    palabras.sort(key=lambda w: (round(w[1] / max(alto * 0.012, 1)), w[0]))
    return " ".join(w[4] for w in palabras)


# --------------------------------------------------------------------------- #
# Degradación
# --------------------------------------------------------------------------- #

def rasterizar(pdf_path, pagina=0, dpi=DPI_BASE) -> np.ndarray:
    with fitz.open(pdf_path) as doc:
        pix = doc[pagina].get_pixmap(dpi=dpi)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    return cv2.cvtColor(img[:, :, :3], cv2.COLOR_RGB2BGR)


def semilla(ident: str, nivel: int) -> np.random.Generator:
    """
    Semilla determinista por (documento, nivel).

    Se usa crc32 y no hash(): el hash de cadenas de Python se aleatoriza en cada
    proceso, lo que haría irreproducible una corrida reanudada.
    """
    return np.random.default_rng(SEED + nivel * 100_003 + zlib.crc32(ident.encode()) % 100_000)


def degradar(img: np.ndarray, nivel: int, rng: np.random.Generator) -> np.ndarray:
    p = NIVELES[nivel]
    out = img

    if p["skew"]:
        ang = rng.uniform(-p["skew"], p["skew"])
        h, w = out.shape[:2]
        M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        out = cv2.warpAffine(out, M, (w, h), borderValue=(255, 255, 255),
                             flags=cv2.INTER_LINEAR)

    if p["dpi"] != DPI_BASE:
        f = p["dpi"] / DPI_BASE
        out = cv2.resize(out, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)

    if p["blur"]:
        out = cv2.GaussianBlur(out, (p["blur"], p["blur"]), 0)

    if p["sombra"]:
        h, w = out.shape[:2]
        grad = np.linspace(1 - p["sombra"], 1.0, w, dtype=np.float32)
        out = np.clip(out.astype(np.float32) * grad[None, :, None], 0, 255).astype(np.uint8)

    if p["ruido"]:
        n = rng.normal(0, p["ruido"], out.shape).astype(np.float32)
        out = np.clip(out.astype(np.float32) + n, 0, 255).astype(np.uint8)

    _, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, p["jpeg"]])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


# --------------------------------------------------------------------------- #
# Lector OCR y elección empírica de la estrategia de lectura
# --------------------------------------------------------------------------- #

class LectorOCR:
    """
    Envuelve RapidOCR y elige la estrategia de lectura midiéndola, no suponiéndola.

    Sobre una página completa el detector pierde texto que sí recupera al leer la
    página por partes. No se asume la causa: se comparan varias estrategias contra
    la capa de texto del propio PDF, que es verdad conocida, y se adopta la que más
    recupera sin inflar la salida con duplicados.

    La comparación usa recall de palabras y no número de caracteres: el solape entre
    teselas duplica texto, y contar caracteres premiaría ese defecto en lugar de
    penalizarlo.

    El modo efectivo queda expuesto en `self.modo`.
    """

    MODOS = ("defecto", "limite_1600", "limite_2400", "mosaico_4x1", "mosaico_3x2")

    def __init__(self, forzar_modo=None):
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError:
            from rapidocr import RapidOCR
        self._RapidOCR = RapidOCR
        self.base = RapidOCR()
        self.modo = forzar_modo
        self.motores = {"defecto": self.base}

        for nombre, lado in (("limite_1600", 1600), ("limite_2400", 2400)):
            self.motores[nombre] = self._motor_con_limite(RapidOCR, lado)

    @staticmethod
    def _motor_con_limite(RapidOCR, lado):
        """
        Construye un motor con el lado mayor acotado.

        `update_det_params` del paquete exige que `det_model_path` venga en los
        argumentos o lanza KeyError, de modo que pasarlo en None es obligatorio
        para que el resto de parámetros del detector lleguen a aplicarse.
        """
        try:
            return RapidOCR(det_limit_side_len=lado, det_limit_type="max",
                            det_model_path=None)
        except Exception:
            return None

    # ---------------------------- estrategias ----------------------------- #

    @staticmethod
    def _ordenar(cajas, alto_px):
        cajas.sort(key=lambda t: (round(t[0] / max(alto_px * 0.012, 1)), t[1]))
        return " ".join(c[2] for c in cajas)

    @classmethod
    def _plano(cls, motor, img):
        res, _ = motor(img)
        if not res:
            return ""
        cajas = []
        for box, txt, _s in res:
            ys = [p[1] for p in box]
            xs = [p[0] for p in box]
            cajas.append((min(ys), min(xs), txt))
        return cls._ordenar(cajas, img.shape[0])

    @classmethod
    def _mosaico(cls, motor, img, filas=4, cols=1, solape=0.10):
        """
        Lectura por teselas con propiedad por centro.

        Cada tesela se recorta con margen para no partir las palabras del borde,
        pero solo conserva las detecciones cuyo centro cae en su región propia.
        Así cada zona de la página pertenece a una sola tesela y el solape deja de
        duplicar texto.

        Con `cols=1` las teselas abarcan todo el ancho, de modo que ninguna línea
        se corta; es el modo preferible en documentos de columna única.
        """
        H, W = img.shape[:2]
        dh, dw = H / filas, W / cols
        oh, ow = int(dh * solape), int(dw * solape)
        cajas = []

        for i in range(filas):
            for j in range(cols):
                cy0, cy1 = i * dh, (i + 1) * dh
                cx0, cx1 = j * dw, (j + 1) * dw
                y0, y1 = max(0, int(cy0) - oh), min(H, int(cy1) + oh)
                x0, x1 = max(0, int(cx0) - ow), min(W, int(cx1) + ow)

                res, _ = motor(img[y0:y1, x0:x1])
                if not res:
                    continue
                for box, txt, _s in res:
                    ys = [p[1] + y0 for p in box]
                    xs = [p[0] + x0 for p in box]
                    centro_y = sum(ys) / len(ys)
                    centro_x = sum(xs) / len(xs)
                    if not (cy0 <= centro_y < cy1 and cx0 <= centro_x < cx1):
                        continue
                    cajas.append((min(ys), min(xs), txt))

        return cls._ordenar(cajas, H)

    def _leer(self, modo, img):
        if modo.startswith("mosaico"):
            filas, cols = (int(x) for x in modo.split("_")[1].split("x"))
            return self._mosaico(self.base, img, filas=filas, cols=cols)
        motor = self.motores.get(modo)
        if motor is None:
            return ""
        return self._plano(motor, img)

    # ---------------------------- verificación ---------------------------- #

    def verificar(self, img: np.ndarray, texto_ref: str, verbose=True) -> dict:
        """
        Mide cada estrategia contra la capa de texto del PDF y adopta la mejor.

        `recall` es la fracción de palabras de la referencia que la estrategia
        recupera. `inflacion` es el cociente entre la longitud leída y la de la
        referencia: por encima de 1.2 indica texto duplicado por el solape.
        Se elige el mayor recall entre las estrategias sin inflación; si todas
        inflan, se elige el mayor recall y se avisa.
        """
        ref = norm_texto(texto_ref)
        ref_toks = [t for t in ref.split() if len(t) > 2]
        base_ref = set(ref_toks)

        medidas = {}
        for modo in self.MODOS:
            t0 = time.time()
            leido = norm_texto(self._leer(modo, img))
            toks = set(t for t in leido.split() if len(t) > 2)
            medidas[modo] = {
                "recall": round(len(base_ref & toks) / max(len(base_ref), 1), 3),
                "inflacion": round(len(leido) / max(len(ref), 1), 2),
                "seg": round(time.time() - t0, 1),
            }

        if self.modo is None:
            limpios = {k: v for k, v in medidas.items() if v["inflacion"] <= 1.2}
            pool = limpios or medidas
            self.modo = max(pool, key=lambda k: pool[k]["recall"])

        if verbose:
            print(f"referencia: {len(base_ref)} palabras únicas, {len(ref)} caracteres\n")
            print(f"{'estrategia':<14}{'recall':>8}{'inflacion':>11}{'seg':>7}")
            for k, v in medidas.items():
                print(f"{k:<14}{v['recall']:>8}{v['inflacion']:>11}{v['seg']:>7}")
            print(f"\nmodo adoptado: {self.modo}")
            if medidas[self.modo]["inflacion"] > 1.2:
                print("aviso: la estrategia elegida infla la salida; hay duplicados residuales")

        return medidas

    def __call__(self, img: np.ndarray) -> str:
        return self._leer(self.modo or "defecto", img)


# --------------------------------------------------------------------------- #
# Brazo A: reglas y expresiones regulares
# --------------------------------------------------------------------------- #

# El motor de OCR omite espacios de forma irregular dentro de una misma página
# («Lunes2dejuniode2025», «CONSEJOGENERALDELPODERJUDICIAL»). Los patrones usan
# por tanto \s* y no \s+: exigir el espacio mediría la segmentación del motor en
# lugar de la presencia del dato.

_TIPOS = (r"Resoluci[óo]n|Orden|Real\s*Decreto(?:\s*Legislativo|\s*Ley)?|Anuncio|"
          r"Acuerdo|Circular|Instrucci[óo]n|Ley(?:\s*Org[áa]nica)?|Extracto|"
          r"Correcci[óo]n|Decreto|Edicto|Convenio|Protocolo")

_RE_ID = re.compile(r"BOE\s*[-–]?\s*A\s*[-–]?\s*(\d{4})\s*[-–]?\s*(\d{1,6})", re.I)
_RE_NUM_DIARIO = re.compile(r"N[úu]m\.?\s*(\d{1,4})", re.I)
_RE_PAGINA = re.compile(r"P[áa]g\.?\s*(\d{1,6})", re.I)
_RE_FECHA = re.compile(r"(\d{1,2})\s*de\s*([a-záéíóú]+?)\s*de\s*(\d{4})", re.I)
_RE_FECHA_CAB = re.compile(r"N[úu]m\.?\s*\d{1,4}\D{0,20}?(\d{1,2})\s*de\s*"
                           r"([a-záéíóú]+?)\s*de\s*(\d{4})", re.I)
_RE_DISPOSICION = re.compile(r"(?<!\d)(\d{3,6})\s{0,3}((?:" + _TIPOS + r").{20,450}?\.)(?=\s|$)",
                             re.I | re.S)
_RE_CODIGO = re.compile(r"^(?:" + _TIPOS + r")\s*([A-Z]{2,5}/\d{1,5}/\d{4}|\d{1,5}/\d{4})", re.I)

# Los conectores de una sola letra («Y», «E») deben poder ir dentro de la corrida:
# exigir dos letras en cada palabra la parte en «MINISTERIO … ECOLOGICA» + «RETO
# DEMOGRAFICO», y lo hace solo cuando el OCR separa bien las palabras.
_RE_CAPS = re.compile(r"[A-ZÁÉÍÓÚÑ]{3,}(?:[,\.]?\s{0,2}(?:[A-ZÁÉÍÓÚÑ]{2,}|[YEO]))*")

_CABEZAS = ("MINISTERIO", "MINISTERIOS", "CONSEJO", "COMUNIDAD", "COMUNIDADES", "BANCO",
            "TRIBUNAL", "JUZGADO", "JUZGADOS", "UNIVERSIDAD", "UNIVERSIDADES", "AGENCIA",
            "COMISION", "JEFATURA", "CORTES", "ADMINISTRACION", "AUTORIDAD", "INSTITUTO",
            "SECRETARIA", "DIRECCION", "CONFEDERACION", "AYUNTAMIENTO", "DIPUTACION",
            "PRESIDENCIA", "FISCALIA", "CONSEJERIA", "JUNTA", "GOBIERNO", "MUTUA",
            "FEDERACION", "CAMARA", "COLEGIO", "FUNDACION", "SOCIEDAD", "CONSORCIO")

# El numeral romano de la sección es opcional en los patrones: el OCR lo lee como
# eles minúsculas o unos («Sec.ll.A.»), de modo que exigirlo deja pasar el
# encabezado de sección, que acaba pegado al nombre del organismo.
_NUM_SEC = r"(?:[IVXL1l|]{1,5}\s*\.?\s*)?"

_PLANTILLA = tuple(re.compile(p, re.I) for p in (
    r"BOLET[IÍ]N\s*OFICIAL\s*DEL\s*ESTADO",
    _NUM_SEC + r"DISPOSICIONES\s*GENERALES",
    _NUM_SEC + r"OTRAS\s*DISPOSICIONES",
    _NUM_SEC + r"AUTORIDADES\s*Y\s*PERSONAL",
    _NUM_SEC + r"ADMINISTRACI[OÓ]N\s*DE\s*JUSTICIA",
    _NUM_SEC + r"ANUNCIOS\s*PARTICULARES",
    _NUM_SEC + r"OTROS\s*ANUNCIOS\s*OFICIALES",
    _NUM_SEC + r"NOMBRAMIENTOS,?\s*SITUACIONES\s*E\s*INCIDENCIAS",
    _NUM_SEC + r"OPOSICIONES\s*Y\s*CONCURSOS",
    r"VERIFICABLE\s*EN", r"[IÍ]NDICE", r"SUPLEMENTO"))

CABECERA_CHARS = 170


def _departamento(texto: str, numero: str | None) -> str | None:
    """
    Nombre del organismo: la última línea en mayúsculas antes del número de la
    disposición.

    El organismo encabeza el bloque de la disposición, de modo que el número que
    la abre es un ancla más fiable que la posición absoluta o la longitud de la
    corrida: el cuerpo contiene fórmulas en mayúsculas más largas que el propio
    encabezado («LA PRESIDENTA DE LA COMUNIDAD AUTÓNOMA DE…»).
    """
    region = texto[:CABECERA_CHARS * 3]
    if numero:
        m = re.search(r"(?<!\d)" + re.escape(numero) + r"(?!\d)", texto[20:])
        if m:
            region = texto[20:20 + m.start()]

    for patron in _PLANTILLA:
        region = patron.sub(" | ", region)

    candidatos = []
    for m in _RE_CAPS.finditer(region):
        cand = re.sub(r"\s+", " ", m.group(0)).strip(" ,.")
        cand = re.sub(r"\s+(?:[YEO])$", "", cand)
        if len(sin_espacios(cand)) < 9:
            continue
        candidatos.append(cand)

    if not candidatos:
        return None

    cabeza = [c for c in candidatos
              if sin_espacios(_sin_tildes(c).upper()).startswith(_CABEZAS)]
    if cabeza:
        return max(cabeza, key=lambda c: len(sin_espacios(c)))
    return candidatos[-1]


def extraer_brazo_a(texto: str) -> dict:
    """
    Extracción por reglas sobre el texto del OCR.

    Devuelve None en los campos que las reglas no localizan: el brazo A omite,
    nunca inventa. `numero_oficial` se busca solo dentro del título extraído,
    porque el cuerpo de las disposiciones cita otras normas con la misma forma y
    tomarlas produciría falsos positivos que falsearían la tasa de abstención.
    """
    v = {c: None for c in CAMPOS}

    m = _RE_ID.search(texto)
    if m:
        v["identificador"] = f"BOE-A-{m.group(1)}-{m.group(2)}"
        v["numero_disposicion"] = m.group(2)

    m = _RE_NUM_DIARIO.search(texto)
    if m:
        v["diario_numero"] = m.group(1)

    m = _RE_PAGINA.search(texto)
    if m:
        v["pagina_inicial"] = m.group(1)

    m = _RE_FECHA_CAB.search(texto[:CABECERA_CHARS * 2]) or _RE_FECHA.search(texto[:CABECERA_CHARS])
    if m:
        v["fecha_publicacion"] = f"{m.group(1)} de {m.group(2)} de {m.group(3)}"

    m = _RE_DISPOSICION.search(texto)
    if m:
        v["titulo"] = re.sub(r"\s+", " ", m.group(2)).strip()
        if v["numero_disposicion"] is None:
            v["numero_disposicion"] = m.group(1)

    if v["titulo"]:
        mc = _RE_CODIGO.match(v["titulo"])
        if mc:
            v["numero_oficial"] = mc.group(1)

    v["departamento"] = _departamento(texto, v["numero_disposicion"])
    return v


# --------------------------------------------------------------------------- #
# Brazos B y C: prompt compartido y lectura de la salida
# --------------------------------------------------------------------------- #

# Los brazos B y C usan el mismo modelo y el mismo prompt. La única diferencia
# entre ellos es el canal de entrada: B recibe el texto del OCR, C recibe la
# imagen. Con modelos distintos, cualquier diferencia entre ambos confundiría el
# efecto del canal visual con el del modelo.

# El prompt describe cada campo y da un ejemplo. Sin esa descripción, los nombres
# internos ("diario_numero", "numero_oficial") son opacos y el modelo asigna los
# valores al campo equivocado: la comparación mediría la calidad del prompt y no
# el método. El brazo A codifica ese mismo conocimiento del dominio en sus
# expresiones regulares, de modo que darlo por escrito iguala las condiciones.

_FICHA_CAMPOS = """- identificador: código completo de la disposición, con formato BOE-A-AAAA-NNNNN. \
Aparece en el margen lateral, precedido de "cve:". Ejemplo: BOE-A-2025-10884
- numero_disposicion: solo el número de orden que encabeza el texto de la disposición, \
sin prefijo ni año. Ejemplo: 10884
- fecha_publicacion: fecha de publicación del diario, en la cabecera superior. \
Ejemplo: 2 de junio de 2025
- diario_numero: número del diario, va justo después de "Núm." en la cabecera. \
Solo el número. Ejemplo: 132
- pagina_inicial: número de página, va justo después de "Pág." en la cabecera. \
Solo el número. Ejemplo: 71489
- departamento: nombre del organismo que dicta la disposición, impreso en mayúsculas \
inmediatamente antes del número de la disposición. Ejemplo: MINISTERIO DE HACIENDA
- titulo: enunciado completo de la disposición, desde su tipo (Ley, Orden, Resolución, \
Acuerdo, Real Decreto, Anuncio...) hasta el primer punto. \
Ejemplo: Ley 2/2025, de 2 de abril, de Simplificación Administrativa de Cantabria.
- numero_oficial: código oficial de la norma, que aparece dentro del título con formato \
LETRAS/NÚMERO/AÑO o NÚMERO/AÑO. Ejemplo: HAC/563/2025. La mayoría de las disposiciones \
NO lo tienen: en ese caso devuelve null."""

_REGLAS = """Reglas:
- Copia el valor tal como aparece, sin la etiqueta que lo precede ("Núm.", "Pág.", "Sec.").
- No corrijas ni completes lo que leas.
- No inventes: si un campo no es legible o no aparece, su valor debe ser null.
- Devuelve SOLO el objeto JSON, sin explicación ni marcas de código."""

PROMPT_IMAGEN = (
    "Esta es la primera página de una disposición publicada en el Boletín Oficial "
    "del Estado (BOE) de España.\n\nExtrae estos campos:\n\n"
    + _FICHA_CAMPOS + "\n\n" + _REGLAS)

PROMPT_TEXTO = (
    "A continuación va el texto que un sistema de OCR extrajo de la primera página de "
    "una disposición publicada en el Boletín Oficial del Estado (BOE) de España. El OCR "
    "comete errores de lectura y con frecuencia omite los espacios entre palabras.\n\n"
    "Extrae estos campos:\n\n"
    + _FICHA_CAMPOS + "\n\n" + _REGLAS + "\n\nTEXTO:\n{texto}")

# Sin recorte efectivo: una página del BOE cabe entera. Recortar el texto dejaba
# fuera el código "cve" del margen, que en orden de lectura cae al final, y el
# brazo B quedaba compitiendo sin acceso a un campo que los otros sí veían.
MAX_CHARS_OCR = 12000

_RE_BLOQUE_JSON = re.compile(r"\{.*\}", re.S)
_RE_PAR = re.compile(r'"(\w+)"\s*:\s*(?:"((?:[^"\\]|\\.)*)"|(null)|(-?\d+(?:\.\d+)?))')


def parsear_json(crudo: str):
    """
    Extrae el objeto JSON de la respuesta del modelo.

    Devuelve None si la salida no contiene JSON válido. Ese caso se contabiliza
    como fallo operativo y no se reintenta en silencio: ocultarlo con reintentos
    inflaría el desempeño aparente del método.

    Los modelos devuelven con frecuencia la cadena "null" en lugar del nulo JSON;
    se normaliza aquí para que el dato guardado diga lo que el modelo quiso decir.
    """
    if not crudo:
        return None
    limpio = re.sub(r"```(?:json)?", "", crudo).strip()
    m = _RE_BLOQUE_JSON.search(limpio)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None

    limpio = {}
    for c in CAMPOS:
        v = obj.get(c)
        if isinstance(v, str) and v.strip().lower() in ("null", "none", "n/a", "-", ""):
            v = None
        limpio[c] = v
    return limpio


# --------------------------------------------------------------------------- #
# Persistencia con reanudación
# --------------------------------------------------------------------------- #

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS ocr (
    doc       TEXT NOT NULL,
    nivel     INTEGER NOT NULL,
    texto     TEXT,
    seg       REAL,
    modo      TEXT,
    fallo     TEXT,
    PRIMARY KEY (doc, nivel)
);
CREATE TABLE IF NOT EXISTS extraccion (
    doc       TEXT NOT NULL,
    nivel     INTEGER NOT NULL,
    brazo     TEXT NOT NULL,
    pred      TEXT,
    crudo     TEXT,
    seg       REAL,
    json_ok   INTEGER,
    fallo     TEXT,
    PRIMARY KEY (doc, nivel, brazo)
);
CREATE TABLE IF NOT EXISTS verdad (
    doc       TEXT PRIMARY KEY,
    valores   TEXT NOT NULL
);
"""


def abrir_bd(path=BD) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=60)
    con.executescript(_ESQUEMA)
    con.execute("PRAGMA journal_mode=WAL")
    return con


def guardar_verdad(con, ident, valores):
    con.execute("INSERT OR REPLACE INTO verdad VALUES (?,?)",
                (ident, json.dumps(valores, ensure_ascii=False)))


def guardar_ocr(con, doc, nivel, texto, seg, modo, fallo=None):
    con.execute("INSERT OR REPLACE INTO ocr VALUES (?,?,?,?,?,?)",
                (doc, nivel, texto, seg, modo, fallo))


def leer_ocr(con, doc, nivel):
    r = con.execute("SELECT texto FROM ocr WHERE doc=? AND nivel=?", (doc, nivel)).fetchone()
    return r[0] if r else None


def guardar_extraccion(con, doc, nivel, brazo, pred, crudo, seg, json_ok, fallo=None):
    con.execute("INSERT OR REPLACE INTO extraccion VALUES (?,?,?,?,?,?,?,?)",
                (doc, nivel, brazo,
                 json.dumps(pred, ensure_ascii=False) if pred is not None else None,
                 crudo, seg, int(bool(json_ok)), fallo))


def pendientes_ocr(con, docs, niveles):
    hechos = {(d, n) for d, n in con.execute("SELECT doc, nivel FROM ocr WHERE fallo IS NULL")}
    return [(d, n) for d in docs for n in niveles if (d, n) not in hechos]


def pendientes_brazo(con, docs, niveles, brazo):
    hechos = {(d, n) for d, n in con.execute(
        "SELECT doc, nivel FROM extraccion WHERE brazo=?", (brazo,))}
    return [(d, n) for d in docs for n in niveles if (d, n) not in hechos]


def rescatar_json(crudo: str):
    """
    Recupera los campos de una salida cuyo JSON quedó incompleto.

    La generación se corta al alcanzar el límite de tokens, de modo que el objeto
    llega truncado a media cadena. Los pares anteriores al corte son válidos y se
    recuperan uno a uno; el par incompleto se descarta.

    No sustituye a `parsear_json`: la validez estricta del JSON se sigue midiendo
    aparte, porque una salida truncada es un fallo operativo real aunque sus
    campos completos puedan aprovecharse.
    """
    if not crudo:
        return None
    hallados = {}
    for m in _RE_PAR.finditer(crudo):
        clave = m.group(1)
        if clave not in CAMPOS or clave in hallados:
            continue
        if m.group(3):
            hallados[clave] = None
        elif m.group(2) is not None:
            v = m.group(2).strip()
            hallados[clave] = None if v.lower() in ("null", "none", "n/a", "-", "") else v
        else:
            hallados[clave] = m.group(4)
    if not hallados:
        return None
    return {c: hallados.get(c) for c in CAMPOS}
