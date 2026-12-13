"""Coherencia de public/data/mallas.json con el grafo curricular de I1.

La malla que usa la interfaz web se carga en ``CourseGraph`` (I1) con una arista
por cada alternativa que pertenece a la misma malla. Para las carreras
verificadas a mano en v1.0 (1CMP y 1MAC) se exige un grafo acíclico y que todo
prerrequisito dentro de la malla aparezca antes que la materia que lo exige.

Desde el bloque 2 el archivo incluye todas las carreras de grado con malla
publicada. Las extraídas automáticamente pueden traer inconsistencias de la
fuente (ciclos entre alternativas, prerrequisitos en el mismo semestre); para
ellas se exige que el servicio las cargue y que cada ajuste quede informado.
"""

import json
import re
import unittest
from pathlib import Path

from domain.carreras import VERIFICADAS_V1, es_codigo_carrera
from domain.curriculum_graph import CourseGraph
from services.catalogo import construir_malla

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
        self.assertLessEqual(set(VERIFICADAS_V1), set(self.data["careers"]))
        self.assertTrue(all(es_codigo_carrera(c) for c in self.data["careers"]))
        for codigo in VERIFICADAS_V1:
            self.assertEqual(self.data["careers"][codigo]["verificacion"], "verificada_manualmente")

    def test_todas_las_carreras_se_cargan_y_los_ajustes_se_informan(self):
        for career, malla in self.data["careers"].items():
            with self.subTest(career=career):
                construida = construir_malla(career, malla, "prueba")
                ajustes = construida.info.get("ajustes_reglas", {})
                originales = {c["code"]: c["req"] for c in malla["courses"]}
                for m in construida.materias:
                    if m.codigo not in ajustes:
                        continue
                    self.assertTrue(originales[m.codigo])  # solo se ajusta una regla publicada
                    self.assertIn("ciclo", ajustes[m.codigo])
                self.assertEqual(len(construida.reglas.topological_order()) >= len(malla["courses"]), True)

    def test_codigos_unicos_y_creditos_validos(self):
        for career, malla in self.data["careers"].items():
            codes = [c["code"] for c in malla["courses"]]
            self.assertEqual(len(codes), len(set(codes)), career)
            maximo = 9 if career in VERIFICADAS_V1 else 14  # Medicina publica 12 semestres
            for course in malla["courses"]:
                self.assertGreaterEqual(course["credits"], 0)
                self.assertTrue(course["sem"] == "V" or 1 <= course["sem"] <= maximo, (career, course["code"]))

    def test_grafo_aciclico_y_orden_de_la_malla(self):
        for career in VERIFICADAS_V1:
            malla = self.data["careers"][career]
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
        en_alguna_malla = {c["code"] for m in self.data["careers"].values() for c in m["courses"]}
        sin_nombre = set()
        for career, malla in self.data["careers"].items():
            own = {c["code"] for c in malla["courses"]}
            for course in malla["courses"]:
                for code in course_codes(course["req"]):
                    if code in own:
                        continue
                    if career in VERIFICADAS_V1:
                        self.assertIn(code, names, f"{career}: falta nombre de {code}")
                    elif code not in names and code not in en_alguna_malla:
                        sin_nombre.add(code)
        # La fuente publica algunas variantes en inglés (sufijo E) sin descripción: no se inventa su
        # nombre (la interfaz muestra el código). Cualquier otro faltante es una regresión del extractor.
        self.assertTrue(all(code.endswith("E") for code in sin_nombre), sorted(sin_nombre))

    def test_estructuras_de_datos_requiere_programacion_avanzada(self):
        for malla in (self.data["careers"][c] for c in VERIFICADAS_V1):
            cmp3002 = next(c for c in malla["courses"] if c["code"] == "CMP 3002")
            self.assertEqual(cmp3002["req"], "CMP 2102")


if __name__ == "__main__":
    unittest.main()
