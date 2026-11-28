"""Métricas de evaluación: coincidencia exacta, recall y abstención."""

import nucleo as N


class TestCoincidenciaExacta:
    def test_identica_tras_normalizar(self):
        assert N.exact_match("identificador", "boe-a-2025-10884",
                             "BOE-A-2025-10884") == 1.0

    def test_distinta(self):
        assert N.exact_match("identificador", "BOE-A-2025-1O884",
                             "BOE-A-2025-10884") == 0.0

    def test_texto_ignora_espacios(self):
        assert N.exact_match("departamento", "COMUNIDADAUTONOMA",
                             "COMUNIDAD AUTONOMA") == 1.0

    def test_prediccion_vacia_no_acierta(self):
        assert N.exact_match("identificador", None, "BOE-A-2025-10884") == 0.0


class TestRecallTokens:
    def test_completo(self):
        assert N.recall_tokens("titulo", "ley de medidas", "Ley de medidas") == 1.0

    def test_parcial(self):
        r = N.recall_tokens("titulo", "ley medidas", "ley de medidas urgentes")
        assert 0.0 < r < 1.0


class TestAbstencion:
    def test_callar_cuando_no_hay_dato(self):
        """El campo opcional ausente: callarse es la respuesta correcta."""
        assert N.abstencion_ok(None, None) == 1.0

    def test_inventar_cuando_no_hay_dato(self):
        assert N.abstencion_ok("2/2025", None) == 0.0

    def test_partida_reporta_solo_la_cara_aplicable(self):
        """Cada documento cuenta en una sola de las dos caras, nunca en ambas.

        Agregarlas daría una cifra engañosa: como el campo falta en el 84 % de
        los documentos, callar siempre produciría 0.84 sin leer nada.
        """
        assert N.abstencion_partida(None, None) == {"calla_bien": 1.0}
        assert N.abstencion_partida("2/2025", None) == {"calla_bien": 0.0}
        assert N.abstencion_partida("2/2025", "2/2025") == {"produce_bien": 1.0}
        assert N.abstencion_partida(None, "2/2025") == {"produce_bien": 0.0}
