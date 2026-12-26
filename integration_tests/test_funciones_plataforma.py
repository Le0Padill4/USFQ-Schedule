"""La migración 0007 es opcional para desplegar: sin ella `/ready` no falla y las funciones nuevas se apagan."""
import unittest
from unittest import mock

from api import funciones as modulo
from api.funciones import Funciones


class _Conexion:
    def __init__(self, motor):
        self.motor = motor

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, _sql):
        self.motor.consultas += 1
        if self.motor.falla:
            raise RuntimeError('sin base')
        return mock.Mock(scalar_one=lambda: self.motor.existe)


class _Motor:
    def __init__(self, existe=False, falla=False):
        self.existe, self.falla, self.consultas = existe, falla, 0

    def connect(self):
        return _Conexion(self)


class FuncionesTest(unittest.TestCase):
    def test_sin_migracion_reintenta_cada_cierto_tiempo(self):
        motor = _Motor(existe=False)
        f = Funciones(motor)
        reloj = [1000.0]
        with mock.patch.object(modulo.time, 'monotonic', lambda: reloj[0]):
            self.assertFalse(f.plataforma())
            self.assertFalse(f.plataforma())
            self.assertEqual(motor.consultas, 1)
            motor.existe = True
            reloj[0] += modulo._REINTENTO_S + 1
            self.assertTrue(f.plataforma())
            motor.existe = False
            self.assertTrue(f.plataforma())  # positivo: no se vuelve a consultar
        self.assertEqual(motor.consultas, 2)

    def test_instancia_recien_iniciada_consulta_en_la_primera_solicitud(self):
        motor = _Motor(existe=True)
        with mock.patch.object(modulo.time, 'monotonic', return_value=0.01):
            self.assertTrue(Funciones(motor).plataforma())
            self.assertEqual(motor.consultas, 1)

    def test_un_error_de_base_no_la_activa(self):
        self.assertFalse(Funciones(_Motor(falla=True)).plataforma())


if __name__ == '__main__':
    unittest.main()
