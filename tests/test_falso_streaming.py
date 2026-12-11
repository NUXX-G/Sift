"""Tests de streaming del servidor falso.

Cubre: AC-04, RF-04, AC-05, RF-05, EC-06 (streaming).
"""

import json
import pytest


def _guion_texto(contenido: str, tamano_fragmento: int | None = None) -> dict:
    pasos = [{"tipo": "texto", "contenido": contenido}]
    if tamano_fragmento is not None:
        return {"tamano_fragmento": tamano_fragmento, "pasos": pasos}
    return {"pasos": pasos}


def _guion_texto_vacio_stream() -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": ""}]}


def _petición(mensajes: list[dict] | None = None) -> dict:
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
# AC-04: streaming fragmenta contenido según tamano_fragmento
# ---------------------------------------------------------------------------

def test_A_AC04_streaming_fragmentos():
    """A-AC-04: streaming fragmenta contenido según tamano_fragmento."""
    from sift.falso_servidor import FalsoServidor

    texto = "Hola mundo, esto es una prueba larga."
    tamano = 20
    servidor = FalsoServidor(_guion_texto(texto, tamano), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=False)

    # La lista debe terminar con DONE
    ultimo = resultado[-1]
    assert "DONE" in str(ultimo) or ultimo.get("content") == "[DONE]" or ultimo.get("event") == "done"

    # Extraer los eventos de contenido (fragmentos)
    # Los chunks tienen delta con parte del contenido
    fragmentos_raw: list[str] = []
    for evento in resultado:
        delta = evento.get("delta", {})
        contenido_delta = delta.get("content", "")
        if contenido_delta:
            fragmentos_raw.append(contenido_delta)

    # Unir fragmentos debe dar el texto completo
    assert "".join(fragmentos_raw) == texto

    # Cada fragmento debe tener tamano_fragmento como máximo
    for f in fragmentos_raw:
        assert len(f) <= tamano


# ---------------------------------------------------------------------------
# RF-04: estructura completa de streaming
# ---------------------------------------------------------------------------

def test_A_RF04_estructura_streaming():
    """A-RF-04-estructura: streaming tiene role, fragmentos, finish_reason, DONE."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hi"), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=False)

    # Debe tener al menos un evento con role
    tiene_role = any(
        evento.get("delta", {}).get("role") == "assistant"
        for evento in resultado
    )
    assert tiene_role

    # Debe tener finish_reason en algún evento
    tiene_finish_reason = any(
        evento.get("finish_reason") == "stop"
        for evento in resultado
    )
    assert tiene_finish_reason

    # Último evento es DONE
    ultimo = resultado[-1]
    assert "DONE" in str(ultimo)


# ---------------------------------------------------------------------------
# AC-05: include_usage genera evento usage antes de DONE
# ---------------------------------------------------------------------------

def test_A_AC05_include_usage_evento_usage():
    """A-AC-05: include_usage true manda evento con choices=[] y usage antes de DONE."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hola"), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=True)

    # Encontrar el evento con choices=[] y usage
    evento_usage_idx = None
    for i, evento in enumerate(resultado):
        if evento.get("choices") == [] and "usage" in evento:
            evento_usage_idx = i
            break

    assert evento_usage_idx is not None, "No se encontró evento con choices=[] y usage"

    # Debe estar justo antes del último evento (DONE)
    assert evento_usage_idx == len(resultado) - 2

    # Verificar que usage tiene las claves esperadas
    uso_evento = resultado[evento_usage_idx]
    usage = uso_evento["usage"]
    assert "prompt_tokens" in usage
    assert "completion_tokens" in usage
    assert "total_tokens" in usage


# ---------------------------------------------------------------------------
# RF-05: include_usage true manda evento con choices=[] y usage
# ---------------------------------------------------------------------------

def test_A_RF05_include_usage_completo():
    """A-RF-05: include_usage true manda evento con choices=[] y usage."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hola"), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=True)

    # Último es DONE
    ultimo = resultado[-1]
    assert "DONE" in str(ultimo)

    # Penúltimo tiene choices=[] y usage
    penultimo = resultado[-2]
    assert penultimo.get("choices") == []
    assert "usage" in penultimo


# ---------------------------------------------------------------------------
# EC-06: streaming con contenido vacío no genera eventos de contenido
# ---------------------------------------------------------------------------

def test_A_EC06_streaming_contenido_vacio():
    """A-EC-06: streaming con contenido vacío no genera eventos de contenido."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto_vacio_stream(), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=False)

    # No debe haber fragmentos de contenido
    fragmentos = [
        evento for evento in resultado
        if evento.get("delta", {}).get("content")
    ]
    assert len(fragmentos) == 0

    # Debe tener el evento con role
    tiene_role = any(
        evento.get("delta", {}).get("role") == "assistant"
        for evento in resultado
    )
    assert tiene_role

    # Debe tener finish_reason
    tiene_finish_reason = any(
        evento.get("finish_reason") == "stop"
        for evento in resultado
    )
    assert tiene_finish_reason

    # Termina con DONE
    assert "DONE" in str(resultado[-1])


# ---------------------------------------------------------------------------
# Streaming con herramienta: tool_calls en chunks
# ---------------------------------------------------------------------------

def test_A_AC03_streaming_herramienta():
    """A-AC-03-streaming: streaming de herramienta con tool_calls."""
    from sift.falso_servidor import FalsoServidor

    guion = {
        "pasos": [
            {
                "tipo": "herramienta",
                "llamadas": [
                    {"nombre": "read", "argumentos": {"filePath": "a.py"}},
                ],
            }
        ],
    }
    servidor = FalsoServidor(guion, reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=False)

    # Debe tener tool_calls en delta
    tiene_tool_calls = any(
        "tool_calls" in evento.get("delta", {})
        for evento in resultado
    )
    assert tiene_tool_calls


# ---------------------------------------------------------------------------
# Streaming sin include_usage: no hay evento usage
# ---------------------------------------------------------------------------

def test_A_RF05_sin_include_usage_no_usage():
    """A-RF-05-sin-usage: sin include_usage no hay evento con choices=[]."""
    from sift.falso_servidor import FalsoServidor

    servidor = FalsoServidor(_guion_texto("Hola"), reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=False)

    for evento in resultado:
        assert not (evento.get("choices") == [] and "usage" in evento)


# ---------------------------------------------------------------------------
# RF-04: tamano_fragmento por defecto (20) cuando no está en el guion
# ---------------------------------------------------------------------------

def test_A_RF04_tamano_fragmento_por_defecto():
    """A-RF-04-default: sin tamano_fragmento en guion, el por defecto es 20 y el contenido
    de 45 caracteres se fragmenta en 20, 20 y 5."""
    from sift.falso_servidor import FalsoServidor

    texto_45 = "012345678901234567890123456789012345678901234"
    guion = {"pasos": [{"tipo": "texto", "contenido": texto_45}]}
    servidor = FalsoServidor(guion, reloj=lambda: 0)
    resultado = servidor.handle_chat_completion(_petición(), streaming=True, incluir_usage=False)

    # Extraer fragmentos de contenido
    fragmentos_raw: list[str] = []
    for evento in resultado:
        contenido_delta = evento.get("delta", {}).get("content")
        if contenido_delta:
            fragmentos_raw.append(contenido_delta)

    # Deben ser 3 fragmentos de 20, 20, 5
    assert len(fragmentos_raw) == 3
    assert fragmentos_raw[0] == texto_45[0:20]
    assert fragmentos_raw[1] == texto_45[20:40]
    assert fragmentos_raw[2] == texto_45[40:45]

    # Unir debe dar el original
    assert "".join(fragmentos_raw) == texto_45
