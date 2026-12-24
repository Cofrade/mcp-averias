import pytest

from averias import logs
from averias.carpeta import Aviso


@pytest.fixture
def app(carpeta):
    return carpeta / "web" / "app.log"


def test_un_traceback_va_con_su_linea(app):
    lista = list(logs.entradas(app))
    assert [e.linea for e in lista] == [1, 2, 3, 6, 7]
    assert lista[2].texto.endswith('File "pagos.py", line 9')


def test_el_nivel_es_un_minimo_y_entiende_sinonimos(app):
    assert [e.nivel for e in logs.filtrar(app, "WARNING")] == [
        "WARNING", "ERROR", "ERROR", "CRITICAL",
    ]  # fmt: skip


def test_filtra_por_hora(app):
    lista = list(logs.filtrar(app, desde="2026-01-12 09:01", hasta="2026-01-12 09:02"))
    assert [e.linea for e in lista] == [2, 3]


def test_una_fecha_mal_escrita_dice_como_hacerlo(app):
    with pytest.raises(Aviso, match="2026-12-14 09:30"):
        list(logs.filtrar(app, desde="ayer"))


def test_antes_de_un_fallo_sale_primero_lo_raro(tmp_path):
    log = tmp_path / "app.log"
    rutina = [f"2026-01-12 09:{m:02}:00 INFO Pedido {m} cobrado" for m in range(30)]
    rutina.insert(3, "2026-01-12 09:02:30 INFO Copia de seguridad hecha")  # raro, pero lejano
    rutina.insert(28, "2026-01-12 09:26:30 INFO Tarifa cargada")
    log.write_text("\n".join([*rutina, "2026-01-12 09:30:00 ERROR Pago rechazado"]), "utf-8")
    ejemplos = [g.ultimo.texto[25:] for g in logs.antes_de(log, 33, minutos=15)]
    assert ejemplos == ["Tarifa cargada", "Pedido 29 cobrado"]


def test_antes_de_una_linea_dentro_de_un_traceback(app):
    # La línea 5 pertenece a la entrada que empieza en la 3.
    assert [g.ultimo.linea for g in logs.antes_de(app, 5, minutos=60)] == [2, 1]


def test_agrupa_mensajes_que_solo_cambian_en_numeros():
    a = logs.firma("2026-01-12 09:02:00 ERROR Pedido 17 rechazado en 0.31 s")
    b = logs.firma("2026-01-12 09:03:00 ERROR Pedido 1804 rechazado en 12.5 s")
    assert a == b == "ERROR Pedido # rechazado en # s"


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("password=hola123 ok", "password=[oculto] ok"),
        ('{"api_key": "abc", "id": 3}', '{"api_key": [oculto], "id": 3}'),
        ("Authorization: Bearer abc.def-1", "Authorization: Bearer [oculto]"),
        ("la clave es larga", "la clave es larga"),
    ],
)
def test_oculta_secretos(texto, esperado):
    assert logs.censurar(texto) == esperado


def test_una_linea_enorme_no_se_carga_entera(tmp_path):
    grande = tmp_path / "grande.log"
    grande.write_text(
        "2026-01-12 09:00:00 INFO " + "x" * 3_000_000 + "\n2026-01-12 09:01:00 INFO fin"
    )
    lista = list(logs.entradas(grande))
    assert [e.linea for e in lista] == [1, 2]
    assert len(lista[0].texto) == logs.MAX_ENTRADA


def test_un_log_vacio_no_falla(tmp_path):
    vacio = tmp_path / "vacio.log"
    vacio.touch()
    assert list(logs.entradas(vacio)) == []
    assert logs.periodo(vacio) == (None, None)
