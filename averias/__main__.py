import argparse
from pathlib import Path

from averias.servidor import crear_servidor


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="mcp-averias",
        description="Servidor MCP para investigar averías en logs y bases SQLite, sin tocarlos.",
    )
    parser.add_argument("carpeta", type=Path, help="carpeta con los logs y las bases de datos")
    carpeta = parser.parse_args().carpeta
    if not carpeta.is_dir():
        parser.error(f"no existe la carpeta {carpeta}")
    crear_servidor(carpeta).run()  # habla por la entrada y la salida estándar


if __name__ == "__main__":
    main()
