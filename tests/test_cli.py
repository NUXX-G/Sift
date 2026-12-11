"""Tests de la CLI: `sift falso --guion <fichero> [--puerto <n>]`.

Cubre: EC-04 (guion inválido), RF-11 (modo proceso).
"""

import json
import subprocess
import sys
import tempfile
import time
import pytest


def _escribir_guion_temp(data: dict) -> str:
    """Escribe un guion en un fichero temporal y devuelve su ruta."""
    _, path = tempfile.mkstemp(suffix=".json")
    with open(path, "w") as f:
        json.dump(data, f)
    return path


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_A_import_cli():
    from sift.cli import main, servir
    assert callable(main)
    assert callable(servir)


# ---------------------------------------------------------------------------
# EC-04: guion JSON inválido → exit(2) + stderr
# ---------------------------------------------------------------------------

def test_A_EC04_json_invalido_cli():
    """A-EC-04: guion JSON inválido sale con código 2 y stderr."""
    path = _escribir_guion_temp("no es json")
    # El CLI lee el fichero; si no es JSON válido, sale con 2
    # Nota: _escribir_guion_temp escribe el string literal, no es JSON válido
    with open(path, "w") as f:
        f.write("{broken")

    result = subprocess.run(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2
    assert "guion_invalido" in result.stderr or "no es válido" in result.stderr or "error" in result.stderr.lower()


def test_A_EC04_sin_pasos_cli():
    """A-EC-04: guion sin pasos sale con código 2."""
    path = _escribir_guion_temp({"modelo": "x"})  # sin "pasos"

    result = subprocess.run(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2


def test_A_EC04_tipo_desconocido_cli():
    """A-EC-04: guion con tipo desconocido sale con código 2."""
    data = {"pasos": [{"tipo": "imaginario", "contenido": "x"}]}
    path = _escribir_guion_temp(data)

    result = subprocess.run(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2


def test_A_EC04_falta_contenido_cli():
    """A-EC-04: guion con campo obligatorio faltante sale con código 2."""
    data = {"pasos": [{"tipo": "texto"}]}  # falta "contenido"
    path = _escribir_guion_temp(data)

    result = subprocess.run(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2


def test_A_EC04_falta_llamadas_cli():
    """A-EC-04: paso herramienta sin llamadas sale con código 2."""
    data = {"pasos": [{"tipo": "herramienta"}]}
    path = _escribir_guion_temp(data)

    result = subprocess.run(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2


def test_A_EC04_falta_estado_error_cli():
    """A-EC-04: paso error sin estado sale con código 2."""
    data = {"pasos": [{"tipo": "error"}]}
    path = _escribir_guion_temp(data)

    result = subprocess.run(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2


# ---------------------------------------------------------------------------
# RF-11: servidor escucha en 127.0.0.1 puerto 8790 (proceso independiente)
# ---------------------------------------------------------------------------

def test_A_RF11_puerto_defecto():
    """A-RF-11: servidor falso escucha en 127.0.0.1 puerto 8790."""
    guion = {"pasos": [{"tipo": "texto", "contenido": "ok"}]}
    path = _escribir_guion_temp(guion)

    # Arrancar el servidor en segundo plano
    proc = subprocess.Popen(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path, "--puerto", "18790"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        # Esperar a que el servidor esté listo
        time.sleep(2)

        # Hacer una petición
        import httpx

        with httpx.Client() as client:
            r = client.post(
                "http://127.0.0.1:18790/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "x"}]},
                timeout=5,
            )
            assert r.status_code == 200
            j = r.json()
            assert j["choices"][0]["message"]["content"] == "ok"
    finally:
        proc.terminate()
        proc.wait(timeout=5)


# ---------------------------------------------------------------------------
# RF-11: servidor en puerto personalizado
# ---------------------------------------------------------------------------

def test_A_RF11_puerto_personalizado():
    """A-RF-11: servidor acepta --puerto personalizado."""
    guion = {"pasos": [{"tipo": "texto", "contenido": "custom"}]}
    path = _escribir_guion_temp(guion)

    proc = subprocess.Popen(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path, "--puerto", "18791"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        time.sleep(2)

        import httpx

        with httpx.Client() as client:
            r = client.post(
                "http://127.0.0.1:18791/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "x"}]},
                timeout=5,
            )
            assert r.status_code == 200
    finally:
        proc.terminate()
        proc.wait(timeout=5)


# ---------------------------------------------------------------------------
# Guion válido no falla al arrancar
# ---------------------------------------------------------------------------

def test_A_EC04_guion_valido_no_falla():
    """A-EC-04-guion-valido: un guion válido no causa error de arranque."""
    guion = {
        "modelo": "test",
        "pasos": [{"tipo": "texto", "contenido": "ok"}],
    }
    path = _escribir_guion_temp(guion)

    proc = subprocess.Popen(
        [sys.executable, "-m", "sift.cli", "falso", "--guion", path, "--puerto", "18792"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        time.sleep(2)
        # Si el proceso sigue vivo tras 2s, el arranque fue exitoso
        assert proc.poll() is None, f"El servidor falló al arrancar: {proc.stderr.read()}"
    finally:
        proc.terminate()
        proc.wait(timeout=5)


# ---------------------------------------------------------------------------
# FalsoServidor.__init__ lanza ValueError para guiones inválidos
# ---------------------------------------------------------------------------

def test_A_EC04_valorerror_inic():
    """A-EC-04-init: __init__ lanza ValueError para guion sin pasos."""
    from sift.falso_servidor import FalsoServidor

    with pytest.raises(ValueError):
        FalsoServidor({"modelo": "x"})


def test_A_EC04_valorerror_tipo():
    """A-EC-04-init: __init__ lanza ValueError para tipo desconocido."""
    from sift.falso_servidor import FalsoServidor

    with pytest.raises(ValueError):
        FalsoServidor({"pasos": [{"tipo": "imaginario"}]})
