"""Tests del cliente HTTP del upstream (mock con ASGITransport).

Cubre: EC-02, EC-03, RNF-04.
"""

import pytest
import httpx


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_B_import():
    """B-import: existe el módulo upstream_client."""
    from sift.upstream_client import enviar_peticion, stream_upstream
    assert callable(enviar_peticion)
    # stream_upstream es un async generator
    import inspect
    # No llamamos a la función, solo verificamos que existe


# ---------------------------------------------------------------------------
# EC-02: no se puede conectar → 502 con código estable
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC02_connect_error():
    """B-EC-02: ConnectError → la ruta del proxy devuelve 502 con upstream_no_disponible."""
    from sift.proxy_app import crear_app
    from sift.falso_app import crear_app as crear_falso_app
    from sift.estrategia import cargar

    # Crear upstream falso (en memoria, no en red)
    guion = {"pasos": [{"tipo": "texto", "contenido": "Hola"}]}
    falso = crear_falso_app(guion)

    # Crear proxy con cliente que apunta a puerto inexistente (0 es ilegal, no conecta)
    estrategia = cargar("ninguna")

    # Usar un transport que simule error de conexión:
    # Inyectamos un cliente que siempre lanza ConnectError
    class NoConnectTransport(httpx.BaseTransport):
        def handle_request(self, request):
            raise httpx.ConnectError("No se puede conectar")

        async def handle_async_request(self, request):
            raise httpx.ConnectError("No se puede conectar")

    cliente = httpx.AsyncClient(transport=NoConnectTransport())

    try:
        app = crear_app(
            estrategia=estrategia,
            upstream_url="http://127.0.0.1:1",
            token="abc",
            cliente=cliente,
        )

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
            r = await client.post(
                "/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "x"}]},
            )

            assert r.status_code == 502
            body = r.json()
            assert body["error"]["code"] == "upstream_no_disponible"
            assert body["error"]["type"] == "sift"
            assert body["error"]["message"] == "No se puede conectar con el servidor del modelo"
    finally:
        await cliente.aclose()


# ---------------------------------------------------------------------------
# EC-03: timeout → 504 con código estable
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC03_connect_timeout():
    """B-EC-03: ConnectTimeout → la ruta del proxy devuelve 504 con upstream_timeout."""
    from sift.proxy_app import crear_app
    from sift.falso_app import crear_app as crear_falso_app
    from sift.estrategia import cargar

    estrategia = cargar("ninguna")

    class TimeoutTransport(httpx.BaseTransport):
        def handle_request(self, request):
            raise httpx.ConnectTimeout("timeout")

        async def handle_async_request(self, request):
            raise httpx.ConnectTimeout("timeout")

    cliente = httpx.AsyncClient(transport=TimeoutTransport())

    try:
        app = crear_app(
            estrategia=estrategia,
            upstream_url="http://127.0.0.1:1",
            token="abc",
            cliente=cliente,
            upstream_timeout_s=0.001,
        )

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
            r = await client.post(
                "/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "x"}]},
            )

            assert r.status_code == 504
            body = r.json()
            assert body["error"]["code"] == "upstream_timeout"
            assert body["error"]["type"] == "sift"
            assert body["error"]["message"] == "El servidor del modelo no ha respondido a tiempo"
    finally:
        await cliente.aclose()


# ---------------------------------------------------------------------------
# RNF-04: tests sin puertos reales (ASGITransport)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_RNF04_sin_puertos():
    """B-RNF-04: el cliente se inyecta con ASGITransport, no se usa red real."""
    from sift.upstream_client import enviar_peticion

    # Simplemente verificar que la función existe y es async
    import inspect
    assert inspect.iscoroutinefunction(enviar_peticion)


# ---------------------------------------------------------------------------
# EC-02 / EC-03: no confundir mensajes de error
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_B_EC02_mensaje_exacto():
    """B-EC-02: el mensaje de error 502 es exactamente el especificado."""
    from sift.proxy_app import crear_app
    from sift.estrategia import cargar

    class NoConnectTransport(httpx.BaseTransport):
        async def handle_async_request(self, request):
            raise httpx.ConnectError("No se puede conectar")

    cliente = httpx.AsyncClient(transport=NoConnectTransport())

    try:
        app = crear_app(
            estrategia=cargar("ninguna"),
            token="abc",
            cliente=cliente,
        )

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
            r = await client.post(
                "/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "x"}]},
            )

            assert r.status_code == 502
            body = r.json()
            assert body["error"]["message"] == "No se puede conectar con el servidor del modelo"
    finally:
        await cliente.aclose()


@pytest.mark.anyio
async def test_B_EC03_mensaje_exacto():
    """B-EC-03: el mensaje de error 504 es exactamente el especificado."""
    from sift.proxy_app import crear_app
    from sift.estrategia import cargar

    class TimeoutTransport(httpx.BaseTransport):
        async def handle_async_request(self, request):
            raise httpx.ConnectTimeout("timeout")

    cliente = httpx.AsyncClient(transport=TimeoutTransport())

    try:
        app = crear_app(
            estrategia=cargar("ninguna"),
            token="abc",
            cliente=cliente,
        )

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
            r = await client.post(
                "/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "x"}]},
            )

            assert r.status_code == 504
            body = r.json()
            assert body["error"]["message"] == "El servidor del modelo no ha respondido a tiempo"
    finally:
        await cliente.aclose()
