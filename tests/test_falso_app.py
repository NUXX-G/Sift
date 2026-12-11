"""Tests de las rutas HTTP del upstream falso con httpx.ASGITransport.

Cubre: RF-01, RF-02, RF-03, RF-04, RF-06, RF-09, RF-10, AC-08, AC-09,
      AC-10, EC-01, EC-02, EC-03, EC-05.
"""

import json
import time

import pytest
import httpx


def _guion_texto(contenido: str = "Hola") -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": contenido}]}


def _guion_textos(secuencia: list[str]) -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": c} for c in secuencia]}


def _guion_con_models() -> dict:
    return {"modelo": "qwen-falso", "pasos": [{"tipo": "texto", "contenido": "x"}]}


# ---------------------------------------------------------------------------
# Helper para crear la app
# ---------------------------------------------------------------------------

def _crear_app(guion: dict, reloj: callable | None = None):
    from sift.falso_app import crear_app
    return crear_app(guion, reloj=reloj)


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_A_import_crear_app():
    from sift.falso_app import crear_app
    assert callable(crear_app)


# ---------------------------------------------------------------------------
# RF-01: consume pasos en orden (2 peticiones)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF01_consume_pasos_en_ordena():
    """A-RF-01: consume pasos en orden."""
    app = _crear_app(_guion_textos(["uno", "dos"]))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "a"}]})
        r2 = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "b"}]})

        assert r1.status_code == 200
        assert r2.status_code == 200

        j1 = r1.json()
        j2 = r2.json()

        assert j1["choices"][0]["message"]["content"] == "uno"
        assert j2["choices"][0]["message"]["content"] == "dos"


# ---------------------------------------------------------------------------
# RF-02: estructura completa de respuesta no-streaming (HTTP)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF02_estructura_http():
    """A-RF-02-http: estructura completa de respuesta no-streaming por HTTP."""
    app = _crear_app(_guion_texto("Hola"))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})

        assert r.status_code == 200
        j = r.json()
        assert j["object"] == "chat.completion"
        assert j["id"].startswith("falso-")
        assert "created" in j
        assert "model" in j
        assert j["choices"][0]["index"] == 0
        assert j["choices"][0]["message"]["role"] == "assistant"
        assert "usage" in j
        assert "prompt_tokens" in j["usage"]


# ---------------------------------------------------------------------------
# RF-03: tool_calls por HTTP
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF03_http_tool_calls():
    """A-RF-03-http: tool_calls por HTTP."""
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
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})

        assert r.status_code == 200
        j = r.json()
        assert j["choices"][0]["message"]["content"] is None
        assert j["choices"][0]["message"]["tool_calls"][0]["id"] == "call_1"
        assert j["choices"][0]["finish_reason"] == "tool_calls"


# ---------------------------------------------------------------------------
# RF-06: paso de error responde 503 sin streaming
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF06_paso_error():
    """A-RF-06: paso de error responde estado y cuerpo sin streaming."""
    guion = {
        "pasos": [
            {
                "tipo": "error",
                "estado": 503,
                "cuerpo": {"error": {"message": "ocupado"}},
            }
        ],
    }
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})

        assert r.status_code == 503
        j = r.json()
        assert j == {"error": {"message": "ocupado"}}


# ---------------------------------------------------------------------------
# RF-06: error respeta el orden del guion (el paso se consume)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF06_consumo_paso_error():
    """A-RF-06-consumo: el paso de error se consume y el siguiente se usa."""
    guion = {
        "pasos": [
            {"tipo": "error", "estado": 503, "cuerpo": {"error": {"message": "ocupado"}}},
            {"tipo": "texto", "contenido": "recuperado"},
        ],
    }
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})
        r2 = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "y"}]})

        assert r1.status_code == 503
        assert r2.status_code == 200
        assert r2.json()["choices"][0]["message"]["content"] == "recuperado"


# ---------------------------------------------------------------------------
# RF-09: guarda peticiones en GET /_falso/peticiones
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF09_guarda_peticiones():
    """A-RF-09: guarda peticiones en GET /_falso/peticiones."""
    app = _crear_app(_guion_textos(["a", "b"]))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})
        await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "y"}]})

        r = await client.get("/_falso/peticiones")
        assert r.status_code == 200
        peticiones = r.json()
        assert len(peticiones) == 2


# ---------------------------------------------------------------------------
# RF-10: GET /v1/models
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF10_models():
    """A-RF-10: GET /v1/models devuelve modelo del guion."""
    guion = {"modelo": "mi-modelo", "pasos": [{"tipo": "texto", "contenido": "x"}]}
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/v1/models")

        assert r.status_code == 200
        j = r.json()
        assert j["object"] == "list"
        assert len(j["data"]) == 1
        assert j["data"][0]["id"] == "mi-modelo"
        assert j["data"][0]["object"] == "model"


# ---------------------------------------------------------------------------
# AC-08: GET /_falso/peticiones devuelve en orden
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_AC08_peticiones_en_ordena():
    """A-AC-08: GET /_falso/peticiones devuelve cuerpos en orden."""
    app = _crear_app(_guion_textos(["a", "b", "c"]))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})
        await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "y"}]})
        await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "z"}]})

        r = await client.get("/_falso/peticiones")
        peticiones = r.json()
        assert len(peticiones) == 3

        # Verificar orden
        cuerpos = [p["cuerpo"]["messages"] for p in peticiones]
        assert cuerpos[0][0]["content"] == "x"
        assert cuerpos[1][0]["content"] == "y"
        assert cuerpos[2][0]["content"] == "z"


# ---------------------------------------------------------------------------
# AC-09: modelo personalizado en GET /v1/models
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_AC09_modelo_personalizado():
    """A-AC-09: GET /v1/models con modelo personalizado."""
    guion = {"modelo": "qwen-falso", "pasos": [{"tipo": "texto", "contenido": "x"}]}
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/v1/models")
        j = r.json()
        assert j["data"][0]["id"] == "qwen-falso"


# ---------------------------------------------------------------------------
# AC-10: created usa reloj fijado
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_AC10_created_reloj_fijado():
    """A-AC-10: created usa el valor del reloj fijado."""
    reloj_fijo = 1765000000
    app = _crear_app(_guion_texto("Hola"), reloj=lambda: reloj_fijo)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})

        assert r.status_code == 200
        j = r.json()
        assert j["created"] == reloj_fijo


# ---------------------------------------------------------------------------
# EC-01: guion agotado → 500
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_EC01_guion_agotado_http():
    """A-EC-01: guion agotado responde 500 con error estructurado."""
    app = _crear_app(_guion_texto("Hola"))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})
        r = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})

        assert r.status_code == 500
        j = r.json()
        assert "error" in j
        assert j["error"]["code"] == "guion_agotado"
        assert j["error"]["type"] == "sift_falso"


# ---------------------------------------------------------------------------
# EC-02: petición sin JSON válido → 400
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_EC02_json_invalido():
    """A-EC-02: petición sin JSON válido responde 400."""
    app = _crear_app(_guion_texto("Hola"))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            content="no es json",
            headers={"content-type": "application/json"},
        )

        assert r.status_code == 400
        j = r.json()
        assert j["error"]["code"] == "peticion_invalida"
        assert "La petición no es JSON válido" in j["error"]["message"]


# ---------------------------------------------------------------------------
# EC-03: JSON sin lista messages → 400
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_EC03_sin_mensajes():
    """A-EC-03: JSON sin messages responde 400."""
    app = _crear_app(_guion_texto("Hola"))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/v1/chat/completions", json={"not_messages": "x"})

        assert r.status_code == 400
        j = r.json()
        assert j["error"]["code"] == "peticion_invalida"
        assert "La petición no tiene una lista de mensajes" in j["error"]["message"]


# ---------------------------------------------------------------------------
# EC-05: petición de error se guarda en /_falso/peticiones
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_EC05_error_se_guarda():
    """A-EC-05: petición de error se guarda en GET /_falso/peticiones."""
    guion = {
        "pasos": [
            {"tipo": "error", "estado": 503, "cuerpo": {"error": {"message": "ocupado"}}},
        ],
    }
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r_error = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})
        assert r_error.status_code == 503

        r_list = await client.get("/_falso/peticiones")
        peticiones = r_list.json()
        assert len(peticiones) == 1

        # La petición guardada debe tener el cuerpo original
        assert "cuerpo" in peticiones[0]
        assert peticiones[0]["cuerpo"]["messages"][0]["content"] == "x"


# ---------------------------------------------------------------------------
# Streaming por HTTP (RF-04)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF04_streaming_http():
    """A-RF-04-http: streaming por HTTP devuelve text/event-stream."""
    guion = _guion_texto("Hola")
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}], "stream": True},
        ) as r:
            assert r.status_code == 200
            assert "text/event-stream" in r.headers.get("content-type", "")
            # Leer eventos SSE
            eventos = []
            async for line in r.aiter_lines():
                eventos.append(line)
            # Debe incluir [DONE]
            assert any("DONE" in line for line in eventos)


# ---------------------------------------------------------------------------
# EC-02 no consume paso
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_EC02_no_consume_paso():
    """A-EC-02-no-consumo: petición JSON inválida no consume el paso del guion."""
    app = _crear_app(_guion_textos(["primero", "segundo"]))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # Petición inválida → no consume
        r_bad = await client.post(
            "/v1/chat/completions",
            content="no es json",
            headers={"content-type": "application/json"},
        )
        assert r_bad.status_code == 400

        # La siguiente petición válida debe obtener el primer paso
        r_ok = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})
        j = r_ok.json()
        assert j["choices"][0]["message"]["content"] == "primero"


# ---------------------------------------------------------------------------
# EC-03 no consume paso
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_EC03_no_consume_paso():
    """A-EC-03-no-consumo: JSON sin messages no consume el paso del guion."""
    app = _crear_app(_guion_textos(["primero", "segundo"]))

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r_bad = await client.post("/v1/chat/completions", json={"not_messages": "x"})
        assert r_bad.status_code == 400

        r_ok = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "x"}]})
        j = r_ok.json()
        assert j["choices"][0]["message"]["content"] == "primero"


# ---------------------------------------------------------------------------
# default modelo por defecto (modelo-falso)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF10_modelo_default():
    """A-RF-10-default: GET /v1/models sin modelo en guion usa 'modelo-falso'."""
    app = _crear_app({"pasos": [{"tipo": "texto", "contenido": "x"}]})

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/v1/models")
        j = r.json()
        assert j["data"][0]["id"] == "modelo-falso"


# ---------------------------------------------------------------------------
# RF-08: retraso_ms — espera antes del primer byte
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF08_retraso_ms():
    """A-RF-08: un paso con retraso_ms=200 tarda al menos 0.2 s en responder."""
    guion = {
        "pasos": [
            {"tipo": "texto", "contenido": "x", "retraso_ms": 200},
        ],
    }
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        t0 = time.monotonic()
        r = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hola"}]})
        t1 = time.monotonic()

        elapsed = t1 - t0
        assert elapsed >= 0.15  # margen para la sobrecarga del proceso
        assert r.status_code == 200
        assert r.json()["choices"][0]["message"]["content"] == "x"


@pytest.mark.anyio
async def test_A_RF08_retraso_cero():
    """A-RF-08-cero: retraso_ms=0 no añade demora perceptible."""
    guion = {
        "pasos": [
            {"tipo": "texto", "contenido": "x", "retraso_ms": 0},
        ],
    }
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        t0 = time.monotonic()
        r = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hola"}]})
        t1 = time.monotonic()

        elapsed = t1 - t0
        assert r.status_code == 200
        assert elapsed < 1.0  # sin retraso debe ser muy rápido


# ---------------------------------------------------------------------------
# RF-07: cached_tokens se transmite por HTTP
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_A_RF07_cached_tokens_http():
    """A-RF-07-cached: un paso con cached_tokens=100 debe devolver
    usage.prompt_tokens_details.cached_tokens=100."""
    guion = {
        "pasos": [
            {"tipo": "texto", "contenido": "x", "cached_tokens": 100},
        ],
    }
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hola"}]})

        assert r.status_code == 200
        j = r.json()
        assert j["usage"]["prompt_tokens_details"]["cached_tokens"] == 100


@pytest.mark.anyio
async def test_A_RF08_retraso_streaming():
    """A-RF-08-streaming: retraso_ms aplica antes del primer byte en streaming."""
    guion = {
        "tamano_fragmento": 100,
        "pasos": [
            {"tipo": "texto", "contenido": "x", "retraso_ms": 200},
        ],
    }
    app = _crear_app(guion)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        t0 = time.monotonic()
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "hola"}], "stream": True},
        ) as r:
            t1 = time.monotonic()

            elapsed = t1 - t0
            assert elapsed >= 0.15
            assert r.headers["content-type"] == "text/event-stream"
            # Leer el body completo para validarlo
            body = ""
            async for line in r.aiter_lines():
                body += line + "\n"
            assert "[DONE]" in body
