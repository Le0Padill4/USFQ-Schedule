"""Casos de cambios hipotéticos y vínculos conservados."""
import unittest

from services import ErrorServicio, ServicioAcademico
from tests.test_i1_reglas_y_vinculos import catalogo

PEDIDAS = ["SYN 1001", "SYN 1002", "SYN 1004"]


class MotorV3(unittest.TestCase):
    def setUp(self):
        self.s = ServicioAcademico(catalogo())

    def generar(self, **opciones):
        return self.s.generar_horarios("202620", "1CMP", requeridas=PEDIDAS, sugerir=False, **opciones)

    def test_reemplaza_la_pareja_completa(self):
        antes = self.generar()
        cambio = self.generar(excluidos=["1A"])
        self.assertTrue(cambio["horarios"])
        self.assertEqual(cambio["excluidos"], ["1A"])
        self.assertIn("histór", cambio["aviso_oferta"])
        for h in cambio["horarios"]:
            self.assertTrue({"1B", "E2"}.issubset(h["nrcs"]))
            self.assertTrue({"1A", "E1"}.isdisjoint(h["nrcs"]))
            self.assertTrue(self.s.validar_horario("202620", "1CMP", h["nrcs"])["valido"])
        self.assertEqual(antes["horarios"], self.generar()["horarios"])

    def test_descartar_ultimo_componente_no_autoriza_solo_teoria(self):
        r = self.generar(excluidos=["L1"])
        self.assertFalse(r["horarios"])
        self.assertEqual(r["sin_opciones"]["SYN 1002"]["faltan_componentes"], ["Laboratorio"])
        self.assertFalse(self.generar(excluidos=["1A", "1B"])["horarios"])
        self.assertFalse(self.generar(profesores_evitar=["Prof Alfa, Ana", "Prof Beta, Bruno",
                                                       "Prof Gama, Gil"])["horarios"])

    def test_fijados_coherentes_y_exclusiones_validadas(self):
        for opciones in [{"fijados": ["1A", "E2"]}, {"fijados": ["1A", "1B"]},
                         {"fijados": ["1A"], "excluidos": ["1A"]}, {"excluidos": ["NRCINEXISTENTE"]}]:
            with self.subTest(opciones=opciones), self.assertRaises(ErrorServicio):
                self.generar(**opciones)
        for h in self.generar(fijados=["1A", "E1"])["horarios"]:
            self.assertTrue({"1A", "E1"}.issubset(h["nrcs"]))

    def test_franjas_personales_y_referencia(self):
        for excluidos in ([], ["4C"], ["4B"], ["1A"], ["1B"], ["L1"]):
            for inicio, fin in [("07:00", "08:20"), ("08:20", "08:30"), ("09:49", "10:00")]:
                opciones = dict(excluidos=excluidos, franjas_bloqueadas=[dict(dia=4, inicio=inicio, fin=fin)],
                                preferencias={"minimize_days": True, "minimize_gaps": True})
                with self.subTest(opciones=opciones):
                    h = self.generar(**opciones)["horarios"]
                    self.assertEqual(h, self.generar(metodo="backtracking", **opciones)["horarios"])
                    for resultado in h:
                        for m in resultado["materias"]:
                            for s in m["secciones"]:
                                for r in s["reuniones"]:
                                    self.assertFalse(r["dia"] == 4 and r["inicio"] < fin and inicio < r["fin"])

    def test_franja_fuera_de_rango(self):
        for inicio in ("25:00", "09:60", "01a00", "10:01", "10:00"):
            with self.subTest(inicio=inicio), self.assertRaises(ErrorServicio):
                self.generar(franjas_bloqueadas=[dict(dia=1, inicio=inicio, fin="10:00")])
