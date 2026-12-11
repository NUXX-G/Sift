"""Punto de carga de estrategias.

Feature B solo admite "ninguna". Para futuras features, aquí se registran
nuevas estrategias.
"""

from __future__ import annotations

import sys
from typing import Callable


# Registro interno de estrategias por nombre
_estrategias: dict[str, Callable[[list[dict]], list[dict]]] = {}


def _registrar(nombre: str, fn: Callable[[list[dict]], list[dict]]) -> None:
    """Registrar una estrategia por nombre."""
    _estrategias[nombre] = fn


# ---------------------------------------------------------------------------
# Registrar las estrategias de la feature B
# ---------------------------------------------------------------------------

_registrar("ninguna", __import__("sift.estrategia_ninguna", fromlist=["pasaje_ninguna"]).pasaje_ninguna)


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------


def cargar(nombre: str) -> Callable[[list[dict]], list[dict]]:
    """Dado un nombre, devuelve la función de pasaje correspondiente.

    Lanza ``SystemExit(2)`` si el nombre no existe.
    """
    if nombre not in _estrategias:
        print(
            f"error: estrategia_desconocida: La estrategia {nombre} no existe",
            file=sys.stderr,
        )
        sys.exit(2)
    return _estrategias[nombre]


def pasaje_mensajes(
    estrategia: Callable[[list[dict]], list[dict]],
    messages: list[dict],
) -> list[dict]:
    """Aplica la estrategia a la lista de mensajes. Función pura."""
    return estrategia(messages)
