"""Importación aditiva en una base PostgreSQL desechable."""
import json
import os
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.app import create_app
from persistence.catalog_import import import_catalog

URL = os.environ.get("USFQ_TEST_DATABASE_URL")
ORIGIN = "https://schedule.test"
FIXTURES = Path(__file__).parent / "fixtures"
RUTA = "/api/v1/me/passed-courses"


@unittest.skipUnless(URL, "USFQ_TEST_DATABASE_URL required")
class HistorialTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        term = "HIST-" + uuid.uuid4().hex[:10]
        malla = json.loads((FIXTURES / "mallas.json").read_text())
        oferta = json.loads((FIXTURES / "oferta.json").read_text())
        oferta["periodo"] = term
        import_catalog(self.engine, malla, oferta, expected_offerings=2, expected_courses={"1CMP": 2})
        self.app = create_app(self.engine, ORIGIN, os.urandom(32), academic_term=term)
        self.usuarios = []
        self.client, self.h = self.registro()
        self.lote = {"carrera": "1CMP", "aprobadas": ["SYN 1001", "SYN 1002"]}

    def registro(self):
        client = TestClient(self.app, base_url=ORIGIN, headers={"origin": ORIGIN},
                            client=("203.0.113." + str(1 + uuid.uuid4().int % 250), 1234))
        self.addCleanup(client.close)
        usuario = "hist" + uuid.uuid4().hex[:12]
        self.usuarios.append(usuario)
        r = client.post("/api/v1/auth/register",
                        json={"usuario": usuario, "password": "synthetic-password", "nickname": "Historial"})
        self.assertEqual(r.status_code, 201, r.text)
        h = {"X-CSRF-Token": client.get("/api/v1/auth/session").json()["csrf"]}
        r = client.patch("/api/v1/me/profile", headers=h, json={"carrera": "1CMP"})
        self.assertEqual(r.status_code, 200, r.text)
        return client, h

    def tearDown(self):
        with self.engine.begin() as c:
            c.execute(text("DELETE FROM app_user WHERE username=ANY(:us)"), {"us": self.usuarios})
        self.engine.dispose()

    def test_aislamiento_atomico_e_idempotente(self):
        otro, h = self.registro()
        self.assertEqual(self.client.patch(RUTA, json=self.lote).status_code, 403)
        self.assertEqual(self.client.patch(RUTA, headers=h, json=self.lote).status_code, 403)
        anon = TestClient(self.app, base_url=ORIGIN, headers={"origin": ORIGIN})
        self.addCleanup(anon.close)
        self.assertEqual(anon.patch(RUTA, json=self.lote).status_code, 401)
        for cambio, error in [({"carrera": "1ABC"}, 409), ({"user_id": "ajeno"}, 422), ({"nota": "A"}, 422),
                              ({"aprobadas": ["SYN 1001", "SYN 1003"]}, 400), ({"aprobadas": []}, 422)]:
            r = self.client.patch(RUTA, headers=self.h, json={**self.lote, **cambio})
            self.assertEqual(r.status_code, error, r.text)
        self.assertEqual(self.client.get(RUTA).json()["aprobadas"], [])
        eq = {"SYN 1002": "Equivalencia sintética"}
        r = self.client.put(RUTA, headers=self.h, json={"aprobadas": [], "equivalencias": eq})
        self.assertEqual(r.status_code, 200, r.text)
        for n in (1, 0):
            r = self.client.patch(RUTA, headers=self.h, json=self.lote)
            self.assertEqual(r.json(), {"agregadas": n})
        self.assertEqual(self.client.get(RUTA).json(), {"aprobadas": ["SYN 1001"], "equivalencias": eq})
        self.assertEqual(otro.get(RUTA).json()["aprobadas"], [])

    def test_limite_por_cuenta_y_origen(self):
        headers = {**self.h, "origin": "https://otro.test"}
        self.assertEqual(self.client.patch(RUTA, headers=headers, json=self.lote).status_code, 403)
        for _ in range(12):
            self.assertEqual(self.client.patch(RUTA, headers=self.h, json=self.lote).status_code, 200)
        self.assertEqual(self.client.patch(RUTA, headers=self.h, json=self.lote).status_code, 429)
        otro, h = self.registro()
        self.assertEqual(otro.patch(RUTA, headers=h, json=self.lote).status_code, 200)

    def test_dos_importaciones_no_se_pisan(self):
        def agregar(codigo):
            return self.client.patch(RUTA, headers=self.h, json={"carrera": "1CMP", "aprobadas": [codigo]}).json()
        with ThreadPoolExecutor(max_workers=2) as pool:
            cambios = list(pool.map(agregar, self.lote["aprobadas"]))
        self.assertEqual(cambios, [{"agregadas": 1}] * 2)
        self.assertEqual(self.client.get(RUTA).json()["aprobadas"], self.lote["aprobadas"])
