import sqlite3
import time

import pytest

from averias import bases
from averias.carpeta import Aviso


@pytest.fixture
def tienda(carpeta):
    return carpeta / "tienda.db"


def test_consulta_y_avisa_de_que_hay_mas(tienda):
    columnas, filas, hay_mas = bases.consultar(tienda, "SELECT id, foto FROM productos", 2)
    assert columnas == ["id", "foto"]
    assert filas == [[1, "<2 bytes>"], [2, None]]
    assert hay_mas


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM productos",
        "/* SELECT */ UPDATE productos SET nombre = 'x'",
        "WITH t AS (SELECT 1) INSERT INTO productos SELECT 9, 'x', NULL FROM t",
        "DROP TABLE productos",
        "CREATE TEMP TABLE t (a)",
        "ATTACH DATABASE 'otra.db' AS otra",
        "PRAGMA writable_schema = ON",
        "PRAGMA database_list",  # enseñaría la ruta completa del archivo
        "SELECT * FROM pragma_database_list",
        "VACUUM INTO 'copia.db'",
        "SELECT load_extension('malo')",
    ],
)
def test_rechaza_todo_lo_que_no_sea_leer(tienda, sql):
    antes = tienda.read_bytes()
    with pytest.raises(Aviso, match="Solo se permite leer"):
        bases.consultar(tienda, sql, 10)
    assert tienda.read_bytes() == antes
    assert [p.name for p in tienda.parent.glob("*.db")] == ["tienda.db"]


@pytest.mark.parametrize("sql", ["SELECT 1; DELETE FROM productos", "", "-- nada"])
def test_pide_una_sola_consulta(tienda, sql):
    with pytest.raises(Aviso, match="consulta"):
        bases.consultar(tienda, sql, 10)


def test_aunque_falle_el_permiso_el_archivo_esta_en_solo_lectura(tienda, monkeypatch):
    monkeypatch.setattr(bases, "_autorizar", lambda *_: sqlite3.SQLITE_OK)
    with pytest.raises(Aviso, match="readonly"):
        bases.consultar(tienda, "DELETE FROM productos", 10)


def test_corta_una_consulta_infinita(tienda, monkeypatch):
    monkeypatch.setattr(bases, "MAX_SEGUNDOS", 0.2)
    inicio = time.monotonic()
    with pytest.raises(Aviso, match="LIMIT"):
        bases.consultar(tienda, "SELECT count(*) FROM infinita", 10)
    assert time.monotonic() - inicio < 2


def test_no_deja_fabricar_un_valor_gigante(tienda):
    with pytest.raises(Aviso):
        bases.consultar(tienda, "SELECT length(zeroblob(500000000))", 10)


def test_el_esquema_no_ejecuta_las_vistas(tienda):
    tablas = {t["nombre"]: t for t in bases.esquema(tienda)}
    assert tablas["productos"]["filas"] == 3
    assert tablas["productos"]["columnas"] == ["id INTEGER", "nombre TEXT", "foto BLOB"]
    assert tablas["infinita"]["filas"] is None


def test_un_archivo_que_no_es_sqlite_lo_explica(tmp_path):
    falsa = tmp_path / "falsa.db"
    falsa.write_text("esto no es una base de datos" * 50)
    with pytest.raises(Aviso, match="not a database"):
        bases.esquema(falsa)
