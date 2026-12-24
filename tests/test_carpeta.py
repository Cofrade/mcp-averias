import pytest

from averias.carpeta import Aviso, Carpeta


def test_solo_ve_logs_y_bases(carpeta):
    c = Carpeta(carpeta)
    assert list(c.logs()) == ["web/app.log"]
    assert list(c.bases()) == ["tienda.db"]


@pytest.mark.parametrize(
    "nombre",
    ["../fuera.log", "web/../../fuera.log", "/etc/passwd", "C:\\Windows\\win.ini", "notas.txt", ""],
)
def test_no_se_puede_salir_de_la_carpeta(carpeta, nombre):
    with pytest.raises(Aviso, match="Disponibles: web/app.log"):
        Carpeta(carpeta).log(nombre)


def test_un_enlace_hacia_fuera_no_cuenta(carpeta):
    try:
        (carpeta / "trampa.log").symlink_to(carpeta.parent / "fuera.log")
    except OSError:
        pytest.skip("Windows no deja crear enlaces sin permisos de administrador")
    assert "trampa.log" not in Carpeta(carpeta).logs()
