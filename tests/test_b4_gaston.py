"""Bloque 4: Gastón multicarrera y planificación con el generador.

Usa el catálogo del repositorio (66 mallas; oferta con docentes seudonimizados) y cuentas sintéticas.
"""
import random
import unittest
from functools import lru_cache

from services import ServicioAcademico
from services.asistente import planificador
from services.asistente.asistente import Asistente, Contexto, normalizar, requisito_legible
from services.asistente.conversacion import Conversacion

ESL = ["ESL 0001", "ESL 0002", "ESL 0003"]


@lru_cache(maxsize=1)
def servicio():
    return ServicioAcademico()


def nuevo():
    return Asistente(ServicioAcademico(), semilla=1)  # catálogo propio: permite contar mallas construidas


class PlanificadorTest(unittest.TestCase):
    def test_ida_y_vuelta(self):
        rng = random.Random(4)
        for _ in range(1500):
            p = {}
            dias = sorted(rng.sample(range(6), rng.randint(0, 3)))
            if dias:
                p["dias_bloqueados"] = dias
            if rng.random() < .5:
                p["hora_entrada"] = f"{rng.randint(7, 12):02d}:{rng.choice([0, 30]):02d}"
            if rng.random() < .5:
                p["hora_salida"] = f"{rng.randint(13, 21):02d}:{rng.choice([0, 15, 30]):02d}"
            if ("hora_entrada" in p or "hora_salida" in p) and rng.random() < .5:
                p["modo_horario"] = "preferencia"
            if rng.random() < .3:
                p["diversidad"] = True
            if rng.random() < .3:
                p["incluir_llenas"] = True
            with self.subTest(p=p):
                self.assertEqual(planificador.leer(normalizar(planificador.escribir(p))), p)

    def test_frases(self):
        casos = {
            "Hazme un horario sin viernes que termine antes de las 3": {"dias_bloqueados": [4], "hora_salida": "15:00"},
            "no quiero clases antes de las 8 ni después de las 6": {"hora_entrada": "08:00", "hora_salida": "18:00"},
            "hazme un horario sin lunes ni viernes": {"dias_bloqueados": [0, 4]},
            "quiero salir antes de las 15:30 de preferencia": {"hora_salida": "15:30", "modo_horario": "preferencia"},
            "nada después de las 5 pm": {"hora_salida": "17:00"},
            "dame horarios variados incluyendo secciones sin cupo": {"diversidad": True, "incluir_llenas": True},
            "hazme un horario sin huecos": {},
        }
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(planificador.leer(normalizar(texto)), esperado)

    def test_aplicar_solo_lo_que_gaston_puede_pedir(self):
        p = {"hora_salida": "12:00", "modo_horario": "preferencia", "dias_bloqueados": [4]}
        self.assertEqual(planificador.aplicar(p, {"hora_salida": None}), {"dias_bloqueados": [4]})
        self.assertEqual(planificador.aplicar(p, {"dias_bloqueados": []}),
                         {"hora_salida": "12:00", "modo_horario": "preferencia"})
        self.assertIsNone(planificador.aplicar(p, {"requeridas": [], "opcionales": []}))
        self.assertIsNone(planificador.aplicar(p, {"creditos_min": 12}))


class CarrerasTest(unittest.TestCase):
    def setUp(self):
        self.a = Asistente(servicio(), semilla=1)

    def r(self, texto, **kw):
        return self.a.responder(texto, **kw)

    def test_listado_y_colegio(self):
        r = self.r("¿Qué carreras hay?")
        self.assertEqual(r["intencion"], "carreras")
        self.assertIn(f"{len(servicio().carreras()['carreras'])} mallas de grado", r["texto"])
        self.assertIn("verificadas a mano (1CMP, 1MAC)", r["texto"])
        r = self.r("¿Qué carreras tiene el Colegio de Ciencias de la Salud?")
        self.assertIn("1MED · Medicina", r["texto"])
        self.assertNotIn("Ciencias Políticas", r["texto"])  # «ciencias» no identifica una carrera

    def test_semestre_con_fuente_y_seguimiento(self):
        r = self.r("¿Qué materias tiene Psicología Clínica en primer semestre?")
        self.assertEqual(r["intencion"], "info_carrera")
        self.assertIn("1PSC", r["texto"])
        self.assertIn("extraída automáticamente", r["texto"])
        self.assertTrue(r["fuentes"][0]["url"].endswith("codigoCarrera=1PSC"))
        siguiente = self.r("¿y en segundo semestre?", conversacion=r["conversacion"])
        self.assertIn("semestre 2", siguiente["texto"])
        self.assertIn("1PSC", siguiente["texto"])

    def test_homonimas_piden_aclaracion_con_botones(self):
        r = self.r("¿Cuántos créditos tiene la carrera de Arquitectura?")
        self.assertEqual(r["intencion"], "aclaracion")
        consultas = [x["consulta"] for x in r["acciones"]]
        self.assertEqual(len(consultas), 2)
        elegida = self.r(consultas[1])
        self.assertEqual(elegida["intencion"], "info_carrera")
        self.assertIn("créditos sumando sus materias y casillas", elegida["texto"])

    def test_creditos_no_se_inventan(self):
        for codigo in ("1CMP", "1PSC", "1MED"):
            m = servicio().malla(codigo)
            suma = sum(x["creditos"] for x in m["materias"])
            r = self.r(f"¿Qué es {codigo}?")
            self.assertIn(f"{suma} créditos", r["texto"])
            if m.get("creditos_totales_publicados") == suma:
                self.assertIn("coincide con el total que publica la malla", r["texto"])

    def test_codigos_de_materia_no_son_carreras(self):
        r = self.r("¿Qué es 3001?")
        self.assertNotEqual(r["intencion"], "info_carrera")
        r = self.r("¿Cuáles son los prerrequisitos de ADM 3001?")
        self.assertEqual(r["intencion"], "prerrequisitos")

    def test_requisito_que_cambia_por_carrera(self):
        s = servicio()
        mallas = s.catalogo.mallas
        variable = None
        for codigo in sorted(mallas.nombres_por_codigo()):
            cars = mallas.carreras_con(codigo)
            if len(cars) > 1 and len({requisito_legible(s.prerrequisitos(c, codigo)) for c in cars[:12]}) > 1:
                variable = codigo
                break
        self.assertIsNotNone(variable, "el catálogo tiene alguna materia con requisitos distintos por carrera")
        r = self.r(f"¿Cuáles son los prerrequisitos de {variable}?")
        self.assertIn("depende de la carrera", r["texto"])
        self.assertGreater(len(set(r["datos"]["por_carrera"].values())), 1)
        self.assertTrue(all(x["tipo"] == "preguntar" for x in r["acciones"]))

    def test_materia_de_otra_carrera(self):
        r = self.r("Prerrequisitos de ADM 3001 en 1ADM")
        self.assertIn("no está en la malla de 1ADM", r["texto"])

    def test_sin_sesion_no_construye_todas_las_mallas(self):
        a = nuevo()
        a.responder("¿Cuáles son los prerrequisitos de Recursos Humanos?")
        self.assertLess(a.s.catalogo.mallas.construidas, 10)

    def test_nombre_repetido_entre_carreras_pide_aclaracion(self):
        r = self.r("¿Cuáles son los prerrequisitos de Recursos Humanos?")
        self.assertEqual(r["intencion"], "aclaracion")
        self.assertEqual({x["texto"].split(" · ")[0] for x in r["acciones"]}, {"ADM 3001", "HSP 3001"})

    def test_muchas_coincidencias_no_adivina(self):
        r = self.r("¿Quién da Física?", conversacion={"ultima_materia": "MAT 1202"})
        self.assertEqual(r["intencion"], "aclaracion")
        self.assertNotIn("MAT 1202", r["texto"])

    def test_conversacion_valida_la_carrera(self):
        self.assertEqual(Conversacion.desde_dict({"ultima_carrera": "1PSC"}).ultima_carrera, "1PSC")
        for malo in ("PSC", "1psc; drop", 7, "1PSCXXXX"):
            self.assertIsNone(Conversacion.desde_dict({"ultima_carrera": malo}).ultima_carrera)


class PlanConSesionTest(unittest.TestCase):
    def setUp(self):
        self.a = Asistente(servicio(), semilla=1)
        self.ctx = Contexto(carrera="1CMP", periodo="202620", aprobadas=list(ESL), nickname="Sintética")

    def test_infactible_ofrece_sugerencias_que_piden_exactamente_el_cambio(self):
        texto = "Hazme un horario sin viernes que termine antes de las 12"
        r = self.a.responder(texto, self.ctx)
        self.assertEqual(r["datos"]["generacion"]["horarios"], [])
        self.assertNotIn("guardar_horario", [x["tipo"] for x in r["acciones"]])
        base = planificador.leer(normalizar(texto))
        sugeridas = {s["descripcion"]: s["cambios"] for s in r["datos"]["generacion"]["sugerencias"]}
        botones = [x for x in r["acciones"] if x["tipo"] == "preguntar"]
        self.assertTrue(botones)
        for b in botones:
            esperado = planificador.aplicar(base, sugeridas[b["texto"]])
            self.assertEqual(planificador.leer(normalizar(b["consulta"])), esperado)
            seguida = self.a.responder(b["consulta"], self.ctx)
            self.assertTrue(seguida["datos"]["generacion"]["horarios"], b)  # la sugerencia era verdadera

    def test_hora_de_salida_obligatoria_se_cumple(self):
        r = self.a.responder("Hazme un horario que termine antes de las 17", self.ctx)
        hs = r["datos"]["generacion"]["horarios"]
        self.assertTrue(hs)
        for h in hs:
            self.assertLessEqual(h["resumen"]["ultima_hora"], "17:00")
        self.assertIn("terminando antes de las 17:00", r["texto"])

    def test_fuentes_de_la_carrera_del_usuario(self):
        ctx = Contexto(carrera="1PSC", periodo="202620", aprobadas=[], nickname="Sintética")
        r = self.a.responder("¿Qué materias puedo tomar?", ctx)
        self.assertTrue(any("codigoCarrera=1PSC" in (f.get("url") or "") for f in r["fuentes"]))
        self.assertFalse(any(f["id"] == "malla_1cmp" for f in r["fuentes"]))


if __name__ == "__main__":
    unittest.main()
