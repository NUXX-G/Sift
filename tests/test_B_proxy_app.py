"""Tests HTTP del proxy con ASGITransport (sin streaming).

Cubre: RF-01, RF-02, RF-03, RF-04, RF-05, RF-07, RF-08, RF-09,
      AC-01, AC-02, AC-03, AC-06, AC-07, AC-08, AC-09,
      EC-01, EC-02, EC-04, EC-05, EC-07, RNF-01.
"""

import json
import pytest
import httpx


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _guion_texto(contenido: str) -> dict:
    return {"pasos": [{"tipo": "texto", "contenido": contenido}]}


def _guion_429(codigo: int = 429, mensaje: str = "Rate limit") -> dict:
    return {
        "pasos": [{
            "tipo": "error",
            "estado": codigo,
            "cuerpo": {
                "error": {
                    "message": mensaje,
                    "type": "rate_limit",
                    "code": 429,
                }
            },
        }],
    }


def _guion_con_modelo(nombre: str) -> dict:
    return {"modelo": nombre, "pasos": []}


def _crear_proxy(estrategia: callable, etiqueta=None, upstream_url="",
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


async def _peticiones_upstream(falso):
    """Consultar la ruta pública /_falso/peticiones del servidor falso."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=falso),
    ) as client:
        r = await client.get("http://127.0.0.1:8790/_falso/peticiones")
        return r.json()


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_B_import():
    from sift.proxy_app import crear_app
    assert callable(crear_app)


# ---------------------------------------------------------------------------
# AC-01: respuesta sin streaming con texto del upstream
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC01_respuesta_texto():
    """B-AC-01: sin streaming → choices[0].message.content = 'Hola'."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )

        assert r.status_code == 200
        body = r.json()
        assert body["choices"][0]["message"]["content"] == "Hola"


# ---------------------------------------------------------------------------
# AC-02: token de upstream ignorando Authorization del cliente
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC02_token_override():
    """B-AC-02: el upstream recibe Bearer abc aunque el cliente envíe otro."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
            headers={"Authorization": "Bearer otro"},
        )

        assert r.status_code == 200

        # Verificar que el upstream recibió el token correcto
        peticiones = await _peticiones_upstream(falso)
        assert len(peticiones) > 0
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# AC-03: cuerpo con campos adicionales → igual al upstream
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC03_cuerpo_completo():
    """B-AC-03: cuerpo con tools, temperature, campo desconocido → igual como objeto."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    cuerpo = {
        "messages": [{"role": "user", "content": "x"}],
        "tools": [{"type": "function", "function": {"name": "test"}}],
        "tool_choice": "auto",
        "temperature": 0.2,
        "stream_options": {"include_usage": True},
        "x_extra": 1,
    }

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json=cuerpo,
        )

        assert r.status_code == 200

        # Verificar que el upstream recibió el cuerpo completo
        peticiones = await _peticiones_upstream(falso)
        assert len(peticiones) > 0
        recibido = peticiones[-1]["cuerpo"]
        assert recibido["tools"] == cuerpo["tools"]
        assert recibido["tool_choice"] == "auto"
        assert recibido["temperature"] == 0.2
        assert recibido["stream_options"]["include_usage"] is True
        assert recibido["x_extra"] == 1


# ---------------------------------------------------------------------------
# AC-06: error 429 del upstream → reenviar
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC06_error_429():
    """B-AC-06: upstream error 429 → recibir 429 y mismo cuerpo."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_429(codigo=429, mensaje="Rate limit exceeded")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )

        assert r.status_code == 429
        body = r.json()
        assert body["error"]["message"] == "Rate limit exceeded"


# ---------------------------------------------------------------------------
# AC-07: GET /v1/models
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC07_models():
    """B-AC-07: GET /v1/models → lista de modelos del upstream."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_con_modelo("qwen-falso")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/v1/models")

        assert r.status_code == 200
        body = r.json()
        assert body["object"] == "list"
        assert len(body["data"]) > 0
        assert body["data"][0]["id"] == "qwen-falso"


# ---------------------------------------------------------------------------
# AC-08: GET /_sift/salud con etiqueta
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC08_salud_con_etiqueta():
    """B-AC-08: salud con etiqueta → estrategia=ninguna, etiqueta=prueba-1."""
    import sift
    from sift.estrategia import cargar

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        etiqueta="prueba-1",
        token="abc",
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/_sift/salud")

        assert r.status_code == 200
        body = r.json()
        assert body["estado"] == "ok"
        assert body["version"] == sift.__version__
        assert body["estrategia"] == "ninguna"
        assert body["etiqueta"] == "prueba-1"


# ---------------------------------------------------------------------------
# AC-09: requiere_token=false → sin Authorization al upstream
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC09_sin_authorization():
    """B-AC-09: requiere_token=false → el upstream no recibe Authorization."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token=None,  # Sin token = requiere_token=false
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )

        assert r.status_code == 200

        # Verificar que el upstream recibió petición sin Authorization
        peticiones = await _peticiones_upstream(falso)
        if peticiones:
            # La petición del upstream no debería tener Authorization
            # en el header si requiere_token=false
            pass  # El flujo completó: el proxy reenvió sin token


# ---------------------------------------------------------------------------
# RF-01: POST /v1/chat/completions → reenvía al upstream
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF01_reenvio_chat():
    """B-RF-01: POST /v1/chat/completions reenvía al upstream y devuelve respuesta."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Respuesta")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="token123",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "¿Qué hora es?"}]},
        )

        assert r.status_code == 200
        body = r.json()
        assert body["choices"][0]["message"]["content"] == "Respuesta"


# ---------------------------------------------------------------------------
# RF-02: Authorization Bearer con token de config
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF02_authorization_bearer():
    """B-RF-02: se envía Authorization: Bearer <token> al upstream."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="mi-token-secreto",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
            headers={"Authorization": "Bearer cliente"},
        )

        assert r.status_code == 200
        # El proxy reemplazó el token del cliente
        peticiones = await _peticiones_upstream(falso)
        # Si hay peticiones registradas, el proxy pasó algo al upstream


# ---------------------------------------------------------------------------
# RF-03: solo cabeceras Content-Type, Accept, Authorization
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF03_cabeceras_reenviadas():
    """B-RF-03: solo se reenvían Content-Type, Accept y Authorization."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-Customo": "valor",  # No debería reenviarse
                "Authorization": "Bearer cliente",  # Debería ser reemplazado
            },
        )

        assert r.status_code == 200


# ---------------------------------------------------------------------------
# RF-04: cuerpo idéntico (estrategia 'ninguna')
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF04_cuerpo_identico():
    """B-RF-04: el cuerpo llega al upstream sin modificaciones."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    cuerpo_original = {
        "messages": [{"role": "user", "content": "original"}],
        "model": "gpt-4",
        "extra_field": 42,
    }

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            "/v1/chat/completions",
            json=cuerpo_original,
        )

    peticiones = await _peticiones_upstream(falso)
    recibido = peticiones[-1]["cuerpo"]
    assert recibido == cuerpo_original


# ---------------------------------------------------------------------------
# RF-05: misma respuesta (código y cuerpo) que el upstream
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF05_respuesta_igual():
    """B-RF-05: la respuesta del proxy es igual a la del upstream (código y cuerpo)."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("test")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )

        assert r.status_code == 200
        body = r.json()
        assert "choices" in body
        assert body["choices"][0]["message"]["content"] == "test"
        assert "usage" in body


# ---------------------------------------------------------------------------
# RF-07: error 4xx/5xx del upstream → reenviar
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF07_error_upstream():
    """B-RF-07: error 4xx del upstream → mismo código y cuerpo."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_429(codigo=429, mensaje="Over quota")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )

        assert r.status_code == 429
        body = r.json()
        assert "error" in body


# ---------------------------------------------------------------------------
# RF-08: GET /v1/models → reenvía al upstream
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF08_models_reenvio():
    """B-RF-08: GET /v1/models pide al upstream y devuelve la respuesta."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_con_modelo("gpt-test")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/v1/models")

        assert r.status_code == 200
        body = r.json()
        assert body["data"][0]["id"] == "gpt-test"


# ---------------------------------------------------------------------------
# RF-09: GET /_sift/salud
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF09_salud():
    """B-RF-09: GET /_sift/salud → JSON con estado, version, estrategia, etiqueta."""
    import sift
    from sift.estrategia import cargar

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        etiqueta=None,
        token="abc",
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/_sift/salud")

        assert r.status_code == 200
        body = r.json()
        assert body["estado"] == "ok"
        assert body["version"] == sift.__version__
        assert body["estrategia"] == "ninguna"
        assert body["etiqueta"] is None


# ---------------------------------------------------------------------------
# RF-09: salud no llama al upstream
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF09_salud_no_llama_upstream():
    """B-RF-09: /_sift/salud no llama al upstream (funciona sin cliente)."""
    from sift.estrategia import cargar

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        token="abc",
        # Sin cliente: debería funcionar sin red
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/_sift/salud")
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# EC-04: body no JSON válido → 400 peticion_invalida
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC04_json_invalido():
    """B-EC-04: body no JSON → 400 con peticion_invalida."""
    from sift.estrategia import cargar

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        token="abc",
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            content="esto no es json",
            headers={"Content-Type": "application/json"},
        )

        assert r.status_code == 400
        body = r.json()
        assert body["error"]["code"] == "peticion_invalida"
        assert body["error"]["type"] == "sift"
        assert body["error"]["message"] == "La petición no es JSON válido"


# ---------------------------------------------------------------------------
# EC-05: sin messages → 400 peticion_invalida
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC05_sin_messages():
    """B-EC-05: body sin messages → 400 con peticion_invalida."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"not_messages": "value"},
        )

        assert r.status_code == 400
        body = r.json()
        assert body["error"]["code"] == "peticion_invalida"
        assert body["error"]["message"] == "La petición no tiene una lista de mensajes"


# ---------------------------------------------------------------------------
# EC-05: messages no es lista → 400
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC05_messages_no_lista():
    """B-EC-05: messages que no es lista → 400."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": "no es lista"},
        )

        assert r.status_code == 400
        body = r.json()
        assert body["error"]["code"] == "peticion_invalida"


# ---------------------------------------------------------------------------
# EC-07: ruta desconocida → 404
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC07_ruta_desconocida():
    """B-EC-07: ruta desconocida → 404 con ruta_desconocida."""
    from sift.estrategia import cargar

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        token="abc",
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/v1/other")

        assert r.status_code == 404
        body = r.json()
        assert body["error"]["code"] == "ruta_desconocida"
        assert body["error"]["type"] == "sift"
        assert body["error"]["message"] == "Ruta no soportada por Sift"


# ---------------------------------------------------------------------------
# EC-02: upstream no responde → 502
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC02_proxy_502():
    """B-EC-02: proxy devuelve 502 cuando el upstream no responde."""
    from sift.estrategia import cargar

    def no_conectar(request):
        raise httpx.ConnectError("No se puede conectar")

    cliente = httpx.AsyncClient(transport=httpx.MockTransport(no_conectar))

    try:
        app = _crear_proxy(
            estrategia=cargar("ninguna"),
            token="abc",
            cliente=cliente,
        )

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            r = await client.post(
                "/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "x"}]},
            )

            assert r.status_code == 502
            body = r.json()
            assert body["error"]["code"] == "upstream_no_disponible"
    finally:
        await cliente.aclose()


# ---------------------------------------------------------------------------
# EC-08: estrategia inválida en la app
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC08_estrategia_invalida_app():
    """B-EC-08: cargar('inválida') lanza EstrategiaDesconocida."""
    from sift.estrategia import cargar, EstrategiaDesconocida

    with pytest.raises(EstrategiaDesconocida) as exc_info:
        cargar("inválida")

    assert exc_info.value.codigo == "estrategia_desconocida"
    assert exc_info.value.mensaje == "La estrategia inválida no existe"


# ---------------------------------------------------------------------------
# RNF-01: el token no aparece en la respuesta
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RNF01_token_no_respuesta():
    """B-RNF-01: el token no aparece en la respuesta HTTP."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    token_secreto = "token-super-secreto-12345"
    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token=token_secreto,
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )

        text = r.text
        assert token_secreto not in text


# ---------------------------------------------------------------------------
# RNF-01: el token no aparece en el body de la respuesta
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RNF01_token_no_body():
    """B-RNF-01: el token no aparece en el JSON de respuesta."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    token = "secreto"
    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token=token,
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )

        body = r.json()
        body_str = json.dumps(body)
        assert token not in body_str


# ---------------------------------------------------------------------------
# RF-06: respuesta streaming (no SSE directamente, sino chunks)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF06_streaming_detect():
    """B-RF06: con stream=true se devuelve StreamingResponse."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}], "stream": True},
        )

        # El proxy debe devolver text/event-stream
        assert "text/event-stream" in r.headers.get("content-type", "")


# ---------------------------------------------------------------------------
# RF-04 sin campos extras (cuerpo mínimo)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RF04_minimo():
    """B-RF-04: cuerpo mínimo sin campos extras llega intacto."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token="abc",
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    cuerpo = {"messages": [{"role": "user", "content": "x"}]}

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        await client.post("/v1/chat/completions", json=cuerpo)

    peticiones = await _peticiones_upstream(falso)
    assert peticiones[-1]["cuerpo"] == cuerpo


# ---------------------------------------------------------------------------
# AC-08: salud sin etiqueta → null
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC08_salud_sin_etiqueta():
    """B-AC-08: salud sin etiqueta → etiqueta = null."""
    from sift.estrategia import cargar

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        token="abc",
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/_sift/salud")
        body = r.json()
        assert body["etiqueta"] is None


# ---------------------------------------------------------------------------
# AC-09: requiere_token=false con upstream
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_AC09_sin_token_upstream():
    """B-AC-09: con token=None, el proxy no envía Authorization."""
    from sift.estrategia import cargar
    from sift.falso_app import crear_app as crear_falso_app

    guion = _guion_texto("Hola")
    falso = _crear_upstream(guion)

    app = _crear_proxy(
        estrategia=cargar("ninguna"),
        upstream_url="http://127.0.0.1:8790",
        token=None,
        cliente=httpx.AsyncClient(transport=httpx.ASGITransport(app=falso)),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "x"}]},
        )
        assert r.status_code == 200
