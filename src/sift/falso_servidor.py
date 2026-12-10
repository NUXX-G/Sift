"""Lógica pura del servidor falso: guion, pasos, estimación de tokens y respuestas.

No hace I/O ni peticiones de red.
"""

from __future__ import annotations

import json
import math
import time
from typing import Callable

# ---------------------------------------------------------------------------
# Estimación de tokens
# ---------------------------------------------------------------------------


def estimar_prompt_tokens(messages: list[dict]) -> int:
    """Calcula prompt_tokens = ceil(len(serializado) / 4)."""
    serializado = json.dumps(messages, ensure_ascii=False, separators=(",", ":"))
    return math.ceil(len(serializado) / 4)


def estimar_completion_tokens(paso: dict) -> int:
    """Calcula completion_tokens del paso actual.

    - texto: ceil(len(contenido) / 4)
    - herramienta: ceil(len(concatenación de args serializados) / 4)
    """
    if paso.get("tipo") == "herramienta":
        partes: list[str] = []
        for llamada in paso.get("llamadas", []):
            args_serializados = json.dumps(
                llamada.get("argumentos", {}),
                ensure_ascii=False,
                separators=(",", ":"),
            )
            partes.append(args_serializados)
        concatenado = "".join(partes)
        return math.ceil(len(concatenado) / 4)
    # texto (incluye vacío)
    contenido = paso.get("contenido", "")
    return math.ceil(len(contenido) / 4)


# ---------------------------------------------------------------------------
# Validación del guion
# ---------------------------------------------------------------------------

_TIPOS_VALIDOS = {"texto", "herramienta", "error"}


def _validar_guion(guion: dict) -> None:
    """Lanza ValueError si el guion no es válido."""
    if "pasos" not in guion:
        raise ValueError("guion_invalido: falta la clave 'pasos'")
    pasos = guion["pasos"]
    if not isinstance(pasos, list):
        raise ValueError("guion_invalido: 'pasos' no es una lista")
    for i, paso in enumerate(pasos):
        tipo = paso.get("tipo")
        if tipo not in _TIPOS_VALIDOS:
            raise ValueError(
                f"guion_invalido: tipo desconocido '{tipo}' en paso {i}"
            )
        if tipo == "texto":
            if "contenido" not in paso:
                raise ValueError(
                    "guion_invalido: paso de texto sin 'contenido'"
                )
        elif tipo == "herramienta":
            if "llamadas" not in paso:
                raise ValueError(
                    "guion_invalido: paso de herramienta sin 'llamadas'"
                )
        elif tipo == "error":
            if "estado" not in paso or "cuerpo" not in paso:
                raise ValueError(
                    "guion_invalido: paso de error sin 'estado' o 'cuerpo'"
                )


# ---------------------------------------------------------------------------
# FalsoServidor
# ---------------------------------------------------------------------------


class FalsoServidor:
    """Motor del servidor falso. Lógica pura + estado."""

    def __init__(
        self,
        guion: dict,
        reloj: Callable[[], int] | None = None,
    ) -> None:
        """Carga y valida el guion, inicializa el estado.

        Parámetros:
            guion: dict ya parseado desde JSON, con al menos "pasos".
            reloj: callable que devuelve segundos Unix como int.
                   None = reloj del sistema.
        """
        _validar_guion(guion)
        self._guion = guion
        self._pasos = list(guion["pasos"])
        self._reloj = reloj if reloj is not None else lambda: int(time.time())
        self._indice_paso = 0
        self._contador_respuesta = 0
        self._contador_tool_calls = 0
        self._peticiones: list[dict] = []

    # ------------------------------------------------------------------
    # handle_chat_completion
    # ------------------------------------------------------------------

    def handle_chat_completion(
        self,
        cuerpo: dict,
        streaming: bool,
        incluir_usage: bool,
    ) -> dict | list[dict]:
        """Procesa una petición POST /v1/chat/completions.

        Devuelve:
            dict: respuesta no-streaming (chat.completion).
            list[dict]: eventos de streaming (chunks + DONE).
        """
        # Guardar petición
        self._peticiones.append({"cabeceras": {}, "cuerpo": cuerpo})

        # Validar petición: necesita clave "messages" con una lista
        if "messages" not in cuerpo or not isinstance(cuerpo.get("messages"), list):
            raise ValueError("peticion_invalida: La petición no tiene una lista de mensajes")

        # Consumir paso
        if self._indice_paso >= len(self._pasos):
            raise ValueError("guion_agotado: El guion no tiene más pasos")

        paso = self._pasos[self._indice_paso]
        tipo = paso["tipo"]

        self._indice_paso += 1

        # Incrementar contador de respuesta para el ID
        self._contador_respuesta += 1

        if tipo == "error":
            # Paso de error: devolver tal cual, no streaming
            return {"error": paso["cuerpo"].get("error", {}), "_http_status": paso["estado"]}

        if tipo == "texto":
            if streaming:
                return self._responder_streaming_texto(paso, cuerpo, incluir_usage)
            else:
                return self._responder_texto(paso, cuerpo, incluir_usage)

        if tipo == "herramienta":
            if streaming:
                return self._responder_streaming_herramienta(paso, cuerpo, incluir_usage)
            else:
                return self._responder_herramienta(paso, cuerpo, incluir_usage)

        # No debería llegar aquí porque la validación ya filtra tipos
        raise ValueError("guion_invalido: tipo desconocido")

    # ------------------------------------------------------------------
    # Helpers para construir IDs y created
    # ------------------------------------------------------------------

    @property
    def _modelo(self) -> str:
        return self._guion.get("modelo", "modelo-falso")

    # ------------------------------------------------------------------
    # No-streaming: texto
    # ------------------------------------------------------------------

    def _responder_texto(
        self, paso: dict, cuerpo: dict, incluir_usage: bool
    ) -> dict:
        contenido = paso.get("contenido", "")
        prompt_tokens = estimar_prompt_tokens(cuerpo["messages"])
        completion_tokens = estimar_completion_tokens(paso)

        uso: dict = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        }
        if "cached_tokens" in paso:
            uso["prompt_tokens_details"] = {
                "cached_tokens": paso["cached_tokens"]
            }

        return {
            "object": "chat.completion",
            "id": f"falso-{self._contador_respuesta}",
            "created": self._reloj(),
            "model": self._modelo,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": contenido,
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": uso,
        }

    # ------------------------------------------------------------------
    # No-streaming: herramienta
    # ------------------------------------------------------------------

    def _responder_herramienta(
        self, paso: dict, cuerpo: dict, incluir_usage: bool
    ) -> dict:
        llamadas_raw = paso.get("llamadas", [])
        tool_calls: list[dict] = []
        for llamada in llamadas_raw:
            self._contador_tool_calls += 1
            tool_calls.append({
                "id": f"call_{self._contador_tool_calls}",
                "type": "function",
                "function": {
                    "name": llamada["nombre"],
                    "arguments": json.dumps(
                        llamada.get("argumentos", {}),
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                },
            })

        prompt_tokens = estimar_prompt_tokens(cuerpo["messages"])
        completion_tokens = estimar_completion_tokens(paso)

        uso: dict = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        }
        if "cached_tokens" in paso:
            uso["prompt_tokens_details"] = {
                "cached_tokens": paso["cached_tokens"]
            }

        return {
            "object": "chat.completion",
            "id": f"falso-{self._contador_respuesta}",
            "created": self._reloj(),
            "model": self._modelo,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": tool_calls,
                    },
                    "finish_reason": "tool_calls",
                }
            ],
            "usage": uso,
        }

    # ------------------------------------------------------------------
    # Streaming: texto
    # ------------------------------------------------------------------

    def _responder_streaming_texto(
        self, paso: dict, cuerpo: dict, incluir_usage: bool
    ) -> list[dict]:
        contenido = paso.get("contenido", "")
        tamano = self._guion.get("tamano_fragmento", 20)
        prompt_tokens = estimar_prompt_tokens(cuerpo["messages"])
        completion_tokens = estimar_completion_tokens(paso)
        id_respuesta = f"falso-{self._contador_respuesta}"

        eventos: list[dict] = []

        # Primer evento: role
        eventos.append({
            "id": id_respuesta,
            "object": "chat.completion.chunk",
            "created": self._reloj(),
            "model": self._modelo,
            "delta": {"role": "assistant", "content": None},
        })

        # Fragmentos de contenido
        if contenido:
            for i in range(0, len(contenido), tamano):
                fragmento = contenido[i:i + tamano]
                eventos.append({
                    "id": id_respuesta,
                    "object": "chat.completion.chunk",
                    "created": self._reloj(),
                    "model": self._modelo,
                    "delta": {"content": fragmento},
                })

        # Evento final: finish_reason
        eventos.append({
            "id": id_respuesta,
            "object": "chat.completion.chunk",
            "created": self._reloj(),
            "model": self._modelo,
            "delta": {},
            "finish_reason": "stop",
        })

        # include_usage
        if incluir_usage:
            uso: dict = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            }
            if "cached_tokens" in paso:
                uso["prompt_tokens_details"] = {
                    "cached_tokens": paso["cached_tokens"]
                }
            eventos.append({
                "id": id_respuesta,
                "object": "chat.completion.chunk",
                "created": self._reloj(),
                "model": self._modelo,
                "choices": [],
                "usage": uso,
            })

        # DONE
        eventos.append({"content": "[DONE]"})
        return eventos

    # ------------------------------------------------------------------
    # Streaming: herramienta
    # ------------------------------------------------------------------

    def _responder_streaming_herramienta(
        self, paso: dict, cuerpo: dict, incluir_usage: bool
    ) -> list[dict]:
        llamadas_raw = paso.get("llamadas", [])
        prompt_tokens = estimar_prompt_tokens(cuerpo["messages"])
        completion_tokens = estimar_completion_tokens(paso)
        id_respuesta = f"falso-{self._contador_respuesta}"

        eventos: list[dict] = []

        # Primer evento: role
        eventos.append({
            "id": id_respuesta,
            "object": "chat.completion.chunk",
            "created": self._reloj(),
            "model": self._modelo,
            "delta": {"role": "assistant", "content": None},
        })

        # Tool calls: un evento por llamada
        for i, llamada in enumerate(llamadas_raw):
            self._contador_tool_calls += 1
            eventos.append({
                "id": id_respuesta,
                "object": "chat.completion.chunk",
                "created": self._reloj(),
                "model": self._modelo,
                "delta": {
                    "tool_calls": [
                        {
                            "index": i,
                            "id": f"call_{self._contador_tool_calls}",
                            "type": "function",
                            "function": {
                                "name": llamada["nombre"],
                                "arguments": json.dumps(
                                    llamada.get("argumentos", {}),
                                    ensure_ascii=False,
                                    separators=(",", ":"),
                                ),
                            },
                        }
                    ]
                },
            })

        # Evento final: finish_reason
        eventos.append({
            "id": id_respuesta,
            "object": "chat.completion.chunk",
            "created": self._reloj(),
            "model": self._modelo,
            "delta": {},
            "finish_reason": "tool_calls",
        })

        # include_usage
        if incluir_usage:
            uso: dict = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            }
            if "cached_tokens" in paso:
                uso["prompt_tokens_details"] = {
                    "cached_tokens": paso["cached_tokens"]
                }
            eventos.append({
                "id": id_respuesta,
                "object": "chat.completion.chunk",
                "created": self._reloj(),
                "model": self._modelo,
                "choices": [],
                "usage": uso,
            })

        # DONE
        eventos.append({"content": "[DONE]"})
        return eventos

    # ------------------------------------------------------------------
    # Request log
    # ------------------------------------------------------------------

    def listar_peticiones(self) -> list[dict]:
        """Devuelve las peticiones guardadas."""
        return list(self._peticiones)

    def listar_modelos(self, modelo: str | None = None) -> dict:
        """Devuelve la respuesta a GET /v1/models."""
        nom = modelo or self._modelo
        return {
            "object": "list",
            "data": [
                {"id": nom, "object": "model"},
            ],
        }
