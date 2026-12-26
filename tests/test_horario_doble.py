"""Horario de doble carrera. Dos mallas inventadas y una sola oferta sintética."""
import unittest

from services import ErrorServicio, ServicioAcademico
from services.catalogo import Catalogo, construir_malla, construir_periodo
from tests.test_u1_servicios import _h, _sec

P, S, T = "1AAA", "1BBB", "202620"
PEDIDAS = ["AAA 1001", "COM 1001", "BBB 1001", "BBB 2001"]
NRCS = ["101", "201", "301", "311", "401"]
DOBLE = {"segunda_carrera": S, "aprobadas_segunda": ["BBB 1002"]}


def curso(codigo, req="", **datos):
    return {"code": codigo, "name": codigo, "credits": 3, "sem": 1, "req": req, **datos}


def servicio(*, comun=None, titulo="Segunda", modalidad="Modalidad presencial"):
    ingles = [curso("ESL 0001", credits=0), curso("ESL 0002", "ESL 0001 | ESLEXO>=1", credits=0)]
    primera = [curso("AAA 1001"), curso("AAA 2001", "AAA 1001"), curso("COM 1001"),
               curso("COM 2001", "COM 1001"), curso("PAS 4000"), curso("MOD 5992"),
               curso("AAA 2002", "BBB 1002"), *ingles]
    segunda = [curso("BBB 1001"), curso("BBB 1002"), curso("BBB 2001", "BBB 1002"),
               curso("BBB 2002", "COM 1001"), curso("COM 1001", **(comun or {})), curso("COM 2001", "COM 1001"),
               curso("PAS 4000"), curso("MOD 5992"), curso("BBB 3001", estado_requisito="no_consultado"),
               curso("HUM", placeholder=True), *ingles]
    origen = construir_malla(P, {"title": "Primera", "modality": "Presencial", "courses": primera,
                                  "nombre_banner": "ALFA"}, "v1")
    destino = construir_malla(S, {"title": titulo, "modality": modalidad, "courses": segunda,
                                   "nombre_banner": "BETA"}, "v2")

    def sec(nrc, codigo, dia, solo=None, tipo="Teoría", liga=()):
        restricciones = {"carreras_incluidos": [solo]} if solo else {"campus_incluidos": ["Campus Sintético"]}
        return _sec(nrc, codigo, tipo, "1", [_h(dia, "08:00", "09:00")], creditos=3 if tipo == "Teoría" else 0,
                    vinculos=liga, restricciones=restricciones)

    periodo = construir_periodo({"periodo": T, "ofertas": [
        sec("101", "AAA 1001", "L", "ALFA"), sec("102", "AAA 1001", "L", "BETA"),
        sec("201", "COM 1001", "M"), sec("202", "COM 1001", "M", "ALFA"),
        sec("301", "BBB 1001", "X", "BETA", liga=("BB",)),
        sec("302", "BBB 1001", "X", "ALFA", liga=("BB",)),
        sec("311", "BBB 1001", "J", "BETA", "Laboratorio", ("BB",)),
        sec("401", "BBB 2001", "V"), sec("402", "BBB 2001", "L"), sec("403", "BBB 2001", "S"),
        sec("501", "AAA 2001", "S"), sec("502", "BBB 3001", "S"),
    ]})
    return ServicioAcademico(Catalogo({P: origen, S: destino}, {}, {T: periodo}))


def estados(s, **kw):
    return {m["codigo"]: m for m in s.elegibilidad(P, segunda_carrera=S, **kw)["materias"]}


class HorarioDobleTest(unittest.TestCase):
    def setUp(self):
        self.s = servicio()

    def test_elegibilidad_separada_y_sin_efectos_sobre_el_perfil(self):
        original = self.s.elegibilidad(P, periodo=T)
        e = self.s.elegibilidad(P, periodo=T, **DOBLE)
        m = {item["codigo"]: item for item in e["materias"]}
        self.assertEqual(len(m), len(e["materias"]))
        self.assertEqual(sum(e["conteo"].values()), len(m))
        self.assertEqual(e["aprobadas"], [])
        self.assertEqual(e["aprobadas_segunda"], ["BBB 1002"])
        self.assertEqual(e["segunda_carrera"], S)
        self.assertEqual(m["COM 1001"]["carreras"], [P, S])
        self.assertEqual(m["AAA 1001"]["carreras"], [P])
        self.assertEqual(m["BBB 2001"]["carreras"], [S])
        self.assertEqual(m["BBB 2001"]["estado"], "habilitada")
        self.assertEqual(m["BBB 2001"]["secciones_en_periodo"], 3)
        self.assertEqual(m["BBB 1002"]["estado"], "aprobada")
        self.assertEqual(m["AAA 2002"]["estado"], "bloqueada")  # externa, nunca se añade a las aprobadas de P
        self.assertEqual(self.s.elegibilidad(P, periodo=T), original)
        self.assertNotIn("segunda_carrera", original)
        self.assertNotIn("carreras", original["materias"][0])

    def test_solo_coincidencias_concretas_habilitan_en_la_segunda(self):
        comunes = estados(self.s, aprobadas=["COM 1001"])
        self.assertEqual(comunes["BBB 2002"]["estado"], "habilitada")
        self.assertEqual(comunes["COM 2001"]["estado"], "habilitada")
        equivalencia = estados(self.s, equivalencias={"COM 1001": "Declarada"})
        self.assertEqual(equivalencia["BBB 2002"]["estado"], "bloqueada")
        self.assertNotEqual(equivalencia["COM 2001"]["estado"], "habilitada")
        for codigo in ["PAS 4000", "MOD 5992", "BBB 3001"]:
            self.assertNotEqual(comunes[codigo]["estado"], "habilitada")

    def test_exoneracion_no_se_transfiere_pero_si_la_aprobacion_directa_sin_creditos(self):
        exonerada = estados(self.s, ingles_exonerado=1)
        self.assertEqual(exonerada["ESL 0001"]["estado"], "exonerada")
        self.assertEqual(exonerada["ESL 0002"]["estado"], "bloqueada")
        directa = estados(self.s, aprobadas=["ESL 0001"])
        self.assertEqual(directa["ESL 0002"]["estado"], "habilitada")

    def test_discrepancias_no_habilitan_ni_reconocen_una_materia_compartida(self):
        for criterio in ({"name": "Otro nombre"}, {"credits": 2}, {"req": "BBB 1002"},
                         {"notas_minimas": {"BBB 1002": "C"}}, {"estado_requisito": "no_interpretable"}):
            with self.subTest(criterio=criterio):
                s = servicio(comun=criterio)
                self.assertNotEqual(estados(s)["COM 1001"]["estado"], "habilitada")
                self.assertEqual(estados(s, aprobadas=["COM 1001"])["BBB 2002"]["estado"], "bloqueada")
                with self.assertRaises(ErrorServicio) as error:
                    s.generar_horarios(T, P, requeridas=PEDIDAS, **DOBLE)
                self.assertEqual(error.exception.codigo, "NOT_ELIGIBLE")
                self.assertFalse(s.validar_horario(T, P, NRCS, **DOBLE)["valido"])
                self.assertTrue(any(a["codigo"] == "COM 1001" for a in s.elegibilidad(P, **DOBLE)["avisos"]))

    def test_rechazo_coherente_en_las_tres_operaciones(self):
        for s, kw, codigo in [
            (self.s, {"segunda_carrera": P}, "INCOMPATIBLE_CAREERS"),
            (self.s, {"segunda_carrera": "1ZZZ"}, "CAREER_NOT_SUPPORTED"),
            (servicio(titulo="Primera"), DOBLE, "INCOMPATIBLE_CAREERS"),
            (servicio(titulo="Medicina Humana"), DOBLE, "INCOMPATIBLE_CAREERS"),
            (servicio(titulo="Odontología"), DOBLE, "INCOMPATIBLE_CAREERS"),
            (servicio(titulo="Medicina Veterinaria"), DOBLE, "INCOMPATIBLE_CAREERS"),
            (servicio(modalidad="Semipresencial"), DOBLE, "INCOMPATIBLE_CAREERS"),
            (self.s, {"aprobadas_segunda": ["BBB 1002"]}, "INVALID_PASSED"),
            *((self.s, dict(DOBLE, aprobadas_segunda=xs), "INVALID_PASSED") for xs in (
                ["COM 1001"], ["AAA 2001"], ["HUM"], ["NOE 9999"], ["ESLEXO>=3"], [None], "BBB 1002")),
        ]:
            for fn, args in ((s.elegibilidad, (P,)), (s.generar_horarios, (T, P)), (s.validar_horario, (T, P, NRCS))):
                with self.subTest(kw=kw, fn=fn.__name__), self.assertRaises(ErrorServicio) as error:
                    fn(*args, **kw)
                self.assertEqual(error.exception.codigo, codigo)

    def test_generacion_y_validacion_comparten_reglas_y_componentes(self):
        for metodo in ("branch_and_bound", "backtracking"):
            g = self.s.generar_horarios(T, P, requeridas=PEDIDAS, metodo=metodo, fijados=["301"],
                                        excluidos=["403"], **DOBLE)
            self.assertEqual(len(g["horarios"]), 1)
            h = g["horarios"][0]
            self.assertCountEqual(h["nrcs"], NRCS)
            self.assertEqual(h["creditos"], 12)
            self.assertEqual(len(h["materias"]), 4)
            origenes = {m["codigo"]: m["carreras"] for m in h["materias"]}
            self.assertEqual(origenes["COM 1001"], [P, S])
            v = self.s.validar_horario(T, P, h["nrcs"], **DOBLE)
            self.assertTrue(v["valido"], v["problemas"])
            self.assertEqual(v["creditos"], 12)
            for r in (g, v):
                self.assertEqual(r["segunda_carrera"], S)
                self.assertEqual(r["aprobadas_segunda"], ["BBB 1002"])
                self.assertTrue(r["restricciones_sin_verificar"])
            self.assertTrue(all(sec["carreras"] == origenes[sec["codigo"]] for sec in v["secciones"]))

    def test_invertir_orden_conserva_nrc_y_creditos_sin_duplicar_compartidas(self):
        contexto = {"segunda_carrera": P, "aprobadas": ["BBB 1002"]}
        g = self.s.generar_horarios(T, S, requeridas=PEDIDAS + ["COM 1001"], excluidos=["403"], **contexto)
        self.assertEqual(len(g["horarios"]), 1)
        h = g["horarios"][0]
        self.assertCountEqual(h["nrcs"], NRCS)
        self.assertEqual(h["creditos"], 12)
        self.assertEqual([m["carreras"] for m in h["materias"] if m["codigo"] == "COM 1001"], [[S, P]])
        self.assertTrue(self.s.validar_horario(T, S, h["nrcs"], **contexto)["valido"])

    def test_profesor_y_franja_personal_aplican_a_la_segunda_carrera(self):
        peticion = dict(DOBLE, requeridas=PEDIDAS, profesores_preferidos=["Docente sintético 403"])
        obligatoria = self.s.generar_horarios(T, P, **peticion)
        self.assertEqual(len(obligatoria["horarios"]), 1)
        self.assertIn("403", obligatoria["horarios"][0]["nrcs"])
        flexible = self.s.generar_horarios(T, P, modo_profesores={"preferidos": "preferencia"},
                                           franjas_bloqueadas=[{"dia": 5, "inicio": "08:30", "fin": "10:00"}],
                                           **peticion)
        self.assertEqual(len(flexible["horarios"]), 1)
        self.assertCountEqual(flexible["horarios"][0]["nrcs"], NRCS)

    def test_validar_restricciones_en_ambas_mallas_y_no_sugerir_nrc_prohibido(self):
        for actual, nuevo in (("101", "102"), ("201", "202"), ("301", "302")):
            nrcs = [nuevo if n == actual else n for n in NRCS]
            v = self.s.validar_horario(T, P, nrcs, **DOBLE)
            self.assertFalse(v["valido"])
            self.assertIn("restriccion", {p["tipo"] for p in v["problemas"]})
            reemplazos = [n for grupo in v["alternativas"].values() for a in grupo for n in a["nrcs"]]
            self.assertIn(actual, reemplazos)
            self.assertNotIn(nuevo, reemplazos)

    def test_reglas_carga_y_vinculos_no_se_relajan(self):
        for codigo in ("BBB 3001", "AAA 2001", "BBB 2001"):
            with self.assertRaises(ErrorServicio) as error:
                self.s.generar_horarios(T, P, requeridas=[codigo], segunda_carrera=S)
            self.assertEqual(error.exception.codigo, "NOT_ELIGIBLE")
        for nrcs, tipo in ((NRCS[:-1], "creditos"), (NRCS[:3] + ["401"], "falta_componente"),
                           (NRCS[:-1] + ["402"], "cruce"), (NRCS[:-1] + ["502"], "no_habilitada")):
            v = self.s.validar_horario(T, P, nrcs, **DOBLE)
            self.assertIn(tipo, {p["tipo"] for p in v["problemas"]})
        g = self.s.generar_horarios(T, P, requeridas=PEDIDAS, excluidos=["311"], sugerir=False, **DOBLE)
        self.assertFalse(g["horarios"])

    def test_automatico_y_sugerencias_conservan_el_contexto_doble(self):
        g = self.s.generar_horarios(T, P, **DOBLE)
        self.assertTrue(g["sugeridas"])
        self.assertTrue(g["horarios"])
        self.assertEqual({m["codigo"] for m in g["horarios"][0]["materias"]}, set(PEDIDAS))
        g = self.s.generar_horarios(T, P, requeridas=PEDIDAS, dias_bloqueados=[4, 5], **DOBLE)
        self.assertFalse(g["horarios"])
        self.assertTrue(any(s["cambios"].get("dias_bloqueados") == [5] for s in g["sugerencias"]))
