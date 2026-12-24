"""Consultas a SQLite que no pueden modificar nada, ni tardar o devolver demasiado."""

import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from averias.carpeta import Aviso

MAX_SEGUNDOS = 3
MAX_CELDA = 500
MAX_BYTES = 1_000_000

PERMITIDO = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_RECURSIVE}


def _autorizar(accion: int, _arg1, funcion, _base, _origen) -> int:
    """SQLite pregunta aquí por cada cosa que quiere hacer una consulta.

    Se permite leer y nada más. Es más fiable que buscar palabras como DELETE en el
    texto, que se puede esquivar con comentarios o daría falsas alarmas.
    """
    if accion in PERMITIDO:
        return sqlite3.SQLITE_OK
    if accion == sqlite3.SQLITE_FUNCTION and funcion != "load_extension":
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


@contextmanager
def _abrir(ruta: Path) -> Iterator[sqlite3.Connection]:
    # Primera barrera: el archivo se abre en modo lectura (mode=ro).
    conexion = sqlite3.connect(f"{ruta.as_uri()}?mode=ro", uri=True)
    # Topes de tiempo y de tamaño de cada valor. Van aquí para que no se escape nada: una
    # vista guardada en la propia base también puede tardar para siempre.
    fin = time.monotonic() + MAX_SEGUNDOS
    conexion.set_progress_handler(lambda: time.monotonic() > fin, 10_000)
    conexion.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_BYTES)
    try:
        yield conexion
    except sqlite3.Error as error:
        raise Aviso(_explicar(error)) from None
    finally:
        conexion.close()


def _explicar(error: sqlite3.Error) -> str:
    texto = str(error)
    if any(p in texto for p in ("not authorized", "authorization denied", "prohibited")):
        return "Solo se permite leer: usa una consulta SELECT."
    if "interrupted" in texto:
        return f"La consulta ha pasado de {MAX_SEGUNDOS} segundos. Añade un filtro o un LIMIT."
    if "one statement" in texto:
        return "Envía una sola consulta cada vez."
    return f"SQLite no ha podido hacer la consulta: {texto}"


def esquema(ruta: Path) -> list[dict]:
    with _abrir(ruta) as conexion:
        nombres = conexion.execute(
            "SELECT name, type FROM sqlite_schema "
            "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        tablas = []
        for nombre, tipo in nombres:
            citado = '"' + nombre.replace('"', '""') + '"'
            columnas = conexion.execute(f"PRAGMA table_info({citado})").fetchall()
            # Contar una vista obliga a ejecutarla entera, así que solo se cuentan las tablas.
            filas = None
            if tipo == "table":
                filas = conexion.execute(f"SELECT count(*) FROM {citado}").fetchone()[0]
            tablas.append(
                {
                    "nombre": nombre,
                    "filas": filas,
                    "columnas": [f"{c[1]} {c[2]}".strip() for c in columnas],
                }
            )
        return tablas


def consultar(ruta: Path, sql: str, limite: int) -> tuple[list[str], list[list], bool]:
    """Devuelve las columnas, las filas y si quedaban más."""
    with _abrir(ruta) as conexion:
        # Segunda barrera: solo se autorizan lecturas.
        conexion.set_authorizer(_autorizar)
        cursor = conexion.execute(sql)
        if cursor.description is None:
            raise Aviso("Escribe una consulta SELECT.")
        columnas = [c[0] for c in cursor.description]
        filas = cursor.fetchmany(limite + 1)
        return columnas, [[_celda(v) for v in f] for f in filas[:limite]], len(filas) > limite


def _celda(valor):
    if isinstance(valor, bytes):
        return f"<{len(valor)} bytes>"
    if isinstance(valor, str) and len(valor) > MAX_CELDA:
        return valor[:MAX_CELDA] + "…"
    return valor
