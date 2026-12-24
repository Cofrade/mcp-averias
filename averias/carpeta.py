"""Qué archivos se pueden leer: solo logs y bases SQLite dentro de una carpeta."""

import re
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

ES_LOG = re.compile(r"\.log(\.\d+)?$", re.IGNORECASE)  # tienda.log, tienda.log.1
ES_BASE = re.compile(r"\.(db|sqlite3?)$", re.IGNORECASE)


class Aviso(ToolError):
    """Un fallo previsto. Su mensaje llega al agente, así que dice cómo seguir."""


class Carpeta:
    def __init__(self, raiz: Path):
        self.raiz = raiz.resolve(strict=True)

    def logs(self) -> dict[str, Path]:
        return self._buscar(ES_LOG)

    def bases(self) -> dict[str, Path]:
        return self._buscar(ES_BASE)

    def log(self, nombre: str) -> Path:
        return self._elegir(nombre, self.logs())

    def base(self, nombre: str) -> Path:
        return self._elegir(nombre, self.bases())

    def _buscar(self, patron: re.Pattern[str]) -> dict[str, Path]:
        encontrados = {}
        for ruta in sorted(self.raiz.rglob("*")):
            # Un enlace simbólico puede apuntar fuera de la carpeta: se mira el destino real.
            real = ruta.resolve()
            if patron.search(ruta.name) and real.is_file() and real.is_relative_to(self.raiz):
                encontrados[ruta.relative_to(self.raiz).as_posix()] = real
        return encontrados

    @staticmethod
    def _elegir(nombre: str, permitidos: dict[str, Path]) -> Path:
        # No se construye ninguna ruta con lo que escribe el agente: el nombre tiene que
        # ser uno de la lista. Así "../../.ssh/id_rsa" ni siquiera llega al disco.
        if nombre in permitidos:
            return permitidos[nombre]
        opciones = ", ".join(permitidos) or "ninguno"
        raise Aviso(f"No existe «{nombre}». Disponibles: {opciones}.")
