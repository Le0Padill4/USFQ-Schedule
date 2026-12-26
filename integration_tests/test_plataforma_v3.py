"""Enlaces de capacidad revocables, visitas y minimización. Solo base de CI."""

import os
import unittest
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from integration_tests import test_planes as planes


@unittest.skipUnless(os.environ.get("USFQ_TEST_DATABASE_URL"), "solo PostgreSQL de pruebas")
class PlataformaV3(unittest.TestCase):
    setUp = planes.PlanesTest.setUp
    tearDown = planes.PlanesTest.tearDown

    def test_visitante_aislado(self):
        with TestClient(self.app, base_url=planes.ORIGIN, headers={"origin": planes.ORIGIN}) as visitante:
            perfil = {"carrera": "1CMP", "aprobadas": []}
            url = "/api/v1/visitor/"
            for operacion in ("eligibility", "projection"):
                self.assertEqual(visitante.post(url + operacion, json={"perfil": perfil}).status_code, 200)
                self.assertEqual(
                    visitante.post(url + operacion, json={"perfil": dict(perfil, user_id="otro")}).status_code, 422
                )
            datos = dict(perfil=perfil, seleccion={"periodo": self.term, "nrcs": ["001"]})
            self.assertEqual(visitante.post(url + "validate", json=datos).status_code, 200)
            self.assertEqual(visitante.get("/api/v1/me/profile").status_code, 401)
            self.assertIsNone(self.client.get("/api/v1/me/profile").json()["carrera"])

    def test_rotacion_visibilidad_revocacion_y_propietario(self):
        sid = uuid.uuid4()
        with self.engine.begin() as c:
            c.execute(
                text("""INSERT INTO saved_schedule(id,user_id,snapshot_id,name,origin)
                SELECT :id,u.id,s.id,'privado','manual' FROM app_user u,catalog_snapshot s
                WHERE u.username=:u AND s.term_id=:t"""),
                dict(id=sid, u=self.usuario, t=self.term),
            )
            c.execute(
                text("""INSERT INTO saved_schedule_offering(schedule_id,snapshot_id,nrc)
                SELECT id,snapshot_id,'001' FROM saved_schedule WHERE id=:id"""),
                dict(id=sid),
            )
        path = f"/api/v1/me/schedules/{sid}/share"
        self.assertEqual(self.client.post(path).status_code, 403)
        with TestClient(self.app, base_url=planes.ORIGIN, headers={"origin": planes.ORIGIN}) as anon:

            def leer(token):
                return anon.post("/api/v1/shared-schedules", json={"token": token})

            self.assertEqual(anon.post(path).status_code, 401)
            anterior = self.client.post(path, headers=self.h).json()["token"]
            token = self.client.post(path, headers=self.h).json()["token"]
            self.assertEqual(leer(anterior).status_code, 404)
            r = leer(token)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(set(r.json()), {"periodo", "secciones"})
            self.assertEqual(set(r.json()["secciones"][0]), {"codigo", "nrc", "componente", "reuniones"})
            self.assertNotIn("privado", r.text)
            self.assertNotIn(self.usuario, r.text)
            self.assertNotIn("Docente", r.text)
            with self.engine.begin() as c:
                c.execute(text("UPDATE schedule_share SET expires_at=now() WHERE schedule_id=:s"), {"s":sid})
            self.assertEqual(leer(token).status_code, 404)
            token = self.client.post(path, headers=self.h).json()["token"]
            self.assertEqual(leer(token).status_code, 200)
            otro = "otra" + uuid.uuid4().hex[:10]
            anon.post(
                "/api/v1/auth/register", json={"usuario": otro, "nickname": "Otra", "password": "synthetic-password"}
            )
            h = {"X-CSRF-Token": anon.get("/api/v1/auth/session").json()["csrf"]}
            for metodo in (anon.delete, anon.post):
                self.assertEqual(metodo(path, headers=h).status_code, 404)
            self.assertEqual(self.client.delete(path, headers=self.h).status_code, 204)
            self.assertEqual(leer(token).status_code, 404)
            with self.engine.begin() as c:
                c.execute(text("DELETE FROM app_user WHERE username=:u"), {"u": otro})

    def test_actividad_sin_identificadores(self):
        self.assertEqual(self.client.get("/api/v1/admin/overview").status_code, 403)
        with self.engine.begin() as c:
            c.execute(
                text("INSERT INTO app_role(user_id,role) SELECT id,'admin' FROM app_user WHERE username=:u"),
                {"u": self.usuario},
            )
        r = self.client.get("/api/v1/admin/overview").json()["actividad"]
        self.assertGreaterEqual(r["sesiones_activas"], 1)
        self.assertNotIn(self.usuario, str(r))
        self.assertIn("generaciones", r)
