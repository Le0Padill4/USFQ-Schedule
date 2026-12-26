"""Escenarios de cupo sobre oferta sintética. La validación sigue siendo obligatoria."""
import os
import unittest
from copy import deepcopy

from integration_tests import test_u4_academic as academic
from persistence.catalog_import import import_catalog


@unittest.skipUnless(os.environ.get("USFQ_TEST_DATABASE_URL"), "PostgreSQL sintético")
class Simulaciones(unittest.TestCase):
    setUp = academic.AcademicHttpTest.setUp
    tearDown = academic.AcademicHttpTest.tearDown

    def test_solo_cupo_y_solo_con_consentimiento(self):
        materias = [dict(code=f"SYN 100{i}", name=f"Curso Sintético {i}", credits=3, sem=1, req="")
                    for i in range(1, 5)]
        m = deepcopy(self.m)
        m["careers"]["1CMP"]["courses"] = materias
        o = deepcopy(self.o)
        o["ofertas"] = [
            dict(codigo=x["code"], nombre=x["name"], creditos=3, cupos=20, inscritos=20 if i == 0 else 0,
                 docente="Docente Sintético 001", docentes=["Docente Sintético 001"],
                 horarios=[dict(dias="LMXJ"[i], inicio="08:00", fin="09:00")],
                 liga="", vinculos=[], restricciones={}, tipo="Teoría", nrc=str(i + 100))
            for i, x in enumerate(materias)
        ]
        import_catalog(self.engine, m, o, expected_offerings=4, expected_courses={"1CMP": 4})
        self.client.patch("/api/v1/me/profile", json={"carrera": "1CMP"}, headers=self.h).raise_for_status()
        ruta = "/api/v1/me/schedules"
        def guardar(datos):
            return self.client.post(ruta, json=datos, headers=self.h)
        base = dict(periodo=o["periodo"], nombre="Opción", nrcs=["100","101","102","103"], origen="manual")
        self.assertEqual(guardar(base).status_code, 422)
        caso = dict(base, simulacion=True)
        self.assertEqual(guardar(dict(caso,nrcs=["100","101","102","103","103"])).status_code, 422)
        self.assertEqual(guardar(dict(caso,nrcs=["100","101","102","999"])).status_code, 422)
        creado = guardar(caso)
        self.assertEqual(creado.status_code, 201, creado.text)
        self.assertTrue(creado.json()["simulacion"])
        uri = ruta + "/" + creado.json()["id"]
        self.assertFalse(self.client.get(uri).json()["detalle"]["valido"])
        self.assertTrue(self.client.get("/api/v1/me/export").json()["horarios"][0]["simulacion"])
        self.assertEqual(self.client.post(uri + "/share",headers=self.h).status_code, 409)
        self.assertEqual(self.client.delete(uri,headers=self.h).status_code, 204)
        self.assertEqual(self.client.get(ruta).json(), [])
