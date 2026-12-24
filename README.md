<img src="docs/cabecera.webp" width="100%" alt="Un laberinto de noche visto desde arriba, dibujado con letras. Una luz sale de un error, «importe no válido», recorre los pasillos, se equivoca una vez y llega al archivo que lo causó: enero-2027.csv.">

# mcp-averias

[![Pruebas](https://github.com/Cofrade/mcp-averias/actions/workflows/pruebas.yml/badge.svg)](https://github.com/Cofrade/mcp-averias/actions/workflows/pruebas.yml)

Servidor [MCP](https://modelcontextprotocol.io) para que un agente como Claude investigue averías: lee los logs, consulta las bases SQLite de una carpeta y busca la causa. No puede modificar nada.

![Un agente encuentra por qué la tienda de ejemplo rechaza pagos](docs/demo.gif)

<sub>Sesión real de un agente (Claude Haiku) que no conocía la respuesta. Está acelerada y muestra 6 de sus 15 llamadas.</sub>

## Cómo probarlo

El repositorio trae una tienda ficticia con una avería dentro. Con [uv](https://docs.astral.sh/uv/) y Claude Code:

```bash
git clone https://github.com/Cofrade/mcp-averias.git
cd mcp-averias
claude mcp add averias -- uv run --directory "$PWD" mcp-averias ejemplo
```

Abre Claude Code y pregunta: *hay clientes que no pueden pagar en la tienda, ¿qué ha pasado?*

Para usarlo con tus datos, sin clonar nada:

```bash
claude mcp add averias -- uvx --from git+https://github.com/Cofrade/mcp-averias mcp-averias /ruta/a/la/carpeta
```

También funciona con Docker, sin red y con la carpeta montada en solo lectura:

```bash
docker build -t mcp-averias .
docker run -i --rm --network none -v "$PWD/ejemplo:/datos:ro" mcp-averias
```

## Herramientas

| Herramienta | Para qué sirve |
|---|---|
| `listar_fuentes` | Qué logs y bases hay, y qué periodo cubre cada log |
| `resumir_errores` | Agrupa los mensajes repetidos: qué falla, cuántas veces y desde cuándo |
| `ver_antes` | Qué pasó en los minutos previos a un fallo, primero lo menos habitual |
| `buscar_en_log` | Líneas por texto, nivel y hora, con páginas |
| `ver_esquema` | Tablas, columnas y número de filas |
| `consultar_base` | Una consulta `SELECT` |

Incluye además la plantilla `investigar`, con los pasos para llegar a la causa y contarla con pruebas.

## Cómo está hecho

```mermaid
flowchart LR
    A[Agente] <-->|MCP por stdio| S[servidor.py]
    S --> C[carpeta.py<br>qué se puede leer]
    S --> L[logs.py]
    S --> B[bases.py]
    L --> F[(Logs)]
    B --> D[(SQLite<br>solo lectura)]
```

## Decisiones

- **El agente nunca escribe una ruta.** El nombre que pide tiene que estar en la lista de archivos permitidos. Con `../../` no se llega a ninguna parte, porque esa ruta no se construye.
- **Dos barreras en SQLite.** El archivo se abre en modo lectura y, además, SQLite pregunta por cada operación y solo se autorizan las de leer. Buscar palabras como `DELETE` en el texto se puede esquivar; esto no.
- **Topes en todo.** Tres segundos por consulta, 200 filas o líneas por respuesta y 500 caracteres por celda. Un `SELECT` infinito se corta y el agente recibe un mensaje que le dice cómo acotarlo.
- **`ver_antes` nació de ver fallar a un agente.** En la primera versión buscaba en los minutos previos al fallo, pero recibía decenas de pedidos rutinarios y la línea importante quedaba fuera. Ahora lo raro va delante.
- **Agrupar antes que listar.** Cuarenta y cinco errores iguales caben en una línea de resumen. El agente gasta menos y ve antes el patrón.
- **Los errores explican cómo seguir.** «No existe ese log. Disponibles: tienda.log» le sirve a un agente; «File not found», no.
- **Búsqueda de texto, no expresiones regulares.** Una expresión mal escrita puede bloquear el proceso, y Python no permite ponerle un límite de tiempo.

## Pruebas

```bash
uv run pytest
```

Arrancan el servidor de verdad y hablan con él por MCP. Hay once intentos de hacer en la base algo que no sea leer, seis de salir de la carpeta y una consulta infinita. GitHub Actions las pasa en Linux y Windows, y repite las del protocolo contra la imagen de Docker.

## Límites

- Los logs se censuran (contraseñas, claves y tokens), pero **las bases de datos no**: lo que haya en las tablas lo verá el agente.
- Un log puede contener texto escrito para engañar al agente. El servidor le avisa de que son datos y no instrucciones, y como solo puede leer, el daño es limitado, pero no lo impide.
- Los logs necesitan fechas como `2026-12-14 09:30:02`. No entiende las de syslog ni los archivos comprimidos.
