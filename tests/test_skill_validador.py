"""Skill usfq-catalog-validator: fixtures con defectos sembrados y datos reales del repositorio."""
import importlib.util
import json
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SKILL = RAIZ / ".claude" / "skills" / "usfq-catalog-validator"


def _cargar(nombre):
    spec = importlib.util.spec_from_file_location(nombre, SKILL / "scripts" / f"{nombre}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


validador = _cargar("validar_catalogo")
evaluador = _cargar("evaluar")
FX = SKILL / "fixtures"


class SkillTest(unittest.TestCase):
    def test_skill_md_tiene_frontmatter(self):
        texto = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(texto.startswith("---\nname: usfq-catalog-validator\ndescription: "))

    def test_fixtures_todos_los_defectos_sin_falsos_positivos(self):
        archivos = sorted(p for p in FX.iterdir() if p.suffix in (".json", ".csv") and p.name != "esperado.json")
        r = evaluador.evaluar(validador.validar(archivos).items)
        self.assertEqual((r["verdaderos_positivos"], r["falsos_negativos"], r["falsos_positivos"]), (25, 0, 0))

    def test_archivos_limpios(self):
        for nombre in ("oferta_valida.json", "malla_valida.json", "malla_multicarrera_valida.json"):
            self.assertEqual(validador.validar([FX / nombre]).errores, [], nombre)

    def test_datos_del_repositorio_sin_errores(self):
        h = validador.validar([RAIZ / "public/data/oferta.json", RAIZ / "public/data/mallas.json"],
                              RAIZ / "public/data/mallas.json")
        self.assertEqual(h.errores, [])

    def test_multicarrera_referencias_entre_carreras_y_ciclos_de_alternativas(self):
        h = validador.validar([FX / "malla_multicarrera_valida.json"])
        self.assertEqual(h.errores, [])
        codigos = {x["codigo"] for x in h.items}
        self.assertIn("PRERREQUISITO", codigos)  # el ciclo de alternativas queda como advertencia
        self.assertIn("ORDEN", codigos)

    def test_comparar_versiones(self):
        h = validador.validar([FX / "malla_multicarrera_valida.json"], comparar=FX / "malla_valida.json")
        detalles = [x["detalle"] for x in h.items if x["codigo"] == "VERSION"]
        self.assertTrue(any("carrera nueva" in d for d in detalles))
        self.assertTrue(any("solo en la versión anterior" in d for d in detalles))
        self.assertEqual(h.errores, [])

    def test_comparar_detecta_nombre_y_reglas_sin_reproducir_texto(self):
        def cursos(nombre, estado):
            return {"careers": {"9SYN": {"courses": [
                {"code": "SYN 1001", "name": nombre, "estado_requisito": estado}]}}}

        h = validador.Hallazgos()
        validador.comparar_versiones("test", cursos("Inicial", "sin_requisitos"),
                                    cursos("Texto de prueba", "no_interpretable"), h)
        self.assertEqual(len(h.items), 2)
        self.assertNotIn("Texto de prueba", str(h.items))

    def test_no_reproduce_valores_personales(self):
        h = validador.validar([FX / "oferta_personales.json"])
        salida = json.dumps(h.items, ensure_ascii=False)
        for valor in ("Pérez Gómez", "profesor.sintetico@ejemplo.edu", "00123456"):
            self.assertNotIn(valor, salida)

    def test_modo_privado_permite_nombres_pero_no_correos(self):
        h = validador.validar([FX / "oferta_personales.json"], privado=True)
        detalles = " ".join(x["detalle"] for x in h.errores)
        self.assertNotIn("no es seudónimo", detalles)
        self.assertIn("correo", detalles)

    def test_cli_codigo_de_salida(self):
        self.assertEqual(validador.main([str(FX / "oferta_valida.json")]), 0)
        self.assertEqual(validador.main([str(FX / "roto.json")]), 1)


if __name__ == "__main__":
    unittest.main()
