"""
Modelo generativo local: Qwen2.5-VL de 7 mil millones de parámetros a 4 bits.

Implementa el protocolo `MotorGenerativo` de `extractores`: recibe una consigna
y, opcionalmente, una página, y devuelve el texto generado. Los motores B y C
comparten una única instancia, de modo que el modelo se carga una vez y ocupa
memoria de vídeo una vez.

Las dependencias pesadas se importan dentro de los métodos para que este módulo
pueda importarse en un entorno sin PyTorch, como el de las pruebas o el del
explorador de la demostración.
"""

from __future__ import annotations

MODELO = "Qwen/Qwen2.5-VL-7B-Instruct"
MIN_PIXELS = 256 * 28 * 28
MAX_PIXELS = 1280 * 28 * 28
MAX_TOKENS = 320


class FaltaPyTorch(RuntimeError):
    """El entorno no tiene instalado requirements-modelos.txt."""


class MotorQwen:
    """Carga el modelo cuantizado a cuatro bits y genera de forma determinista.

    La temperatura es cero: la misma página produce la misma salida, lo que
    permite reanudar una corrida interrumpida sin alterar los resultados ya
    almacenados.
    """

    def __init__(self, modelo: str = MODELO, max_tokens: int = MAX_TOKENS):
        self._nombre = modelo
        self._max_tokens = max_tokens
        self._cargado = None

    # -- carga ------------------------------------------------------------- #

    def _cargar(self):
        if self._cargado is not None:
            return self._cargado
        try:
            import torch
            from transformers import (AutoProcessor, BitsAndBytesConfig,
                                      Qwen2_5_VLForConditionalGeneration)
        except ImportError as e:
            raise FaltaPyTorch(
                "La extracción en vivo necesita PyTorch, transformers y "
                "bitsandbytes. Ver la sección Instalación del README."
            ) from e

        cuantizacion = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True)

        def cargar(local: bool):
            procesador = AutoProcessor.from_pretrained(
                self._nombre, min_pixels=MIN_PIXELS, max_pixels=MAX_PIXELS,
                local_files_only=local)
            modelo = Qwen2_5_VLForConditionalGeneration.from_pretrained(
                self._nombre, quantization_config=cuantizacion, device_map="auto",
                torch_dtype=torch.float16, local_files_only=local)
            return procesador, modelo

        # Se intenta primero la caché local. Sin esto, la biblioteca consulta el
        # repositorio remoto en cada carga aunque los pesos ya estén en disco, lo
        # que hace depender de la red una corrida de varias horas.
        try:
            procesador, modelo = cargar(local=True)
        except (OSError, EnvironmentError):
            print("el modelo no está en la caché local; se descargará")
            procesador, modelo = cargar(local=False)

        modelo.eval()
        self._cargado = (procesador, modelo, torch)
        return self._cargado

    @property
    def listo(self) -> bool:
        return self._cargado is not None

    def precalentar(self) -> None:
        """Carga el modelo por adelantado, para no pagarlo durante una demostración."""
        self._cargar()

    # -- generación -------------------------------------------------------- #

    def generar(self, consigna: str, imagen=None) -> str:
        procesador, modelo, torch = self._cargar()
        contenido = [{"type": "text", "text": consigna}]
        if imagen is not None:
            contenido.insert(0, {"type": "image", "image": self._a_pil(imagen)})
        mensajes = [{"role": "user", "content": contenido}]

        texto = procesador.apply_chat_template(
            mensajes, tokenize=False, add_generation_prompt=True)
        entrada = self._preparar(procesador, texto, mensajes, imagen)
        entrada = entrada.to(modelo.device)

        with torch.inference_mode():
            salida = modelo.generate(**entrada, max_new_tokens=self._max_tokens,
                                     do_sample=False)
        generado = procesador.decode(salida[0][entrada.input_ids.shape[1]:],
                                     skip_special_tokens=True)
        torch.cuda.empty_cache()
        return generado

    @staticmethod
    def _a_pil(imagen):
        import cv2
        from PIL import Image
        if hasattr(imagen, "shape"):
            return Image.fromarray(cv2.cvtColor(imagen, cv2.COLOR_BGR2RGB))
        return imagen

    def _preparar(self, procesador, texto, mensajes, imagen):
        if imagen is None:
            return procesador(text=[texto], return_tensors="pt")
        try:
            from qwen_vl_utils import process_vision_info
        except ImportError:
            return procesador(text=[texto], images=[self._a_pil(imagen)],
                              return_tensors="pt")
        imagenes, videos = process_vision_info(mensajes)
        return procesador(text=[texto], images=imagenes, videos=videos,
                          padding=True, return_tensors="pt")
