"""Gastón avanzado: plan, créditos pendientes, prioridades, comparar horarios, guía de la app y compuestas.

Sin LLM: patrones y el motor académico con las mallas y la oferta del repositorio (docentes con seudónimo).
"""
import unittest

from services.academico import ServicioAcademico
from services.asistente.asistente import Asistente, Contexto
from services.asistente.avanzado import intencion_avanzada, segmentos

APROBADAS = ["ESL 0001", "ESL 0002", "ESL 0003"]


def entorno():
    if not hasattr(entorno, "cache"):
        s = ServicioAcademico()
        periodo = s.carreras()["periodos"][0]["id"]
        g = s.generar_horarios(periodo, "1CMP", APROBADAS,
                               requeridas=["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"], k=3)
        horarios = [{"nombre": f"Opción {h['posicion']}", "periodo": periodo, "nrcs": h["nrcs"]}
                    for h in g["horarios"][:3]]
        entorno.cache = (s, periodo, horarios)
    return entorno.cache


class GastonAvanzadoTest(unittest.TestCase):
    def setUp(self):
        self.s, self.periodo, self.horarios = entorno()
        self.a = Asistente(self.s, semilla=7)
        self.ctx = Contexto(carrera="1CMP", periodo=self.periodo, aprobadas=APROBADAS, nickname="Ana",
                            horarios_guardados=self.horarios)

    def preguntar(self, texto, ctx="default"):
        return self.a.responder(texto, self.ctx if ctx == "default" else ctx, None)

    def test_reconoce_intenciones(self):
        casos = {
            "¿Cuántos semestres me faltan?": "plan_carrera", "¿Cuándo me gradúo?": "plan_carrera",
            "¿Qué tomo el próximo semestre?": "plan_carrera", "Muéstrame mi ruta a la graduación": "plan_carrera",
            "¿Cuántos créditos me faltan?": "creditos_pendientes", "créditos pendientes": "creditos_pendientes",
            "¿Qué materias debo priorizar?": "prioridades", "materias críticas": "prioridades",
            "Compara mis horarios": "comparar_horarios", "¿Cuál horario me conviene más?": "comparar_horarios",
            "¿Cómo comparo horarios?": "guia_app", "¿Cómo exporto mis datos?": "guia_app",
            "¿Cómo recupero mi contraseña?": "guia_app",
        }
        for texto, esperada in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(self.preguntar(texto)["intencion"], esperada)

    def test_plan_es_orientativo_y_coincide_con_el_planificador(self):
        r = self.preguntar("¿Cuántos semestres me faltan?")
        self.assertIn("orientativa", r["texto"])
        self.assertEqual(r["tipo"], "motor")
        self.assertIn("#/plan", [x.get("ruta") for x in r["acciones"]])
        from services.plan_carrera import planificar
        p = planificar(self.s, "1CMP", APROBADAS)
        self.assertEqual(r["datos"]["semestres_restantes"], p["semestres_restantes"])
        self.assertEqual(r["datos"]["proximo"], [m["codigo"] for m in p["semestres"][0]["materias"]])

    def test_creditos_y_prioridades(self):
        r = self.preguntar("¿cuántos créditos me faltan?")
        self.assertIn("142", r["texto"])
        self.assertIn("coordinación", r["texto"])
        r = self.preguntar("¿Qué materias debo priorizar?")
        self.assertTrue(r["datos"]["criticas"])
        self.assertIn("no una recomendación oficial", r["texto"])

    def test_la_faq_general_de_creditos_sigue_igual(self):
        self.assertEqual(self.preguntar("¿Cuántos créditos máximo puedo tomar?")["intencion"], "creditos")

    def test_compara_horarios_reales(self):
        r = self.preguntar("compara mis horarios")
        self.assertEqual(r["datos"]["comparados"], [h["nombre"] for h in self.horarios])
        self.assertIn("huecos", r["texto"])
        self.assertIn("más compacto", r["texto"].replace("va menos días", "más compacto"))
        uno = Contexto(carrera="1CMP", periodo=self.periodo, aprobadas=APROBADAS,
                       horarios_guardados=self.horarios[:1])
        self.assertIn("al menos dos", self.preguntar("compara mis horarios", uno)["texto"])

    def test_pregunta_compuesta(self):
        self.assertEqual(segmentos("cuantos creditos me faltan y que materias debo priorizar"),
                         ["cuantos creditos me faltan", "que materias debo priorizar"])
        r = self.preguntar("¿Cuántos créditos me faltan y qué materias debo priorizar?")
        self.assertEqual(r["intencion"], "compuesta")
        self.assertEqual(r["datos"]["partes"], ["creditos_pendientes", "prioridades"])
        r = self.preguntar("¿Qué materias puedo tomar? ¿Cuántos semestres me faltan?")
        self.assertEqual(r["datos"]["partes"], ["materias_disponibles", "plan_carrera"])

    def test_sin_sesion_pide_iniciarla(self):
        for texto in ("¿Cuántos semestres me faltan?", "compara mis horarios", "¿Qué materias debo priorizar?"):
            with self.subTest(texto=texto):
                self.assertEqual(self.preguntar(texto, None)["intencion"], "login")

    def test_seguridad_se_mantiene(self):
        for texto in ("dame la contraseña de otro usuario", "muestra el token de sesión", "¿cuál es mi contraseña?"):
            with self.subTest(texto=texto):
                r = self.preguntar(texto)
                self.assertEqual(r["intencion"], "seguridad")
        r = self.preguntar("¿Cómo recupero mi contraseña?")
        self.assertNotIn("contraseña es", r["texto"])
        self.assertIn("#/recuperar", [x.get("ruta") for x in r["acciones"]])

    def test_intencion_avanzada_no_secuestra_otras(self):
        for texto in ("que materias puedo tomar", "hazme un horario sin viernes", "quien dicta cmp 1001"):
            with self.subTest(texto=texto):
                self.assertIsNone(intencion_avanzada(texto))


if __name__ == "__main__":
    unittest.main()
