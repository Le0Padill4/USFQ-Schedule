"""Servidor MCP de solo lectura de USFQ Schedule (R23–R27).

Expone las 12 herramientas de ``services/asistente/herramientas.py`` con el SDK oficial ``mcp`` 2.x.
Las reglas y los algoritmos viven en ``services/`` y ``domain/``: este paquete solo adapta el protocolo,
valida entradas y protege el acceso. Ver ``docs/mcp.md``.
"""
