"""Tests de la lógica pura del servidor falso (FalsoServidor, estimar_*).

Cubre: AC-01, AC-02, AC-03, RF-02, RF-03, RF-07 (con y sin cached_tokens),
      AC-07, EC-06 (lógica), EC-01 (guion agotado), estimación de tokens.
"""

import json
import math
import pytest


# ---------------------------------------------------------------------------
# Fixtures de guiones mínimos
# ---------------------------------------------------------------------------

def _guion_texto(contenido: str = "Hola") -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": contenido}]}


def _guion_textos(secuencia: list[str]) -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": c} for c in secuencia]}


def _guion_herramienta(
    nombre: str = "read",
    argumentos: dict | None = None,
) -> dict:
    if argumentos is None:
        argumentos = {"filePath": "a.py"}
    return {
        "pasos": [
            {
                "tipo": "herramienta",
                "llamadas": [
                    {"nombre": nombre, "argumentos": argumentos}
                ],
            }
        ],
    }


def _guion_con_cached() -> dict:
    return {
        "pasos": [
            {"tipo": "texto", "contenido": "test", "cached_tokens": 100},
        ],
    }


def _guion_sin_cached() -> dict:
    return {
        "pasos": [
            {"tipo": "texto", "contenido": "test"},
        ],
    }


def _guion_error() -> dict:
    return {
        "pasos": [
            {
                "tipo": "error",
                "estado": 503,
                "cuerpo": {"error": {"message": "ocupado"}},
            }
        ],
    }


def _guion_texto_vacio() -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": ""}]}


def _guion_herramientas_multiples() -> dict:
    return {
        "pasos": [
            {
                "tipo": "herramienta",
                "llamadas": [
                    {"nombre": "read", "argumentos": {"filePath": "a.py"}},
                    {"nombre": "write", "argumentos": {"filePath": "b.py", "content": "hola"}},
                ],
            }
        ],
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _petición(mensajes: list[dict] | None = None) -> dict:
    if mensajes is None:
        mensajes = [{"role": "user", "content": "Hola"}]
    return {"messages": mensajes}


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_A_import():
    from sift.falso_servidor import FalsoServidor
    from sift.falso_servidor import estimar_prompt_tokens
    from sift.falso_servidor import estimar_completion_tokens
    assert callable(FalsoServidor)
    assert callable(estimar_prompt_tokens)
    assert callable(estimar_completion_tokens)


# ---------------------------------------------------------------------------
# AC-01: responde texto simple en no-streaming
# ---------------------------------------------------------------------------

def test_A_AC01_responde_texto_simple():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hola"), reloj=lambda: 1765000000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert resultado["choices"][0]["message"]["content"] == "Hola"
    assert resultado["choices"][0]["message"]["role"] == "assistant"
    assert resultado["choices"][0]["finish_reason"] == "stop"


# ---------------------------------------------------------------------------
# AC-02: avanza pasos entre peticiones
# ---------------------------------------------------------------------------

def test_A_AC02_avanza_pasos():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_textos(["uno", "dos"]), reloj=lambda: 1765000000)

    r1 = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)
    r2 = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert r1["choices"][0]["message"]["content"] == "uno"
    assert r2["choices"][0]["message"]["content"] == "dos"


# ---------------------------------------------------------------------------
# AC-03: devuelve tool_calls correctos
# ---------------------------------------------------------------------------

def test_A_AC03_tool_calls():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_herramienta(), reloj=lambda: 1765000000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert resultado["choices"][0]["message"]["content"] is None
    tc = resultado["choices"][0]["message"]["tool_calls"]
    assert len(tc) == 1
    assert tc[0]["id"] == "call_1"
    assert tc[0]["type"] == "function"
    assert tc[0]["function"]["name"] == "read"
    assert tc[0]["function"]["arguments"] == json.dumps(
        {"filePath": "a.py"}, ensure_ascii=False, separators=(",", ":")
    )
    assert resultado["choices"][0]["finish_reason"] == "tool_calls"


# ---------------------------------------------------------------------------
# AC-07: cached_tokens=100 se refleja en la respuesta
# ---------------------------------------------------------------------------

def test_A_AC07_cached_tokens_100():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_con_cached(), reloj=lambda: 1765000000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert resultado["usage"]["prompt_tokens_details"]["cached_tokens"] == 100


# ---------------------------------------------------------------------------
# RF-02: estructura completa de respuesta no-streaming
# ---------------------------------------------------------------------------

def test_A_RF02_estructura_completa():
    from sift.falso_servidor import FalsoServidor

    guion = {"modelo": "mi-modelo", "tamano_fragmento": 10, "pasos": [{"tipo": "texto", "contenido": "Hola"}]}
    reloj_fijo = 1765000000
    servidor = FalsoServidor(guion, reloj=lambda: reloj_fijo)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert resultado["object"] == "chat.completion"
    assert resultado["id"].startswith("falso-")
    assert resultado["created"] == reloj_fijo
    assert resultado["model"] == "mi-modelo"
    assert resultado["choices"][0]["index"] == 0
    assert resultado["choices"][0]["message"]["role"] == "assistant"
    assert resultado["choices"][0]["message"]["content"] == "Hola"
    assert resultado["choices"][0]["finish_reason"] == "stop"
    assert "usage" in resultado
    assert "prompt_tokens" in resultado["usage"]
    assert "completion_tokens" in resultado["usage"]
    assert "total_tokens" in resultado["usage"]
    assert resultado["usage"]["total_tokens"] == (
        resultado["usage"]["prompt_tokens"] + resultado["usage"]["completion_tokens"]
    )


# ---------------------------------------------------------------------------
# RF-03: estructura completa de tool_calls
# ---------------------------------------------------------------------------

def test_A_RF03_estructura_tool_calls():
    from sift.falso_servidor import FalsoServidor

    guion = _guion_herramienta("read", {"filePath": "a.py"})
    servidor = FalsoServidor(guion, reloj=lambda: 1765000000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    tc = resultado["choices"][0]["message"]["tool_calls"]
    assert len(tc) == 1
    assert tc[0]["id"] == "call_1"
    assert tc[0]["type"] == "function"
    assert tc[0]["function"]["name"] == "read"
    assert isinstance(tc[0]["function"]["arguments"], str)
    assert resultado["choices"][0]["finish_reason"] == "tool_calls"


def test_A_RF03_multiple_tool_calls():
    """A-RF-03: tool_calls con múltiples llamadas numera secuencialmente."""
    from sift.falso_servidor import FalsoServidor

    guion = _guion_herramientas_multiples()
    servidor = FalsoServidor(guion, reloj=lambda: 1765000000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    tc = resultado["choices"][0]["message"]["tool_calls"]
    assert len(tc) == 2
    # Los ids deben ser call_1 y call_2 (numera a lo largo del guion)
    assert tc[0]["id"] == "call_1"
    assert tc[1]["id"] == "call_2"
    assert tc[0]["function"]["name"] == "read"
    assert tc[1]["function"]["name"] == "write"


# ---------------------------------------------------------------------------
# RF-07: cached_tokens / sin cached_tokens
# ---------------------------------------------------------------------------

def test_A_RF07_con_cached_tokens():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_con_cached(), reloj=lambda: 1765000000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert resultado["usage"]["prompt_tokens_details"]["cached_tokens"] == 100


def test_A_RF07_sin_cached_tokens():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_sin_cached(), reloj=lambda: 1765000000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert "prompt_tokens_details" not in resultado["usage"]


# ---------------------------------------------------------------------------
# EC-01: guion agotado lanza ValueError
# ---------------------------------------------------------------------------

def test_A_EC01_guion_agotado():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hola"), reloj=lambda: 1765000000)
    # Consumir el único paso
    servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)
    # Segunda petición → agotado
    with pytest.raises(ValueError) as exc_info:
        servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)
    assert "guion_agotado" in str(exc_info.value)


# ---------------------------------------------------------------------------
# EC-03: JSON válido pero sin lista messages → ValueError
# ---------------------------------------------------------------------------

def test_A_EC03_sin_mensajes():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hola"), reloj=lambda: 1765000000)
    with pytest.raises(ValueError) as exc_info:
        servidor.handle_chat_completion({"not_messages": "x"}, streaming=False, incluir_usage=False)
    assert "peticion_invalida" in str(exc_info.value) or "messages" in str(exc_info.value)


# ---------------------------------------------------------------------------
# EC-06: paso de texto vacío (lógica pura — no-streaming)
# ---------------------------------------------------------------------------

def test_A_EC06_texto_vacio_no_streaming():
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto_vacio(), reloj=lambda: 1765000000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert resultado["choices"][0]["message"]["content"] == ""
    assert resultado["choices"][0]["message"]["role"] == "assistant"
    assert resultado["choices"][0]["finish_reason"] == "stop"


# ---------------------------------------------------------------------------
# EC-04: guion inválido lanza ValueError en __init__
# ---------------------------------------------------------------------------

def test_A_EC04_sin_pasos():
    with pytest.raises(ValueError) as exc_info:
        from sift.falso_servidor import FalsoServidor
        FalsoServidor({"modelo": "x"})  # falta "pasos"
    assert "guion_invalido" in str(exc_info.value) or "pasos" in str(exc_info.value)


def test_A_EC04_pasos_no_es_lista():
    with pytest.raises(ValueError) as exc_info:
        from sift.falso_servidor import FalsoServidor
        FalsoServidor({"pasos": "no_es_una_lista"})  # pasos debe ser lista
    assert "guion_invalido" in str(exc_info.value) or "pasos" in str(exc_info.value)


def test_A_EC04_tipo_desconocido():
    with pytest.raises(ValueError) as exc_info:
        from sift.falso_servidor import FalsoServidor
        FalsoServidor({"pasos": [{"tipo": "imaginario", "contenido": "x"}]})
    assert "guion_invalido" in str(exc_info.value) or "imaginario" in str(exc_info.value)


def test_A_EC04_falta_contenido_texto():
    with pytest.raises(ValueError) as exc_info:
        from sift.falso_servidor import FalsoServidor
        FalsoServidor({"pasos": [{"tipo": "texto"}]})  # falta "contenido"
    assert "guion_invalido" in str(exc_info.value) or "contenido" in str(exc_info.value)


def test_A_EC04_falta_estado_error():
    with pytest.raises(ValueError) as exc_info:
        from sift.falso_servidor import FalsoServidor
        FalsoServidor({"pasos": [{"tipo": "error"}]})  # falta "estado" y "cuerpo"
    assert "guion_invalido" in str(exc_info.value)


def test_A_EC04_falta_llamadas_herramienta():
    with pytest.raises(ValueError) as exc_info:
        from sift.falso_servidor import FalsoServidor
        FalsoServidor({"pasos": [{"tipo": "herramienta"}]})  # falta "llamadas"
    assert "guion_invalido" in str(exc_info.value)


# ---------------------------------------------------------------------------
# Estimar prompt_tokens
# ---------------------------------------------------------------------------

def test_A_estimar_prompt_tokens():
    from sift.falso_servidor import estimar_prompt_tokens

    mensajes = [{"role": "user", "content": "Hola"}]
    serializado = json.dumps(mensajes, ensure_ascii=False, separators=(",", ":"))
    esperado = math.ceil(len(serializado) / 4)
    assert estimar_prompt_tokens(mensajes) == esperado


def test_A_estimar_prompt_tokens_vacia():
    from sift.falso_servidor import estimar_prompt_tokens

    assert estimar_prompt_tokens([]) == math.ceil(len("[]") / 4)


# ---------------------------------------------------------------------------
# Estimar completion_tokens
# ---------------------------------------------------------------------------

def test_A_estimar_completion_tokens_texto():
    from sift.falso_servidor import estimar_completion_tokens

    paso = {"tipo": "texto", "contenido": "Hola"}
    assert estimar_completion_tokens(paso) == math.ceil(len("Hola") / 4)


def test_A_estimar_completion_tokens_herramienta():
    from sift.falso_servidor import estimar_completion_tokens

    paso = {
        "tipo": "herramienta",
        "llamadas": [
            {"nombre": "read", "argumentos": {"filePath": "a.py"}},
        ],
    }
    args_serializados = json.dumps(
        {"filePath": "a.py"}, ensure_ascii=False, separators=(",", ":")
    )
    assert estimar_completion_tokens(paso) == math.ceil(len(args_serializados) / 4)


def test_A_estimar_completion_tokens_redondeo_arriba():
    from sift.falso_servidor import estimar_completion_tokens

    # "abc" = 3 chars / 4 = 0.75 → ceil = 1
    assert estimar_completion_tokens({"tipo": "texto", "contenido": "abc"}) == 1

    # "" = 0 chars / 4 = 0 → ceil = 0
    assert estimar_completion_tokens({"tipo": "texto", "contenido": ""}) == 0

    # 5 chars / 4 = 1.25 → ceil = 2
    assert estimar_completion_tokens({"tipo": "texto", "contenido": "12345"}) == 2


# ---------------------------------------------------------------------------
# default modelo
# ---------------------------------------------------------------------------

def test_A_RF02_modelo_default():
    """A-RF-modelo-default: modelo por defecto es 'modelo-falso'."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor({"pasos": [{"tipo": "texto", "contenido": "x"}]}, reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)
    assert resultado["model"] == "modelo-falso"


# ---------------------------------------------------------------------------
# default id numérico
# ---------------------------------------------------------------------------

def test_A_RF02_id_secuencial():
    """A-RF-02-id-secuencial: id empieza en 1 y se numera por respuesta."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(
        _guion_textos(["a", "b"]),
        reloj=lambda: 1765000000,
    )
    r1 = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)
    r2 = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert r1["id"] == "falso-1"
    assert r2["id"] == "falso-2"


# ---------------------------------------------------------------------------
# EC-06: texto vacío no consume paso en streaming (se prueba en falso_streaming)
# ---------------------------------------------------------------------------

# El EC-06 completo en streaming se prueba en test_falso_streaming.py.


# ---------------------------------------------------------------------------
# RF-04: handle_chat_completion con streaming devuelve lista de eventos
# ---------------------------------------------------------------------------

def test_A_RF04_streaming_devuelve_lista():
    """A-RF-04-streaming: handle_chat_completion con streaming devuelve list[dict]."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hi"), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=False)

    assert isinstance(resultado, list)
    assert len(resultado) > 0


# ---------------------------------------------------------------------------
# RF-05: streaming con include_usage
# ---------------------------------------------------------------------------

def test_A_RF05_streaming_include_usage():
    """A-RF-05-streaming-include-usage: include_usage true genera evento con usage."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hola"), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=True)

    # El último evento debe ser "DONE"
    assert resultado[-1].get("content") == "[DONE]" or "event" in resultado[-1]

    # Debe haber un evento con usage y choices=[] antes de DONE
    has_usage_event = False
    for evento in resultado:
        if evento.get("choices") == [] and "usage" in evento:
            has_usage_event = True
    assert has_usage_event


# ---------------------------------------------------------------------------
# RF-04: streaming sin include_usage no tiene evento usage
# ---------------------------------------------------------------------------

def test_A_RF04_streaming_sin_include_usage():
    """A-RF-04-streaming-no-usage: sin include_usage no hay evento con choices=[]."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hola"), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=False)

    for evento in resultado:
        assert not (evento.get("choices") == [] and "usage" in evento)


# ---------------------------------------------------------------------------
# RF-08: retraso_ms — la respuesta contiene el campo (verificación de estructura)
# ---------------------------------------------------------------------------

def test_A_RF08_retraso_ms_presente():
    """A-RF-08-estructura: el paso con retraso_ms no altera la estructura de la respuesta."""
    from sift.falso_servidor import FalsoServidor

    guion = {
        "pasos": [
            {"tipo": "texto", "contenido": "x", "retraso_ms": 200},
        ],
    }
    servidor = FalsoServidor(guion, reloj=lambda: 1000)
    resultado = servidor.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert resultado["choices"][0]["message"]["content"] == "x"
    assert resultado["choices"][0]["finish_reason"] == "stop"
    assert "usage" in resultado


def test_A_RF08_retraso_ms_cero():
    """A-RF-08-cero: retraso_ms=0 produce la misma estructura que sin retraso_ms."""
    from sift.falso_servidor import FalsoServidor

    guion0 = {"pasos": [{"tipo": "texto", "contenido": "x", "retraso_ms": 0}]}
    guion_sin = {"pasos": [{"tipo": "texto", "contenido": "x"}]}

    srv0 = FalsoServidor(guion0, reloj=lambda: 0)
    srv_sin = FalsoServidor(guion_sin, reloj=lambda: 0)

    r0 = srv0.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)
    rsin = srv_sin.handle_chat_completion(_petición(), streaming=False, incluir_usage=False)

    assert r0["choices"][0]["message"]["content"] == rsin["choices"][0]["message"]["content"]
    assert r0["usage"] == rsin["usage"]
