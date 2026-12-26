"""Prueba de humo del contenedor MCP con un cliente MCP real por stdio (``docker run -i``).

    python scripts/mcp/humo_contenedor.py IMAGEN URL_POSTGRES_SOLO_LECTURA
"""
from __future__ import annotations

import asyncio
import sys

from mcp import Client, StdioServerParameters

PERFIL = {"sintetico": True, "carrera": "1CMP", "aprobadas": ["ESL 0001", "ESL 0002", "ESL 0003"]}


async def principal(imagen: str, url: str) -> int:
    p = StdioServerParameters(command="docker", args=["run", "--rm", "-i", "--network", "host", "--read-only",
                                                      "--cap-drop", "ALL", "-e", "USFQ_CATALOG_MODE=synthetic",
                                                      "-e", f"USFQ_MCP_DATABASE_URL={url}",
                                                      imagen])
    async with Client(p) as c:
        nombres = [t.name for t in (await c.list_tools()).tools]
        assert len(nombres) == 12, nombres
        r = await c.call_tool("get_eligible_courses", {"perfil": PERFIL})
        assert not r.is_error, r.content
        assert r.meta["usfq/fuente"] == "postgresql", r.meta
        estados = {m["codigo"]: m["estado"] for m in r.structured_content["materias"]}
        assert estados["ESL 0004"] == "habilitada" and estados["ESL 0005"] == "bloqueada", estados
        r = await c.call_tool("generate_schedules", {"perfil": PERFIL, "requeridas": ["MAT 1201", "MAT 1401",
                                                     "ESP 1001", "CMP 1001", "ECN 1001"], "k": 2})
        assert r.structured_content["estado"] in ("optimo", "parcial") and r.structured_content["horarios"]
    print(f"OK contenedor: {len(nombres)} herramientas; elegibilidad y generación desde PostgreSQL de solo lectura")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(principal(sys.argv[1], sys.argv[2])))
