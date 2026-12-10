"""CLI del proyecto Sift.

Comando principal:  `sift <subcomando> [opciones]`

Subcomandos:
    falso   — arranca el upstream falso en modo proceso independiente.
    servir  — arranca el proxy (aún no implementado).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import uvicorn

from sift.falso_app import crear_app


# ---------------------------------------------------------------------------
# Subcomando: falso
# ---------------------------------------------------------------------------

def _cmd_falso(args: argparse.Namespace) -> None:
    """Arranca el servidor falso desde un fichero de guion."""
    guion_path = Path(args.guion)
    try:
        with open(guion_path, "r", encoding="utf-8") as f:
            contenido = f.read()
    except FileNotFoundError:
        print(f"error: fichero no encontrado: {guion_path}", file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        print(f"error: no se pudo leer el guion: {exc}", file=sys.stderr)
        sys.exit(2)

    # Parsear JSON
    try:
        guion = json.loads(contenido)
    except json.JSONDecodeError as exc:
        print(f"error: guion_invalido: el fichero no es JSON válido: {exc}", file=sys.stderr)
        sys.exit(2)

    # Validar guion
    try:
        from sift.falso_servidor import FalsoServidor
        FalsoServidor(guion)  # lanza ValueError si es inválido
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)

    app = crear_app(guion)
    uvicorn.run(app, host="127.0.0.1", port=args.puerto)


# ---------------------------------------------------------------------------
# Subcomando: servir
# ---------------------------------------------------------------------------

def _cmd_servir(args: argparse.Namespace) -> None:
    """Arranca el proxy (placeholder)."""
    print("error: servir no está implementado aún", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sift", description="Sift: proxy compresor de contexto para agentes")
    subparsers = parser.add_subparsers(dest="comando", required=True)

    # falso
    p_falso = subparsers.add_parser("falso", help="Arranca el servidor falso")
    p_falso.add_argument("--guion", required=True, help="Ruta al fichero JSON del guion")
    p_falso.add_argument("--puerto", type=int, default=8790, help="Puerto (default: 8790)")
    p_falso.set_defaults(func=_cmd_falso)

    # servir
    p_servir = subparsers.add_parser("servir", help="Arranca el proxy")
    p_servir.add_argument("--config", default="sift.toml", help="Ruta al fichero de configuración")
    p_servir.add_argument("--puerto", type=int, default=8790, help="Puerto (default: 8790)")
    p_servir.set_defaults(func=_cmd_servir)

    return parser


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    args.func(args)


# Alias público para tests y otros módulos
servir = _cmd_servir


if __name__ == "__main__":
    main()
