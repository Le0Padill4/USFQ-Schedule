"""Arranque del MCP (R27).

    python -m servidor_mcp                       # stdio (por defecto)
    USFQ_MCP_HTTP_PRUEBAS=1 python -m servidor_mcp --transport http --host 127.0.0.1 --port 8765

Streamable HTTP queda **deshabilitado** salvo con ``USFQ_MCP_HTTP_PRUEBAS=1`` y solo en loopback. No hay
autenticación todavía: no se debe publicar ese puerto. Los registros van a stderr; stdout es del protocolo.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys

import anyio

LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m servidor_mcp", description="MCP de solo lectura de USFQ Schedule")
    p.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--progreso-local", help="Resumen privado exportado por el estudiante. Solo stdio.")
    a = p.parse_args(argv)
    progreso_local = None
    if a.progreso_local is not None:
        if a.transport != "stdio":
            p.error("Un resumen personal solo puede abrirse por stdio")
        from servidor_mcp.perfil import leer_progreso
        try:
            progreso_local = leer_progreso(a.progreso_local)
        except (ValueError, OSError, RecursionError):
            p.error("Se necesita un resumen MCP válido y privado, con permisos 0600")
    logging.basicConfig(stream=sys.stderr, level=os.environ.get("USFQ_MCP_LOG", "WARNING"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from servidor_mcp.catalogo import ConfiguracionInvalida

    if a.transport == "http":
        if os.environ.get("USFQ_MCP_HTTP_PRUEBAS") != "1":
            print("Streamable HTTP está deshabilitado: falta autenticación acordada con I2. "
                  "Solo para pruebas aisladas: USFQ_MCP_HTTP_PRUEBAS=1 y host de loopback.", file=sys.stderr)
            return 2
        if a.host not in LOOPBACK:
            print(f"Host {a.host!r} rechazado: el transporte HTTP de pruebas solo escucha en loopback.",
                  file=sys.stderr)
            return 2
    from servidor_mcp.servidor import crear_servidor

    try:
        servidor, estado = crear_servidor(progreso_local=progreso_local)
    except ConfiguracionInvalida as e:
        print(f"Configuración inválida: {e}", file=sys.stderr)
        return 2
    try:
        if a.transport == "stdio":
            from mcp.server.stdio import stdio_server

            async def correr():
                async with stdio_server() as (lectura, escritura):
                    await servidor.run(lectura, escritura, servidor.create_initialization_options())

            anyio.run(correr)
        else:
            import uvicorn

            app = servidor.streamable_http_app(host=a.host, max_request_body_size=64 * 1024, max_sessions=8)
            uvicorn.run(app, host=a.host, port=a.port, log_level="warning")
    finally:
        estado.origen.cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
