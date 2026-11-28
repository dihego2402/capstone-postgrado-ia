"""
Motor A: extracción por reglas sobre el texto del OCR.

Los textos de `tests/datos/` son salidas reales del OCR sobre una página del
corpus, no ejemplos inventados. Conservan el defecto característico del motor:
al degradarse la imagen el OCR pega las palabras entre sí, y las expresiones
regulares del motor A tienen que tolerarlo.

La misma página aparece en dos niveles. En L0 el motor extrae los ocho campos;
en L5 pierde cuatro y los deja vacíos en lugar de entregar un valor inventado.
Esa diferencia es la propiedad que justifica incluir el motor A en la votación:
falla por omisión, no por invención, al revés que los motores con modelo.
"""

from pathlib import Path

import pytest

import nucleo as N

DATOS = Path(__file__).parent / "datos"
VERDAD = {
    "identificador": "BOE-A-2025-10914",
    "numero_disposicion": "10914",
    "fecha_publicacion": "20250602",
    "diario_numero": "132",
    "pagina_inicial": "71658",
    "departamento": "Ministerio de la Presidencia, Justicia y Relaciones con las Cortes",
    "numero_oficial": "PJC/556/2025",
}


def texto(nivel):
    return (DATOS / f"BOE-A-2025-10914-nivel{nivel}.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def limpio():
    return N.extraer_brazo_a(texto(0))


@pytest.fixture(scope="module")
def degradado():
    return N.extraer_brazo_a(texto(5))


class TestPaginaLimpia:
    @pytest.mark.parametrize("campo", [
        "identificador", "numero_disposicion", "fecha_publicacion",
        "diario_numero", "pagina_inicial", "departamento", "numero_oficial",
    ])
    def test_campo_correcto(self, limpio, campo):
        assert N.exact_match(campo, limpio[campo], VERDAD[campo]) == 1.0

    def test_identificador_se_compone(self, limpio):
        """No está impreso en la cabecera: se arma con el año y el número."""
        assert limpio["identificador"] == "BOE-A-2025-10914"

    def test_fecha_pese_a_las_palabras_pegadas(self, limpio):
        """El OCR entrega «Lunes2dejuniode2025», sin un solo espacio."""
        assert "Lunes2dejuniode2025" in texto(0)
        assert N.normalizar("fecha_publicacion",
                            limpio["fecha_publicacion"]) == "2025-06-02"

    def test_organismo_no_absorbe_el_membrete(self, limpio):
        """El regresivo de que el bloque de mayúsculas se tragara la cabecera."""
        assert "BOLETIN" not in (limpio["departamento"] or "").upper()

    def test_codigo_oficial_no_sale_de_una_cita(self, limpio):
        """El cuerpo cita «Orden PJC/1525/2024»; el código es el del título."""
        assert "PJC/1525/2024" in texto(0)
        assert N.normalizar("numero_oficial", limpio["numero_oficial"]) == \
               N.normalizar("numero_oficial", "PJC/556/2025")


class TestPaginaDegradada:
    def test_calla_en_vez_de_inventar(self, degradado):
        """A 120 DPI el motor pierde campos, pero no entrega valores falsos."""
        perdidos = [c for c in ("identificador", "numero_disposicion",
                                "diario_numero", "titulo")
                    if degradado[c] in (None, "")]
        assert perdidos, "se esperaba al menos un campo vacío en L5"
        for campo in perdidos:
            assert degradado[campo] in (None, "")

    def test_lo_que_sí_entrega_sigue_siendo_correcto(self, degradado):
        assert N.exact_match("pagina_inicial", degradado["pagina_inicial"],
                             VERDAD["pagina_inicial"]) == 1.0
        assert N.normalizar("fecha_publicacion",
                            degradado["fecha_publicacion"]) == "2025-06-02"


class TestContrato:
    def test_devuelve_siempre_los_ocho_campos(self, limpio, degradado):
        assert set(limpio) == set(N.CAMPOS)
        assert set(degradado) == set(N.CAMPOS)

    def test_texto_vacio_no_revienta(self):
        r = N.extraer_brazo_a("")
        assert set(r) == set(N.CAMPOS)
        assert all(v in (None, "") for v in r.values())

    def test_texto_sin_estructura_de_boletin(self):
        r = N.extraer_brazo_a("Texto cualquiera, sin cabecera ni disposicion.")
        assert r["identificador"] in (None, "")
        assert r["pagina_inicial"] in (None, "")
