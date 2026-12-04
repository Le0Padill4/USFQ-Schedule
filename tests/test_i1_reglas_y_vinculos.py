"""Reglas académicas estrictas, componentes vinculados, restricciones y profesores.

Escenarios en spec/features/i1_reglas_vinculos.feature. Salvo la clase
``MallaPublicaTest`` (reglas de la malla pública), todo usa datos sintéticos.
"""
import unittest

from services import CREDITOS_MAX, CREDITOS_MIN, ErrorServicio, ServicioAcademico
from services.catalogo import Catalogo, construir_malla, construir_periodo
from tests.test_u1_servicios import _h, _sec, _sin_cruces


def catalogo() -> Catalogo:
    """Malla y oferta inventadas; los nombres de docentes son sintéticos."""
    malla = {"title": "Sintética", "modality": "prueba", "courses": [
        {"code": "SYN 0001", "name": "Nivel 1", "credits": 0, "sem": 1, "req": ""},
        {"code": "SYN 0002", "name": "Nivel 2", "credits": 0, "sem": 1, "req": "SYN 0001 | ESLEXO>=1"},
        {"code": "SYN 0003", "name": "Nivel 3", "credits": 0, "sem": 2, "req": "SYN 0002 | ESLEXO>=2"},
        {"code": "SYN 0004", "name": "Nivel 4", "credits": 0, "sem": 2, "req": "SYN 0003 | ESLEXO>=3"},
        {"code": "SYN 0005", "name": "Nivel 5", "credits": 0, "sem": 3, "req": "SYN 0004 | ESLEXO>=4"},
        {"code": "SYN 1001", "name": "Física", "credits": 4, "sem": 1, "req": ""},
        {"code": "SYN 1002", "name": "Cálculo", "credits": 4, "sem": 1, "req": ""},
        {"code": "SYN 1003", "name": "Álgebra", "credits": 4, "sem": 1, "req": ""},
        {"code": "SYN 1004", "name": "Química", "credits": 4, "sem": 1, "req": ""},
        {"code": "SYN 2001", "name": "Y", "credits": 4, "sem": 2, "req": "SYN 1001 & SYN 1002"},
        {"code": "SYN 2002", "name": "O", "credits": 4, "sem": 2, "req": "SYN 1003 | EXT 9001"},
        {"code": "SYN 3001", "name": "Cadena", "credits": 4, "sem": 3, "req": "SYN 2001"},
    ]}
    t = [_h("LX", "07:00", "08:20")]
    oferta = {"periodo": "202620", "fuente": "fixture", "consultado": "2026-01-01", "ofertas": [
        # Teoría + ejercicios: 1A va con E1, 1B va con E2 («Agrupado con» sintético).
        _sec("1A", "SYN 1001", "Teoría", "1", t, vinculos=("A1", "A2"), docentes=["Prof Alfa, Ana"]),
        _sec("1B", "SYN 1001", "Teoría", "2", [_h("MJ", "07:00", "08:20")], vinculos=("B1", "B2"),
             docentes=["Prof Beta, Bruno", "Prof Gama, Gil"]),
        _sec("E1", "SYN 1001", "Ejercicios", "3", [_h("V", "07:00", "08:20")], creditos=0, vinculos=("A1", "A2")),
        _sec("E2", "SYN 1001", "Ejercicios", "4", [_h("V", "08:30", "09:50")], creditos=0, vinculos=("B1", "B2"),
             docentes=[]),
        # Teoría + laboratorio; L2 está lleno.
        _sec("2A", "SYN 1002", "Teoría", "1", [_h("MJ", "08:30", "09:50")], vinculos=("C1", "C2")),
        _sec("L1", "SYN 1002", "Laboratorio", "2", [_h("V", "10:00", "11:50")], creditos=0, vinculos=("C1", "C2")),
        _sec("L2", "SYN 1002", "Laboratorio", "3", [_h("V", "13:00", "14:50")], creditos=0, vinculos=("C1", "C2"),
             cupos=10, inscritos=10),
        # Sin códigos de vinculación con dos componentes: vinculación desconocida.
        _sec("3A", "SYN 1003", "Teoría", "1", [_h("LX", "10:00", "11:20")]),
        _sec("3E", "SYN 1003", "Ejercicios", "2", [_h("J", "10:00", "11:20")], creditos=0),
        # Restricciones del catálogo.
        _sec("4A", "SYN 1004", "Teoría", "1", [_h("LX", "13:00", "14:20")],
             restricciones={"campus_incluidos": ["Campus S"], "carreras_incluidos": ["OTRA CARRERA"]}),
        _sec("4B", "SYN 1004", "Teoría", "2", [_h("MJ", "13:00", "14:20")],
             restricciones={"campus_incluidos": ["Campus S"], "clases_excluidos": ["Primer Año, Semestre 1"]},
             docentes=["Prof Delta, Dora"]),
        _sec("4C", "SYN 1004", "Teoría", "3", [_h("LX", "16:00", "17:20")],
             restricciones={"campus_incluidos": ["Campus S"], "carreras_incluidos": ["COMPUTACIÓN"]},
             docentes=["Prof Epsilon, Eva"]),
        _sec("N4", "SYN 0004", "Teoría", "1", [_h("LX", "16:00", "17:20")], creditos=0),
        _sec("ZV", "SYN 3001", "Teoría", "1", [_h("V", "07:00", "08:20")]),
    ]}
    mallas = {"1CMP": construir_malla("1CMP", malla, "sintetica@2")}
    nombres = {m.codigo: m.nombre for m in mallas["1CMP"].materias}
    return Catalogo(mallas, nombres, {"202620": construir_periodo(oferta)}, {"mallas": "fixture"})


class ElegibilidadEstrictaTest(unittest.TestCase):
    def setUp(self):
        self.s = ServicioAcademico(catalogo())

    def estados(self, aprobadas=(), **kw):
        r = self.s.elegibilidad("1CMP", list(aprobadas), **kw)
        return r, {m["codigo"]: m for m in r["materias"]}

    def test_secuencia_de_niveles(self):
        _, m = self.estados(["SYN 0001", "SYN 0002", "SYN 0003"])
        self.assertEqual([m[f"SYN 000{i}"]["estado"] for i in range(1, 6)],
                         ["aprobada", "aprobada", "aprobada", "habilitada", "bloqueada"])
        self.assertEqual(m["SYN 0005"]["faltan"], [["SYN 0004", "ESLEXO>=4"]])
        self.assertIn("SYN 0004 (Nivel 4)", m["SYN 0005"]["motivo"])

    def test_exoneracion_valida(self):
        _, m = self.estados([], ingles_exonerado=3)
        self.assertEqual(m["SYN 0004"]["estado"], "habilitada")
        self.assertEqual(m["SYN 0005"]["estado"], "bloqueada")
        self.assertEqual(m["SYN 0003"]["estado"], "exonerada")  # cubierta por ESLEXO>=3, no «aprobada»
        self.assertEqual(m["SYN 0001"]["estado"], "exonerada")
        with self.assertRaises(ErrorServicio) as e:
            self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 0003"], ingles_exonerado=3)
        self.assertIn("exoneración", e.exception.mensaje)

    def test_y_o_cadena_y_externos(self):
        _, m = self.estados(["SYN 1001"])
        self.assertEqual(m["SYN 2001"]["estado"], "bloqueada")
        self.assertEqual(m["SYN 2001"]["faltan"], [["SYN 1002"]])
        self.assertEqual(m["SYN 3001"]["estado"], "bloqueada")
        self.assertEqual(m["SYN 2002"]["requisitos_externos"], ["EXT 9001"])
        _, m = self.estados(["SYN 1001", "SYN 1002", "EXT 9001"])
        self.assertEqual(m["SYN 2001"]["estado"], "habilitada")
        self.assertEqual(m["SYN 2002"]["estado"], "habilitada")  # alternativa externa aprobada
        self.assertEqual(m["SYN 3001"]["estado"], "bloqueada")    # cadena: falta SYN 2001

    def test_equivalencia_declarada(self):
        _, m = self.estados([], equivalencias={"SYN 1003": "Álgebra aprobada en otra universidad"})
        self.assertEqual(m["SYN 1003"]["estado"], "aprobada")
        self.assertEqual(m["SYN 1003"]["origen"], "equivalencia")
        self.assertEqual(m["SYN 2002"]["estado"], "habilitada")

    def test_aprobadas_no_se_vuelven_a_ofrecer_y_reglas_desconocidas(self):
        r, m = self.estados(["SYN 1001"])
        self.assertEqual(m["SYN 1001"]["estado"], "aprobada")
        self.assertTrue(any("Correquisitos" in x for x in r["reglas_desconocidas"]))
        with self.assertRaises(ErrorServicio) as e:
            self.s.generar_horarios("202620", "1CMP", ["SYN 1001"], requeridas=["SYN 1001"])
        self.assertIn("ya está aprobada", e.exception.mensaje)

    def test_bloqueadas_y_cero_creditos_no_entran_al_generador(self):
        for codigo in ("SYN 2001", "SYN 0004"):
            with self.subTest(codigo=codigo), self.assertRaises(ErrorServicio) as e:
                self.s.generar_horarios("202620", "1CMP", [], requeridas=[codigo])
            self.assertEqual(e.exception.codigo, "NOT_ELIGIBLE")

    def test_oferta_por_periodo(self):
        _, m = self.estados([], periodo="202620")
        self.assertEqual(m["SYN 1001"]["secciones_en_periodo"], 4)
        self.assertEqual(m["SYN 2001"]["secciones_en_periodo"], 0)


class VinculosTest(unittest.TestCase):
    def setUp(self):
        self.s = ServicioAcademico(catalogo())

    def test_teoria_elige_su_ejercicio_vinculado(self):
        r = self.s.componentes("202620", "1CMP", "1A")
        self.assertEqual(r["elegida"]["nrcs"], ["1A", "E1"])
        self.assertEqual([(i["nrc"], "no está agrupada" in i["motivo"]) for i in r["incompatibles"]], [("E2", True)])

    def test_laboratorio_sin_cupo_se_descarta(self):
        r = self.s.componentes("202620", "1CMP", "2A")
        self.assertEqual(r["elegida"]["nrcs"], ["2A", "L1"])
        self.assertEqual([c["nrcs"] for c in r["rechazadas"]], [["2A", "L2"]])
        self.assertIn("sin cupo", r["rechazadas"][0]["motivos"][0])

    def test_cruce_con_la_seleccion(self):
        # 4B (MJ 13:00) no choca; N4 (LX 16:00) tampoco: se elige 1A+E1.
        r = self.s.componentes("202620", "1CMP", "1A", seleccion=["4B", "N4"])
        self.assertEqual(r["elegida"]["nrcs"], ["1A", "E1"])
        # 1A (LX 07:00) choca con la teoría 1A de la selección? No: misma materia se ignora.
        r = self.s.componentes("202620", "1CMP", "1A", seleccion=["1B"])
        self.assertEqual(r["elegida"]["nrcs"], ["1A", "E1"])
        # ZV ocupa el viernes 07:00, igual que E1: 1A se queda sin combinación válida.
        r = self.s.componentes("202620", "1CMP", "1A", seleccion=["ZV"])
        self.assertIsNone(r["elegida"])
        self.assertIn("se cruza con SYN 3001 (ZV)", r["rechazadas"][0]["motivos"][0])
        self.assertIn("cruce", r["motivo"])

    def test_vinculacion_desconocida(self):
        r = self.s.componentes("202620", "1CMP", "3A")
        self.assertIsNone(r["elegida"])
        self.assertEqual(r["vinculacion"], "desconocida")
        g = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002"],
                                    opcionales=["SYN 1003", "SYN 1004"], k=5)
        self.assertEqual(g["sin_opciones"]["SYN 1003"]["vinculacion"], "desconocida")

    def test_generador_respeta_vinculos_y_no_duplica_creditos(self):
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1004"], k=10)
        self.assertTrue(r["horarios"])
        for h in r["horarios"]:
            self.assertTrue(_sin_cruces(h))
            pares = {tuple(x["nrc"] for x in m["secciones"]) for m in h["materias"]}
            self.assertTrue(pares <= {("1A", "E1"), ("1B", "E2"), ("2A", "L1"), ("4B",), ("4C",)}, pares)
            self.assertEqual(h["creditos"], 12)  # 3 materias × 4; ejercicios y labs no suman

    def test_validar_detecta_componentes_no_vinculados(self):
        r = self.s.validar_horario("202620", "1CMP", ["1A", "E2", "2A", "L1", "4C"])
        tipos = {p["tipo"] for p in r["problemas"]}
        self.assertIn("no_vinculados", tipos)
        ok = self.s.validar_horario("202620", "1CMP", ["1A", "E1", "2A", "L1", "4C"])
        self.assertTrue(ok["valido"], ok["problemas"])


class RestriccionesYProfesoresTest(unittest.TestCase):
    def setUp(self):
        self.s = ServicioAcademico(catalogo())

    def nrcs(self, **kw):
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1004"], k=20, **kw)
        return r, {n for h in r["horarios"] for n in h["nrcs"]}

    def test_restriccion_de_carrera_y_nivel(self):
        r, usados = self.nrcs()
        self.assertNotIn("4A", usados)  # restringido a otra carrera
        self.assertTrue(any("4B" in a for a in r["restricciones_sin_verificar"]))
        _, usados = self.nrcs(nivel="Primer Año, Semestre 1")
        self.assertNotIn("4B", usados)
        self.assertIn("4C", usados)
        v = self.s.validar_horario("202620", "1CMP", ["4A"])
        self.assertIn("restriccion", {p["tipo"] for p in v["problemas"]})

    def test_profesores_preferidos_y_evitados(self):
        r, usados = self.nrcs(profesores_preferidos=["Prof Epsilon, Eva"])
        self.assertNotIn("4B", usados)
        self.assertTrue(all(h["profesores_preferidos"] == ["Prof Epsilon, Eva"] for h in r["horarios"]))
        _, usados = self.nrcs(profesores_evitar=["prof alfa, ana"])
        self.assertNotIn("1A", usados)
        with self.assertRaises(ErrorServicio):
            self.nrcs(profesores_preferidos=["X"], profesores_evitar=["x"])

    def test_multiples_docentes_y_sin_asignar(self):
        secciones = {s["nrc"]: s for s in self.s.oferta("202620", "SYN 1001")["secciones"]}
        self.assertEqual(secciones["1B"]["docentes"], ["Prof Beta, Bruno", "Prof Gama, Gil"])
        self.assertEqual(secciones["1B"]["docente"], "Prof Beta, Bruno / Prof Gama, Gil")
        self.assertEqual(secciones["E2"]["docentes"], [])
        self.assertFalse(secciones["E2"]["docente_asignado"])
        p = self.s.profesores("202620", "gama")
        self.assertEqual([x["nombre"] for x in p["profesores"]], ["Prof Gama, Gil"])
        self.assertEqual(p["profesores"][0]["nrcs"], ["1B"])
        self.assertEqual([s["nrc"] for s in self.s.oferta("202620", profesor="beta")["secciones"]], ["1B"])

    def test_resultados_parciales(self):
        import services.academico as academico
        anterior = academico.OPCIONES_REDUCIDAS
        academico.OPCIONES_REDUCIDAS = 1
        try:
            r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1004"],
                                        k=5, presupuesto_nodos=6)
        finally:
            academico.OPCIONES_REDUCIDAS = anterior
        self.assertEqual(r["estado"], "parcial")
        self.assertIn("Parciales", r["estado_descripcion"])
        completo = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1004"], k=5)
        self.assertEqual(completo["estado"], "optimo")
        self.assertGreater(len(completo["horarios"]), len(r["horarios"]))
        for h in r["horarios"]:
            self.assertTrue(_sin_cruces(h))
            self.assertTrue(CREDITOS_MIN <= h["creditos"] <= CREDITOS_MAX)


class MallaPublicaTest(unittest.TestCase):
    """Reglas de la malla pública 1CMP (inglés ESL 0001–0006)."""

    @classmethod
    def setUpClass(cls):
        cls.s = ServicioAcademico()

    def test_ingles_3_aprobado(self):
        r = self.s.elegibilidad("1CMP", ["ESL 0001", "ESL 0002", "ESL 0003"])
        m = {x["codigo"]: x for x in r["materias"]}
        self.assertEqual([m[f"ESL 000{i}"]["estado"] for i in range(1, 7)],
                         ["aprobada", "aprobada", "aprobada", "habilitada", "bloqueada", "bloqueada"])
        self.assertIn("ESL 0004", m["ESL 0005"]["motivo"])

    def test_vinculos_reales_mat_1201(self):
        """Con la oferta publicada, cada teoría de MAT 1201 va solo con sus ejercicios agrupados."""
        r = self.s.componentes("202620", "1CMP", "4348")
        if r["vinculacion"] != "compatible":
            self.skipTest("la oferta cargada no trae códigos de vinculación")
        todas = [r["elegida"]] + r["alternativas"] + r["rechazadas"]
        for c in todas:
            if c:
                secs = c["secciones"]
                self.assertTrue(set(secs[0]["vinculos"]) & set(secs[1]["vinculos"]))


if __name__ == "__main__":
    unittest.main()

class RestriccionesNoVerificadasTest(unittest.TestCase):
    def test_campus_y_claves_desconocidas_se_informan(self):
        from dataclasses import replace

        from services.restricciones_seccion import revisar
        section=next(s for s in catalogo().periodos['202620'].secciones if s.nrc=='4B')
        section=replace(section, restricciones=section.restricciones + (('modalidad_incluidos',('Sintética',)),))
        result=revisar(section,'1CMP')
        self.assertTrue(any('campus' in x.lower() for x in result.sin_verificar))
        self.assertTrue(any('modalidad_incluidos' in x for x in result.sin_verificar))
