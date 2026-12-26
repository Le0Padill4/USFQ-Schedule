"""Calendario sintético, concurrencia, aislamiento y ciclo de vida."""
import os
import unittest
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from integration_tests import test_u4_academic as academic


@unittest.skipUnless(os.environ.get("USFQ_TEST_DATABASE_URL"), "PostgreSQL sintético")
class Semestre(unittest.TestCase):
    tearDown = academic.AcademicHttpTest.tearDown

    def setUp(self):
        academic.AcademicHttpTest.setUp(self)
        self.ruta = "/api/v1/me/semesters/" + self.o["periodo"]
        self.vacio = dict(revision=0, eventos=[], asistencias=[], metas=[])
        self.ev = dict(id=str(uuid.uuid4()), titulo="Entrega sintética", materia="SYN 1001",
                       fecha="2028-02-29", hora="12:00", tipo="tarea", aviso=15, hecho=False, peso=30.25, nota=None)
        self.datos = dict(revision=0, eventos=[self.ev],
                          asistencias=[dict(id=str(uuid.uuid4()), materia="SYN 1001", fecha="2027-01-15", estado="falta")],
                          metas=[dict(materia="SYN 1001", objetivo=87.5, asistencia=80)])

    def guardar(self, **cambios):
        return self.client.put(self.ruta, json={**self.datos, **cambios}, headers=self.h)

    def test_concurrencia_privacidad_y_borrado(self):
        self.assertEqual(self.client.get(self.ruta).json(), self.vacio)
        self.assertEqual(self.client.get(self.ruta + "otro").status_code, 404)
        self.assertEqual(self.client.put(self.ruta, json=self.datos).status_code, 403)
        self.assertEqual(self.guardar(revision=1).status_code, 409)
        self.assertEqual(self.guardar().json(), dict(self.datos, revision=1))
        self.assertEqual(self.guardar().status_code, 409)
        nuevo = self.guardar(revision=1, eventos=[dict(self.ev, nota=94)]).json()
        self.assertEqual(nuevo["revision"], 2)
        self.assertEqual(self.guardar(revision=1, eventos=[]).status_code, 409)
        self.assertEqual(self.client.get(self.ruta).json(), nuevo)
        with TestClient(self.client.app, base_url="https://schedule.test",
                        headers={"origin":"https://schedule.test"}, client=("192.0.2.237",1234)) as otro:
            self.assertEqual(otro.get(self.ruta).status_code, 401)
            otro.post("/api/v1/auth/register", json=dict(usuario="t" + uuid.uuid4().hex[:14],
                                                        password="synthetic-password", nickname="Otra")).raise_for_status()
            self.assertEqual(otro.get(self.ruta).json(), self.vacio)
            self.assertEqual(otro.get("/api/v1/me/export").json()["semestres"], {})
        exportado = self.client.get("/api/v1/me/export").json()
        self.assertEqual(exportado["semestres"], {self.o["periodo"]: nuevo})
        self.client.post("/api/v1/me/account/delete", headers=self.h, json={
            "password":"synthetic-password", "confirmacion":exportado["cuenta"]["usuario"]}).raise_for_status()
        with self.engine.connect() as con:
            self.assertEqual(con.execute(text("SELECT count(*) FROM semester_workspace WHERE term_id=:t"),
                                         {"t":self.o["periodo"]}).scalar_one(), 0)

    def test_datos_acotados(self):
        for campos in (dict(fecha="2027-02-29"), dict(hora="24:01"), dict(aviso=True), dict(hecho=1),
                       dict(nota=1.234), dict(peso=101), dict(materia=""), dict(id="otro"), dict(extra=1),
                       dict(titulo=" \x00"), dict(tipo="otro"), dict(aviso=10081)):
            self.assertEqual(self.guardar(eventos=[dict(self.ev, **campos)]).status_code, 422)
        for campos in (dict(eventos=[self.ev] * 2), dict(revision=False), dict(asistencias=[{}]*501),
                       dict(metas=self.datos["metas"]*2), dict(user_id="otro"),
                       dict(eventos=[self.ev,dict(self.ev, id=str(uuid.uuid4()), peso=70)])):
            self.assertEqual(self.guardar(**campos).status_code, 422)
        self.assertEqual(self.client.get(self.ruta).json(), self.vacio)
