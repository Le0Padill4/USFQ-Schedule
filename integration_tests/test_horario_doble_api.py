"""Contrato de horarios de dos carreras con FastAPI y PostgreSQL sintético."""

import os
import unittest
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.app import create_app
from persistence.catalog_import import import_catalog
from tests.test_horario_doble_dev import CURSOS, DOBLE, datos

URL = os.environ.get("USFQ_TEST_DATABASE_URL")
ORIGEN = "https://schedule.test"
RUTA = "/api/v1/me/schedules"


@unittest.skipUnless(URL, "USFQ_TEST_DATABASE_URL requerida")
class HorarioDobleHTTP(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        self.addCleanup(self.engine.dispose)
        self.periodo = "T" + uuid.uuid4().hex[:10]
        mallas, oferta = datos(self.periodo)
        # Dos alternativas compatibles con los mismos NRC para aislar la comprobación del puntaje.
        for original, otra in (("1CMP", "1ART"), ("1MAT", "1BIO")):
            mallas["careers"][otra] = dict(mallas["careers"][original], career=otra, title="Otra carrera " + otra)
        import_catalog(self.engine, mallas, oferta, expected_offerings=4,
                       expected_courses={"1CMP": 2, "1MAT": 5, "1ART": 2, "1BIO": 5})
        app = create_app(self.engine, ORIGEN, b"synthetic-test-secret-at-least-32bytes", academic_term=self.periodo)
        self.client = TestClient(app, base_url=ORIGEN, headers={"origin": ORIGEN},
                                 client=("192.0.2." + str(1 + uuid.uuid4().int % 180), 1234))
        self.addCleanup(self.client.close)
        self.body = dict(DOBLE, periodo=self.periodo)
        self.h = {}

    def registrar(self):
        nombre = "syn" + uuid.uuid4().hex[:12]
        credenciales = {"usuario": nombre, "password": "synthetic-password", "nickname": "Demo"}
        self.post("/api/v1/auth/register", credenciales, 201)
        self.h = {"X-CSRF-Token": self.client.get("/api/v1/auth/session").json()["csrf"]}
        # El importador impide retirar carreras activas, incluso entre períodos sintéticos de distintas pruebas.
        self.addCleanup(self.cambiar, None)
        self.cambiar("1CMP")

    def cambiar(self, carrera):
        r = self.client.patch("/api/v1/me/profile", json={"carrera": carrera}, headers=self.h)
        self.assertEqual(r.status_code, 200, r.text)

    def post(self, ruta, datos, estado=200):
        r = self.client.post(ruta, json=datos, headers=self.h)
        self.assertEqual(r.status_code, estado, r.text)
        return r.json()

    def test_guardado_privado_cambio_y_borrado(self):
        self.registrar()
        ruta = "/api/v1/schedules/"
        self.assertEqual(self.client.post(ruta + "eligibility", json=self.body).status_code, 403)
        eleg = self.post(ruta + "eligibility", self.body)
        self.assertEqual(len(eleg["materias"]), 6)
        opcion = self.post(ruta + "generate", dict(self.body, requeridas=CURSOS))["horarios"][0]
        sel = dict(self.body, nrcs=opcion["nrcs"])
        self.assertTrue(self.post(ruta + "validate", sel)["valido"])
        guardar = dict(sel, origen="generado", nombre="Ensayo", puntaje=opcion["puntaje"],
                       comprobante_puntaje=opcion["comprobante_puntaje"])
        self.post(RUTA, dict(guardar, aprobadas_segunda=["SYN 1100", "SYN 1101"]), 422)
        guardado = self.post(RUTA, guardar, 201)
        self.assertEqual(guardado["puntaje"], opcion["puntaje"])
        self.assertEqual(self.client.get(RUTA).json(), [guardado])
        detalle = RUTA + "/" + guardado["id"]
        self.assertTrue(self.client.get(detalle).json()["detalle"]["valido"])
        exportado = self.client.get("/api/v1/me/export").json()
        for k, v in dict(DOBLE, carrera="1CMP").items():
            self.assertEqual(guardado[k], v)
            self.assertEqual(exportado["horarios"][0][k], v)
        self.assertEqual(exportado["progreso"]["aprobadas"], [])
        self.assertEqual(len(self.client.get("/api/v1/me/eligibility").json()["materias"]), 2)
        with patch("api.academic.contexto_desde_perfil", return_value=None) as contexto:
            self.post("/api/v1/assistant/messages", {"mensaje": "hola"})
            self.assertEqual(contexto.call_args.args[4], [])
        enlace = self.post(detalle + "/share", {}, 201)
        with TestClient(self.client.app, base_url=ORIGEN, headers={"origin": ORIGEN}) as externo:
            self.assertEqual(externo.get(detalle).status_code, 401)
            r = externo.post("/api/v1/shared-schedules", json={"token": enlace["token"]})
            self.assertEqual(r.status_code, 200, r.text)
            publico = r.json()
            self.assertEqual(len(publico["secciones"]), 4)
        for clave in ("segunda_carrera", "aprobadas_segunda", "1MAT", "SYN 1100"):
            self.assertNotIn(clave, str(publico))
        self.cambiar("1MAT")
        self.assertTrue(self.client.get(RUTA).json()[0]["historico"])
        self.assertIsNone(self.client.get(detalle).json()["detalle"])
        self.cambiar("1CMP")
        self.assertTrue(self.client.get(detalle).json()["detalle"]["valido"])
        self.assertEqual(self.client.delete(detalle, headers=self.h).status_code, 204)
        with self.engine.connect() as c:
            self.assertIsNone(c.execute(text("SELECT 1 FROM schedule_dual WHERE schedule_id=:id"),
                                        {"id": guardado["id"]}).first())

    def test_comprobante_no_se_reutiliza_entre_carreras_con_los_mismos_nrc(self):
        self.registrar()
        ruta = "/api/v1/schedules/"
        opcion = self.post(ruta + "generate", dict(self.body, requeridas=CURSOS))["horarios"][0]
        sel = dict(self.body, nrcs=opcion["nrcs"])
        for principal, segunda in (("1CMP", "1BIO"), ("1ART", "1MAT")):
            self.cambiar(principal)
            otro = dict(sel, segunda_carrera=segunda)
            self.assertTrue(self.post(ruta + "validate", otro)["valido"])
            guardar = dict(otro, origen="generado", nombre="Ensayo", puntaje=opcion["puntaje"],
                           comprobante_puntaje=opcion["comprobante_puntaje"])
            self.assertEqual(self.post(RUTA, guardar, 422)["error"]["codigo"], "INVALID_INPUT")
        self.assertEqual(self.client.get(RUTA).json(), [])
        # La copia de una visita se vuelve a validar y se guarda sin puntaje autenticado.
        copia = self.post(RUTA, dict(sel, nombre="Visita", origen="generado", puntaje=999999), 201)
        self.assertIsNone(copia["puntaje"])
        self.assertEqual(copia["carrera"], "1ART")
        self.assertEqual(copia["aprobadas_segunda"], DOBLE["aprobadas_segunda"])

    def test_visita_y_rechazo_de_contextos_invalidos(self):
        visita = "/api/v1/visitor/"
        p = {"perfil": {"carrera": "1CMP"}}
        self.post("/api/v1/schedules/eligibility", self.body, 401)
        self.assertEqual(len(self.post(visita + "eligibility", dict(DOBLE, **p))["materias"]), 6)
        opcion = self.post(visita + "generate", dict(p, solicitud=dict(self.body, requeridas=CURSOS)))["horarios"][0]
        self.assertNotIn("comprobante_puntaje", opcion)
        seleccion = dict(self.body, nrcs=opcion["nrcs"])
        self.assertTrue(self.post(visita + "validate", dict(p, seleccion=seleccion))["valido"])
        for mal in ({"aprobadas_segunda": ["SYN 1100"]}, dict(DOBLE, aprobadas_segunda=["SYN 1100"] * 301),
                    {"perfil": dict(p["perfil"], **DOBLE)}, dict(DOBLE, periodo=self.periodo)):
            self.post(visita + "eligibility", {**p, **mal}, 422)
        self.registrar()
        for mal, estado, codigo in (
            (dict(self.body, segunda_carrera="1CMP"), 400, "INCOMPATIBLE_CAREERS"),
            (dict(self.body, segunda_carrera="1XYZ"), 404, "CAREER_NOT_SUPPORTED"),
            (dict(self.body, aprobadas_segunda=["SYN 1002"]), 400, "INVALID_PASSED"),
        ):
            guardar = dict(mal, nombre="Error", origen="manual", nrcs=opcion["nrcs"])
            self.assertEqual(self.post(RUTA, guardar, estado)["error"]["codigo"], codigo)
        self.assertEqual(self.client.get(RUTA).json(), [])
