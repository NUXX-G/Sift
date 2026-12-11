# -*- coding: utf-8 -*-
"""Tests de la línea de comandos (CLI) del proxy.

Cubre: RF-11, RNF-02, EC-01, EC-08, EC-09, EC-10.
Los tests de CLI lanzan subprocesos con subprocess.run usando sys.executable.
"""

import subprocess
import sys
import os
import tempfile
import pytest


def _toml_valid_proxy(proxy_section=True):
    """Return a TOML string with a minimal valid upstream+strategy config."""
    lines = ["[upstream]", "url = 'http://127.0.0.1:8790'", ""]
    if proxy_section:
        lines.append("[proxy]")
        lines.append("host = '127.0.0.1'")
        lines.append("puerto = 8787")
        lines.append("")
    lines.append("[estrategia]")
    lines.append("nombre = 'ninguna'")
    lines.append("")
    return "\n".join(lines)


def _run_servir(toml_path, extra_args=None, token="abc", env_override=None):
    """Helper: run `python -m sift.cli servir --config <path>`."""
    cmd = [sys.executable, "-m", "sift.cli", "servir", "--config", toml_path]
    if extra_args:
        cmd.extend(extra_args)
    env = os.environ.copy()
    if env_override is not None:
        env.update(env_override)
    else:
        env["SIFT_UPSTREAM_TOKEN"] = token
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=5,
        env=env,
    )


# -----------------------------------------------------------------------
# RF-11: línea stdout con la información del proxy escuchando
# -----------------------------------------------------------------------

def test_B_RF11_linea_salida():
    """B-RF-11: salida stdout con línea de Sift escuchando en ..."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".toml", delete=False, encoding="utf-8"
    ) as f:
        f.write(_toml_valid_proxy(proxy_section=True))
        f.flush()
        path = f.name

    try:
        result = _run_servir(path, token="abc")
        esperado = "Sift escuchando en http://127.0.0.1:8787 -> http://127.0.0.1:8790 (estrategia: ninguna)"
        assert esperado in result.stdout
    except subprocess.TimeoutExpired:
        pytest.fail("Timeout ejecutando CLI con config valida")


def test_B_RF11_con_host_puerto_explicitos():
    """B-RF-11: con host y puerto explícitos en [proxy], la línea stdout los refleja."""
    config = (
        "[upstream]\nurl = 'http://10.0.0.5:443'\n"
        "[proxy]\nhost = '0.0.0.0'\npuerto = 9999\n"
        "[estrategia]\nnombre = 'ninguna'\n"
    )
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".toml", delete=False, encoding="utf-8"
    ) as f:
        f.write(config)
        f.flush()
        path = f.name

    try:
        result = _run_servir(path, token="abc")
        esperado = "Sift escuchando en http://0.0.0.0:9999 -> http://10.0.0.5:443 (estrategia: ninguna)"
        assert esperado in result.stdout
    except subprocess.TimeoutExpired:
        pytest.fail("Timeout ejecutando CLI con config valida")


# -----------------------------------------------------------------------
# RNF-02: por defecto escucha en 127.0.0.1
# -----------------------------------------------------------------------

def test_B_RNF02_host_default():
    """B-RNF-02: sin --host, el proxy escucha en 127.0.0.1"""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".toml", delete=False, encoding="utf-8"
    ) as f:
        f.write(_toml_valid_proxy(proxy_section=True))
        f.flush()
        path = f.name

    try:
        result = _run_servir(path, token="abc")
        assert "http://127.0.0.1:8787" in result.stdout, (
            "Se esperaba 127.0.0.1 en stdout, got: " + repr(result.stdout)
        )
    except subprocess.TimeoutExpired:
        pytest.fail("Timeout al ejecutar CLI con config valida")


# -----------------------------------------------------------------------
# EC-01: sin la variable de entorno del token del upstream
# -----------------------------------------------------------------------

def test_B_EC01_token_no_configurado():
    """B-EC-01: sin SIFT_UPSTREAM_TOKEN sale con code 2 y error en stderr"""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".toml", delete=False, encoding="utf-8"
    ) as f:
        f.write(_toml_valid_proxy())
        f.flush()
        path = f.name

    env_clear_token = os.environ.copy()
    env_clear_token.pop("SIFT_UPSTREAM_TOKEN", None)
    result = subprocess.run(
        [sys.executable, "-m", "sift.cli", "servir", "--config", path],
        capture_output=True,
        text=True,
        timeout=5,
        env=env_clear_token,
    )
    assert result.returncode == 2, f"Se esperaba code 2, got {result.returncode}"
    assert "error: token_no_configurado:" in result.stderr, (
        "Se esperaba error en stderr, got: " + repr(result.stderr)
    )


# -----------------------------------------------------------------------
# EC-08: estrategia que no existe
# -----------------------------------------------------------------------

def test_B_EC08_estrategia_desconocida():
    """B-EC-08: con --estrategia un valor que no existe, sale con code 2 y error en stderr"""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".toml", delete=False, encoding="utf-8"
    ) as f:
        f.write(_toml_valid_proxy())
        f.flush()
        path = f.name

    result = _run_servir(path, extra_args=["--estrategia", "fantasma"], token="abc")
    assert result.returncode == 2, f"Se esperaba code 2, got {result.returncode}"
    assert "error: estrategia_desconocida:" in result.stderr, (
        "Se esperaba error en stderr, got: " + repr(result.stderr)
    )


# -----------------------------------------------------------------------
# EC-09: fichero de config no existe / TOML inválido
# -----------------------------------------------------------------------

def test_B_EC09_config_no_existe():
    """B-EC-09: --config con un path que no existe, sale con code 2 y error en stderr"""
    result = subprocess.run(
        [sys.executable, "-m", "sift.cli", "servir", "--config", "/sin/existe.toml"],
        capture_output=True,
        text=True,
        timeout=5,
        env=os.environ.copy(),
    )
    assert result.returncode == 2, f"Se esperaba code 2, got {result.returncode}"
    assert "error: configuracion_invalida:" in result.stderr, (
        "Se esperaba error en stderr, got: " + repr(result.stderr)
    )


def test_B_EC09_toml_invalido():
    """B-EC-09: fichero TOML con sintaxis rotosa, sale con code 2 y error en stderr"""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".toml", delete=False, encoding="utf-8"
    ) as f:
        f.write("esto no es toml [[[")
        f.flush()
        path = f.name

    result = _run_servir(path, token="abc")
    assert result.returncode == 2, f"Se esperaba code 2, got {result.returncode}"
    assert "error: configuracion_invalida:" in result.stderr, (
        "Se esperaba error en stderr, got: " + repr(result.stderr)
    )


# -----------------------------------------------------------------------
# EC-10: TOML sin upstream.url
# -----------------------------------------------------------------------

def test_B_EC10_falta_upstream_url():
    """B-EC-10: config TOML que no tiene upstream.url falla con code 2 y error en stderr"""
    config = "[upstream]\n[estrategia]\nnombre = 'ninguna'\n"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".toml", delete=False, encoding="utf-8"
    ) as f:
        f.write(config)
        f.flush()
        path = f.name

    result = _run_servir(path, token="abc")
    assert result.returncode == 2, f"Se esperaba code 2, got {result.returncode}"
    assert "error: configuracion_invalida:" in result.stderr, (
        "Se esperaba error en stderr, got: " + repr(result.stderr)
    )
    # La spec indica que el mensaje debe mencionar el campo faltante
    assert "upstream.url" in result.stderr or "Falta upstream.url" in result.stderr, (
        "Se esperaba referencia a 'upstream.url' en stderr, got: " + repr(result.stderr)
    )
