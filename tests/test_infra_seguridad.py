"""Bloque 1: encabezados de seguridad, separación de entornos y observabilidad sin datos personales."""
import io
import json
import logging
import re
import unittest
from pathlib import Path

from api import observabilidad as obs
from api.entorno import ConfiguracionInvalida, detectar
from api.seguridad_http import CSP, ENCABEZADOS

RAIZ = Path(__file__).resolve().parent.parent
PROD = "postgresql+psycopg://usfq_api:x@prod.example:6543/postgres"


class EncabezadosTest(unittest.TestCase):
    def test_vercel_declara_los_mismos_encabezados_para_todo(self):
        config = json.loads((RAIZ / "vercel.json").read_text(encoding="utf-8"))
        global_ = next(h for h in config["headers"] if h["source"] == "/(.*)")
        self.assertEqual({h["key"]: h["value"] for h in global_["headers"]}, ENCABEZADOS)

    def test_nginx_de_compose_declara_los_mismos_encabezados(self):
        nginx = (RAIZ / "deploy/nginx.conf").read_text(encoding="utf-8")
        for clave, valor in ENCABEZADOS.items():
            self.assertIn(f'add_header {clave} "{valor}" always;', nginx)

    def test_csp_sin_scripts_en_linea_ni_eval(self):
        self.assertIn("script-src 'self'", CSP)
        self.assertNotIn("unsafe-eval", CSP)
        self.assertNotRegex(CSP, r"script-src[^;]*unsafe-inline")
        self.assertIn("frame-ancestors 'none'", CSP)

    def test_html_compatible_con_la_csp(self):
        html = (RAIZ / "public/index.html").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\son[a-z]+\s*=", html), "manejador de eventos en línea")
        for script in re.findall(r"<script([^>]*)>(.*?)</script>", html, re.S):
            self.assertIn("src=", script[0])
            self.assertEqual(script[1].strip(), "")
        for js in (RAIZ / "public/js").glob("*.js"):
            texto = js.read_text(encoding="utf-8")
            self.assertNotRegex(texto, r"\beval\(|new Function\(|javascript:", js.name)

    def test_purga_programada_una_vez_al_dia(self):
        config = json.loads((RAIZ / "vercel.json").read_text(encoding="utf-8"))
        self.assertEqual(config["crons"], [{"path": "/api/v1/internal/maintenance/purge", "schedule": "0 9 * * *"}])


class EntornoTest(unittest.TestCase):
    def test_produccion_en_vercel(self):
        e = detectar({"VERCEL": "1", "VERCEL_ENV": "production", "USFQ_DATABASE_URL": PROD})
        self.assertEqual((e.nombre, e.solo_lectura, e.serverless, e.url_base), ("production", False, True, PROD))

    def test_preview_sin_base_propia_es_solo_lectura(self):
        e = detectar({"VERCEL": "1", "VERCEL_ENV": "preview", "USFQ_DATABASE_URL": PROD})
        self.assertEqual((e.nombre, e.solo_lectura), ("preview", True))

    def test_preview_con_base_propia_escribe_en_ella(self):
        propia = "postgresql+psycopg://preview:x@preview.example:6543/postgres"
        e = detectar({"VERCEL": "1", "VERCEL_ENV": "preview", "USFQ_DATABASE_URL": PROD,
                      "USFQ_PREVIEW_DATABASE_URL": propia})
        self.assertEqual((e.url_base, e.solo_lectura), (propia, False))

    def test_preview_que_reusa_la_url_de_produccion_sigue_en_solo_lectura(self):
        e = detectar({"VERCEL": "1", "VERCEL_ENV": "preview", "USFQ_DATABASE_URL": PROD,
                      "USFQ_PREVIEW_DATABASE_URL": PROD})
        self.assertTrue(e.solo_lectura)

    def test_desarrollo_local_y_errores(self):
        self.assertEqual(detectar({"USFQ_DATABASE_URL": PROD}).nombre, "development")
        with self.assertRaises(ConfiguracionInvalida):
            detectar({"USFQ_DATABASE_URL": "sqlite:///x.db"})
        with self.assertRaises(ConfiguracionInvalida):
            detectar({"USFQ_DATABASE_URL": PROD, "USFQ_ENVIRONMENT": "staging"})

    # La prueba de ``motor`` (necesita SQLAlchemy) está en integration_tests/test_infra_bloque1.py:
    # los jobs de pruebas unitarias del CI no instalan dependencias de base de datos.


class ObservabilidadTest(unittest.TestCase):
    def setUp(self):
        self.salida = io.StringIO()
        self.manejador = logging.StreamHandler(self.salida)
        obs.LOGGER.addHandler(self.manejador)
        obs.LOGGER.setLevel(logging.INFO)

    def tearDown(self):
        obs.LOGGER.removeHandler(self.manejador)

    def test_solo_campos_de_la_lista_blanca(self):
        obs.registrar("solicitud", estado=200, ruta="/api/v1/me/profile", usuario="alguien", password="secreto",
                      cookie="usfq_session=abc", aprobadas=["CMP 3002"])
        linea = json.loads(self.salida.getvalue().strip())
        self.assertEqual(set(linea), {"evento", "ts", "estado", "ruta"})
        self.assertNotIn("secreto", self.salida.getvalue())

    def test_valores_largos_se_truncan(self):
        obs.registrar("x", codigo="A" * 500)
        self.assertEqual(len(json.loads(self.salida.getvalue())["codigo"]), 120)

    def test_id_de_solicitud(self):
        self.assertEqual(obs.id_solicitud("abcdef0123456789"), "abcdef0123456789")
        for malo in (None, "", "corto", "con espacios y más", "x" * 65, "<script>"):
            generado = obs.id_solicitud(malo)
            self.assertRegex(generado, r"^[0-9a-f]{16}$")


class SeparacionEntornosV3(unittest.TestCase):
    def test_preview_no_admite_sobrescribir_el_entorno(self):
        entorno = detectar({"VERCEL": "1", "VERCEL_ENV": "preview", "USFQ_ENVIRONMENT": "production",
                            "USFQ_DATABASE_URL": PROD})
        self.assertEqual((entorno.nombre, entorno.solo_lectura), ("preview", True))

    def test_preview_no_confunde_parametros_con_otra_base(self):
        entorno = detectar({"VERCEL": "1", "VERCEL_ENV": "preview", "USFQ_DATABASE_URL": PROD,
                            "USFQ_PREVIEW_DATABASE_URL": PROD + "?sslmode=require"})
        self.assertTrue(entorno.solo_lectura)

    def test_ruta_desconocida_no_se_registra_literalmente(self):
        from types import SimpleNamespace

        from api.observabilidad import plantilla_ruta
        request = SimpleNamespace(scope={}, url=SimpleNamespace(path="/api/v1/no-registrada/confidencial"))
        self.assertEqual(plantilla_ruta(request), "<api>")


if __name__ == "__main__":
    unittest.main()
