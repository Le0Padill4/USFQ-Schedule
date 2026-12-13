"""U1: capa de servicios sobre domain/ (escenarios en spec/features/u1_servicios.feature)."""
import random
import unittest
from itertools import combinations

from domain.scheduling import meetings_overlap
from services import CREDITOS_MAX, CREDITOS_MIN, ErrorServicio, ServicioAcademico, cargar_json
from services.catalogo import Catalogo, construir_malla, construir_periodo
from services.requisitos import RequisitoInvalido, a_grupos, analizar, codigos, evaluar


def _h(dias, inicio, fin):
    return {"dias": dias, "inicio": inicio, "fin": fin}


def _sec(nrc, codigo, tipo, paralelo, horarios, creditos=4, cupos=30, inscritos=0, vinculos=(), docentes=None,
         restricciones=None):
    return {"docentes": [f"Docente sintético {nrc}"] if docentes is None else list(docentes),
            "vinculos": list(vinculos), "restricciones": restricciones or {"campus_incluidos": ["Campus S"]},
            "nrc": nrc, "codigo": codigo, "nombre": f"Sintética {codigo}", "tipo": tipo, "paralelo": paralelo,
            "creditos": creditos, "cupos": cupos, "inscritos": inscritos, "lugar": "Aula S", "horarios": horarios}


def catalogo_sintetico() -> Catalogo:
    """Malla y oferta inventadas para pruebas; no son datos de la USFQ."""
    malla = {"title": "Carrera sintética", "modality": "prueba", "courses": [
        {"code": "SYN 1001", "name": "Base", "credits": 4, "sem": 1, "req": ""},
        {"code": "SYN 1002", "name": "Base dos", "credits": 4, "sem": 1, "req": ""},
        {"code": "SYN 1003", "name": "Base tres", "credits": 4, "sem": 1, "req": ""},
        {"code": "SYN 1004", "name": "Base cuatro", "credits": 4, "sem": 1, "req": ""},
        {"code": "SYN 2001", "name": "Segunda", "credits": 4, "sem": 2, "req": "SYN 1001"},
        {"code": "SYN 2002", "name": "Alternativa", "credits": 4, "sem": 2,
         "req": "SYN 1001 | (SYN 1002 & SYN 1003)"},
        {"code": "SYN 2003", "name": "Inglés", "credits": 4, "sem": 2, "req": "SYN 1004 | ESLEXO>=2"},
        {"code": "SYN 0001", "name": "Nivel sin créditos", "credits": 0, "sem": 1, "req": ""},
        {"code": "HUM", "name": "Casilla genérica", "credits": 3, "sem": 2, "req": "", "placeholder": True},
    ]}
    oferta = {"periodo": "202620", "periodo_nombre": "Sintético", "fuente": "fixture", "consultado": "2026-01-01",
              "ofertas": [
                  # SYN 1001: 101 y 102 se agrupan con los ejercicios 111; 103 con 112.
                  _sec("101", "SYN 1001", "Teoría", "1", [_h("LX", "07:00", "08:20")], vinculos=("AA", "AB")),
                  _sec("102", "SYN 1001", "Teoría", "2", [_h("LX", "07:00", "08:20")], inscritos=10,
                       vinculos=("AA", "AB")),
                  _sec("103", "SYN 1001", "Teoría", "3", [_h("MJ", "07:00", "08:20")], vinculos=("AC", "AD")),
                  _sec("111", "SYN 1001", "Ejercicios", "9", [_h("V", "07:00", "08:20")], creditos=0,
                       vinculos=("AA", "AB")),
                  _sec("112", "SYN 1001", "Ejercicios", "10", [_h("J", "13:00", "14:20")], creditos=0,
                       vinculos=("AC", "AD")),
                  _sec("201", "SYN 1002", "Teoría", "1", [_h("LX", "07:00", "08:20")]),
                  _sec("202", "SYN 1002", "Teoría", "2", [_h("MJ", "08:30", "09:50")]),
                  _sec("301", "SYN 1003", "Teoría", "1", [_h("LX", "08:30", "09:50")]),
                  _sec("302", "SYN 1003", "Teoría", "2", [_h("LX", "10:00", "11:20")], cupos=20, inscritos=20),
                  _sec("401", "SYN 1004", "Teoría", "1", [_h("MJ", "10:00", "11:20")], vinculos=("BA", "BB"),
                       docentes=["Docente Uno, Ana", "Docente Dos, Beto"]),
                  _sec("402", "SYN 1004", "Laboratorio", "5", [_h("V", "10:00", "11:50")], creditos=0,
                       vinculos=("BA", "BB"), docentes=[]),
                  _sec("403", "SYN 1004", "Teoría", "2", [], vinculos=("BA", "BB")),
              ]}
    otro = {"periodo": "202710", "periodo_nombre": "Otro", "fuente": "fixture", "consultado": "2027-01-01",
            "ofertas": [_sec("101", "SYN 1001", "Teoría", "1", [_h("LX", "13:00", "14:20")])]}
    mallas = {"1CMP": construir_malla("1CMP", malla, "sintetica@1")}
    nombres = {m.codigo: m.nombre for m in mallas["1CMP"].materias}
    periodos = {p.codigo: p for p in (construir_periodo(oferta), construir_periodo(otro))}
    return Catalogo(mallas, nombres, periodos, {"mallas": "fixture"})


def _sin_cruces(horario) -> bool:
    reuniones = []
    for materia in horario["materias"]:
        for s in materia["secciones"]:
            for r in s["reuniones"]:
                a = int(r["inicio"][:2]) * 60 + int(r["inicio"][3:])
                b = int(r["fin"][:2]) * 60 + int(r["fin"][3:])
                reuniones.append((s["nrc"], r["dia"], a, b))
    return not any(x[1] == y[1] and x[2] < y[3] and y[2] < x[3] for x, y in combinations(reuniones, 2))


class RequisitosTest(unittest.TestCase):
    def test_grupos_equivalen_a_la_expresion_en_las_mallas_publicas(self):
        cat = cargar_json()
        rnd = random.Random(20261201)
        expresiones = {m.requisito for malla in cat.mallas.values() for m in malla.materias if m.requisito}
        expresiones |= {"AAA 1000 | (BBB 1000 & CCC 1000) | (DDD 1000 & (EEE 1000 | FFF 1000))",
                        "(AAA 1000 | BBB 1000) & CCC 1000"}
        for texto in sorted(expresiones):
            arbol = analizar(texto)
            grupos = a_grupos(arbol)
            universo = list(codigos(arbol))
            for _ in range(200):
                aprobadas = {c for c in universo if rnd.random() < 0.5}
                esperado = evaluar(arbol, aprobadas)
                obtenido = all(any(c in aprobadas for c in g) for g in grupos)
                self.assertEqual(esperado, obtenido, (texto, sorted(aprobadas)))

    def test_requisito_mal_formado(self):
        for texto in ("SYN 1001 &", "(SYN 1001 | SYN 1002", "SYN 1001 ? SYN 1002"):
            with self.assertRaises(RequisitoInvalido):
                analizar(texto)


class ElegibilidadTest(unittest.TestCase):
    def setUp(self):
        self.s = ServicioAcademico(catalogo_sintetico())

    def estados(self, *args, **kw):
        r = self.s.elegibilidad("1CMP", *args, **kw)
        return r, {m["codigo"]: m for m in r["materias"]}

    def test_estados_y_faltantes(self):
        r, m = self.estados(["SYN 1002", "NOE 9999"])
        self.assertEqual(m["SYN 1002"]["estado"], "aprobada")
        self.assertEqual(m["SYN 1001"]["estado"], "habilitada")
        self.assertEqual(m["SYN 2001"]["estado"], "bloqueada")
        self.assertEqual(m["SYN 2002"]["faltan"], [["SYN 1001", "SYN 1003"]])
        self.assertEqual(r["ignoradas"], ["NOE 9999"])
        self.assertEqual(r["creditos"]["aprobados"], 4)

    def test_alternativa_y_condicion_de_ingles(self):
        _, m = self.estados(["SYN 1002", "SYN 1003"])
        self.assertEqual(m["SYN 2002"]["estado"], "habilitada")
        self.assertEqual(m["SYN 2003"]["estado"], "bloqueada")
        _, m = self.estados([], ingles_exonerado=2)
        self.assertEqual(m["SYN 2003"]["estado"], "habilitada")

    def test_aviso_de_aprobada_sin_prerrequisito(self):
        r, _ = self.estados(["SYN 2001"])
        self.assertEqual([a["codigo"] for a in r["avisos"]], ["SYN 2001"])

    def test_condicion_no_se_acepta_como_aprobada(self):
        r, m = self.estados(["ESLEXO>=2"])
        self.assertEqual(r["ignoradas"], ["ESLEXO>=2"])
        self.assertEqual(m["SYN 2003"]["estado"], "bloqueada")

    def test_diferencial_con_la_expresion_en_la_malla_real(self):
        s = ServicioAcademico()
        rnd = random.Random(7)
        for carrera, malla in s.catalogo.mallas.items():
            codigos_malla = [m.codigo for m in malla.materias]
            for _ in range(60):
                aprobadas = [c for c in codigos_malla if rnd.random() < 0.35]
                nivel = rnd.randint(0, 7)
                r = s.elegibilidad(carrera, aprobadas, ingles_exonerado=nivel)
                cumplidos = set(aprobadas) | {f"ESLEXO>={n}" for n in range(1, nivel + 1)}
                ajustadas = malla.info.get("ajustes_reglas", {})
                for item in r["materias"]:
                    materia = malla.materia(item["codigo"])
                    if item["codigo"] in cumplidos:
                        esperado = "aprobada"
                    elif not materia.requisito_conocido:
                        esperado = "desconocida"  # regla desconocida, no ausente
                    elif item["codigo"] in ajustadas:  # ciclo de la fuente: alternativa omitida (más estricta)
                        cumple = all(any(c in cumplidos for c in g) for g in materia.grupos)
                        esperado = "habilitada" if cumple else "bloqueada"
                    else:
                        esperado = "habilitada" if evaluar(materia.arbol, cumplidos) else "bloqueada"
                    if item["estado"] == "exonerada" and esperado == "habilitada":
                        # La malla acepta ESLEXO>=k en lugar de ESL 000k.
                        self.assertTrue(item["codigo"].startswith("ESL") and int(item["codigo"][-1]) <= nivel)
                        continue
                    self.assertEqual(item["estado"], esperado, (carrera, item["codigo"]))


class HorariosTest(unittest.TestCase):
    def setUp(self):
        self.s = ServicioAcademico(catalogo_sintetico())

    def test_horarios_sin_cruces_con_componentes_y_creditos(self):
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1003"],
                                    opcionales=["SYN 1004"], k=20)
        self.assertTrue(r["horarios"])
        for h in r["horarios"]:
            self.assertTrue(_sin_cruces(h), h["nrcs"])
            self.assertTrue(CREDITOS_MIN <= h["creditos"] <= CREDITOS_MAX)
            syn1001 = next(m for m in h["materias"] if m["codigo"] == "SYN 1001")
            self.assertEqual({s["componente"] for s in syn1001["secciones"]}, {"Teoría", "Ejercicios"})
            self.assertNotIn("302", h["nrcs"])  # sin cupo
            self.assertNotIn("403", h["nrcs"])  # sin horario publicado
            for m in h["materias"]:
                if m["codigo"] == "SYN 1004":
                    self.assertEqual({s["componente"] for s in m["secciones"]}, {"Teoría", "Laboratorio"})

    def test_paralelos_equivalentes_se_agrupan(self):
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1003"], k=20)
        materias = [m for h in r["horarios"] for m in h["materias"] if m["codigo"] == "SYN 1001"
                    and [x["nrc"] for x in m["secciones"]] == ["101", "111"]]
        self.assertTrue(materias)
        self.assertEqual(materias[0]["equivalentes"], [["102", "111"]])  # mismo horario, menos cupo
        self.assertFalse(any("102" in h["nrcs"] for h in r["horarios"]))

    def test_branch_and_bound_y_backtracking_coinciden(self):
        kw = dict(requeridas=["SYN 1001", "SYN 1002"], opcionales=[("SYN 1003", 2), ("SYN 1004", 1)], k=10,
                  preferencias={"minimize_days": True, "minimize_gaps": True})
        a = self.s.generar_horarios("202620", "1CMP", [], metodo="branch_and_bound", **kw)["horarios"]
        b = self.s.generar_horarios("202620", "1CMP", [], metodo="backtracking", **kw)["horarios"]
        self.assertEqual([(h["puntaje"], h["nrcs"]) for h in a], [(h["puntaje"], h["nrcs"]) for h in b])

    def test_nrc_fijado(self):
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1003"],
                                    fijados=["103"], k=20)
        self.assertTrue(r["horarios"])
        self.assertTrue(all("103" in h["nrcs"] for h in r["horarios"]))
        with self.assertRaises(ErrorServicio) as e:
            self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001"], fijados=["999"])
        self.assertEqual(e.exception.codigo, "UNKNOWN_NRC")

    def test_mismo_nrc_en_otro_periodo_no_se_mezcla(self):
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1003"], k=50)
        for h in r["horarios"]:
            for m in h["materias"]:
                self.assertTrue(all(s["periodo"] == "202620" for s in m["secciones"]))
        otro = self.s.oferta("202710")["secciones"]
        self.assertEqual([(s["nrc"], s["reuniones"][0]["inicio"]) for s in otro], [("101", "13:00")])

    def test_dias_bloqueados(self):
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1003"],
                                    dias_bloqueados=[4], k=20)
        for h in r["horarios"]:
            self.assertTrue(all(x["dia"] != 4 for m in h["materias"] for s in m["secciones"] for x in s["reuniones"]))

    def test_errores_de_politica(self):
        casos = [
            (dict(requeridas=["SYN 2001"]), "NOT_ELIGIBLE"),
            (dict(requeridas=["HUM"]), "NOT_ELIGIBLE"),
            (dict(requeridas=["SYN 1001"], creditos_min=10), "INVALID_RANGE"),
            (dict(requeridas=["SYN 1001"], creditos_max=18), "INVALID_RANGE"),
            (dict(requeridas=["SYN 1001"], k=0), "INVALID_RANGE"),
            (dict(requeridas=["SYN 1001"], metodo="magia"), "INVALID_METHOD"),
            (dict(requeridas=["SYN 1001"], preferencias={"peso_raro": 1}), "INVALID_PREFERENCES"),
            (dict(requeridas=["SYN 1001", "SYN 1002", "SYN 1003"], presupuesto_nodos=2), "SEARCH_LIMIT"),
        ]
        for kw, codigo in casos:
            with self.subTest(kw=kw), self.assertRaises(ErrorServicio) as e:
                self.s.generar_horarios("202620", "1CMP", [], **kw)
            self.assertEqual(e.exception.codigo, codigo)
        for args, codigo in ((("202620", "9XYZ"), "CAREER_NOT_SUPPORTED"), (("209910", "1CMP"), "UNKNOWN_TERM")):
            with self.assertRaises(ErrorServicio) as e:
                self.s.generar_horarios(*args, [], requeridas=["SYN 1001"])
            self.assertEqual(e.exception.codigo, codigo)

    def test_cero_creditos_sin_oferta(self):
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1003"],
                                    opcionales=["SYN 0001"], k=5)
        self.assertIn("SYN 0001", r["sin_opciones"])
        self.assertTrue(r["horarios"])

    def test_validar_seleccion_manual(self):
        r = self.s.validar_horario("202620", "1CMP", ["101", "201", "302", "401"])
        tipos = {p["tipo"] for p in r["problemas"]}
        self.assertFalse(r["valido"])
        self.assertIn("cruce", tipos)  # 101 y 201 comparten LX 07:00
        self.assertIn("sin_cupo", tipos)
        self.assertIn("falta_componente", tipos)
        cruce = next(p for p in r["problemas"] if p["tipo"] == "cruce")
        self.assertEqual(sorted(cruce["nrcs"]), ["101", "201"])
        ok = self.s.validar_horario("202620", "1CMP", ["103", "112", "201", "301", "401", "402"])
        self.assertTrue(ok["valido"], ok["problemas"])
        self.assertEqual(ok["creditos"], 16)

    def test_consultas(self):
        self.assertEqual(self.s.buscar_materias("base", "1CMP")["total"], 4)
        p = self.s.prerrequisitos("1CMP", "SYN 2002")
        self.assertEqual([[x["codigo"] for x in g] for g in p["grupos"]], [["SYN 1001", "SYN 1002"],
                                                                         ["SYN 1001", "SYN 1003"]])
        self.assertIn("SYN 2001", self.s.prerrequisitos("1CMP", "SYN 1001")["habilita"])
        secciones = self.s.oferta("202620", "SYN 1001")["secciones"]
        self.assertEqual(len(secciones), 5)
        self.assertEqual(secciones[0]["docentes"], ["Docente sintético 101"])


class DatosPublicadosTest(unittest.TestCase):
    """Humo con la malla pública y la oferta 202620 publicadas en public/data."""

    @classmethod
    def setUpClass(cls):
        cls.s = ServicioAcademico()

    def test_primer_semestre_cmp(self):
        primer = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"]
        r = self.s.generar_horarios("202620", "1CMP", [], requeridas=primer, k=5,
                                    preferencias={"minimize_days": True})
        self.assertTrue(r["horarios"])
        for h in r["horarios"]:
            self.assertTrue(_sin_cruces(h))
            self.assertEqual(h["creditos"], 15)
            self.assertEqual(sorted(m["codigo"] for m in h["materias"]), sorted(primer))
            for m in h["materias"]:
                ofrecidos = {s.componente for s in self.s.catalogo.periodos["202620"].secciones
                             if s.codigo == m["codigo"] and s.reuniones}
                self.assertEqual({s["componente"] for s in m["secciones"]}, ofrecidos)
            seleccion = self.s.validar_horario("202620", "1CMP", h["nrcs"])
            self.assertFalse([p for p in seleccion["problemas"] if p["tipo"] != "sin_cupo"], seleccion["problemas"])

    def test_docente_solo_con_nombre(self):
        r = self.s.oferta("202620", "MAT 1201")
        self.assertTrue(r["secciones"])
        for s in r["secciones"]:
            self.assertIn("docente", s)
            self.assertFalse({"correo", "mail", "banner_id", "profesor"} & set(s))
            self.assertNotIn("@", s["docente"])

    def test_reuniones_reales_validas(self):
        for s in self.s.catalogo.periodos["202620"].secciones:
            self.assertFalse(any(meetings_overlap(a, b) for a, b in combinations(s.reuniones, 2)), s.nrc)


if __name__ == "__main__":
    unittest.main()
