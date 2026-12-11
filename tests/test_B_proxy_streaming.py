"""Tests de streaming SSE del proxy.

Cubre: RF-06, RF-12, AC-04, AC-05, EC-06.
"""

import pytest
import httpx


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _guion_texto(contenido: str) -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": contenido}]}


def _guion_texto_fragmentado(
    contenido: str, tamano_fragmento: int = 20,
) -> dict:
    """Guion con un paso de tipo texto; el upstream falso se encarga de
    fragmentar la respuesta en streaming según tamano_fragmento."""
    return {"pasos": [{"tipo": "texto", "contenido": contenido}],
            "tamano_fragmento": tamano_fragmento}


def _crear_proxy(estrategia, etiqueta=None, upstream_url="",
                 token=None, cliente=None, upstream_timeout_s=600.0):
    from sift.proxy_app import crear_app
    return crear_app(
        estrategia=estrategia,
        etiqueta=etiqueta,
        upstream_url=upstream_url or "http://127.0.0.1:8790",
        upstream_timeout_s=upstream_timeout_s,
        token=token,
        cliente=cliente,
    )


def _crear_upstream(guion: dict):
    from sift.falso_app import crear_app as crear_falso_app
    return crear_falso_app(guion)


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_B_import():
    from sift.proxy_app import crear_app
    assert callable(crear_app)


# ---------------------------------------------------------------------------
# AC-04: streaming → event: message, data con fragmento
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC04_chunk_message():
    """B-AC-04: streaming → event: message, data con fragmento."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto_fragmentado("Primer segundo trozo", tamano_fragmento=10)
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": True,
            },
        ) as r:
            assert r.status_code == 200
            lines = []
            async for line in r.aiter_lines():
                lines.append(line)

            # Debe haber al menos un chunk de mensaje
            mensajes_chunk = [l for l in lines if l.startswith("data:")]
            assert len(mensajes_chunk) > 0

            # Los datos deben contener "Primer"
            datos_chunk = [l[5:].strip() for l in mensajes_chunk]
            # Cada dato es JSON con delta.content
            contenido_total = ""
            for dato in datos_chunk:
                import json
                obj = json.loads(dato)
                delta = obj.get("choices", [{}])[0].get("delta", {})
                if delta.get("content"):
                    contenido_total += delta["content"]

            assert "Primer" in contenido_total


# ---------------------------------------------------------------------------
# AC-05: stream_options.include_usage → event: usage en último chunk
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC05_usage_chunk():
    """B-AC-05: stream_options.include_usage=true → event: usage al final."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": True,
                "stream_options": {"include_usage": True},
            },
        ) as r:
            assert r.status_code == 200

            datos = []
            async for line in r.aiter_lines():
                if line.startswith("data:"):
                    import json
                    datos.append(json.loads(line[5:].strip()))

            # Último evento debe tener usage
            assert len(datos) > 0
            ultimo = datos[-1]
            assert "usage" in ultimo


# ---------------------------------------------------------------------------
# RF-06: streaming detecta stream=true y devuelve StreamingResponse
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF06_stream_true():
    """B-RF-06: con stream=true se devuelve streaming."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        r = await client.post(
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": True,
            },
        )

        assert r.status_code == 200
        assert "text/event-stream" in r.headers.get("content-type", "")


# ---------------------------------------------------------------------------
# RF-06: streaming sin stream (false) → no es streaming
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF06_stream_false():
    """B-RF-06: sin stream → respuesta normal JSON."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        r = await client.post(
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": False,
            },
        )

        assert r.status_code == 200
        assert "text/event-stream" not in r.headers.get("content-type", "")
        body = r.json()
        assert body["choices"][0]["message"]["content"] == "Hola"


# ---------------------------------------------------------------------------
# RF-12: streaming envía cada fragmento como evento
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF12_fragmentos_streaming():
    """B-RF-12: cada fragmento se envía como evento SSE separado."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto_fragmentado("ABC", tamano_fragmento=1)
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": True,
            },
        ) as r:
            assert r.status_code == 200

            import json
            chunks_recibidos = []
            async for line in r.aiter_lines():
                if line.startswith("data:"):
                    datos = json.loads(line[5:].strip())
                    for choice in datos.get("choices", []):
                        delta = choice.get("delta", {})
                        if delta.get("content"):
                            chunks_recibidos.append(delta["content"])

            assert "A" in chunks_recibidos
            assert "B" in chunks_recibidos
            assert "C" in chunks_recibidos


# ---------------------------------------------------------------------------
# EC-06: stream=true sin include_usage → sin evento usage
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC06_stream_usage_false():
    """B-EC-06: stream=true sin include_usage → no hay evento usage."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": True,
            },
        ) as r:
            assert r.status_code == 200

            import json
            tiene_usage = False
            async for line in r.aiter_lines():
                if line.startswith("data:"):
                    datos = json.loads(line[5:].strip())
                    if "usage" in datos:
                        tiene_usage = True

            assert tiene_usage is False


# ---------------------------------------------------------------------------
# RF-12: eventos DONE
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF12_evento_done():
    """B-RF-12: el último evento de streaming es [DONE]."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": True,
            },
        ) as r:
            assert r.status_code == 200

            tiene_done = False
            async for line in r.aiter_lines():
                if line.strip() == "data: [DONE]":
                    tiene_done = True

            assert tiene_done is True


# ---------------------------------------------------------------------------
# RF-06: streaming envía cada fragmento como evento SSE
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF06_eventos_sse():
    """B-RF-06: cada fragmento se envía como evento SSE."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto_fragmentado("x", tamano_fragmento=1)
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": True,
            },
        ) as r:
            assert r.status_code == 200
            # Debe ser text/event-stream
            ct = r.headers.get("content-type", "")
            assert "text/event-stream" in ct


# ---------------------------------------------------------------------------
# EC-06: sin stream ni stream_options → no hay usage
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC06_sin_stream():
    """B-EC-06: sin stream → no se envían chunks."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )

        assert r.status_code == 200
        body = r.json()
        # Respuesta no-streaming normal
        assert "choices" in body
        assert "text/event-stream" not in r.headers.get("content-type", "")


# ---------------------------------------------------------------------------
# EC-06: stream_options con otro campo → no activa include_usage
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC06_stream_options_sin_include():
    """B-EC-06: stream_options sin include_usage → no envía usage."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso), base_url='http://test'),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "x"}],
                "stream": True,
                "stream_options": {"algo_mas": True},
            },
        ) as r:
            assert r.status_code == 200

            import json
            tiene_usage = False
            async for line in r.aiter_lines():
                if line.startswith("data:"):
                    datos = json.loads(line[5:].strip())
                    if "usage" in datos:
                        tiene_usage = True

            assert tiene_usage is False
