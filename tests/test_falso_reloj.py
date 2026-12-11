"""Tests de determinismo y reloj del upstream falso.

Cubre: RNF-02, AC-10, RF-12.
"""

import json
import pytest


def _guion_texto(contenido: str = "Hola") -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": contenido}]}


def _guion_textos(secuencia: list[str]) -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": c} for c in secuencia]}


def _peticion(mensajes: list[dict] | None = None) -> dict:
    if mensajes is None:
        mensajes = [{"role": "user", "content": "Hola"}]
    return {"messages": mensajes}


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_A_import():
    from sift.falso_servidor import FalsoServidor
    assert callable(FalsoServidor)


# ---------------------------------------------------------------------------
# RNF-02: determinismo — mismas entradas producen mismas respuestas
# ---------------------------------------------------------------------------

def test_A_RNF02_determinismo():
    """A-RNF-02: mismas entradas producen mismas respuestas (determinismo)."""
    from sift.falso_servidor import FalsoServidor

    reloj_fijo = 1765000000
    guion = _guion_textos(["uno", "dos"])

    servidor1 = FalsoServidor(guion, reloj=lambda: reloj_fijo)
    r1a = servidor1.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)
    r1b = servidor1.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)

    servidor2 = FalsoServidor(guion, reloj=lambda: reloj_fijo)
    r2a = servidor2.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)
    r2b = servidor2.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)

    # Las respuestas deben ser idénticas
    assert json.dumps(r1a, sort_keys=True) == json.dumps(r2a, sort_keys=True)
    assert json.dumps(r1b, sort_keys=True) == json.dumps(r2b, sort_keys=True)

    # Y los contenidos esperados
    assert r1a["choices"][0]["message"]["content"] == "uno"
    assert r2a["choices"][0]["message"]["content"] == "uno"
    assert r1b["choices"][0]["message"]["content"] == "dos"
    assert r2b["choices"][0]["message"]["content"] == "dos"

    # Los IDs deben ser iguales (falso-1, falso-2)
    assert r1a["id"] == r2a["id"]
    assert r1b["id"] == r2b["id"]

    # created debe ser igual
    assert r1a["created"] == r2a["created"] == reloj_fijo


# ---------------------------------------------------------------------------
# AC-10: created usa el valor del reloj fijado
# ---------------------------------------------------------------------------

def test_A_AC10_created_reloj_fijado():
    """A-AC-10: created usa el valor del reloj fijado."""
    from sift.falso_servidor import FalsoServidor

    reloj_fijo = 1765000000
    servidor = FalsoServidor(_guion_texto(), reloj=lambda: reloj_fijo)

    resultado = servidor.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)

    assert resultado["created"] == reloj_fijo


# ---------------------------------------------------------------------------
# AC-10: creado no es time.time()
# ---------------------------------------------------------------------------

def test_A_AC10_no_es_time_real():
    """A-AC-10: created no depende de time.time() cuando el reloj está fijado."""
    import time
    from sift.falso_servidor import FalsoServidor

    reloj_fijo = 1765000000
    servidor = FalsoServidor(_guion_texto(), reloj=lambda: reloj_fijo)

    resultado = servidor.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)

    # El reloj fijado es fijo, no el actual
    assert resultado["created"] == reloj_fijo
    assert resultado["created"] != time.time()


# ---------------------------------------------------------------------------
# RF-12: los tests pueden fijar el reloj
# ---------------------------------------------------------------------------

def test_A_RF12_reloj_inyectable():
    """A-RF-12: los tests pueden fijar el reloj del servidor falso."""
    from sift.falso_servidor import FalsoServidor

    # Fijar a un valor concreto
    servidor = FalsoServidor(_guion_texto(), reloj=lambda: 12345)
    r1 = servidor.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)

    assert r1["created"] == 12345

    # Cambiar el valor del reloj
    servidor2 = FalsoServidor(_guion_texto(), reloj=lambda: 67890)
    r2 = servidor2.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)

    assert r2["created"] == 67890


# ---------------------------------------------------------------------------
# RF-12: None usa el reloj del sistema
# ---------------------------------------------------------------------------

def test_A_RF12_reloj_sistema():
    """A-RF-12-sistema: reloj=None usa time.time()."""
    import time
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto(), reloj=None)
    r = servidor.handle_chat_completion(_peticion(), streaming=False, incluir_usage=False)

    # created debe estar cerca de time.time() (diferencia de pocos segundos)
    ahora = time.time()
    assert abs(r["created"] - ahora) < 10


# ---------------------------------------------------------------------------
# RNF-02: streaming determinista
# ---------------------------------------------------------------------------

def test_A_RNF02_streaming_determinista():
    """A-RNF-02-streaming: streaming con mismo reloj produce mismo resultado."""
    from sift.falso_servidor import FalsoServidor

    guion = {"tamano_fragmento": 5, "pasos": [{"tipo": "texto", "contenido": "abcd"}]}
    reloj_fijo = 0

    servidor1 = FalsoServidor(guion, reloj=lambda: reloj_fijo)
    r1 = servidor1.handle_chat_completion(_peticion(), streaming=True, incluir_usage=False)

    servidor2 = FalsoServidor(guion, reloj=lambda: reloj_fijo)
    r2 = servidor2.handle_chat_completion(_peticion(), streaming=True, incluir_usage=False)

    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
