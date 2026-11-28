"""
Generador de degradación: reproducibilidad y monotonía de la escalera.

La semilla depende del documento y del nivel, de modo que cada imagen recibe
una realización distinta pero repetible. Sin eso, reanudar una corrida
produciría imágenes diferentes a las de la corrida original.
"""

import numpy as np

import nucleo as N


def pagina_sintetica(alto=1200, ancho=850):
    """Página blanca con bandas negras, suficiente para ver el efecto."""
    img = np.full((alto, ancho, 3), 255, dtype=np.uint8)
    for y in range(100, alto - 100, 60):
        img[y:y + 12, 80:ancho - 80] = 0
    return img


class TestSemilla:
    def test_reproducible_entre_llamadas(self):
        a = N.semilla("BOE-A-2025-10884", 3).integers(0, 10**6, 20)
        b = N.semilla("BOE-A-2025-10884", 3).integers(0, 10**6, 20)
        assert np.array_equal(a, b)

    def test_reproducible_entre_procesos(self):
        """`hash()` de Python se aleatoriza por proceso; aquí se usa crc32.

        Si esta prueba falla, una corrida reanudada al día siguiente
        degradaría las imágenes de otra forma que la corrida original.
        """
        esperado = N.semilla("BOE-A-2025-10884", 3).integers(0, 10**6, 5)
        import subprocess, sys, json
        salida = subprocess.run(
            [sys.executable, "-I", "-c",
             "import sys; sys.path.insert(0,'src'); import nucleo as N, json; "
             "print(json.dumps(N.semilla('BOE-A-2025-10884',3)"
             ".integers(0,10**6,5).tolist()))"],
            capture_output=True, text=True, check=True)
        assert json.loads(salida.stdout) == esperado.tolist()

    def test_distinta_por_documento_y_por_nivel(self):
        a = N.semilla("BOE-A-2025-10884", 3).integers(0, 10**6, 10)
        assert not np.array_equal(a, N.semilla("BOE-A-2025-10899", 3)
                                  .integers(0, 10**6, 10))
        assert not np.array_equal(a, N.semilla("BOE-A-2025-10884", 4)
                                  .integers(0, 10**6, 10))


class TestEscalera:
    def test_siete_niveles_congelados(self):
        assert list(N.NIVELES) == list(range(7))
        assert [N.NIVELES[n]["dpi"] for n in range(7)] == \
               [300, 200, 170, 150, 135, 120, 105]

    def test_parametros_monotonos(self):
        """Cada nivel degrada al menos tanto como el anterior."""
        for clave, creciente in (("jpeg", False), ("skew", True),
                                 ("ruido", True), ("sombra", True)):
            serie = [N.NIVELES[n][clave] for n in range(7)]
            orden = sorted(serie, reverse=not creciente)
            assert serie == orden, f"{clave} no es monótono: {serie}"

    def test_resolucion_decreciente(self):
        img = pagina_sintetica()
        altos = [N.degradar(img, n, N.semilla("doc", n)).shape[0] for n in range(7)]
        assert altos == sorted(altos, reverse=True)

    def test_degradar_es_reproducible(self):
        img = pagina_sintetica()
        a = N.degradar(img, 4, N.semilla("doc", 4))
        b = N.degradar(img, 4, N.semilla("doc", 4))
        assert np.array_equal(a, b)

    def test_nivel_cero_conserva_la_resolucion(self):
        img = pagina_sintetica()
        assert N.degradar(img, 0, N.semilla("doc", 0)).shape[:2] == img.shape[:2]
