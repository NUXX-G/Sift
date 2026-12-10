import subprocess
import sys
from pathlib import Path

import pytest

from contador import contar_palabras

RAIZ = Path(__file__).resolve().parent.parent


def ejecutar(*args):
    return subprocess.run(
        [sys.executable, str(RAIZ / "contar.py"), *args],
        capture_output=True,
        text=True,
        cwd=RAIZ,
    )


@pytest.fixture
def fichero(tmp_path):
    ruta = tmp_path / "texto.txt"
    ruta.write_text("hola que tal\nmuy bien\ngracias", encoding="utf-8")
    return ruta


def test_palabras_por_defecto(fichero):
    r = ejecutar(str(fichero))
    assert r.returncode == 0
    assert r.stdout == "palabras: 6\n"


def test_lineas(fichero):
    r = ejecutar(str(fichero), "--lineas")
    assert r.stdout == "palabras: 6\nlineas: 3\n"


def test_caracteres(fichero):
    r = ejecutar(str(fichero), "--caracteres")
    assert r.stdout == "palabras: 6\ncaracteres: 27\n"


def test_orden_fijo_aunque_cambie_el_de_los_argumentos(fichero):
    r = ejecutar(str(fichero), "--caracteres", "--lineas")
    assert r.stdout == "palabras: 6\nlineas: 3\ncaracteres: 27\n"


def test_fichero_vacio(tmp_path):
    vacio = tmp_path / "vacio.txt"
    vacio.write_text("", encoding="utf-8")
    r = ejecutar(str(vacio), "--lineas", "--caracteres")
    assert r.stdout == "palabras: 0\nlineas: 0\ncaracteres: 0\n"


def test_salto_final_no_suma_linea(tmp_path):
    f = tmp_path / "f.txt"
    f.write_text("a\nb\n", encoding="utf-8")
    r = ejecutar(str(f), "--lineas")
    assert r.stdout == "palabras: 2\nlineas: 2\n"


def test_fichero_inexistente():
    r = ejecutar("no_existe.txt")
    assert r.returncode == 1
    assert r.stderr == "error: no existe no_existe.txt\n"


def test_funcion_palabras():
    assert contar_palabras("  uno   dos ") == 2


def test_funciones_nuevas_en_contador():
    import contador

    assert contador.contar_lineas("a\nb") == 2
    assert contador.contar_caracteres("ab\ncd") == 4
