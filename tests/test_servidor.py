"""El servidor de verdad, arrancado como lo arranca un agente y hablando MCP."""

import os
import shlex
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

pytestmark = pytest.mark.anyio

RAIZ = Path(__file__).parent.parent
# En CI se repite contra la imagen de Docker cambiando esta variable.
ORDEN = os.environ.get("ORDEN_MCP")


def servidor() -> StdioServerParameters:
    orden = shlex.split(ORDEN) if ORDEN else [sys.executable, "-m", "averias", "ejemplo"]
    return StdioServerParameters(command=orden[0], args=orden[1:], cwd=str(RAIZ))


async def test_todas_las_herramientas_se_anuncian_de_solo_lectura():
    async with Client(servidor()) as cliente:
        herramientas = (await cliente.list_tools()).tools
        assert {h.name for h in herramientas} == {
            "listar_fuentes", "resumir_errores", "ver_antes",
            "buscar_en_log", "ver_esquema", "consultar_base",
        }  # fmt: skip
        assert all(h.annotations.read_only_hint and h.description for h in herramientas)


async def test_se_llega_a_la_causa_de_la_averia_de_ejemplo():
    async with Client(servidor()) as cliente:

        async def pedir(nombre, **datos):
            respuesta = await cliente.call_tool(nombre, datos)
            assert not respuesta.is_error, respuesta.content
            return respuesta.structured_content

        fuentes = await pedir("listar_fuentes")
        assert [f["nombre"] for f in fuentes["logs"]] == ["tienda.log"]

        peor = (await pedir("resumir_errores", archivo="tienda.log"))["grupos"][0]
        assert "importe no válido" in peor["ejemplo"]
        assert peor["primera"] == "2026-12-14 09:30:32"

        antes = (await pedir("ver_antes", archivo="tienda.log", linea=peor["linea"]))["result"]
        assert "enero-2027.csv" in antes[0]["ejemplo"]

        sql = "SELECT count(*) FROM productos WHERE precio_centimos = 0"
        assert (await pedir("consultar_base", base="tienda.db", sql=sql))["filas"] == [[12]]


async def test_las_paginas_cubren_todo_sin_repetir():
    async with Client(servidor()) as cliente:
        vistas, siguiente = [], 1
        while siguiente:
            datos = {"archivo": "tienda.log", "desde_linea": siguiente, "limite": 200}
            pagina = (await cliente.call_tool("buscar_en_log", datos)).structured_content
            vistas += [x["linea"] for x in pagina["lineas"]]
            siguiente = pagina["siguiente"]
        assert vistas == list(range(1, 683))


async def test_un_fallo_previsto_le_dice_al_agente_como_seguir():
    async with Client(servidor()) as cliente:
        r = await cliente.call_tool("buscar_en_log", {"archivo": "../pyproject.toml"})
        assert r.is_error
        assert "Disponibles: tienda.log" in r.content[0].text
