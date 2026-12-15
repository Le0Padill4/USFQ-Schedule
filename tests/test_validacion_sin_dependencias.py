"""La validación en seco del catálogo (panel admin y adaptador de desarrollo) no necesita SQLAlchemy.

Este archivo corre en el job mínimo de CI, que no instala dependencias: si ``persistence.catalog_import``
volviera a importar SQLAlchemy al cargarse, fallaría aquí antes que en el E2E del panel.
"""
import json
import unittest
from pathlib import Path

from persistence.catalog_import import CATALOG_SOURCES, InvalidCatalog, validate

DATOS = Path(__file__).resolve().parents[1] / "public" / "data"


class ValidacionSinDependenciasTest(unittest.TestCase):
    def setUp(self):
        self.mallas = json.loads((DATOS / "mallas.json").read_text(encoding="utf-8"))
        self.oferta = json.loads((DATOS / "oferta.json").read_text(encoding="utf-8"))

    def test_catalogo_sintetico_es_valido(self):
        validate(self.mallas, self.oferta)

    def test_rechaza_sin_eco_de_datos(self):
        roto = dict(self.oferta, periodo_nombre="contacto: persona.sintetica@example.com")
        with self.assertRaises(InvalidCatalog) as ctx:
            validate(self.mallas, roto)
        self.assertNotIn("example.com", str(ctx.exception))

    def test_fuentes_de_catalogo(self):
        self.assertEqual(CATALOG_SOURCES, ("synthetic", "authorized"))


if __name__ == "__main__":
    unittest.main()
