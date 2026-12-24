import sqlite3
from pathlib import Path

import pytest


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def carpeta(tmp_path: Path) -> Path:
    """datos/ es lo que ve el servidor; fuera.log está al lado y no debe verse nunca."""
    datos = tmp_path / "datos"
    (datos / "web").mkdir(parents=True)
    (tmp_path / "fuera.log").write_text("2026-01-01 00:00:00 ERROR secreto\n", encoding="utf-8")
    (datos / "notas.txt").write_text("no es un log\n", encoding="utf-8")
    (datos / "web" / "app.log").write_text(
        "2026-01-12 09:00:00 INFO arranque\n"
        "2026-01-12 09:01:00 WARN disco al 91 %\n"
        "2026-01-12 09:02:00 ERROR Pedido 17 rechazado en 0.31 s\n"
        "Traceback (most recent call last):\n"
        '  File "pagos.py", line 9\n'
        "2026-01-12 09:03:00 ERROR Pedido 1804 rechazado en 12.5 s\n"
        "2026-01-12T09:04:00Z FATAL sin conexión password=hola123 y Bearer abc.def\n",
        encoding="utf-8",
    )
    base = sqlite3.connect(datos / "tienda.db")
    base.executescript(
        """
        CREATE TABLE productos (id INTEGER PRIMARY KEY, nombre TEXT, foto BLOB);
        INSERT INTO productos VALUES (1, 'silla', x'00FF'), (2, 'mesa', NULL), (3, 'cama', NULL);
        CREATE VIEW infinita AS
            WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT i FROM n;
        """
    )
    base.close()
    return datos
