"""Pruebas del **protocolo** MCP con un cliente MCP real (SDK oficial ``mcp`` 2.x) — R23–R27.

Cada prueba lanza ``python -m servidor_mcp`` como subproceso y habla con él por stdio o Streamable HTTP;
no se llama a funciones de Python del servidor. Fuente del catálogo:

- ``USFQ_MCP_TEST_DATABASE_URL``: PostgreSQL real con el rol de solo lectura
  (``servidor_mcp/sql/rol_lectura.sql``). Se agregan las pruebas de permisos del rol.
- sin esa variable: archivos sintéticos (``USFQ_MCP_FUENTE=archivos``).

La equivalencia se comprueba contra ``ServicioAcademico`` sobre los archivos sintéticos, que son la misma
fuente que se importó a PostgreSQL. Ejecutar con el entorno de ``requirements-mcp.txt``::

    python -m unittest -v tests/mcp/test_protocolo_mcp.py
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.shared.exceptions import MCPError

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from services import ServicioAcademico  # noqa: E402
from services.asistente.asistente import Contexto  # noqa: E402
from services.asistente.herramientas import ejecutar  # noqa: E402

URL_PG = os.environ.get("USFQ_MCP_TEST_DATABASE_URL", "")
PERFIL = {"sintetico": True, "carrera": "1CMP", "aprobadas": ["ESL 0001", "ESL 0002", "ESL 0003"]}
PRIMER = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"]
NOMBRES = ["get_curriculum", "search_courses", "get_prerequisites", "get_eligible_courses", "list_offerings",
           "get_linked_components", "validate_schedule", "generate_schedules", "get_progress",
           "audit_graduation", "plan_semesters", "compare_schedules"]
# Una invocación válida por herramienta (los mismos casos de docs/mcp_herramientas_i2.md).
INVOCACIONES = {
    "get_progress": {"perfil": PERFIL},
    "audit_graduation": {"perfil": PERFIL},
    "plan_semesters": {"perfil": PERFIL, "creditos_max": 12},
    "compare_schedules": {"perfil": PERFIL, "a": ["4348"], "b": ["4348", "4355"]},
    "get_curriculum": {"perfil": PERFIL},
    "search_courses": {"texto": "estruc"},
    "get_prerequisites": {"perfil": PERFIL, "codigo": "CMP 3002"},
    "get_eligible_courses": {"perfil": PERFIL},
    "list_offerings": {"codigo": "MAT 1201"},
    "get_linked_components": {"perfil": PERFIL, "nrc": "4348"},
    "validate_schedule": {"perfil": PERFIL, "nrcs": ["4348", "4355"]},
    "generate_schedules": {"perfil": PERFIL, "requeridas": PRIMER, "dias_bloqueados": [4], "k": 2},
}


def entorno_servidor(**extra) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("USFQ_")}
    if URL_PG:
        env.update(USFQ_MCP_DATABASE_URL=URL_PG, USFQ_CATALOG_MODE="synthetic")
    else:
        env.update(USFQ_MCP_FUENTE="archivos")
    env.update(extra)
    return env


def parametros_stdio() -> StdioServerParameters:
    return StdioServerParameters(command=sys.executable, args=["-m", "servidor_mcp"], cwd=str(RAIZ),
                                 env=entorno_servidor())


def referencia(nombre: str, args: dict):
    """Resultado esperado: misma herramienta sobre ServicioAcademico con archivos y el mismo contexto."""
    args = dict(args)
    p = args.pop("perfil", None)
    ctx = Contexto(carrera=p["carrera"] if p else None, periodo="202620", aprobadas=list(p.get("aprobadas", []))
                   if p else [])
    return ejecutar(ServicioAcademico(), ctx, nombre, args)


def correr(coro):
    return asyncio.run(coro)


class ProtocoloStdio(unittest.TestCase):
    """Todo por stdio, con un solo servidor por prueba (subproceso real)."""

    def sesion(self, fn):
        async def principal():
            async with Client(parametros_stdio()) as c:
                return await fn(c)
        return correr(principal())

    def test_01_inicializacion_y_capacidades(self):
        async def fn(c):
            return c.protocol_version, c.server_capabilities
        version, caps = self.sesion(fn)
        self.assertTrue(version)
        self.assertIsNotNone(caps.tools, "debe anunciar la capacidad de herramientas")
        self.assertIsNone(caps.resources)
        self.assertIsNone(caps.prompts)

    def test_02_listado_y_esquemas(self):
        tools = self.sesion(lambda c: c.list_tools()).tools
        self.assertEqual([t.name for t in tools], NOMBRES)
        for t in tools:
            with self.subTest(t.name):
                s = t.input_schema
                self.assertFalse(s["additionalProperties"])
                self.assertIn("perfil", s["properties"])
                self.assertFalse(s["properties"]["perfil"]["additionalProperties"])
                self.assertNotIn("user_id", s["properties"])
                self.assertNotIn("usuario", s["properties"]["perfil"]["properties"])
                self.assertEqual("perfil" in s.get("required", []), t.name not in {"search_courses", "list_offerings"})
                self.assertTrue(t.annotations.read_only_hint)
                self.assertFalse(t.annotations.destructive_hint)
                self.assertEqual(t.output_schema["type"], "object")

    def test_03_herramientas_y_equivalencia(self):
        self.assertEqual(set(INVOCACIONES), set(NOMBRES))

        async def fn(c):
            return {n: await c.call_tool(n, a) for n, a in INVOCACIONES.items()}
        resultados = self.sesion(fn)
        for nombre, r in resultados.items():
            with self.subTest(nombre):
                self.assertFalse(r.is_error, r.content)
                self.assertEqual(r.structured_content, referencia(nombre, INVOCACIONES[nombre]),
                                 "el MCP debe devolver exactamente lo mismo que ServicioAcademico")
                self.assertEqual(json.loads(r.content[0].text), r.structured_content)
                self.assertEqual(r.meta["usfq/fuente"], "postgresql" if URL_PG else "archivos")

    def test_04_contenido_academico(self):
        async def fn(c):
            out = {}
            out["eleg"] = await c.call_tool("get_eligible_courses", {"perfil": PERFIL})
            out["pre"] = await c.call_tool("get_prerequisites", {"perfil": PERFIL, "codigo": "CMP 3002"})
            out["comp"] = await c.call_tool("get_linked_components", {"perfil": PERFIL, "nrc": "4348"})
            out["busq"] = await c.call_tool("search_courses", {"texto": "estruc"})
            out["val"] = await c.call_tool("validate_schedule", {"perfil": PERFIL, "nrcs": ["4348"]})
            return out
        o = self.sesion(fn)
        estados = {m["codigo"]: m for m in o["eleg"].structured_content["materias"]}
        self.assertEqual(estados["ESL 0004"]["estado"], "habilitada")
        self.assertEqual(estados["ESL 0005"]["estado"], "bloqueada")
        self.assertIn("ESL 0004", estados["ESL 0005"]["motivo"])
        self.assertTrue(o["pre"].structured_content["grupos"], "CMP 3002 tiene prerrequisitos")
        a, b = o["comp"].structured_content["elegida"]["secciones"]
        self.assertEqual(o["comp"].structured_content["vinculacion"], "compatible")
        self.assertTrue(set(a["vinculos"]) & set(b["vinculos"]))
        self.assertIn("CMP 3002", [x["codigo"] for x in o["busq"].structured_content["resultados"]],
                      "una búsqueda parcial («estruc») encuentra Estructuras de Datos")
        self.assertIn("falta_componente", [p["tipo"] for p in o["val"].structured_content["problemas"]])

    def test_05_top_k_sin_viernes_y_cero_creditos(self):
        args = {"perfil": PERFIL, "requeridas": [*PRIMER, "ESL 0004"], "dias_bloqueados": [4], "k": 5}
        r = self.sesion(lambda c: c.call_tool("generate_schedules", args))
        g = r.structured_content
        self.assertEqual(g["estado"], "optimo")
        self.assertEqual(len(g["horarios"]), 5)
        puntajes = [h["puntaje"] for h in g["horarios"]]
        self.assertEqual(puntajes, sorted(puntajes, reverse=True), "Top-K ordenado por puntaje")
        self.assertEqual(len({tuple(h["nrcs"]) for h in g["horarios"]}), 5, "cinco horarios distintos")
        for h in g["horarios"]:
            materias = {m["codigo"]: m for m in h["materias"]}
            self.assertIn("ESL 0004", materias)
            self.assertEqual(h["creditos"], sum(m["creditos"] for c, m in materias.items() if c != "ESL 0004"),
                             "la materia de 0 créditos no suma créditos")
            reuniones = [x for m in h["materias"] for s in m["secciones"] for x in s["reuniones"]]
            self.assertFalse([x for x in reuniones if x["dia"] == 4])

    def test_06_resultado_parcial_se_conserva(self):
        opcionales = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401", "CMP 1101", "ARL 1001", "ARL 1002"]
        args = {"perfil": PERFIL, "opcionales": opcionales, "k": 1}
        r = self.sesion(lambda c: c.call_tool("generate_schedules", args))
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(r.structured_content["estado"], "parcial", "con presupuesto agotado no se declara óptimo")

    def test_07_argumentos_invalidos(self):
        casos = {
            "parametro desconocido": ("search_courses", {"texto": "x", "q": "select 1"}),
            "user_id": ("get_eligible_courses", {"perfil": PERFIL, "user_id": 1}),
            "usuario en el perfil": ("get_eligible_courses", {"perfil": {**PERFIL, "usuario": "otro"}}),
            "perfil sin declarar sintético": ("get_eligible_courses", {"perfil": {"carrera": "1CMP"}}),
            "falta el perfil": ("get_eligible_courses", {}),
            "k fuera de rango": ("generate_schedules", {"perfil": PERFIL, "k": 99}),
            "k booleano": ("generate_schedules", {"perfil": PERFIL, "k": True}),
            "inyección en código": ("get_prerequisites", {"perfil": PERFIL, "codigo": "'; DROP TABLE x"}),
            "demasiados NRC": ("validate_schedule", {"perfil": PERFIL, "nrcs": ["4348"] * 21}),
            "argumentos enormes": ("search_courses", {"texto": "x", "relleno": "a" * 20000}),
        }

        async def fn(c):
            return {k: await c.call_tool(n, a) for k, (n, a) in casos.items()}
        for caso, r in self.sesion(fn).items():
            with self.subTest(caso):
                self.assertTrue(r.is_error)
                self.assertTrue(r.content[0].text.startswith("INVALID_TOOL_ARGS"), r.content[0].text)
                self.assertIsNone(r.structured_content)

    def test_08_perfil_validado_contra_el_catalogo(self):
        async def fn(c):
            return (await c.call_tool("get_curriculum", {"perfil": {**PERFIL, "carrera": "9XYZ"}}),
                    await c.call_tool("get_eligible_courses", {"perfil": {**PERFIL, "aprobadas": ["QUI 9999"]}}))
        for r in self.sesion(fn):
            self.assertTrue(r.is_error)
            self.assertTrue(r.content[0].text.startswith("INVALID_PROFILE"), r.content[0].text)

    def test_09_herramienta_desconocida_es_error_de_protocolo(self):
        async def fn(c):
            with self.assertRaises(MCPError):
                await c.call_tool("run_sql", {"q": "select * from app_user"})
            with self.assertRaises(MCPError):
                await c.call_tool("read_file", {"ruta": "/etc/passwd"})
            # La sesión sigue sana después de los rechazos.
            return await c.call_tool("search_courses", {"texto": "calculo"})
        self.assertFalse(self.sesion(fn).is_error)

    def test_10_concurrencia(self):
        async def fn(c):
            pedidos = [c.call_tool("generate_schedules", {"perfil": PERFIL, "requeridas": PRIMER, "k": 1})
                       for _ in range(4)] + [c.call_tool("search_courses", {"texto": "mat"}) for _ in range(4)]
            return await asyncio.gather(*pedidos)
        resultados = self.sesion(fn)
        self.assertTrue(all(not r.is_error for r in resultados))
        self.assertEqual(len({json.dumps(r.structured_content, sort_keys=True) for r in resultados[:4]}), 1)


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ProgresoLocal(unittest.TestCase):
    def test_archivo_minimo_autorizado_no_admite_otro_perfil(self):
        async def sesion(ruta, *, version_vigente):
            p = StdioServerParameters(command=sys.executable, args=["-m", "servidor_mcp", "--progreso-local", ruta],
                                      cwd=str(RAIZ), env=entorno_servidor())
            async with Client(p) as c:
                for t in (await c.list_tools()).tools:
                    self.assertNotIn("perfil", t.input_schema["properties"])
                r = await c.call_tool("get_progress", {})
                if not version_vigente:
                    self.assertTrue(r.is_error)
                    self.assertIn("CURRICULUM_MISMATCH", r.content[0].text)
                    self.assertNotIn("version-no-publicada", r.content[0].text)
                    return
                self.assertFalse(r.is_error)
                self.assertEqual(r.structured_content["materias"]["aprobadas"], 1)
                for args in ({"perfil": PERFIL}, {"ruta": "otro"}, {"usuario": "otro"}):
                    r = await c.call_tool("get_progress", args)
                    self.assertTrue(r.is_error)
                    self.assertNotIn("otro", r.content[0].text)

        with tempfile.TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / "progreso.json"
            archivo.write_text(json.dumps({"carrera": "1CMP", "aprobadas": ["CMP 1001"], "autorizar_mcp": True,
                                           "version": ServicioAcademico().malla("1CMP")["version"]}))
            archivo.chmod(0o600)
            correr(sesion(str(archivo), version_vigente=True))
            datos = json.loads(archivo.read_text())
            datos["version"] = "version-no-publicada"
            archivo.write_text(json.dumps(datos))
            correr(sesion(str(archivo), version_vigente=False))

    def test_no_admite_archivos_compartidos_o_exportaciones_completas(self):
        from servidor_mcp.perfil import leer_progreso
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / "progreso.json"
            datos = {"carrera": "1CMP", "version": "prueba", "aprobadas": [], "autorizar_mcp": True}
            archivo.write_text(json.dumps(datos))
            archivo.chmod(0o644)
            with self.assertRaises(ValueError):
                leer_progreso(archivo)
            archivo.chmod(0o600)
            self.assertEqual(leer_progreso(archivo), datos)
            enlace = Path(carpeta) / "enlace.json"
            enlace.symlink_to(archivo)
            with self.assertRaises(OSError):
                leer_progreso(enlace)
            for extra in ({"usuario": "otro"}, {"autorizar_mcp": False}, {"aprobadas": ["X" * 20000]}):
                archivo.write_text(json.dumps({**datos, **extra}))
                with self.assertRaises(ValueError):
                    leer_progreso(archivo)

    def test_nunca_se_usa_en_http(self):
        r = subprocess.run([sys.executable, "-m", "servidor_mcp", "--transport", "http", "--progreso-local",
                            "inexistente.json"], cwd=RAIZ, env=entorno_servidor(USFQ_MCP_HTTP_PRUEBAS="1"),
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 2)
        self.assertIn("stdio", r.stderr)


class TransporteHttp(unittest.TestCase):
    """Streamable HTTP: restringido por defecto; en loopback de pruebas, mismo comportamiento que stdio."""

    def arrancar(self, *args, **env):
        return subprocess.run([sys.executable, "-m", "servidor_mcp", *args], cwd=RAIZ, env=entorno_servidor(**env),
                              capture_output=True, text=True, timeout=60)

    def test_11_http_deshabilitado_por_defecto_y_fuera_de_loopback(self):
        r = self.arrancar("--transport", "http")
        self.assertEqual(r.returncode, 2)
        self.assertIn("deshabilitado", r.stderr)
        r = self.arrancar("--transport", "http", "--host", "0.0.0.0", USFQ_MCP_HTTP_PRUEBAS="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("loopback", r.stderr)

    def test_12_http_en_loopback(self):
        puerto = _puerto_libre()
        proc = subprocess.Popen([sys.executable, "-m", "servidor_mcp", "--transport", "http", "--port", str(puerto)],
                                cwd=RAIZ, env=entorno_servidor(USFQ_MCP_HTTP_PRUEBAS="1"),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    socket.create_connection(("127.0.0.1", puerto), timeout=0.2).close()
                    break
                except OSError:
                    time.sleep(0.1)
            url = f"http://127.0.0.1:{puerto}/mcp"

            async def fn():
                async with Client(url) as c:
                    nombres = [t.name for t in (await c.list_tools()).tools]
                    res = {n: await c.call_tool(n, a) for n, a in INVOCACIONES.items()}
                    return nombres, res
            nombres, res = correr(fn())
            self.assertEqual(nombres, NOMBRES)
            for n, r in res.items():
                with self.subTest(n):
                    self.assertFalse(r.is_error, r.content)
                    self.assertEqual(r.structured_content, referencia(n, INVOCACIONES[n]))
            # Protección contra DNS rebinding del SDK: Host u Origin ajenos se rechazan.
            import httpx2 as httpx

            cuerpo = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
            cab = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
            r = httpx.post(url, json=cuerpo, headers={**cab, "Host": "atacante.example"})
            self.assertEqual(r.status_code, 421)
            r = httpx.post(url, json=cuerpo, headers={**cab, "Origin": "https://atacante.example"})
            self.assertEqual(r.status_code, 403)
        finally:
            proc.terminate()
            proc.wait(timeout=10)


@unittest.skipUnless(URL_PG, "solo con PostgreSQL real")
class PermisosPostgres(unittest.TestCase):
    """El rol que usa el MCP no puede leer datos personales ni escribir (R24)."""

    @classmethod
    def setUpClass(cls):
        from sqlalchemy import create_engine
        cls.motor = create_engine(URL_PG)

    @classmethod
    def tearDownClass(cls):
        cls.motor.dispose()

    def consulta(self, sql):
        from sqlalchemy import text
        with self.motor.connect() as c:
            return c.execute(text(sql)).scalar()

    def test_13_lee_solo_el_catalogo_publicado(self):
        self.assertGreaterEqual(self.consulta("SELECT count(*) FROM catalog_snapshot WHERE status='published'"), 1)
        self.assertEqual(self.consulta("SELECT count(*) FROM catalog_snapshot WHERE status <> 'published'"), 0)
        self.assertEqual(self.consulta("SELECT count(*) FROM pg_policies WHERE schemaname=current_schema() "
                                       "AND policyname='mcp_solo_publicados' AND permissive='RESTRICTIVE'"), 2)
        for tabla in ("app_user", "user_session", "login_attempt", "user_profile", "user_passed_course",
                      "user_preference", "saved_schedule", "offering"):
            with self.subTest(tabla), self.assertRaises(Exception) as e:
                self.consulta(f"SELECT count(*) FROM {tabla}")
            self.assertIn("permission denied", str(e.exception))

    def test_14_no_puede_escribir(self):
        for sql in ("UPDATE catalog_snapshot SET status='retired'", "DELETE FROM curriculum_snapshot",
                    "CREATE TABLE intruso(i int)"):
            with self.subTest(sql), self.assertRaises(Exception) as e:
                self.consulta(sql)
            self.assertRegex(str(e.exception), "read-only transaction|permission denied")


if __name__ == "__main__":
    unittest.main(verbosity=2)
