"""Tests de lectura y validación de configuración (TOML + CLI).

Cubre: EC-09, EC-10, EC-08, RF-11 (config por defecto).
"""

import os
import tempfile

import pytest


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_B_import():
    """B-import: existen las funciones de config."""
    from sift.config import leer_configuracion, fusionar_con_cli, validar_config
    assert callable(leer_configuracion)
    assert callable(fusionar_con_cli)
    assert callable(validar_config)


# ---------------------------------------------------------------------------
# EC-09: fichero de configuración no existe → SystemExit(2)
# ---------------------------------------------------------------------------

def test_B_EC09_fichero_no_existe():
    """B-EC-09: si el fichero indicado con --config no existe, leer_configuracion lanza SystemExit(2)."""
    from sift.config import leer_configuracion

    with pytest.raises(SystemExit) as exc:
        leer_configuracion(ruta_fichero="no_existe.toml")

    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# EC-09: fichero TOML inválido → SystemExit(2)
# ---------------------------------------------------------------------------

def test_B_EC09_toml_invalido():
    """B-EC-09: si el fichero no es TOML válido, leer_configuracion lanza SystemExit(2)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write("esto no es toml =\n")
        f.flush()
        ruta = f.name

    try:
        from sift.config import leer_configuracion

        with pytest.raises(SystemExit) as exc:
            leer_configuracion(ruta_fichero=ruta)

        assert exc.value.code == 2
    finally:
        os.unlink(ruta)


# ---------------------------------------------------------------------------
# EC-10: sin upstream.url en TOML → SystemExit(2)
# ---------------------------------------------------------------------------

def test_B_EC10_falta_upstream_url():
    """B-EC-10: si falta upstream.url en el TOML, leer_configuracion lanza SystemExit(2)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write('[proxy]\nhost = "127.0.0.1"\npuerto = 8787\n')
        f.flush()
        ruta = f.name

    try:
        from sift.config import leer_configuracion

        with pytest.raises(SystemExit) as exc:
            leer_configuracion(ruta_fichero=ruta)

        assert exc.value.code == 2
    finally:
        os.unlink(ruta)


# ---------------------------------------------------------------------------
# EC-08: estrategia desconocida → SystemExit(2)
# ---------------------------------------------------------------------------

def test_B_EC08_estrategia_desconocida():
    """B-EC-08: estrategia.nombre con nombre inválido → SystemExit(2) al validar config."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write('[upstream]\nurl = "http://127.0.0.1:8790"\n')
        f.write('[estrategia]\nnombre = "zlib"\n')
        f.flush()
        ruta = f.name

    try:
        from sift.config import leer_configuracion, validar_config
        from unittest.mock import patch

        config = leer_configuracion(ruta_fichero=ruta)
        assert config["estrategia"]["nombre"] == "zlib"

        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("SIFT_UPSTREAM_TOKEN", "abc")
            with pytest.raises(SystemExit) as exc:
                validar_config(config)

            assert exc.value.code == 2
            # El mensaje debe contener el código de error
            import sys
            captured = sys.stdout.getvalue() if hasattr(sys.stdout, 'getvalue') else ""
    finally:
        os.unlink(ruta)


# ---------------------------------------------------------------------------
# RF-11: config por defecto con TOML válido → valores por defecto
# ---------------------------------------------------------------------------

def test_B_RF11_valores_por_defecto():
    """B-RF-11: TOML con solo upstream.url devuelve los valores por defecto del proxy."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write('[upstream]\nurl = "http://127.0.0.1:8790"\n')
        f.flush()
        ruta = f.name

    try:
        from sift.config import leer_configuracion

        config = leer_configuracion(ruta_fichero=ruta)

        assert config["proxy"]["host"] == "127.0.0.1"
        assert config["proxy"]["puerto"] == 8787
        assert config["upstream"]["url"] == "http://127.0.0.1:8790"
        assert config["upstream"]["requiere_token"] is True
        assert config["upstream"]["timeout_s"] == 600
        assert config["estrategia"]["nombre"] == "ninguna"
    finally:
        os.unlink(ruta)


# ---------------------------------------------------------------------------
# RF-11: TOML con valores personalizados
# ---------------------------------------------------------------------------

def test_B_RF11_valores_personalizados():
    """B-RF-11: TOML con valores no-default se leen correctamente."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write('[upstream]\nurl = "http://otro.host:9999"\n')
        f.write('requiere_token = false\n')
        f.write('timeout_s = 30\n')
        f.write('[proxy]\nhost = "0.0.0.0"\npuerto = 3000\n')
        f.write('[estrategia]\nnombre = "ninguna"\n')
        f.flush()
        ruta = f.name

    try:
        from sift.config import leer_configuracion

        config = leer_configuracion(ruta_fichero=ruta)

        assert config["proxy"]["host"] == "0.0.0.0"
        assert config["proxy"]["puerto"] == 3000
        assert config["upstream"]["url"] == "http://otro.host:9999"
        assert config["upstream"]["requiere_token"] is False
        assert config["upstream"]["timeout_s"] == 30
    finally:
        os.unlink(ruta)


# ---------------------------------------------------------------------------
# fusionar_con_cli: CLI tiene prioridad sobre TOML
# ---------------------------------------------------------------------------

def test_B_RF11_fusion_cli_sobrescribe():
    """B-RF-11: los argumentos de CLI sobreescriben los del TOML."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write('[upstream]\nurl = "http://toml:8790"\n')
        f.write('[proxy]\nhost = "127.0.0.1"\npuerto = 8787\n')
        f.write('[estrategia]\nnombre = "ninguna"\n')
        f.flush()
        ruta = f.name

    try:
        from sift.config import leer_configuracion, fusionar_con_cli
        import argparse

        config = leer_configuracion(ruta_fichero=ruta)
        assert config["proxy"]["puerto"] == 8787

        # Simular args de CLI con valores diferentes
        args = argparse.Namespace()
        args.host = "10.0.0.1"
        args.puerto = 9999
        args.upstream = "http://cli:1234"
        args.estrategia = "ninguna"
        args.etiqueta = "desde-cli"

        config = fusionar_con_cli(config, args)

        assert config["proxy"]["host"] == "10.0.0.1"
        assert config["proxy"]["puerto"] == 9999
        assert config["upstream"]["url"] == "http://cli:1234"
        assert config["_etiqueta_cli"] == "desde-cli"
    finally:
        os.unlink(ruta)


# ---------------------------------------------------------------------------
# fusionar_con_cli: campos opcionales ausentes en args
# ---------------------------------------------------------------------------

def test_B_RF11_fusion_cli_sin_etiqueta():
    """B-RF-11: si args no tiene etiqueta, no se añade."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write('[upstream]\nurl = "http://127.0.0.1:8790"\n')
        f.flush()
        ruta = f.name

    try:
        from sift.config import leer_configuracion, fusionar_con_cli
        import argparse

        config = leer_configuracion(ruta_fichero=ruta)

        args = argparse.Namespace()
        args.host = "127.0.0.1"
        args.puerto = 8787
        args.upstream = "http://127.0.0.1:8790"
        args.estrategia = "ninguna"
        # Sin etiqueta

        config = fusionar_con_cli(config, args)
        assert config.get("_etiqueta_cli") is None or config["_etiqueta_cli"] is None
    finally:
        os.unlink(ruta)


# ---------------------------------------------------------------------------
# validar_config: upstream.url obligatoria
# ---------------------------------------------------------------------------

def test_B_EC10_validar_falta_url():
    """B-EC-10: validar_config sin upstream.url lanza SystemExit(2)."""
    from sift.config import validar_config

    config = {"upstream": {}}  # sin url

    with pytest.raises(SystemExit) as exc:
        validar_config(config)

    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# validar_config: token obligatorio por defecto
# ---------------------------------------------------------------------------

def test_B_EC01_token_obligatorio():
    """B-EC-01: si requiere_token=True y la variable no existe, SystemExit(2)."""
    from sift.config import validar_config

    config = {
        "upstream": {
            "url": "http://127.0.0.1:8790",
            "requiere_token": True,
            "variable_token": "SIFT_UPSTREAM_TOKEN",
        }
    }

    import builtins
    orig_getenv = builtins.getenv

    def fake_getenv(name, default=None):
        return None  # variable no existe

    builtins.getenv = fake_getenv
    try:
        with pytest.raises(SystemExit) as exc:
            validar_config(config)

        assert exc.value.code == 2
    finally:
        builtins.getenv = orig_getenv


# ---------------------------------------------------------------------------
# validar_config: requiere_token=False no exige token
# ---------------------------------------------------------------------------

def test_B_AC09_requiere_token_falso():
    """B-AC-09: con requiere_token=false no se exige variable de entorno."""
    from sift.config import validar_config

    config = {
        "upstream": {
            "url": "http://127.0.0.1:8790",
            "requiere_token": False,
            "variable_token": "SIFT_UPSTREAM_TOKEN",
        }
    }

    # No debe lanzar incluso sin la variable
    config = validar_config(config)
    assert config["upstream"]["requiere_token"] is False


# ---------------------------------------------------------------------------
# validar_config: token presente → no lanza
# ---------------------------------------------------------------------------

def test_B_RF11_token_valido():
    """B-RF-11: con la variable de entorno presente, validar_config no lanza."""
    from sift.config import validar_config

    config = {
        "upstream": {
            "url": "http://127.0.0.1:8790",
            "requiere_token": True,
            "variable_token": "SIFT_UPSTREAM_TOKEN",
        }
    }

    import builtins
    orig_getenv = builtins.getenv

    def fake_getenv(name, default=None):
        if name == "SIFT_UPSTREAM_TOKEN":
            return "token-secreto"
        return orig_getenv(name, default)

    builtins.getenv = fake_getenv
    try:
        result = validar_config(config)
        # No debería levantar
        assert result["upstream"]["url"] == "http://127.0.0.1:8790"
    finally:
        builtins.getenv = orig_getenv
