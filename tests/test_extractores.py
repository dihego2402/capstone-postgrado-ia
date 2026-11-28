"""
Interfaz común de extractores.

Lo que se comprueba aquí es el contrato, no la calidad de las lecturas: que
los tres motores sean intercambiables, que devuelvan siempre los ocho campos,
que una salida truncada del modelo se rescate en vez de perderse, y que
incorporar un motor nuevo no exija tocar nada más. Todo con dobles de prueba,
sin GPU ni corpus.
"""

from pathlib import Path

import pytest

import extractores as X
import nucleo as N

DATOS = Path(__file__).parent / "datos"
TEXTO_OCR = (DATOS / "BOE-A-2025-10914-nivel0.txt").read_text(encoding="utf-8")

SALIDA_BUENA = (
    '{"identificador": "BOE-A-2025-10914", "numero_disposicion": "10914", '
    '"fecha_publicacion": "2 de junio de 2025", "diario_numero": "132", '
    '"pagina_inicial": "71658", "departamento": "Ministerio de la Presidencia", '
    '"titulo": "Orden PJC/556/2025", "numero_oficial": "PJC/556/2025"}')

# Cortada por el límite de tokens, como ocurre en el 0.8 % al 3.5 % de los casos.
SALIDA_TRUNCADA = (
    '{"identificador": "BOE-A-2025-10914", "numero_disposicion": "10914", '
    '"fecha_publicacion": "2 de junio de 2025", "diario_numero": "132", '
    '"pagina_inicial": "71658", "departamento": "Ministerio de la Pres')


class OCRFalso:
    """Devuelve siempre el mismo texto y cuenta cuántas veces lo llamaron."""

    def __init__(self, texto=TEXTO_OCR):
        self.texto = texto
        self.llamadas = 0

    def __call__(self, imagen):
        self.llamadas += 1
        return self.texto


class ModeloFalso:
    """Registra con qué lo invocaron y devuelve una salida preparada."""

    def __init__(self, salida=SALIDA_BUENA):
        self.salida = salida
        self.consignas = []
        self.imagenes = []

    def generar(self, consigna, imagen=None):
        self.consignas.append(consigna)
        self.imagenes.append(imagen)
        return self.salida


IMAGEN = object()   # los dobles no la miran


class TestContrato:
    @pytest.mark.parametrize("clave", ["A", "B", "C"])
    def test_los_tres_cumplen_la_interfaz(self, clave):
        motores = X.construir(OCRFalso(), ModeloFalso())
        assert isinstance(motores[clave], X.Extractor)
        assert motores[clave].clave == clave
        assert motores[clave].modalidad in ("texto", "imagen")

    @pytest.mark.parametrize("clave", ["A", "B", "C"])
    def test_devuelven_siempre_los_ocho_campos(self, clave):
        motores = X.construir(OCRFalso(), ModeloFalso())
        lectura = motores[clave].extraer(IMAGEN)
        assert set(lectura.campos) == set(N.CAMPOS)
        assert lectura.segundos >= 0

    def test_son_intercambiables(self):
        """El código que los consume no distingue entre ellos."""
        motores = X.construir(OCRFalso(), ModeloFalso())
        for motor in motores.values():
            lectura = motor.extraer(IMAGEN)
            assert isinstance(lectura, X.Lectura)

    def test_una_lectura_incompleta_se_rechaza(self):
        with pytest.raises(ValueError, match="faltan campos"):
            X.Lectura({"identificador": "x"}, 0.1)


class TestModalidad:
    def test_el_motor_de_imagen_no_usa_el_ocr(self):
        ocr = OCRFalso()
        X.ExtractorImagen(ModeloFalso()).extraer(IMAGEN)
        assert ocr.llamadas == 0

    def test_los_motores_de_texto_sí_lo_usan(self):
        ocr = OCRFalso()
        modelo = ModeloFalso()
        X.ExtractorReglas(ocr).extraer(IMAGEN)
        X.ExtractorTexto(ocr, modelo).extraer(IMAGEN)
        assert ocr.llamadas == 2

    def test_la_pagina_se_transcribe_una_sola_vez(self):
        """Dos motores leen el mismo texto; el OCR corre una vez por página."""
        ocr = OCRFalso()
        motores = X.construir(ocr, ModeloFalso())
        for motor in motores.values():
            motor.extraer(IMAGEN)
        assert ocr.llamadas == 1

    def test_una_pagina_distinta_vuelve_a_transcribirse(self):
        ocr = OCRFalso()
        compartido = X.OCRUnaVez(ocr)
        compartido(object())
        compartido(object())
        assert ocr.llamadas == 2

    def test_solo_el_motor_de_imagen_recibe_la_pagina(self):
        modelo = ModeloFalso()
        X.ExtractorTexto(OCRFalso(), modelo).extraer(IMAGEN)
        X.ExtractorImagen(modelo).extraer(IMAGEN)
        assert modelo.imagenes == [None, IMAGEN]

    def test_comparten_modelo_y_difieren_solo_en_la_consigna(self):
        """La base de la comparación entre modalidades: un solo modelo."""
        modelo = ModeloFalso()
        motores = X.construir(OCRFalso(), modelo)
        assert motores["B"]._modelo is motores["C"]._modelo


class TestSalidaDelModelo:
    def test_json_correcto(self):
        lectura = X.ExtractorImagen(ModeloFalso()).extraer(IMAGEN)
        assert lectura.json_ok
        assert lectura.campos["identificador"] == "BOE-A-2025-10914"

    def test_json_truncado_se_rescata(self):
        """No se repite la inferencia: se recuperan los campos ya emitidos."""
        lectura = X.ExtractorImagen(ModeloFalso(SALIDA_TRUNCADA)).extraer(IMAGEN)
        assert not lectura.json_ok
        assert lectura.campos["identificador"] == "BOE-A-2025-10914"
        assert lectura.campos["pagina_inicial"] == "71658"
        assert lectura.campos["titulo"] is None

    def test_basura_no_revienta(self):
        lectura = X.ExtractorImagen(ModeloFalso("lo siento, no puedo")).extraer(IMAGEN)
        assert set(lectura.campos) == set(N.CAMPOS)
        assert all(v is None for v in lectura.campos.values())

    def test_se_conserva_la_salida_cruda(self):
        """Permite reinterpretar sin volver a inferir si cambia el analizador."""
        lectura = X.ExtractorImagen(ModeloFalso()).extraer(IMAGEN)
        assert lectura.crudo == SALIDA_BUENA


class TestExtensibilidad:
    def test_los_tres_motores_iniciales_están_registrados(self):
        assert set(X.REGISTRO) >= {"A", "B", "C"}

    def test_se_puede_añadir_un_motor_sin_tocar_el_resto(self):
        class ExtractorConstante(X.Extractor):
            clave, nombre, modalidad = "Z", "Constante", "imagen"

            def extraer(self, imagen):
                return X.Lectura({c: "x" for c in N.CAMPOS}, 0.0)

        X.registrar(ExtractorConstante)
        try:
            assert X.REGISTRO["Z"] is ExtractorConstante
            assert set(ExtractorConstante().extraer(IMAGEN).campos) == set(N.CAMPOS)
        finally:
            del X.REGISTRO["Z"]

    def test_no_se_puede_pisar_una_clave_existente(self):
        class Impostor(X.Extractor):
            clave, nombre, modalidad = "A", "Impostor", "texto"

            def extraer(self, imagen):
                return X.Lectura({c: None for c in N.CAMPOS}, 0.0)

        with pytest.raises(ValueError, match="ya está tomada"):
            X.registrar(Impostor)

    def test_un_extractor_sin_implementar_no_se_instancia(self):
        class Incompleto(X.Extractor):
            clave, nombre, modalidad = "Y", "Incompleto", "texto"

        with pytest.raises(TypeError):
            Incompleto()
