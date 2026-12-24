FROM python:3.13-slim

WORKDIR /srv
COPY pyproject.toml README.md ./
COPY averias averias
RUN pip install --no-cache-dir . && useradd --create-home averias
USER averias

# La carpeta con los logs y las bases se monta en /datos.
ENTRYPOINT ["mcp-averias", "/datos"]
