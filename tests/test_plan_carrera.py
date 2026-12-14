"""«Mi plan de carrera»: la proyección respeta el grafo curricular, la carga y lo fijado, y no promete nada.

Usa las mallas del repositorio (sin oferta: el plan no depende de NRC).
"""
import unittest

from services.academico import ErrorServicio, ServicioAcademico
from services.plan_carrera import CREDITOS_MAX, planificar
from services.requisitos import es_condicion


def servicio():
    if not hasattr(servicio, "s"):
        servicio.s = ServicioAcademico()
    return servicio.s


class PlanCarreraTest(unittest.TestCase):
    def verificar_orden(self, carrera, plan, aprobadas=(), en_curso=()):
        malla = servicio()._malla(carrera)
        propios = {m.codigo: m for m in malla.materias}
        semestre_de = {c: 0 for c in [*aprobadas, *en_curso]}
        vistos = set()
        for s in plan["semestres"]:
            for m in s["materias"]:
                self.assertNotIn(m["codigo"], vistos, "una materia aparece dos veces")
                vistos.add(m["codigo"])
                semestre_de[m["codigo"]] = s["numero"]
        for codigo, numero in semestre_de.items():
            if numero == 0 or not propios[codigo].requisito_conocido:
                continue
            for grupo in propios[codigo].grupos:
                internos = [c for c in grupo if c in propios and not es_condicion(c)]
                if not internos or len(internos) < len([c for c in grupo if not es_condicion(c)]):
                    continue  # el grupo admite una condición o un requisito externo
                self.assertTrue(any(semestre_de.get(c, 99) < numero for c in internos),
                                f"{codigo} (semestre {numero}) sin {grupo} antes")
        return vistos

    def test_respeta_prerrequisitos_y_carga_en_varias_carreras(self):
        for carrera in ("1CMP", "1MAC", "1PSC", "1ARQ", "1MED", "1GST"):
            with self.subTest(carrera=carrera):
                plan = planificar(servicio(), carrera, creditos_max=15)
                self.verificar_orden(carrera, plan)
                for s in plan["semestres"]:
                    self.assertLessEqual(s["creditos"], 15)
                ubicadas = sum(len(s["materias"]) for s in plan["semestres"]) + len(plan["sin_ubicar"])
                self.assertEqual(ubicadas, plan["materias"]["pendientes"])
                self.assertEqual(plan["creditos"]["planificados"] + sum(x["creditos"] for x in plan["sin_ubicar"]),
                                 plan["creditos"]["pendientes"])

    def test_aprobadas_y_en_curso_se_distinguen(self):
        s = servicio()
        sem1 = [m["codigo"] for m in s.malla("1CMP")["materias"] if m["semestre"] == "1" and not m["marcador"]]
        aprobadas, en_curso = sem1[:3], sem1[3:5]
        plan = planificar(s, "1CMP", aprobadas, en_curso=en_curso)
        self.assertEqual([m["codigo"] for m in plan["en_curso"]], en_curso)
        self.assertEqual(plan["materias"]["aprobadas"], 3)
        self.assertEqual(plan["materias"]["en_curso"], 2)
        planificadas = self.verificar_orden("1CMP", plan, aprobadas, en_curso)
        self.assertFalse(planificadas & set(aprobadas + en_curso))
        total = plan["creditos"]
        self.assertEqual(total["aprobados"] + total["en_curso"] + total["exonerados"] + total["pendientes"],
                         total["total_malla"])

    def test_carga_por_semestre_y_materia_fijada(self):
        base = planificar(servicio(), "1CMP", creditos_max=12)
        malla = servicio()._malla("1CMP")
        tarde = next(m["codigo"] for s in reversed(base["semestres"]) for m in s["materias"]
                     if malla.materia(m["codigo"]).grupos and malla.materia(m["codigo"]).requisito_conocido)
        temprana = next(m["codigo"] for m in base["semestres"][0]["materias"] if m["desbloquea"] == 0)
        plan = planificar(servicio(), "1CMP", creditos_max=12, cargas={"2": 18}, fijadas={temprana: 3, tarde: 1})
        self.assertEqual(plan["semestres"][1]["tope"], 18)
        self.assertLessEqual(plan["semestres"][1]["creditos"], 18)
        en_3 = [m for m in plan["semestres"][2]["materias"] if m["codigo"] == temprana]
        self.assertTrue(en_3 and en_3[0]["fijada"])
        self.assertTrue(any(tarde in a for a in plan["avisos"]))  # sin prerrequisitos no se adelanta
        self.assertNotIn(tarde, [m["codigo"] for m in plan["semestres"][0]["materias"]])

    def test_criticas_ordenadas_por_cadena(self):
        plan = planificar(servicio(), "1CMP")
        cadenas = [c["cadena"] for c in plan["criticas"]]
        self.assertEqual(cadenas, sorted(cadenas, reverse=True))
        self.assertGreaterEqual(cadenas[0], 4)

    def test_reglas_desconocidas_quedan_por_verificar(self):
        s = servicio()
        carrera = next(c["id"] for c in s.carreras()["carreras"] if c["reglas_desconocidas"])
        plan = planificar(s, carrera)
        marcadas = [m for x in plan["semestres"] for m in x["materias"] if m.get("requisito_por_verificar")]
        self.assertEqual(len(marcadas) + sum(1 for x in plan["sin_ubicar"]
                                             if not s._malla(carrera).materia(x["codigo"]).requisito_conocido),
                         plan["materias"]["requisito_por_verificar"])
        self.assertTrue(marcadas)

    def test_es_orientativo_y_cita_lo_publicado(self):
        plan = planificar(servicio(), "1CMP")
        self.assertIn("orientativa", plan["aviso"])
        self.assertIn("no garantiza", plan["aviso"])
        publicado = plan["graduacion"]["publicado"]
        self.assertEqual(publicado["creditos_totales_publicados"], plan["creditos"]["total_malla"])
        claves = {k for s in plan["semestres"] for m in s["materias"] for k in m} | set(plan)
        self.assertFalse({"fecha", "anio", "graduacion_estimada"} & claves)  # sin fechas inventadas

    def test_entradas_invalidas(self):
        for kw in ({"creditos_max": 2}, {"creditos_max": CREDITOS_MAX + 1}, {"creditos_max": True},
                   {"fijadas": {"XXX 0000": 1}}, {"fijadas": {"CMP 1101": 0}}, {"cargas": {"1": 99}}):
            with self.subTest(kw=kw), self.assertRaises(ErrorServicio) as e:
                planificar(servicio(), "1CMP", **kw)
            self.assertEqual(e.exception.codigo, "INVALID_PLAN")


if __name__ == "__main__":
    unittest.main()
