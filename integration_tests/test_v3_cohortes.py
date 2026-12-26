"""Importación, resolución e historial por año de ingreso sobre PostgreSQL desechable."""
import hashlib
import json
import os
import unittest
import uuid
from copy import deepcopy
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.app import create_app
from persistence.catalog_import import InvalidCatalog, import_catalog, json_text, republish_curriculum
from persistence.import_cli import expected_courses
from persistence.repository import CatalogRepository, limpiar_cache

URL = os.environ.get("USFQ_TEST_DATABASE_URL")
FIXTURES = Path(__file__).parent / "fixtures"
FUENTE = "https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla?codigoCarrera=1CMP"


class CLI(unittest.TestCase):
    def test_sin_claves_sobrescritas(self):
        with self.assertRaises(InvalidCatalog):
            expected_courses('{"1CMP":51,"1CMP":54}')


@unittest.skipUnless(URL, "USFQ_TEST_DATABASE_URL required")
class CohortesTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(limpiar_cache)
        self.term = "TEST-" + uuid.uuid4().hex
        self.malla = json.loads((FIXTURES / "mallas.json").read_text(encoding="utf-8"))
        self.oferta = json.loads((FIXTURES / "oferta.json").read_text(encoding="utf-8"))
        self.oferta["periodo"] = self.term
        self.conteos = {"1CMP": 2}
        app = create_app(self.engine, "https://schedule.test", b"synthetic-test-secret-at-least-32bytes",
                         catalog_source="synthetic", academic_term=self.term)
        self.client = TestClient(app, base_url="https://schedule.test")
        self.addCleanup(self.client.close)
        self.link = {"version": "actual", "fuente": FUENTE, "consultado": "2026-01-01"}

    def publicar(self, malla):
        return import_catalog(self.engine, malla, self.oferta, expected_offerings=2, expected_courses=self.conteos)

    def consultar(self, anio, carrera="1CMP"):
        return self.client.get(f"/api/v1/careers/{carrera}/curriculum/cohorts/{anio}")

    def test_republicar_no_confunde_versiones_de_igual_fecha(self):
        sid = self.publicar(self.malla)
        self.assertEqual(self.consultar(2024).json()["estado"], "sin_confirmar")
        ruta = "/api/v1/careers/coverage"
        self.assertEqual(self.client.get(ruta, params={"term": "otro"}).status_code, 404)
        cobertura = self.client.get(ruta, params={"term": self.term}).json()
        self.assertEqual(cobertura["periodo"], self.term)
        self.assertEqual(cobertura["carreras"][0]["materias"], 2)
        nueva = deepcopy(self.malla)
        primera = hashlib.sha256(json_text(self.malla).encode()).hexdigest()
        nueva["careers"]["1CMP"]["cohortes"] = {"2024": dict(self.link, version=primera), "2025": self.link}
        nueva["careers"]["1CMP"]["courses"][0]["credits"] = 2
        sid2 = self.publicar(nueva)
        self.assertNotEqual(sid, sid2)
        segundo = republish_curriculum(self.engine, nueva, term=self.term, catalog_source="synthetic",
                                        expected_courses=self.conteos)
        self.assertEqual(segundo, (sid2, sid2, 2))
        vieja = self.consultar(2024).json()
        actual = self.consultar(2025).json()
        self.assertEqual(vieja["estado"], "documentada")
        self.assertEqual(vieja["fuente"], FUENTE)
        self.assertEqual(vieja["malla"]["materias"][0]["creditos"], 0)
        self.assertEqual(actual["malla"]["materias"][0]["creditos"], 2)
        self.assertNotEqual(vieja["version"], actual["version"])
        self.assertIsNone(self.consultar(2026).json()["malla"])
        self.assertEqual(self.consultar("2026xyz").status_code, 422)
        self.assertEqual(self.consultar(1899).status_code, 422)
        self.assertEqual(self.consultar(2024, "9SYN").status_code, 404)
        with self.engine.connect() as c:
            runs = c.execute(text("SELECT count(*) FROM import_run WHERE snapshot_id IN (:a,:b)"),
                             {"a": sid, "b": sid2}).scalar_one()
        self.assertEqual(runs, 2)

    def test_bloquea_una_version_de_otro_periodo_sin_retirar_vigente(self):
        primera = hashlib.sha256(json_text(self.malla).encode()).hexdigest()
        self.oferta["periodo"] = "TEST-" + uuid.uuid4().hex
        self.publicar(self.malla)
        self.oferta["periodo"] = self.term
        self.malla["retrieved"] = "2025-07-08"
        sid = self.publicar(self.malla)
        self.malla["careers"]["1CMP"]["cohortes"] = {"2024": dict(self.link, version=primera)}
        with self.engine.connect() as c:
            antes = c.execute(text("SELECT count(*) FROM import_failure WHERE category='validation'")).scalar_one()
        with self.assertRaisesRegex(InvalidCatalog, "COHORTE_VERSION"):
            self.publicar(self.malla)
        self.assertEqual(CatalogRepository(self.engine).published_snapshot(self.term)["id"], sid)
        with self.engine.connect() as c:
            despues = c.execute(text("SELECT count(*) FROM import_failure WHERE category='validation'")).scalar_one()
        self.assertEqual(despues, antes + 1)
