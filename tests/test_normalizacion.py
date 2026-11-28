"""
Normalización canónica por tipo de campo.

La normalización se congeló antes de medir, de modo que un cambio aquí
invalidaría las métricas publicadas. Estas pruebas fijan ese contrato.
"""

import pytest

import nucleo as N


class TestIdentificador:
    def test_mayusculas_y_espacios(self):
        assert N.norm_id(" boe-a-2025-10884 ") == N.norm_id("BOE-A-2025-10884")

    def test_vacio(self):
        assert N.norm_id(None) == ""
        assert N.norm_id("") == ""


class TestNumero:
    @pytest.mark.parametrize("entrada,esperado", [
        ("71.489", "71489"),
        ("071489", "71489"),
        (" 132 ", "132"),
        ("1,234", "1234"),
    ])
    def test_separadores_y_ceros(self, entrada, esperado):
        assert N.norm_numero(entrada) == esperado

    def test_cero_no_desaparece(self):
        assert N.norm_numero("0") == "0"


class TestFecha:
    @pytest.mark.parametrize("entrada", [
        "20250602", "2025-06-02", "02/06/2025", "2 de junio de 2025",
    ])
    def test_formatos_equivalentes(self, entrada):
        assert N.norm_fecha(entrada) == "2025-06-02"

    def test_dia_mes_no_se_invierten(self):
        """El regresivo de la fecha de ocho dígitos leída como dd/mm/aaaa."""
        assert N.norm_fecha("02/06/2025") == "2025-06-02"
        assert N.norm_fecha("06/02/2025") == "2025-02-06"


class TestTexto:
    def test_sin_tildes_ni_mayusculas(self):
        assert N.norm_texto("COMUNIDAD AUTÓNOMA") == N.norm_texto("comunidad autonoma")

    def test_espacios_colapsados(self):
        assert N.norm_texto("a   b") == N.norm_texto("a b")

    def test_sin_espacios_tolera_pegado_del_ocr(self):
        """El OCR une palabras al degradarse la imagen; la métrica lo absorbe."""
        a = N.sin_espacios(N.norm_texto("CONSEJO GENERAL DEL PODER JUDICIAL"))
        b = N.sin_espacios(N.norm_texto("CONSEJOGENERALDELPODERJUDICIAL"))
        assert a == b


class TestDespacho:
    def test_normalizar_enruta_por_tipo(self):
        assert N.normalizar("pagina_inicial", "071489") == "71489"
        assert N.normalizar("fecha_publicacion", "20250602") == "2025-06-02"

    def test_campo_desconocido_falla_de_inmediato(self):
        """Un campo fuera del esquema es un error de programación, no un dato."""
        with pytest.raises(KeyError):
            N.normalizar("campo_inexistente", "valor")
