"""Aplicación FastAPI del proxy transparente.

Cubre D-06, D-09, D-10: rutas del proxy, handler 404, salud sin upstream.
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Callable

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse

from sift import upstream_client


# ---------------------------------------------------------------------------
# Helpers de error (formato OpenAI / Sift)
# ---------------------------------------------------------------------------


def _error_json(codigo: str, mensaje: str, status: int) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": codigo, "message": mensaje, "type": "sift"}},
    )


# ---------------------------------------------------------------------------
# Cabeceras a reenviar
# ---------------------------------------------------------------------------


def _cabeceras_proxy(
    request: Request,
    token: str | None,
) -> dict[str, str]:
    """Devuelve las cabeceras que se reenvían al upstream."""
    cabeceras: dict[str, str] = {}

    # Content-Type siempre
    ct = request.headers.get("content-type")
    if ct:
        cabeceras["Content-Type"] = ct

    # Accept
    accept = request.headers.get("accept")
    if accept:
        cabeceras["Accept"] = accept

    # Authorization: usar el token del proxy (no el del cliente)
    if token is not None:
        cabeceras["Authorization"] = f"Bearer {token}"

    return cabeceras


# ---------------------------------------------------------------------------
# Crear la app
# ---------------------------------------------------------------------------


def crear_app(
    estrategia: Callable[[list[dict]], list[dict]],
    etiqueta: str | None = None,
    upstream_url: str = "",
    upstream_timeout_s: float = 600.0,
    token: str | None = None,
    cliente: httpx.AsyncClient | None = None,
) -> FastAPI:
    """Crea la aplicación FastAPI del proxy."""

    app = FastAPI()

    # Capturar en closure para las rutas
    _upstream_url = upstream_url
    _upstream_timeout_s = upstream_timeout_s
    _token = token
    _cliente = cliente

    # ------------------------------------------------------------------
    # Obtener nombre de la estrategia para /_sift/salud
    # ------------------------------------------------------------------
    _modulo = estrategia.__module__
    if _modulo.endswith("estrategia_ninguna"):
        _nombre_estrategia = "ninguna"
    else:
        _nombre_estrategia = estrategia.__name__

    # ------------------------------------------------------------------
    # Helpers internos (definidos dentro de crear_app para closure)
    # ------------------------------------------------------------------

    def _respuesta_directa(resp: httpx.Response) -> Response:
        """Convierte una ``httpx.Response`` en una ``fastapi.Response``."""
        resp_headers = dict(resp.headers)
        return Response(
            content=resp.content,
            status_code=resp.status_code,
            headers=resp_headers,
        )

    async def _chat_bloque(request: Request, cuerpo: dict) -> Response:
        """Manejo de POST /v1/chat/completions sin streaming."""
        if _cliente is None:
            return _error_json(
                "configuracion_incompleta",
                "No se puede llamar al upstream: no hay cliente HTTP",
                500,
            )

        cabeceras = _cabeceras_proxy(request, _token)

        try:
            resp = await upstream_client.enviar_peticion(
                _cliente,
                f"{_upstream_url}/v1/chat/completions",
                cabeceras,
                cuerpo,
                _upstream_timeout_s,
            )
        except httpx.ConnectError:
            return _error_json(
                "upstream_no_disponible",
                "No se puede conectar con el servidor del modelo",
                502,
            )
        except httpx.ConnectTimeout:
            return _error_json(
                "upstream_timeout",
                "El servidor del modelo no ha respondido a tiempo",
                504,
            )

        return _respuesta_directa(resp)

    async def _chat_streaming(request: Request, cuerpo: dict) -> StreamingResponse:
        """Manejo de POST /v1/chat/completions con streaming."""
        if _cliente is None:
            return _error_json(
                "configuracion_incompleta",
                "No se puede llamar al upstream: no hay cliente HTTP",
                500,
            )

        cabeceras = _cabeceras_proxy(request, _token)

        gen = _stream_chunks(
            _cliente,
            f"{_upstream_url}/v1/chat/completions",
            cabeceras,
            cuerpo,
            _upstream_timeout_s,
        )

        return StreamingResponse(
            gen,
            media_type="text/event-stream",
        )

    async def _stream_chunks(
        cliente: httpx.AsyncClient,
        url: str,
        cabeceras: dict[str, str],
        cuerpo: dict,
        timeout_s: float,
    ) -> AsyncIterator[bytes]:
        """Generator que itera los chunks del upstream."""
        async for chunk in upstream_client.stream_upstream(
            cliente, url, cabeceras, cuerpo, timeout_s
        ):
            yield chunk

    # ------------------------------------------------------------------
    # Ruta: GET /_sift/salud (no llama al upstream)
    # ------------------------------------------------------------------

    @app.get("/_sift/salud")
    async def salud():
        import sift
        return {
            "estado": "ok",
            "version": sift.__version__,
            "estrategia": _nombre_estrategia,
            "etiqueta": etiqueta,
        }

    # ------------------------------------------------------------------
    # Ruta: GET /v1/models → reenvía al upstream
    # ------------------------------------------------------------------

    @app.get("/v1/models")
    async def models_proxy():
        if _cliente is None:
            return _error_json(
                "configuracion_incompleta",
                "No se puede llamar al upstream: no hay cliente HTTP",
                500,
            )
        try:
            headers = {"Authorization": f"Bearer {_token}"} if _token else {}
            resp = await _cliente.get(
                f"{_upstream_url}/v1/models",
                headers=headers,
                timeout=_upstream_timeout_s,
            )
            return _respuesta_directa(resp)
        except httpx.ConnectError:
            return _error_json(
                "upstream_no_disponible",
                "No se puede conectar con el servidor del modelo",
                502,
            )
        except httpx.ConnectTimeout:
            return _error_json(
                "upstream_timeout",
                "El servidor del modelo no ha respondido a tiempo",
                504,
            )

    # ------------------------------------------------------------------
    # Ruta: POST /v1/chat/completions
    # ------------------------------------------------------------------

    @app.post("/v1/chat/completions")
    async def chat_completions(request: Request):
        # Validar JSON
        try:
            cuerpo = json.loads(await request.body())
        except Exception:
            return _error_json(
                "peticion_invalida",
                "La petición no es JSON válido",
                400,
            )

        # Validar messages
        if not isinstance(cuerpo.get("messages"), list):
            return _error_json(
                "peticion_invalida",
                "La petición no tiene una lista de mensajes",
                400,
            )

        # Determinar si es streaming
        es_streaming = cuerpo.get("stream", False) is True

        if es_streaming:
            return await _chat_streaming(request, cuerpo)
        else:
            return await _chat_bloque(request, cuerpo)

    # ------------------------------------------------------------------
    # Handler 404 personalizado
    # ------------------------------------------------------------------

    @app.exception_handler(404)
    async def _handle_404(request: Request, exc):  # noqa: ARG001
        return _error_json(
            "ruta_desconocida",
            "Ruta no soportada por Sift",
            404,
        )

    return app
