# Imagen independiente del MCP de solo lectura. I2 la incorpora al Compose definitivo.
#   docker build -f servidor_mcp/Dockerfile -t usfq-mcp .
#   docker run --rm -i -e USFQ_MCP_DATABASE_URL=postgresql+psycopg://usfq_mcp_lectura:…@db/usfq usfq-mcp
# Transporte stdio por defecto. No se expone ningún puerto.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements-mcp.txt .
RUN pip install -r requirements-mcp.txt

# Solo el código que el MCP necesita: motor, servicios, lector del catálogo y el propio servidor.
COPY domain/ domain/
COPY services/ services/
COPY persistence/repository.py persistence/repository.py
COPY servidor_mcp/ servidor_mcp/

RUN useradd --system --uid 10001 --no-create-home usfqmcp \
    && python -c "import servidor_mcp.servidor"
USER 10001

ENTRYPOINT ["python", "-m", "servidor_mcp"]
