"""Las dos mallas informan su avance por separado, incluso para materias compartidas."""
import unittest

from tests.test_horario_doble import P, S, T, servicio


class ProgresoSegunda(unittest.TestCase):
    def test_individual_sin_mezclar_totales_ni_equivalencias(self):
        motor = servicio()
        doble = motor.elegibilidad(P, ["AAA 1001", "COM 1001"], segunda_carrera=S,
                                  aprobadas_segunda=["BBB 1002"], periodo=T)
        segunda = doble["progreso_segunda"]
        self.assertEqual(segunda, motor.elegibilidad(S, ["COM 1001", "BBB 1002"], periodo=T))
        self.assertEqual(segunda["carrera"], S)
        self.assertEqual(segunda["conteo"]["aprobada"], 2)
        self.assertEqual(doble["conteo"]["aprobada"], 3)
        self.assertNotIn("progreso_segunda", motor.elegibilidad(P, ["AAA 1001"]))
        sin = motor.elegibilidad(P, [], equivalencias={"COM 1001": "Externa"}, segunda_carrera=S)
        self.assertEqual(sin["progreso_segunda"]["conteo"]["aprobada"], 0)
