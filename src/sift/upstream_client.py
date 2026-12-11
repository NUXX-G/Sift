"""Cliente HTTP del upstream.

Cubre D-02 (timeout configurable), D-07 (streaming SSE), D-08 (cabeceras).
"""

from __future__ import annotations

import json
from typing import AsyncIterator

import httpx


# ---------------------------------------------------------------------------
# Envío de peticiones no-streaming
# ---------------------------------------------------------------------------


async def enviar_peticion(
    cliente: httpx.AsyncClient,
    url: str,
    cabeceras: dict[str, str],
    cuerpo: dict,
    timeout_s: float = 600.0,
) -> httpx.Response:
    """Envía POST a *url* con las cabeceras y el cuerpo (como dict).

    Devuelve la ``Response`` de httpx.

    Lanza ``httpx.ConnectTimeout`` si no conecta a tiempo.
    Lanza ``httpx.ConnectError`` si no se puede conectar.
    """
    return await cliente.post(
        url,
        headers=cabeceras,
        content=json.dumps(cuerpo, ensure_ascii=False, separators=(",", ":")),
        timeout=timeout_s,
    )


# ---------------------------------------------------------------------------
# Streaming
# ---------------------------------------------------------------------------


async def stream_upstream(
    cliente: httpx.AsyncClient,
    url: str,
    cabeceras: dict[str, str],
    cuerpo: dict,
    timeout_s: float = 600.0,
) -> AsyncIterator[bytes]:
    """Async generator que itera chunks de la respuesta streaming (SSE).

    Cada chunk es ``bytes``.

    Si la conexión se corta a mitad, se propaga la excepción sin
    enviar ``data: [DONE]``.
    """
    async with cliente.stream(
        "POST",
        url,
        headers=cabeceras,
        content=json.dumps(cuerpo, ensure_ascii=False, separators=(",", ":")),
        timeout=timeout_s,
    ) as response:
        async for chunk in response.aiter_bytes():
            yield chunk
