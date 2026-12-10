"""CLI: cuenta palabras de un fichero."""

import argparse
import sys
from pathlib import Path

from contador import contar_palabras


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Cuenta cosas de un fichero de texto")
    parser.add_argument("fichero")
    args = parser.parse_args(argv)

    ruta = Path(args.fichero)
    if not ruta.exists():
        print(f"error: no existe {args.fichero}", file=sys.stderr)
        return 1

    texto = ruta.read_text(encoding="utf-8")
    print(f"palabras: {contar_palabras(texto)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
