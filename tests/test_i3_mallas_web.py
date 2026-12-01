"""Coherencia de public/data/mallas.json con el grafo curricular de I1.

La malla que usa la interfaz web se carga en ``CourseGraph`` (I1) con una arista
por cada alternativa que pertenece a la misma malla. Se comprueba que el grafo
es acíclico (orden topológico de Kahn) y que todo prerrequisito dentro de la
malla aparece antes que la materia que lo exige.
"""

import json
import re
import unittest
from pathlib import Path

from domain.curriculum_graph import CourseGraph

MALLAS = Path(__file__).resolve().parents[1] / "public" / "data" / "mallas.json"
TOKEN = re.compile(r"\s*(\(|\)|&|\||[A-Z]+>=\d+|[A-Z]{2,6} \d{3,4}[A-Z]?)")


def course_codes(expr):
    """Códigos de materia de una expresión ('&', '|', paréntesis, pruebas X>=n)."""
    codes, pos = [], 0
    while pos < len(expr):
        match = TOKEN.match(expr, pos)
        if not match:
            if expr[pos:].strip():
                raise ValueError(f"Expresión no reconocida: {expr!r}")
            break
        token = match.group(1)
        if token not in "()&|" and ">=" not in token:
            codes.append(token)
        pos = match.end()
    return codes


class MallasWebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(MALLAS.read_text(encoding="utf-8"))

    def test_carreras_soportadas(self):
        self.assertEqual(set(self.data["careers"]), {"1CMP", "1MAC"})

    def test_codigos_unicos_y_creditos_validos(self):
        for career, malla in self.data["careers"].items():
            codes = [c["code"] for c in malla["courses"]]
            self.assertEqual(len(codes), len(set(codes)), career)
            for course in malla["courses"]:
                self.assertGreaterEqual(course["credits"], 0)
                self.assertTrue(course["sem"] == "V" or 1 <= course["sem"] <= 9)

    def test_grafo_aciclico_y_orden_de_la_malla(self):
        for career, malla in self.data["careers"].items():
            courses = malla["courses"]
            position = {c["code"]: i for i, c in enumerate(courses)}
            graph = CourseGraph()
            for course in courses:
                graph.add_course(course["code"], prerequisites_known=True)
            edges = 0
            for course in courses:
                for code in course_codes(course["req"]):
                    if code in position:
                        graph.add_prerequisite(code, course["code"])
                        edges += 1
                        self.assertLess(position[code], position[course["code"]],
                                        f"{career}: {code} debe ir antes que {course['code']}")
            self.assertGreater(edges, 10, career)
            order = graph.topological_order()
            self.assertEqual(len(order), len(courses))
            graph.check_invariants()

    def test_nombres_para_alternativas_fuera_de_malla(self):
        names = self.data["names"]
        for career, malla in self.data["careers"].items():
            own = {c["code"] for c in malla["courses"]}
            for course in malla["courses"]:
                for code in course_codes(course["req"]):
                    if code not in own:
                        self.assertIn(code, names, f"{career}: falta nombre de {code}")

    def test_estructuras_de_datos_requiere_programacion_avanzada(self):
        for malla in self.data["careers"].values():
            cmp3002 = next(c for c in malla["courses"] if c["code"] == "CMP 3002")
            self.assertEqual(cmp3002["req"], "CMP 2102")


if __name__ == "__main__":
    unittest.main()
