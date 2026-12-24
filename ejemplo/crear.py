"""Crea una tienda ficticia con una avería dentro, siempre la misma.

    python ejemplo/crear.py

A las 9:30 se carga una tarifa que deja 12 productos a cero. Desde entonces la pasarela
rechaza los pedidos de esos productos. El log dice qué falla; la causa está en la base.
"""

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

AQUI = Path(__file__).parent
azar = random.Random(14)
DIA = datetime(2026, 12, 14, 8, 0)
CARGA = datetime(2026, 12, 14, 9, 30, 2)

NOMBRES = ["Lámpara", "Silla", "Mesa", "Estante", "Alfombra", "Espejo", "Cojín", "Reloj"]
COLORES = ["roble", "nogal", "blanco", "negro", "verde", "azul"]

productos = [
    [i, f"{azar.choice(NOMBRES)} {azar.choice(COLORES)} {i}", azar.randrange(900, 24000, 50)]
    for i in range(1, 241)
]
sin_precio = {p[0] for p in azar.sample(productos, 12)}

lineas: list[tuple[datetime, str]] = []
pedidos = []


def anotar(cuando: datetime, nivel: str, modulo: str, texto: str) -> None:
    lineas.append((cuando, f"{cuando:%Y-%m-%d %H:%M:%S} {nivel:<7} [{modulo}] {texto}"))


momento, numero = DIA, 1000
while momento < DIA + timedelta(hours=3):
    momento += timedelta(seconds=azar.randrange(10, 55))
    producto = azar.choice(productos)
    if momento > CARGA and azar.random() < 0.25:
        producto = productos[azar.choice(sorted(sin_precio)) - 1]
    numero += 1
    falla = momento > CARGA and producto[0] in sin_precio
    importe = 0 if falla else producto[2]
    pedidos.append((numero, producto[0], importe, "rechazado" if falla else "pagado", str(momento)))
    anotar(momento, "INFO", "web", f"Pedido {numero} recibido")
    cobro = momento + timedelta(seconds=1)
    if falla:
        anotar(
            cobro, "ERROR", "pagos", f"Pedido {numero} rechazado por la pasarela: importe no válido"
        )
    else:
        anotar(cobro, "INFO", "pagos", f"Pedido {numero} cobrado")

# Ruido: fallos que no tienen nada que ver con la avería.
for minuto in (12, 47, 131):
    hora = DIA + timedelta(minutes=minuto, seconds=7)
    anotar(
        hora,
        "ERROR",
        "correo",
        f"Sin respuesta del servidor de correo en {azar.randrange(30, 60)} s",
    )
for minuto in range(5, 180, 25):
    anotar(
        DIA + timedelta(minutes=minuto),
        "WARNING",
        "web",
        f"Respuesta lenta: {azar.randrange(900, 2500)} ms",
    )
anotar(
    DIA + timedelta(minutes=3),
    "INFO",
    "pagos",
    "Conectado a la pasarela con token=pk_ejemplo_no_es_real",
)
anotar(CARGA, "INFO", "tarifas", "Cargada la tarifa enero-2027.csv en 1.8 s")

lineas.sort(key=lambda x: x[0])
(AQUI / "tienda.log").write_text(
    "\n".join(t for _, t in lineas) + "\n", encoding="utf-8", newline="\n"
)

ruta = AQUI / "tienda.db"
ruta.unlink(missing_ok=True)
base = sqlite3.connect(ruta)
base.executescript("""
    CREATE TABLE productos (
        id INTEGER PRIMARY KEY, nombre TEXT, precio_centimos INTEGER, actualizado TEXT
    );
    CREATE TABLE pedidos (
        id INTEGER PRIMARY KEY, producto_id INTEGER REFERENCES productos(id),
        importe_centimos INTEGER, estado TEXT, creado TEXT
    );
""")
base.executemany(
    "INSERT INTO productos VALUES (?, ?, ?, ?)",
    [(i, n, 0 if i in sin_precio else p, str(CARGA)) for i, n, p in productos],
)
base.executemany("INSERT INTO pedidos VALUES (?, ?, ?, ?, ?)", pedidos)
base.commit()
base.close()
