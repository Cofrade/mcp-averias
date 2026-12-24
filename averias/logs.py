"""Lectura de logs línea a línea, sin cargar el archivo entero en memoria."""

import itertools
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from averias.carpeta import Aviso

FECHA = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?")
NIVEL = re.compile(r"\b(DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL)\b")
SINONIMOS = {"WARN": "WARNING", "FATAL": "CRITICAL"}
NIVELES = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

MAX_LINEA = 10_000
MAX_ENTRADA = 4_000

SECRETOS = [
    re.compile(
        r"(?i)\b((?:password|passwd|contraseña|clave|token|secret|api[_-]?key)[\"']?\s*[:=]\s*)"
        r"(\"[^\"]*\"|'[^']*'|[^\s,;&]+)"
    ),
    re.compile(r"(?i)\b(bearer\s+)([\w.~+/=-]+)"),
]


@dataclass
class Entrada:
    linea: int
    fecha: datetime | None
    nivel: str | None
    texto: str


def entradas(ruta: Path) -> Iterator[Entrada]:
    """Cada entrada es una línea con fecha y las que la siguen sin ella (un traceback)."""
    actual: Entrada | None = None
    for numero, linea in _lineas(ruta):
        fecha = _fecha(linea)
        if fecha is None and actual is not None:
            if len(actual.texto) < MAX_ENTRADA:
                actual.texto = f"{actual.texto}\n{linea}"[:MAX_ENTRADA]
            continue
        if actual:
            yield actual
        nivel = NIVEL.search(linea[:150])
        nombre = SINONIMOS.get(nivel.group(), nivel.group()) if nivel else None
        actual = Entrada(numero, fecha, nombre, linea[:MAX_ENTRADA])
    if actual:
        yield actual


def filtrar(
    ruta: Path,
    nivel: str | None = None,
    desde: str | None = None,
    hasta: str | None = None,
) -> Iterator[Entrada]:
    inicio, fin = leer_fecha(desde), leer_fecha(hasta)
    minimo = NIVELES.index(nivel) if nivel else None
    for e in entradas(ruta):
        if minimo is not None and (e.nivel is None or NIVELES.index(e.nivel) < minimo):
            continue
        if inicio and (e.fecha is None or e.fecha < inicio):
            continue
        if fin and (e.fecha is None or e.fecha > fin):
            continue
        yield e


@dataclass
class Grupo:
    """Mensajes con la misma firma."""

    primero: Entrada
    ultimo: Entrada
    veces: int = 1


def agrupar(lista: Iterable[Entrada]) -> dict[str, Grupo]:
    grupos: dict[str, Grupo] = {}
    for e in lista:
        grupo = grupos.get(firma(e.texto))
        if grupo:
            grupo.ultimo = e
            grupo.veces += 1
        else:
            grupos[firma(e.texto)] = Grupo(e, e)
    return grupos


def antes_de(ruta: Path, linea: int, minutos: int) -> list[Grupo]:
    """Los mensajes de los minutos previos a una línea, primero los menos habituales.

    Lo que casi nunca pasa y ocurre justo antes de un fallo es el mejor sospechoso. Las
    veces se cuentan desde el principio del log, no solo en esos minutos.
    """
    hasta_ella = itertools.takewhile(lambda e: e.linea <= linea, entradas(ruta))
    objetivo = None
    for objetivo in hasta_ella:  # noqa: B007  interesa la última: contiene la línea pedida
        pass
    if objetivo is None or objetivo.fecha is None:
        raise Aviso(f"La línea {linea} no tiene fecha, así que no sé qué pasó antes.")

    anteriores = itertools.takewhile(lambda e: e.linea < objetivo.linea, entradas(ruta))
    inicio = objetivo.fecha - timedelta(minutes=minutos)
    recientes = [
        g for g in agrupar(anteriores).values() if g.ultimo.fecha and g.ultimo.fecha >= inicio
    ]
    return sorted(recientes, key=lambda g: (g.veces, -g.ultimo.linea))


def leer_fecha(texto: str | None) -> datetime | None:
    if not texto:
        return None
    try:
        # Se compara con la hora tal y como está escrita en el log, sin zonas horarias.
        return datetime.fromisoformat(texto).replace(tzinfo=None)
    except ValueError:
        raise Aviso(f"No entiendo la fecha «{texto}». Usa el formato 2026-12-14 09:30.") from None


def firma(texto: str) -> str:
    """Quita lo que cambia de un mensaje a otro para poder agruparlos.

    'Pedido 1042 rechazado' y 'Pedido 1043 rechazado' tienen la misma firma.
    """
    primera = texto.split("\n", 1)[0]
    primera = FECHA.sub("", primera, count=1)
    primera = re.sub(r"\b[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", "#", primera)
    primera = re.sub(r"\b0x[0-9a-f]+\b", "#", primera, flags=re.IGNORECASE)
    return " ".join(re.sub(r"\d+([.,:]\d+)*", "#", primera).split())


def censurar(texto: str) -> str:
    for patron in SECRETOS:
        texto = patron.sub(r"\1[oculto]", texto)
    return texto


def periodo(ruta: Path) -> tuple[datetime | None, datetime | None]:
    """Primera y última fecha, leyendo solo el principio y el final del archivo."""
    with ruta.open("rb") as f:
        principio = f.read(MAX_LINEA)
        f.seek(max(0, ruta.stat().st_size - MAX_LINEA))
        final = f.read()
    fechas = [
        [_fecha(linea) for linea in trozo.decode("utf-8", "replace").splitlines()]
        for trozo in (principio, final)
    ]
    return (
        next((f for f in fechas[0] if f), None),
        next((f for f in reversed(fechas[1]) if f), None),
    )


def _lineas(ruta: Path) -> Iterator[tuple[int, str]]:
    numero = 1
    with ruta.open(encoding="utf-8", errors="replace") as f:
        # readline con tope: una línea de varios gigas no agota la memoria.
        while trozo := f.readline(MAX_LINEA):
            yield numero, trozo.rstrip("\n")
            numero += trozo.endswith("\n")


def _fecha(linea: str) -> datetime | None:
    encontrada = FECHA.search(linea[:60])
    if not encontrada:
        return None
    try:
        return datetime.fromisoformat(encontrada.group())
    except ValueError:  # 2026-13-45: parece una fecha, pero no lo es
        return None
