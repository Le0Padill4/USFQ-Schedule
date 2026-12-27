"""Doble carrera con dos sesiones independientes y datos sintéticos en PostgreSQL."""
import os
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.app import create_app
from persistence.catalog_import import import_catalog
from tests.test_horario_doble_dev import datos
from tests.test_perfil_doble_dev import BASE, DOBLE_INICIAL, PERFIL, RUTA

URL = os.environ.get("USFQ_TEST_DATABASE_URL")
ORIGEN = "https://schedule.test"


@unittest.skipUnless(URL, "USFQ_TEST_DATABASE_URL requerida")
class PerfilDobleHTTP(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        self.addCleanup(self.engine.dispose)
        self.periodo = "T" + uuid.uuid4().hex[:10]
        mallas, oferta = datos(self.periodo)
        import_catalog(self.engine, mallas, oferta, expected_offerings=4, expected_courses={"1CMP": 2, "1MAT": 5})
        self.app = create_app(self.engine, ORIGEN, b"synthetic-test-secret-at-least-32bytes",
                              academic_term=self.periodo)
        self.a = self.cliente()
        self.credenciales = self.registrar(self.a)
        self.addCleanup(self.a.patch, PERFIL, json={"carrera": None})

    def cliente(self):
        cli = TestClient(self.app, base_url=ORIGEN, headers={"origin": ORIGEN},
                         client=("192.0.2." + str(1 + uuid.uuid4().int % 180), 1234))
        self.addCleanup(cli.close)
        return cli

    def registrar(self, cli):
        cred = {"usuario": "syn" + uuid.uuid4().hex[:12], "password": "clave-sintetica-1", "nickname": "Demo"}
        self.assertEqual(cli.post("/api/v1/auth/register", json=cred).status_code, 201)
        cli.headers["X-CSRF-Token"] = cli.get("/api/v1/auth/session").json()["csrf"]
        self.assertEqual(cli.patch(PERFIL, json={"carrera": "1CMP"}).status_code, 200)
        return cred

    def test_horario_principal_privado_e_independiente_de_preferencias(self):
        ruta = "/api/v1/me/primary-schedule"
        preferencias = "/api/v1/me/preferences"
        horarios = "/api/v1/me/schedules"
        b = self.cliente()
        self.assertEqual(b.get(ruta).status_code, 401)
        self.registrar(b)
        self.addCleanup(b.patch, PERFIL, json={"carrera": None})
        self.assertEqual(self.a.get(ruta).json(), {"id": None})
        creado = self.a.post(horarios, json={"periodo": self.periodo, "nombre": "Plan A",
                                            "origen": "manual", "segunda_carrera": "1MAT",
                                            "aprobadas_segunda": ["SYN 1100"], "nrcs": ["001","002","003","004"]})
        self.assertEqual(creado.status_code, 201)
        elegido = {"id": creado.json()["id"]}
        self.assertEqual(self.a.put(ruta, json=elegido, headers={"X-CSRF-Token": ""}).status_code, 403)
        self.assertEqual(b.put(ruta, json=elegido).status_code, 404)
        self.assertEqual(b.put(ruta, json={}).status_code, 422)
        self.assertEqual(self.a.put(ruta, json=elegido).json(), elegido)
        self.assertEqual(b.get(ruta).json(), {"id": None})
        anterior = self.a.get(preferencias).json()
        self.assertNotIn("horario_principal", anterior)
        self.assertEqual(self.a.put(preferencias, json=dict(anterior, minimize_days=True)).status_code, 200)
        self.assertEqual(self.a.get(ruta).json(), elegido)
        self.assertEqual(self.a.get("/api/v1/me/export").json()["preferencias"]["horario_principal"], elegido["id"])
        self.assertEqual(self.a.put(ruta, json={"id": None}).json(), {"id": None})
        self.assertTrue(self.a.get(preferencias).json()["minimize_days"])
        self.assertEqual(self.a.put(ruta, json=elegido).json(), elegido)
        self.assertEqual(self.a.delete(horarios + "/" + elegido["id"]).status_code, 204)
        self.assertEqual(self.a.get(ruta).json(), {"id": None})
        self.assertEqual(self.a.put(ruta, json=elegido).status_code, 404)

    def test_aislamiento_revision_exportacion_y_cascada(self):
        b = self.cliente()
        self.assertEqual(b.get(RUTA).status_code, 401)
        self.assertEqual(b.put(RUTA, json=DOBLE_INICIAL).status_code, 401)
        self.registrar(b)
        self.addCleanup(b.patch, PERFIL, json={"carrera": None})
        self.assertEqual(self.a.get(RUTA).json(), BASE)
        self.assertEqual(self.a.put(RUTA, json=DOBLE_INICIAL, headers={"X-CSRF-Token": ""}).status_code, 403)
        self.assertEqual(self.a.put(RUTA, json=dict(DOBLE_INICIAL, aprobadas_segunda=["SYN 1100"] * 2)).json(),
                         dict(DOBLE_INICIAL, revision=1))
        self.assertEqual(self.a.get(RUTA).json(), dict(DOBLE_INICIAL, revision=1))
        self.assertEqual(b.get(RUTA).json(), BASE)
        self.assertEqual(self.a.put(RUTA, json=DOBLE_INICIAL).status_code, 409)
        self.assertEqual(self.a.patch(PERFIL, json={"nickname": "Cambio"}).status_code, 200)
        self.assertEqual(self.a.get(RUTA).json(), dict(DOBLE_INICIAL, revision=1))
        self.assertEqual(self.a.patch(PERFIL, json={"carrera": "1MAT"}).status_code, 200)
        self.assertEqual(self.a.get(RUTA).json(), dict(BASE, carrera="1MAT", revision=2))
        self.assertEqual(self.a.put(RUTA, json=dict(BASE, revision=2)).status_code, 409)
        self.assertEqual(self.a.patch(PERFIL, json={"carrera": "1CMP"}).status_code, 200)
        r = self.a.get(RUTA).json()
        self.assertIsNone(r["segunda_carrera"])
        activar = dict(carrera="1CMP", segunda_carrera="1MAT", revision=r["revision"])
        self.assertEqual(self.a.put(RUTA, json=activar).json(), dict(DOBLE_INICIAL, revision=r["revision"] + 1))
        exportado = self.a.get("/api/v1/me/export").json()
        self.assertEqual(exportado["perfil_doble"]["aprobadas_segunda"], ["SYN 1100"])
        self.assertEqual(exportado["progreso"]["aprobadas"], [])
        with self.engine.connect() as c:
            uid = c.scalar(text("SELECT id FROM app_user WHERE username=:nombre"),
                           {"nombre": self.credenciales["usuario"]})
            self.assertTrue(c.scalar(text("SELECT 1 FROM profile_dual WHERE user_id=:uid"), {"uid": uid}))
            self.assertTrue(c.scalar(text("SELECT relrowsecurity FROM pg_class WHERE oid='profile_dual'::regclass")))
            self.assertFalse(c.scalar(text("""
                SELECT EXISTS(SELECT 1 FROM information_schema.table_privileges
                              WHERE table_schema=current_schema() AND table_name='profile_dual'
                                AND grantee IN ('anon','authenticated','PUBLIC'))""")))
        borrar = dict(confirmacion=self.credenciales["usuario"], password=self.credenciales["password"])
        self.assertEqual(self.a.post("/api/v1/me/account/delete", json=borrar).status_code, 204)
        with self.engine.connect() as c:
            self.assertIsNone(c.scalar(text("SELECT 1 FROM profile_dual WHERE user_id=:uid"), {"uid": uid}))

    def test_avance_individual_y_coincidencias_se_recalculan(self):
        self.a.put(RUTA, json=DOBLE_INICIAL)
        seleccion = {"periodo": self.periodo, "segunda_carrera": "1MAT", "aprobadas_segunda": ["SYN 1100"]}
        for codigos in (["SYN 1001", "SYN 1002"], []):
            r = self.a.put("/api/v1/me/passed-courses", json={"aprobadas": codigos, "equivalencias": {}})
            self.assertEqual(r.status_code, 200)
            principal = self.a.get("/api/v1/me/eligibility").json()
            segunda = self.a.post("/api/v1/schedules/eligibility", json=seleccion).json()["progreso_segunda"]
            self.assertEqual(principal["conteo"]["aprobada"], len(codigos))
            self.assertEqual(segunda["conteo"]["aprobada"], 2 if codigos else 1)
            self.assertEqual(self.a.get(RUTA).json(), dict(DOBLE_INICIAL, revision=1))

    def test_antes_de_0012_se_puede_editar_y_exportar_la_principal(self):
        with patch("api.perfil_doble.disponible", return_value=False):
            self.assertEqual(self.a.get(RUTA).status_code, 503)
            self.assertEqual(self.a.put(RUTA, json=DOBLE_INICIAL).status_code, 503)
            self.assertEqual(self.a.patch(PERFIL, json={"carrera": "1MAT"}).status_code, 200)
            r = self.a.get("/api/v1/me/export")
            self.assertEqual(r.status_code, 200)
            self.assertNotIn("perfil_doble", r.json())

    def test_forma_y_malla_se_validan_antes_de_guardar(self):
        for cambios in ({"segunda_carrera": "1CMP"}, {"segunda_carrera": "1XXX"},
                        {"aprobadas_segunda": ["SYN 1002"]}, {"aprobadas_segunda": ["EXT 0000"]},
                        {"aprobadas_segunda": ["SYN 1001"]}, {"aprobadas_segunda": None},
                        {"revision": True}, {"user_id": 1}, {"segunda_carrera": None}):
            with self.subTest(cambios=cambios):
                r = self.a.put(RUTA, json=dict(DOBLE_INICIAL, **cambios))
                self.assertTrue(400 <= r.status_code < 500, r.text)
                self.assertEqual(self.a.get(RUTA).json(), BASE)
        self.assertEqual(self.a.put(RUTA, json={"carrera": "1CMP", "revision": 0}).status_code, 422)

    def test_dos_pestanas_solo_una_escritura(self):
        otra = self.cliente()
        otra.cookies.update(self.a.cookies)
        otra.headers["X-CSRF-Token"] = self.a.headers["X-CSRF-Token"]
        with ThreadPoolExecutor(2) as executor:
            respuestas = list(executor.map(lambda c: c.put(RUTA, json=DOBLE_INICIAL), (self.a, otra)))
        self.assertEqual(sorted(r.status_code for r in respuestas), [200, 409])
        self.assertEqual(self.a.get(RUTA).json(), dict(DOBLE_INICIAL, revision=1))
