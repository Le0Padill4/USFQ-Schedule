"""Invariantes de la auditoría de restricciones sobre 1CMP y 1MAC (malla pública, oferta publicada)."""
import unittest

from scripts.auditoria.auditar_restricciones import invariantes
from services import ServicioAcademico


class AuditoriaTest(unittest.TestCase):
    def test_ninguna_bloqueada_entra(self):
        _, cont = invariantes(ServicioAcademico(), 80, semilla=7)
        self.assertEqual(cont["fallos"], [])
        self.assertEqual(cont["rechazos_generador"], cont["rechazos_validar"])
        self.assertGreater(cont["rechazos_componentes"], 50)


if __name__ == "__main__":
    unittest.main()
