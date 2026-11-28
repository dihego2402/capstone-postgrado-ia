"""
Interfaz común de extractores.

Cada motor recibe una página y devuelve el mismo contrato: los ocho campos, el
tiempo de inferencia y si la salida fue interpretable. Esa uniformidad es lo
que permite que el generador de degradación, las métricas y el almacenamiento
no sepan nada del motor que están evaluando, y que añadir un motor nuevo no
obligue a tocar ninguna de esas tres piezas.

Para incorporar un motor basta con heredar de `Extractor`, implementar
`extraer` y registrarlo:

    @registrar
    class ExtractorPropio(Extractor):
        clave, nombre, modalidad = "D", "Mi motor", "imagen"

        def extraer(self, imagen):
            ...
            return Lectura(campos, segundos, json_ok=True)

Los motores generativos reciben un `MotorGenerativo` en el constructor en lugar
de crearlo ellos mismos, de modo que dos extractores pueden compartir un único
modelo en memoria y las pruebas pueden sustituirlo por un doble.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import nucleo as N


@dataclass(frozen=True)
class Lectura:
    """Salida de un extractor sobre una página."""

    campos: dict[str, str | None]
    segundos: float
    json_ok: bool = True
    crudo: str | None = None
    fallo: str | None = None

    def __post_init__(self):
        faltan = set(N.CAMPOS) - set(self.campos)
        if faltan:
            raise ValueError(f"faltan campos en la lectura: {sorted(faltan)}")


@runtime_checkable
class MotorGenerativo(Protocol):
    """Lo mínimo que un extractor necesita de un modelo generativo."""

    def generar(self, consigna: str, imagen=None) -> str:
        ...


@runtime_checkable
class MotorOCR(Protocol):
    """Lo mínimo que un extractor necesita de un motor de OCR."""

    def __call__(self, imagen) -> str:
        ...


class Extractor(ABC):
    """Contrato común. Un motor es una página de entrada y una `Lectura` de salida."""

    clave: str = ""
    nombre: str = ""
    modalidad: str = ""          # "texto" o "imagen"

    @abstractmethod
    def extraer(self, imagen) -> Lectura:
        """Procesa una página y devuelve los ocho campos."""

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.clave}: {self.nombre}>"


REGISTRO: dict[str, type[Extractor]] = {}


def registrar(cls: type[Extractor]) -> type[Extractor]:
    """Da de alta un extractor bajo su clave."""
    if not cls.clave:
        raise ValueError(f"{cls.__name__} no define clave")
    if cls.clave in REGISTRO:
        raise ValueError(f"la clave {cls.clave!r} ya está tomada por "
                         f"{REGISTRO[cls.clave].__name__}")
    REGISTRO[cls.clave] = cls
    return cls


def _interpretar(crudo: str) -> tuple[dict, bool]:
    """Interpreta la salida del modelo; si viene truncada, intenta rescatarla."""
    campos = N.parsear_json(crudo)
    if campos is not None:
        return _completar(campos), True
    return _completar(N.rescatar_json(crudo) or {}), False


def _completar(campos: dict) -> dict:
    """Garantiza los ocho campos, con None donde el motor no dijo nada."""
    return {c: campos.get(c) or None for c in N.CAMPOS}


class OCRUnaVez:
    """Reutiliza la transcripción mientras la página sea la misma.

    Los motores A y B leen la misma imagen. Sin esta envoltura el OCR correría
    dos veces por página, que en la extracción en vivo son segundos de más
    delante de quien mira.
    """

    def __init__(self, ocr: MotorOCR):
        self._ocr = ocr
        self._ultima = None
        self._texto = None

    def __call__(self, imagen) -> str:
        if imagen is not self._ultima:
            self._texto = self._ocr(imagen)
            self._ultima = imagen
        return self._texto


@registrar
class ExtractorReglas(Extractor):
    """Motor A. Expresiones regulares sobre el texto del OCR.

    Falla por omisión: cuando una expresión no encuentra su campo, lo deja
    vacío en lugar de proponer un valor. Esa es la razón de incluirlo junto a
    los motores con modelo, que fallan por invención.
    """

    clave, nombre, modalidad = "A", "OCR + reglas", "texto"

    def __init__(self, ocr: MotorOCR):
        self._ocr = ocr

    def extraer(self, imagen) -> Lectura:
        t0 = time.perf_counter()
        texto = self._ocr(imagen)
        campos = _completar(N.extraer_brazo_a(texto))
        return Lectura(campos, time.perf_counter() - t0, json_ok=True)


@registrar
class ExtractorTexto(Extractor):
    """Motor B. El modelo interpreta la transcripción que produjo el OCR."""

    clave, nombre, modalidad = "B", "OCR + modelo", "texto"

    def __init__(self, ocr: MotorOCR, modelo: MotorGenerativo):
        self._ocr = ocr
        self._modelo = modelo

    def extraer(self, imagen) -> Lectura:
        t0 = time.perf_counter()
        texto = self._ocr(imagen)
        crudo = self._modelo.generar(
            N.PROMPT_TEXTO.format(texto=(texto or "")[:N.MAX_CHARS_OCR]))
        campos, ok = _interpretar(crudo)
        return Lectura(campos, time.perf_counter() - t0, json_ok=ok, crudo=crudo)


@registrar
class ExtractorImagen(Extractor):
    """Motor C. El modelo lee la página directamente, sin pasar por el OCR.

    Comparte modelo y consigna con el motor B. La única diferencia entre ambos
    es el canal de entrada, de modo que su comparación mide el aporte del canal
    visual sin confundirlo con una diferencia de modelo.
    """

    clave, nombre, modalidad = "C", "Imagen + modelo", "imagen"

    def __init__(self, modelo: MotorGenerativo):
        self._modelo = modelo

    def extraer(self, imagen) -> Lectura:
        t0 = time.perf_counter()
        crudo = self._modelo.generar(N.PROMPT_IMAGEN, imagen=imagen)
        campos, ok = _interpretar(crudo)
        return Lectura(campos, time.perf_counter() - t0, json_ok=ok, crudo=crudo)


def construir(ocr: MotorOCR, modelo: MotorGenerativo) -> dict[str, Extractor]:
    """Instancia los tres motores iniciales compartiendo OCR y modelo.

    El OCR se envuelve para que la página se transcriba una sola vez aunque la
    consuman dos motores.
    """
    compartido = OCRUnaVez(ocr)
    return {
        "A": ExtractorReglas(compartido),
        "B": ExtractorTexto(compartido, modelo),
        "C": ExtractorImagen(modelo),
    }
