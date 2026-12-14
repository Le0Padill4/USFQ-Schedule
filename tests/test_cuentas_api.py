"""Piezas puras de las cuentas: formato de los códigos de recuperación e identificadores de sesión."""
import re
import unittest

try:
    from api.cuentas import ALFABETO, normalizar, nuevo_codigo, sesion_id
except ImportError:  # job mínimo de CI: sin FastAPI, Argon2 ni SQLAlchemy
    ALFABETO = None


@unittest.skipIf(ALFABETO is None, 'dependencias de la API no instaladas (job mínimo)')
class CodigosTest(unittest.TestCase):
    def test_formato_y_alfabeto_sin_caracteres_ambiguos(self):
        codigos = {nuevo_codigo() for _ in range(200)}
        self.assertEqual(len(codigos), 200)
        for c in codigos:
            self.assertRegex(c, r'^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$')
            self.assertFalse(set(c) & set('01OI'))
        self.assertEqual(len(ALFABETO), 32)  # 12 símbolos de 5 bits: 60 bits por código

    def test_normalizar_acepta_espacios_guiones_y_minusculas(self):
        self.assertEqual(normalizar(' abcd-efgh ijkl '), 'ABCDEFGHIJKL')

    def test_id_de_sesion_no_revela_el_hash(self):
        h = 'a' * 64
        sid = sesion_id(h)
        self.assertTrue(re.fullmatch(r'[0-9a-f]{20}', sid))
        self.assertNotIn(sid, h)
        self.assertNotEqual(sesion_id('b' * 64), sid)


if __name__ == '__main__':
    unittest.main()
