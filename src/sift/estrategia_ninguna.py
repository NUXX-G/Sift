"""Estrategia 'ninguna': pasaje de mensajes sin modificaciones.

Función pura: devuelve los mensajes tal como se reciben.
"""

from __future__ import annotations


def pasaje_ninguna(messages: list[dict]) -> list[dict]:
    """Devuelve *messages* sin cambios.

    Para la feature B, la estrategia 'ninguna' no modifica la lista de mensajes.
    """
    return list(messages)
