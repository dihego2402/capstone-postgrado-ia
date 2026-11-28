"""
Tabla de calibración: desempeño medido de cada método por campo y resolución.

Los valores provienen del experimento sobre 300 documentos del Boletín Oficial del
Estado degradados en siete niveles, 2 100 páginas por método. No son estimaciones:
son la coincidencia exacta observada.

El sistema la usa para dos cosas: declarar la confianza de cada campo según cuántos
métodos coincidan, y decidir a cuál creerle cuando los tres difieren.
"""

CAMPOS = ["identificador", "numero_disposicion", "fecha_publicacion", "diario_numero",
          "pagina_inicial", "departamento", "titulo", "numero_oficial"]

ETIQUETAS = {
    "identificador": "Identificador",
    "numero_disposicion": "N.º de disposición",
    "fecha_publicacion": "Fecha de publicación",
    "diario_numero": "N.º de diario",
    "pagina_inicial": "Página inicial",
    "departamento": "Organismo",
    "titulo": "Título",
    "numero_oficial": "Código oficial",
}

# Un solo nombre por método en toda la herramienta: el canal de entrada, que es
# lo que de verdad los distingue. Dos de ellos comparten modelo y consigna.
METODOS = {"A": "OCR + reglas", "B": "OCR + modelo", "C": "Imagen + modelo"}
QUE_HACE = {
    "A": "expresiones regulares sobre el texto del OCR",
    "B": "el modelo interpreta la transcripción del OCR",
    "C": "el modelo lee la imagen, sin pasar por el OCR",
}

DPI_NIVEL = [300, 200, 170, 150, 135, 120, 105]

# Coincidencia exacta medida, por método, campo y nivel (n = 300 por celda)
EXACTITUD = {
    "A": {
        "identificador":      [0.993, 0.990, 0.897, 0.380, 0.070, 0.000, 0.000],
        "numero_disposicion": [0.993, 0.993, 0.963, 0.723, 0.430, 0.060, 0.000],
        "fecha_publicacion":  [1.000, 1.000, 1.000, 1.000, 0.977, 0.657, 0.000],
        "diario_numero":      [1.000, 1.000, 1.000, 0.990, 0.823, 0.450, 0.000],
        "pagina_inicial":     [1.000, 1.000, 1.000, 1.000, 0.997, 0.970, 0.000],
        "departamento":       [0.987, 0.993, 0.993, 0.993, 0.990, 0.990, 0.370],
        "titulo":             [0.677, 0.593, 0.527, 0.373, 0.060, 0.000, 0.000],
        "numero_oficial":     [0.809, 0.723, 0.596, 0.617, 0.362, 0.085, 0.000],
    },
    "B": {
        "identificador":      [1.000, 1.000, 0.947, 0.693, 0.407, 0.287, 0.367],
        "numero_disposicion": [1.000, 1.000, 0.957, 0.733, 0.457, 0.340, 0.380],
        "fecha_publicacion":  [0.997, 1.000, 0.993, 0.987, 0.980, 0.883, 0.217],
        "diario_numero":      [1.000, 1.000, 0.990, 0.993, 0.990, 0.923, 0.130],
        "pagina_inicial":     [1.000, 1.000, 1.000, 0.993, 0.993, 0.983, 0.007],
        "departamento":       [0.873, 0.933, 0.950, 0.963, 0.960, 0.937, 0.690],
        "titulo":             [0.653, 0.677, 0.690, 0.663, 0.330, 0.137, 0.003],
        "numero_oficial":     [0.021, 0.000, 0.000, 0.043, 0.000, 0.021, 0.000],
    },
    "C": {
        "identificador":      [0.997, 0.973, 0.930, 0.970, 0.943, 0.707, 0.487],
        "numero_disposicion": [1.000, 0.983, 0.940, 0.977, 0.973, 0.963, 0.853],
        "fecha_publicacion":  [0.997, 1.000, 1.000, 1.000, 1.000, 0.997, 0.850],
        "diario_numero":      [1.000, 1.000, 1.000, 1.000, 1.000, 0.990, 0.720],
        "pagina_inicial":     [1.000, 0.997, 1.000, 1.000, 1.000, 0.997, 0.580],
        "departamento":       [0.743, 0.740, 0.730, 0.727, 0.737, 0.733, 0.720],
        "titulo":             [0.930, 0.933, 0.943, 0.947, 0.930, 0.923, 0.197],
        "numero_oficial":     [0.128, 0.149, 0.255, 0.191, 0.191, 0.106, 0.000],
    },
}

# Acierto de la votación por mayoría, por nivel, sobre 15 029 comparaciones
ACIERTO_3DE3 = [1.000, 1.000, 1.000, 1.000, 1.000, 0.999, 1.000]
ACIERTO_2DE3 = [0.794, 0.929, 0.939, 0.941, 0.906, 0.906, 0.866]

COBERTURA = {"3/3": 0.596, "2/3": 0.176, "0/3": 0.228}
ACIERTO_GLOBAL = {"3/3": 1.000, "2/3": 0.902}

# Punto de quiebre del método de reglas: resolución a la que cruza 0.5
QUIEBRE = {
    "titulo": 167, "identificador": 155, "numero_oficial": 143,
    "numero_disposicion": 139, "diario_numero": 122,
    "fecha_publicacion": 116, "pagina_inicial": 113, "departamento": 108,
}

# Validación externa: 50 escaneos reales a ~188 DPI efectivos
CORPUS_REAL = {
    "identificador":      {"A": 1.00, "B": 1.00, "C": 0.98},
    "numero_disposicion": {"A": 1.00, "B": 1.00, "C": 0.98},
    "fecha_publicacion":  {"A": 1.00, "B": 1.00, "C": 1.00},
    "diario_numero":      {"A": 1.00, "B": 1.00, "C": 1.00},
    "pagina_inicial":     {"A": 1.00, "B": 1.00, "C": 1.00},
    "departamento":       {"A": 1.00, "B": 0.94, "C": 0.86},
    "titulo":             {"A": 0.44, "B": 0.56, "C": 0.98},
    "numero_oficial":     {"A": 0.714, "B": 0.00, "C": 0.143},
}

UMBRAL_REVISION = 0.70
MARGEN_EMPATE = 0.03


def indice_nivel(dpi: float) -> int:
    """Nivel medido más cercano a la resolución recibida."""
    return min(range(len(DPI_NIVEL)), key=lambda i: abs(DPI_NIVEL[i] - dpi))


def exactitud(metodo: str, campo: str, dpi: float) -> float:
    return EXACTITUD[metodo][campo][indice_nivel(dpi)]


def resolver(campo: str, valores: dict, dpi: float) -> dict:
    """
    Decide qué valor entregar y con qué confianza, a partir de las tres lecturas.

    `valores` es {"A": …, "B": …, "C": …} ya normalizado, con None donde el método
    no leyó nada.

    Tres situaciones, cada una con su confianza medida:

    - Los tres coinciden. Acierto observado: 100 %.
    - Dos de tres coinciden. Acierto observado entre 79 % y 94 % según la
      resolución; se entrega el valor mayoritario.
    - Ninguno coincide. No hay consenso que invocar, así que se entrega la lectura
      del método con mayor exactitud medida para ese campo a esa resolución, y el
      campo se marca para revisión: la confianza es la de un método solo.
    """
    i = indice_nivel(dpi)
    no_vacios = {m: v for m, v in valores.items() if v not in (None, "")}

    if not no_vacios:
        return {"valor": None, "confianza": 0.0, "estado": "ausente",
                "fuente": "—", "patron": "0/3",
                "nota": "Ningún método pudo leer este campo."}

    conteo = {}
    for m, v in no_vacios.items():
        conteo.setdefault(v, []).append(m)
    valor_mas, quienes = max(conteo.items(), key=lambda kv: len(kv[1]))

    if len(quienes) == 3:
        return {"valor": valor_mas, "confianza": ACIERTO_3DE3[i], "estado": "acuerdo",
                "fuente": "A+B+C", "patron": "3/3",
                "nota": "Los tres métodos leyeron lo mismo."}

    if len(quienes) == 2:
        disidente = [m for m in valores if m not in quienes]
        otro = valores.get(disidente[0]) if disidente else None
        nota = ("Dos de los tres métodos coinciden. El tercero leyó algo distinto."
                if otro else
                "Dos de los tres métodos coinciden. El tercero no leyó nada.")
        return {"valor": valor_mas, "confianza": ACIERTO_2DE3[i], "estado": "mayoria",
                "fuente": "+".join(sorted(quienes)), "patron": "2/3", "nota": nota}

    if len(no_vacios) == 1:
        solo = next(iter(no_vacios))
        conf = exactitud(solo, campo, dpi)
        return {"valor": no_vacios[solo], "confianza": conf,
                "estado": "revisar" if conf < UMBRAL_REVISION else "unico",
                "fuente": solo, "patron": "1/3",
                "nota": f"Solo «{METODOS[solo]}» leyó este campo. Su exactitud "
                        f"medida aquí es {conf:.0%}."}

    mejor = max(no_vacios, key=lambda m: exactitud(m, campo, dpi))
    conf = exactitud(mejor, campo, dpi)
    rivales = sorted((exactitud(m, campo, dpi) for m in no_vacios), reverse=True)
    empate = len(rivales) > 1 and (rivales[0] - rivales[1]) < MARGEN_EMPATE

    otras = [f"«{v}»" for m, v in no_vacios.items() if m != mejor]
    if empate:
        nota = ("Los métodos discrepan y a esta resolución aciertan por igual. "
                "No hay base para preferir uno.")
    else:
        nota = (f"Los tres discrepan. A esta resolución «{METODOS[mejor]}» acierta "
                f"{conf:.0%} en este campo, así que se muestra su lectura.")
    if otras:
        nota += " Los otros leyeron: " + ", ".join(otras) + "."

    return {"valor": no_vacios[mejor], "confianza": conf,
            "estado": "revisar" if (empate or conf < UMBRAL_REVISION) else "discrepancia",
            "fuente": mejor, "patron": "0/3", "nota": nota}
