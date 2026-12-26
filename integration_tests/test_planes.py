"""«Mi plan de carrera» contra PostgreSQL: proyección con el progreso de la sesión y escenarios guardados."""
import json
import os
import unittest
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.app import create_app
from persistence.catalog_import import import_catalog

URL = os.environ.get('USFQ_TEST_DATABASE_URL')
ORIGIN = 'https://schedule.test'
FIXTURES = Path(__file__).parent / 'fixtures'


@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class PlanesTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        self.term = 'PLN-T' + uuid.uuid4().hex[:10]
        malla = json.loads((FIXTURES / 'mallas.json').read_text())
        oferta = json.loads((FIXTURES / 'oferta.json').read_text())
        oferta['periodo'] = self.term
        import_catalog(self.engine, malla, oferta, expected_offerings=2, expected_courses={'1CMP': 2})
        self.app = create_app(self.engine, ORIGIN, b'synthetic-test-secret-at-least-32bytes', academic_term=self.term)
        self.client = TestClient(self.app, base_url=ORIGIN, headers={'origin': ORIGIN},
                                 client=('203.0.113.' + str(1 + uuid.uuid4().int % 250), 1234))
        self.usuario = 'pln' + uuid.uuid4().hex[:12]
        r = self.client.post('/api/v1/auth/register',
                             json={'usuario': self.usuario, 'password': 'synthetic-password', 'nickname': 'Plan'})
        self.assertEqual(r.status_code, 201, r.text)
        self.h = {'X-CSRF-Token': self.client.get('/api/v1/auth/session').json()['csrf']}

    def tearDown(self):
        self.client.close()
        with self.engine.begin() as c:
            c.execute(text('DELETE FROM app_user WHERE username=:u'), {'u': self.usuario})
        self.engine.dispose()

    def test_proyeccion_y_escenarios(self):
        r = self.client.post('/api/v1/me/plan/projection', headers=self.h, json={})
        self.assertEqual(r.json()['error']['codigo'], 'NO_CAREER')
        self.assertEqual(self.client.patch('/api/v1/me/profile', headers=self.h, json={'carrera': '1CMP'}).status_code,
                         200)
        self.assertEqual(self.client.post('/api/v1/me/plan/projection', json={}).status_code, 403)  # CSRF
        r = self.client.post('/api/v1/me/plan/projection', headers=self.h, json={'creditos_max': 12})
        self.assertEqual(r.status_code, 200, r.text)
        plan = r.json()
        self.assertIn('orientativa', plan['aviso'])
        self.assertEqual(plan['creditos']['planificados'] + sum(x['creditos'] for x in plan['sin_ubicar']),
                         plan['creditos']['pendientes'])
        malo = self.client.post('/api/v1/me/plan/projection', headers=self.h, json={'fijadas': {'XXX 9999': 1}})
        self.assertEqual(malo.json()['error']['codigo'], 'INVALID_PLAN')
        self.assertEqual(self.client.post('/api/v1/me/plan/projection', headers=self.h,
                                          json={'creditos_max': 99}).status_code, 422)

        listado = self.client.get('/api/v1/me/plans').json()
        if not self.app.state.funciones.plataforma():
            self.assertEqual(listado, {'disponible': False, 'planes': []})
            r = self.client.post('/api/v1/me/plans', headers=self.h, json={'nombre': 'A'})
            self.assertEqual(r.json()['error']['codigo'], 'FEATURE_NOT_READY')
            return
        r = self.client.post('/api/v1/me/plans', headers=self.h,
                             json={'nombre': 'Ritmo normal', 'parametros': {'creditos_max': 15}, 'notas': 'base'})
        self.assertEqual(r.status_code, 201, r.text)
        pid = r.json()['id']
        r = self.client.put(f'/api/v1/me/plans/{pid}', headers=self.h,
                            json={'nombre': 'Ritmo ligero', 'parametros': {'creditos_max': 12, 'cargas': {'2': 9}}})
        self.assertEqual(r.json()['parametros']['cargas'], {'2': 9})
        planes = self.client.get('/api/v1/me/plans').json()['planes']
        self.assertEqual([p['nombre'] for p in planes], ['Ritmo ligero'])
        otro = TestClient(self.app, base_url=ORIGIN, headers={'origin': ORIGIN})
        try:  # aislamiento: otra cuenta no ve ni borra el plan
            nombre = 'plo' + uuid.uuid4().hex[:12]
            otro.post('/api/v1/auth/register', json={'usuario': nombre, 'password': 'synthetic-password',
                                                     'nickname': 'Otro'})
            ho = {'X-CSRF-Token': otro.get('/api/v1/auth/session').json()['csrf']}
            self.assertEqual(otro.delete(f'/api/v1/me/plans/{pid}', headers=ho).status_code, 404)
            with self.engine.begin() as c:
                c.execute(text('DELETE FROM app_user WHERE username=:u'), {'u': nombre})
        finally:
            otro.close()
        for i in range(9):
            self.client.post('/api/v1/me/plans', headers=self.h, json={'nombre': f'P{i}'})
        self.assertEqual(self.client.post('/api/v1/me/plans', headers=self.h, json={'nombre': 'Once'}).status_code, 409)
        self.assertEqual(self.client.delete(f'/api/v1/me/plans/{pid}', headers=self.h).status_code, 204)


if __name__ == '__main__':
    unittest.main()
