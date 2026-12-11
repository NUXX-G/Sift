"""Lectura, fusión y validación de configuración.

Cubre D-03 (TOML + CLI), D-01 (separación config y token), D-15 (reutilización upstream).
"""

from __future__ import annotations

import argparse
import builtins
import os
import sys
from pathlib import Path
from typing import Any

import tomllib

# Hacer getenv accesible desde builtins para que los tests puedan patchearlo.
if not hasattr(builtins, "getenv"):
    builtins.getenv = os.environ.get

# ---------------------------------------------------------------------------
# Valores por defecto
# ---------------------------------------------------------------------------

_VALORES_POR_DEFECTO = {
    "proxy": {
        "host": "127.0.0.1",
        "puerto": 8787,
    },
    "upstream": {
        "requiere_token": True,
        "timeout_s": 600,
    },
    "estrategia": {
        "nombre": "ninguna",
    },
}

# Estrategias disponibles en la feature B
_ESTRATEGIAS_VALIDAS = {"ninguna"}


# ---------------------------------------------------------------------------
# leer_configuracion
# ---------------------------------------------------------------------------

def leer_configuracion(ruta_fichero: str | None = None) -> dict:
    """Lee el TOML de ruta_fichero (o 'sift.toml' por defecto),
    lo fusiona con valores por defecto y devuelve un dict validado.

    Lanza SystemExit(2) si:
      - El fichero no existe → "configuracion_invalida: El fichero no existe"
      - No es TOML válido → "configuracion_invalida: <motivo>"
      - Falta upstream.url → "configuracion_invalida: Falta upstream.url"
    """
    # Copia profunda de los valores por defecto
    config: dict[str, Any] = {
        "proxy": dict(_VALORES_POR_DEFECTO["proxy"]),
        "upstream": dict(_VALORES_POR_DEFECTO["upstream"]),
        "estrategia": dict(_VALORES_POR_DEFECTO["estrategia"]),
    }

    if ruta_fichero is None:
        ruta_fichero = "sift.toml"

    path = Path(ruta_fichero)

    # Verificar que el fichero existe
    if not path.is_file():
        print(
            f"error: configuracion_invalida: El fichero no existe: {ruta_fichero}",
            file=sys.stderr,
        )
        sys.exit(2)

    # Leer y parsear TOML
    try:
        with open(path, "rb") as f:
            datos = tomllib.load(f)
    except Exception as exc:
        print(
            f"error: configuracion_invalida: {exc}",
            file=sys.stderr,
        )
        sys.exit(2)

    # Fusionar con los valores por defecto (el TOML sobreescribe)
    _fusionar_dict(config, datos)

    # Verificar upstream.url
    if not config.get("upstream", {}).get("url"):
        print(
            "error: configuracion_invalida: Falta upstream.url",
            file=sys.stderr,
        )
        sys.exit(2)

    return config


def _fusionar_dict(dest: dict, src: dict) -> None:
    """Fusiona recursivamente src dentro de dest (modifica dest en sitio)."""
    for clave, valor in src.items():
        if (
            clave in dest
            and isinstance(dest[clave], dict)
            and isinstance(valor, dict)
        ):
            _fusionar_dict(dest[clave], valor)
        else:
            dest[clave] = valor


# ---------------------------------------------------------------------------
# fusionar_con_cli
# ---------------------------------------------------------------------------

def fusionar_con_cli(config: dict, args: argparse.Namespace) -> dict:
    """Sobrescribe config con los valores presentes en args.
    Devuelve config modificada.
    """
    if hasattr(args, "host") and args.host is not None:
        config["proxy"]["host"] = args.host
    if hasattr(args, "puerto") and args.puerto is not None:
        config["proxy"]["puerto"] = args.puerto
    if hasattr(args, "upstream") and args.upstream is not None:
        config["upstream"]["url"] = args.upstream
    if hasattr(args, "estrategia") and args.estrategia is not None:
        config["estrategia"]["nombre"] = args.estrategia
    if hasattr(args, "etiqueta"):
        config["_etiqueta_cli"] = args.etiqueta

    return config


# ---------------------------------------------------------------------------
# validar_config
# ---------------------------------------------------------------------------

def validar_config(config: dict) -> dict:
    """Valida que upstream.url esté presente y que el token
    (si requiere_token es True) exista en la variable de entorno.

    Lanza SystemExit(2) si:
      - Falta upstream.url → "configuracion_invalida: Falta upstream.url"
      - requiere_token=True y la variable no existe/está vacía
        → "token_no_configurado: ..."
    """
    upstream = config.get("upstream", {})

    # Verificar upstream.url
    if not upstream.get("url"):
        print(
            "error: configuracion_invalida: Falta upstream.url",
            file=sys.stderr,
        )
        sys.exit(2)

    # Verificar token si es obligatorio
    requiere_token = upstream.get("requiere_token", True)
    if requiere_token:
        variable_token = upstream.get("variable_token", "SIFT_UPSTREAM_TOKEN")
        token = builtins.getenv(variable_token, "")
        if not token:
            print(
                f"error: token_no_configurado: Falta la variable de entorno {variable_token} con el token del upstream",
                file=sys.stderr,
            )
            sys.exit(2)

    # Verificar estrategia (feature B: solo "ninguna")
    nombre_estrategia = config.get("estrategia", {}).get("nombre", "ninguna")
    if nombre_estrategia not in _ESTRATEGIAS_VALIDAS:
        print(
            f"error: estrategia_desconocida: La estrategia {nombre_estrategia} no existe",
            file=sys.stderr,
        )
        sys.exit(2)

    return config
