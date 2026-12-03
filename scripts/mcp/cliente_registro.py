"""Cliente MCP real (SDK oficial) que registra cada invocación para la evidencia de la demostración.

    python scripts/mcp/cliente_registro.py EVIDENCIA.jsonl listar
    python scripts/mcp/cliente_registro.py EVIDENCIA.jsonl llamar HERRAMIENTA '{"perfil": {...}, ...}'

Lanza ``python -m servidor_mcp`` por stdio con el entorno actual. Usa ``USFQ_MCP_DATABASE_URL`` o
``USFQ_MCP_FUENTE=archivos``. Cada línea del JSONL guarda la fecha, la operación, los argumentos (sintéticos),
``is_error``, el texto de error si lo hay y el resultado estructurado completo, para poder verificarlo después.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

RAIZ = Path(__file__).resolve().parents[2]


async def principal(evidencia: Path, operacion: str, nombre: str | None, args: dict) -> int:
    p = StdioServerParameters(command=sys.executable, args=["-m", "servidor_mcp"], cwd=str(RAIZ),
                              env={**os.environ, "USFQ_MCP_LOG": "INFO"})
    async with Client(p) as c:
        registro = {"fecha": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "protocolo": c.protocol_version,
                    "operacion": operacion}
        if operacion == "listar":
            tools = (await c.list_tools()).tools
            registro["herramientas"] = [t.name for t in tools]
            print(json.dumps(registro["herramientas"], ensure_ascii=False))
        else:
            r = await c.call_tool(nombre, args)
            registro.update(herramienta=nombre, argumentos=args, is_error=bool(r.is_error),
                            fuente=(r.meta or {}).get("usfq/fuente"),
                            error=r.content[0].text if r.is_error else None, resultado=r.structured_content)
            print(json.dumps(r.structured_content if not r.is_error else {"error": r.content[0].text},
                             ensure_ascii=False))
    with evidencia.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[2] not in ("listar", "llamar"):
        print(__doc__)
        sys.exit(2)
    nombre = sys.argv[3] if sys.argv[2] == "llamar" else None
    argumentos = json.loads(sys.argv[4]) if sys.argv[2] == "llamar" else {}
    sys.exit(asyncio.run(principal(Path(sys.argv[1]), sys.argv[2], nombre, argumentos)))
