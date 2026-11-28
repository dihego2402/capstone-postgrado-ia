"""
Votación por mayoría entre los tres motores y declaración de confianza.

Es la capa que convierte tres lecturas en un valor con un número de confianza
respaldado por la medición. Un cambio aquí altera lo que el sistema promete.
"""

import pytest

import calibracion as CAL

VALOR = "BOE-A-2025-10884"
OTRO = "BOE-A-2025-1O884"
TERCERO = "BOE-A-2025-10883"


class TestPatrones:
    def test_los_tres_coinciden(self):
        r = CAL.resolver("identificador", {"A": VALOR, "B": VALOR, "C": VALOR}, 300)
        assert (r["patron"], r["estado"], r["valor"]) == ("3/3", "acuerdo", VALOR)
        assert r["confianza"] == 1.0

    def test_mayoria_de_dos_entrega_el_valor_mayoritario(self):
        r = CAL.resolver("identificador", {"A": OTRO, "B": VALOR, "C": VALOR}, 150)
        assert (r["patron"], r["estado"], r["valor"]) == ("2/3", "mayoria", VALOR)
        assert r["fuente"] == "B+C"

    def test_sin_consenso_elige_al_mas_exacto_medido(self):
        r = CAL.resolver("identificador", {"A": OTRO, "B": TERCERO, "C": VALOR}, 120)
        assert r["patron"] == "0/3"
        assert r["fuente"] == "C"      # a 120 DPI el canal visual es el más exacto
        assert r["valor"] == VALOR

    def test_un_solo_metodo_no_es_discrepancia(self):
        r = CAL.resolver("identificador", {"A": None, "B": None, "C": VALOR}, 120)
        assert r["patron"] == "1/3"
        assert "discrepan" not in r["nota"]

    def test_ninguna_lectura(self):
        r = CAL.resolver("identificador", {"A": None, "B": None, "C": None}, 120)
        assert (r["estado"], r["valor"], r["confianza"]) == ("ausente", None, 0.0)

    def test_cadena_vacia_cuenta_como_ausencia(self):
        r = CAL.resolver("identificador", {"A": "", "B": "", "C": VALOR}, 300)
        assert r["patron"] == "1/3"


class TestConfianza:
    def test_el_acuerdo_total_nunca_baja_del_resto(self):
        for dpi in CAL.DPI_NIVEL:
            i = CAL.indice_nivel(dpi)
            assert CAL.ACIERTO_3DE3[i] >= CAL.ACIERTO_2DE3[i]

    def test_la_confianza_sale_de_la_tabla_medida(self):
        """No es una heurística: es la frecuencia observada en el experimento."""
        r = CAL.resolver("identificador", {"A": OTRO, "B": VALOR, "C": VALOR}, 150)
        assert r["confianza"] == CAL.ACIERTO_2DE3[CAL.indice_nivel(150)]

    def test_confianza_baja_manda_a_revision(self):
        r = CAL.resolver("titulo", {"A": None, "B": None, "C": "algo"}, 105)
        assert r["estado"] == "revisar"
        assert r["confianza"] < CAL.UMBRAL_REVISION


class TestTablaDeCalibracion:
    def test_los_tres_metodos_cubren_los_ocho_campos(self):
        for metodo in ("A", "B", "C"):
            assert set(CAL.EXACTITUD[metodo]) == set(CAL.CAMPOS)

    def test_una_medicion_por_nivel(self):
        for metodo, campos in CAL.EXACTITUD.items():
            for campo, serie in campos.items():
                assert len(serie) == len(CAL.DPI_NIVEL), f"{metodo}/{campo}"
                assert all(0.0 <= x <= 1.0 for x in serie), f"{metodo}/{campo}"

    def test_cada_campo_tiene_etiqueta(self):
        assert set(CAL.ETIQUETAS) == set(CAL.CAMPOS)

    @pytest.mark.parametrize("dpi,esperado", [(300, 0), (205, 1), (105, 6), (90, 6)])
    def test_el_nivel_se_elige_por_cercania(self, dpi, esperado):
        assert CAL.indice_nivel(dpi) == esperado
