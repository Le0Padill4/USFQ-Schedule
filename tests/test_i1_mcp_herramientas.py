"""Conformidad de las 12 herramientas de solo lectura (docs/mcp_herramientas_i2.md).

I2 puede reutilizar estos casos contra su servidor MCP: misma entrada, mismo resultado o mismo código de error.
Contexto sintético: 1CMP con ESL 0001–0003 aprobadas, período 202620 con docentes seudónimos.
"""
import copy
import unittest

from services import ErrorServicio, ServicioAcademico
from services.asistente.asistente import Contexto
from services.asistente.herramientas import HERRAMIENTAS, ejecutar

PRIMER_SEMESTRE = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"]


class HerramientasMcpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = ServicioAcademico()
        cls.ctx = Contexto(carrera="1CMP", periodo="202620", aprobadas=["ESL 0001", "ESL 0002", "ESL 0003"])

    def rechazo(self, nombre, args, codigo, ctx=None):
        with self.assertRaises(ErrorServicio) as e:
            ejecutar(self.s, ctx or self.ctx, nombre, args)
        self.assertEqual(e.exception.codigo, codigo)

    def test_01_catalogo_de_esquemas(self):
        self.assertEqual(len(HERRAMIENTAS), 12)
        for nombre, h in HERRAMIENTAS.items():
            with self.subTest(nombre):
                self.assertFalse(h["parametros"]["additionalProperties"])
                self.assertNotIn("usuario", h["parametros"]["properties"])
                self.assertNotIn("carrera", h["parametros"]["properties"])

    def test_02_a_09_respuestas(self):
        self.assertEqual(len(ejecutar(self.s, self.ctx, "get_curriculum", {})["materias"]), 54)
        self.assertEqual(ejecutar(self.s, self.ctx, "search_courses", {"texto": "cálculo"})["resultados"][0]["codigo"],
                         "MAT 1201")
        grupos = ejecutar(self.s, self.ctx, "get_prerequisites", {"codigo": "MAT 1202"})["grupos"]
        self.assertIn("MAT 1201", [x["codigo"] for x in grupos[0]])
        eleg = {m["codigo"]: m for m in ejecutar(self.s, self.ctx, "get_eligible_courses", {})["materias"]}
        self.assertEqual(eleg["ESL 0004"]["estado"], "habilitada")
        self.assertEqual(eleg["ESL 0005"]["estado"], "bloqueada")
        self.assertIn("ESL 0004", eleg["ESL 0005"]["motivo"])
        secciones = ejecutar(self.s, self.ctx, "list_offerings", {"codigo": "MAT 1201"})["secciones"]
        self.assertTrue({"Teoría", "Ejercicios"} <= {s["componente"] for s in secciones})
        comp = ejecutar(self.s, self.ctx, "get_linked_components", {"nrc": "4348"})
        self.assertEqual(comp["vinculacion"], "compatible")
        a, b = comp["elegida"]["secciones"]
        self.assertTrue(set(a["vinculos"]) & set(b["vinculos"]))
        val = ejecutar(self.s, self.ctx, "validate_schedule", {"nrcs": ["4348"]})
        self.assertFalse(val["valido"])
        self.assertIn("falta_componente", [p["tipo"] for p in val["problemas"]])
        gen = ejecutar(self.s, self.ctx, "generate_schedules",
                       {"requeridas": PRIMER_SEMESTRE, "dias_bloqueados": [4], "k": 2})
        self.assertEqual(gen["estado"], "optimo")
        self.assertTrue(1 <= len(gen["horarios"]) <= 2)
        for h in gen["horarios"]:
            self.assertFalse([x for m in h["materias"] for s in m["secciones"] for x in s["reuniones"]
                              if x["dia"] == 4])

    def test_10_a_15_rechazos(self):
        self.rechazo("run_sql", {"q": "select 1"}, "TOOL_NOT_ALLOWED")
        self.rechazo("search_courses", {"texto": "x", "usuario": "otro"}, "INVALID_TOOL_ARGS")
        self.rechazo("get_eligible_courses", {"carrera": "1MAC"}, "INVALID_TOOL_ARGS")
        self.rechazo("get_prerequisites", {"codigo": "'; DROP"}, "INVALID_TOOL_ARGS")
        self.rechazo("validate_schedule", {"nrcs": ["4348"] * 21}, "INVALID_TOOL_ARGS")
        self.rechazo("generate_schedules", {"k": True}, "INVALID_TOOL_ARGS")
        self.rechazo("generate_schedules", {"k": 99}, "INVALID_TOOL_ARGS")

    def test_16_sin_carrera(self):
        self.rechazo("get_curriculum", {}, "CAREER_NOT_SUPPORTED", Contexto(carrera=None, periodo="202620"))

    def test_17_solo_lectura(self):
        antes = copy.deepcopy(self.ctx)
        ejecutar(self.s, self.ctx, "generate_schedules", {"requeridas": PRIMER_SEMESTRE, "k": 1})
        ejecutar(self.s, self.ctx, "validate_schedule", {"nrcs": ["4348", "4355"]})
        self.assertEqual(self.ctx, antes)


if __name__ == "__main__":
    unittest.main()
