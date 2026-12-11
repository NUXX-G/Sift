"""Aplicación FastAPI del servidor falso.

Rutas que usa el agente y los tests del benchmark:
  POST /v1/chat/completions   — responde con el siguiente paso del guion
  GET  /v1/models             — devuelve modelos registrados
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from sift.falso_servidor import FalsoServidor


# ---------------------------------------------------------------------------
# Helpers para los cuerpos de error (formato OpenAI)
# ---------------------------------------------------------------------------

def _error_openai(codigo: str, mensaje: str) -> dict:
    return {"error": {"code": codigo, "message": mensaje, "type": "sift_falso"}}


# ---------------------------------------------------------------------------
# Crear la app
# ---------------------------------------------------------------------------

def crear_app(
    guion: dict,
    reloj: Callable[[], int] | None = None,
) -> FastAPI:
    """Construye y devuelve la aplicación FastAPI del upstream falso.

    Parámetros:
        guion: dict ya parseado con "pasos" (y opcionalmente "modelo",
               "tamano_fragmento").
        reloj: callable devolviendo segundos Unix como int.
               None = reloj del sistema.
    """
    servidor = FalsoServidor(guion, reloj=reloj)
    app = FastAPI()

    # --- GET /v1/models --------------------------------------------------

    @app.get("/v1/models")
    async def v1_models():
        # Si hay modelo en el guion se usa; sino devuelve "modelo-falso"
        return servidor.listar_modelos()

    # --- POST /v1/chat/completions ---------------------------------------

    @app.post("/v1/chat/completions")
    async def v1_chat_completions(request: Request):
        # Leer el cuerpo como JSON
        try:
            cuerpo = await request.json()
        except (json.JSONDecodeError, Exception):
            return JSONResponse(
                status_code=400,
                content=_error_openai("peticion_invalida", "La petición no es JSON válido"),
            )

        streaming = cuerpo.get("stream", False)
        incluir_usage = (
            cuerpo.get("stream_options", {}).get("include_usage") is True
        )

        try:
            respuesta = servidor.handle_chat_completion(cuerpo, streaming, incluir_usage)
        except ValueError as exc:
            msg = str(exc)
            if "guion_invalido" in msg:
                return JSONResponse(
                    status_code=400,
                    content=_error_openai("guion_invalido", msg),
                )
            if "peticion_invalida" in msg:
                return JSONResponse(
                    status_code=400,
                    content=_error_openai("peticion_invalida", "La petición no tiene una lista de mensajes"),
                )
            if "guion_agotado" in msg:
                return JSONResponse(
                    status_code=500,
                    content=_error_openai("guion_agotado", "El guion no tiene más pasos"),
                )
            return JSONResponse(
                status_code=400,
                content=_error_openai("peticion_invalida", msg),
            )

        # Si la respuesta incluye error del upstream (paso de error del guion)
        if isinstance(respuesta, dict) and "_http_status" in respuesta:
            status = respuesta.pop("_http_status")
            return JSONResponse(status_code=status, content=respuesta)

        # retraso_ms: aplicar antes de construir la respuesta
        paso_actual = servidor._pasos[servidor._indice_paso - 1]
        retraso_ms = paso_actual.get("retraso_ms", 0)
        if retraso_ms and retraso_ms > 0:
            await asyncio.sleep(retraso_ms / 1000)

        if streaming:
            # Devolver como StreamingResponse
            async def event_stream():
                for evento in respuesta:  # lista de dicts y el DONE
                    if evento == "[DONE]":
                        yield "data: [DONE]\n\n"
                    else:
                        yield f"data: {json.dumps(evento, ensure_ascii=False)}\n\n"
                return
            return StreamingResponse(
                event_stream(),
                media_type="text/event-stream",
                headers={"content-type": "text/event-stream"},
            )

        return JSONResponse(content=respuesta)

    # --- GET /_falso/peticiones ---------------------------------------------

    @app.get("/_falso/peticiones")
    async def falso_peticiones():
        return servidor.listar_peticiones()

    return app
