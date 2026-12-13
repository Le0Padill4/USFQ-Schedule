"""Bloque 3: personalización del generador en el servicio (catálogo sintético de test_i1_reglas_y_vinculos).

Restricciones duras frente a preferencias, sugerencias de infactibilidad (verificadas y nunca
aplicadas solas), diversidad, resumen de cada horario y límite de tiempo.
"""
import time
import unittest

from services import ErrorServicio
from services.academico import ServicioAcademico, _BusquedaExcedida, _distancia, _Presupuesto
from tests.test_i1_reglas_y_vinculos import catalogo

PEDIDAS = ["SYN 1001", "SYN 1002", "SYN 1004"]  # 12 créditos: todas obligatorias


class GeneradorPersonalizadoTest(unittest.TestCase):
    def setUp(self):
        self.s = ServicioAcademico(catalogo())

    def gen(self, **kw):
        kw.setdefault("requeridas", PEDIDAS)
        kw.setdefault("k", 20)
        return self.s.generar_horarios("202620", "1CMP", [], **kw)

    @staticmethod
    def terminos(h):
        return {t["termino"]: t for t in h["explicacion"]}

    # ---------------------------------------------------------------- hora de entrada y salida
    def test_hora_de_salida_obligatoria(self):
        r = self.gen(hora_salida="16:00")
        self.assertTrue(r["horarios"])
        for h in r["horarios"]:
            self.assertLessEqual(h["resumen"]["ultima_hora"], "16:00")
            self.assertNotIn("4C", h["nrcs"])  # 4C empieza a las 16:00
        self.assertEqual(r["modos"]["horario"], "obligatorio")

    def test_hora_de_entrada_imposible_sugiere_sin_aplicar(self):
        r = self.gen(hora_entrada="07:30")  # toda la oferta de SYN 1001 empieza a las 07:00
        self.assertEqual(r["horarios"], [])
        self.assertTrue(r["sugerencias_completas"])
        descripciones = {x["descripcion"]: x for x in r["sugerencias"]}
        self.assertIn("Quitar la hora de entrada", descripciones)
        self.assertIn("Tratar la hora de entrada/salida como preferencia", descripciones)
        for sug in r["sugerencias"]:  # cada sugerencia se verificó: aplicarla da horarios
            self.assertTrue(self.gen(**{"hora_entrada": "07:30", **sug["cambios"]})["horarios"], sug)

    def test_hora_de_entrada_como_preferencia(self):
        r = self.gen(hora_entrada="07:30", modo_horario="preferencia")
        self.assertTrue(r["horarios"])
        evitado = self.terminos(r["horarios"][0])["avoided_minutes"]
        self.assertGreater(evitado["valor"], 0)  # se paga en el puntaje, no se excluye
        self.assertLess(evitado["peso"], 0)

    def test_hora_invalida(self):
        for kw in ({"hora_entrada": "7"}, {"hora_entrada": "10:00", "hora_salida": "09:00"},
                   {"hora_salida": "25:00"}, {"modo_horario": "a veces"}):
            with self.assertRaises(ErrorServicio, msg=kw):
                self.gen(**kw)

    # ---------------------------------------------------------------- profesores
    def test_preferido_como_preferencia_no_vuelve_infactible(self):
        # Obligatorio (comportamiento anterior): solo 4C para SYN 1004, que la salida a las 16:00 excluye.
        duro = self.gen(profesores_preferidos=["Prof Epsilon, Eva"], hora_salida="16:00")
        self.assertEqual(duro["horarios"], [])
        self.assertIn("Tratar los profesores preferidos como preferencia",
                      {x["descripcion"] for x in duro["sugerencias"]})
        blando = self.gen(profesores_preferidos=["Prof Epsilon, Eva"], hora_salida="16:00",
                          modo_profesores={"preferidos": "preferencia"})
        self.assertTrue(blando["horarios"])
        self.assertEqual(blando["modos"]["profesores_preferidos"], "preferencia")

    def test_preferido_suma_puntos(self):
        r = self.gen(profesores_preferidos=["Prof Epsilon, Eva"], modo_profesores={"preferidos": "preferencia"})
        mejor = r["horarios"][0]
        self.assertIn("4C", mejor["nrcs"])
        self.assertEqual(self.terminos(mejor)["preferred_teacher"]["valor"], 1)
        # Es preferencia: entre los 20 también hay horarios sin ese profesor, con menos puntaje.
        sin = [h for h in r["horarios"] if "4C" not in h["nrcs"]]
        self.assertTrue(sin)
        self.assertLess(max(h["puntaje"] for h in sin), mejor["puntaje"])

    def test_evitado_como_preferencia_penaliza(self):
        duro = self.gen(profesores_evitar=["prof alfa, ana"])
        self.assertFalse(any("1A" in h["nrcs"] for h in duro["horarios"]))
        blando = self.gen(profesores_evitar=["prof alfa, ana"], modo_profesores={"evitar": "preferencia"})
        con_alfa = [h for h in blando["horarios"] if "1A" in h["nrcs"]]
        self.assertTrue(con_alfa)
        for h in con_alfa:
            self.assertEqual(h["profesores_evitados"], ["Prof Alfa, Ana"])
            self.assertEqual(self.terminos(h)["avoided_teacher"]["valor"], 1)
        self.assertNotIn("1A", blando["horarios"][0]["nrcs"])

    def test_modo_invalido(self):
        with self.assertRaises(ErrorServicio):
            self.gen(modo_profesores={"preferidos": "siempre"})

    # ---------------------------------------------------------------- infactibilidad honesta
    def test_sin_sugerencias_falsas(self):
        # Martes y jueves bloqueados: SYN 1002 solo tiene teoría MJ y no hay relajación única que alcance.
        r = self.gen(dias_bloqueados=[1, 3])
        self.assertEqual(r["horarios"], [])
        self.assertEqual(r["sugerencias"], [])
        self.assertTrue(r["sugerencias_completas"])

    def test_dia_bloqueado_que_se_puede_liberar(self):
        r = self.gen(dias_bloqueados=[4])  # todos los ejercicios/laboratorios son el viernes
        self.assertEqual(r["horarios"], [])
        self.assertEqual([x["cambios"] for x in r["sugerencias"]][:1], [{"dias_bloqueados": []}])
        self.assertEqual(r["sugerencias"][0]["descripcion"], "Permitir clases el viernes")
        self.assertFalse(self.gen(dias_bloqueados=[4], sugerir=False).get("sugerencias"))

    # ---------------------------------------------------------------- diversidad y resumen
    def test_diversidad(self):
        normal = self.gen(k=3)
        diverso = self.gen(k=3, diversidad=True)
        self.assertIsNone(normal["diversidad"])
        self.assertIn("No son necesariamente", diverso["diversidad"]["descripcion"])
        self.assertEqual([h["posicion"] for h in diverso["horarios"]], list(range(1, len(diverso["horarios"]) + 1)))
        hs = diverso["horarios"]
        for i, a in enumerate(hs):
            for b in hs[i + 1:]:
                if a["posicion_por_puntaje"] <= diverso["diversidad"]["candidatos"]:
                    self.assertGreater(_distancia(a["nrcs"], b["nrcs"]), 0)
        self.assertEqual(hs[0]["nrcs"], normal["horarios"][0]["nrcs"])  # el mejor siempre se conserva

    def test_resumen(self):
        h = self.gen(k=1, fijados=["1A", "2A", "4B"])["horarios"][0]
        res = h["resumen"]
        self.assertEqual(res["primera_hora"], "07:00")
        self.assertEqual(res["dias_libres"], [])
        self.assertIn(4, res["dias"])
        self.assertGreaterEqual(res["huecos_minutos"], 0)
        self.assertGreater(res["minutos_de_clase"], 0)


class ConstructorManualTest(unittest.TestCase):
    """El servidor valida la selección manual y propone alternativas que no se aplican solas."""

    def setUp(self):
        self.s = ServicioAcademico(catalogo())

    def validar(self, nrcs):
        return self.s.validar_horario("202620", "1CMP", nrcs)

    def test_cruce_con_alternativa_que_encaja(self):
        v = self.validar(["1A", "E1", "ZV"])  # E1 (V 07:00) se cruza con ZV (V 07:00)
        self.assertIn("cruce", {p["tipo"] for p in v["problemas"]})
        self.assertEqual([a["nrcs"] for a in v["alternativas"]["SYN 1001"]], [["1B", "E2"]])
        self.assertEqual(v["alternativas"]["SYN 3001"], [])  # no hay otra sección: se dice, no se inventa
        aplicado = self.validar(["1B", "E2", "ZV"])
        self.assertNotIn("cruce", {p["tipo"] for p in aplicado["problemas"]})

    def test_alternativas_sin_secciones_llenas_ni_actuales(self):
        v = self.validar(["2A", "L2", "1A", "E1"])  # L2 está lleno
        self.assertIn("sin_cupo", {p["tipo"] for p in v["problemas"]})
        for alts in v["alternativas"].values():
            for a in alts:
                self.assertFalse(any(x["llena"] for x in a["secciones"]))
                self.assertNotEqual(set(a["nrcs"]), {"2A", "L2"})
        self.assertEqual([a["nrcs"] for a in v["alternativas"]["SYN 1002"]], [["2A", "L1"]])

    def test_sin_cruces_no_hay_alternativas_y_hay_resumen(self):
        v = self.validar(["1A", "E1", "2A", "L1"])  # solo falla por créditos: nada que cambiar de sección
        self.assertEqual({p["tipo"] for p in v["problemas"]}, {"creditos"})
        self.assertEqual(v["alternativas"], {})
        self.assertEqual(v["resumen"]["primera_hora"], "07:00")
        self.assertEqual(v["resumen"]["dias_libres"], [])


class LimiteDeTiempoTest(unittest.TestCase):
    def test_presupuesto_corta_por_tiempo(self):
        p = _Presupuesto(10**9, time.monotonic() - 1)
        with self.assertRaises(_BusquedaExcedida) as e:
            for _ in range(1024):
                p.nodes += 1
        self.assertEqual(e.exception.motivo, "tiempo")
        self.assertEqual(p.nodes, 511)

    def test_presupuesto_corta_por_nodos(self):
        p = _Presupuesto(5)
        with self.assertRaises(_BusquedaExcedida) as e:
            for _ in range(10):
                p.nodes += 1
        self.assertEqual(e.exception.motivo, "nodos")


if __name__ == "__main__":
    unittest.main()
