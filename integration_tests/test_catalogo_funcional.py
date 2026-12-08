"""Regression coverage for functional publication using only disposable data."""
import json
import os
from pathlib import Path
import unittest
import uuid
from copy import deepcopy

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.app import create_app
from persistence.catalog_import import InvalidCatalog, import_catalog
from persistence.repository import CatalogRepository

URL = os.environ.get('USFQ_TEST_DATABASE_URL')
FIXTURES = Path(__file__).parent / 'fixtures'
ORIGIN = 'https://schedule.test'


@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class CatalogoFuncionalTest(unittest.TestCase):
    def test_publication_preserves_users_progress_and_history(self):
        engine = create_engine(URL)
        self.addCleanup(engine.dispose)
        malla = json.loads((FIXTURES / 'mallas.json').read_text())
        oferta = json.loads((FIXTURES / 'oferta.json').read_text())
        term = 'TEST-' + uuid.uuid4().hex
        oferta['periodo'] = term
        old_id = import_catalog(engine, malla, oferta, expected_offerings=2, expected_courses={'1CMP': 2})
        secret = b'synthetic-test-secret-at-least-32bytes'
        client_args = dict(base_url=ORIGIN, headers={'origin': ORIGIN})
        with TestClient(create_app(engine, ORIGIN, secret, academic_term=term), **client_args) as test_client:
            name = 'test' + uuid.uuid4().hex[:12]
            account = {'usuario': name, 'password': 'synthetic-password', 'nickname': 'Test'}
            self.assertEqual(test_client.post('/api/v1/auth/register', json=account).status_code, 201)
            headers = {'X-CSRF-Token': test_client.get('/api/v1/auth/session').json()['csrf']}
            self.assertEqual(test_client.patch('/api/v1/me/profile', headers=headers, json={'carrera': '1CMP'}).status_code, 200)
            self.assertEqual(test_client.put('/api/v1/me/passed-courses', headers=headers,
                                            json={'aprobadas': ['SYN 1001', 'SYN 1002'], 'equivalencias': {}}).status_code, 200)
            self.assertEqual(test_client.put('/api/v1/me/preferences', headers=headers,
                                            json={'free_day': 4, 'profesores_preferidos': ['Docente Sintético 001']}).status_code, 200)
            historical_id = uuid.uuid4()
            with engine.begin() as connection:
                user = connection.execute(text('SELECT id FROM app_user WHERE username=:name'), {'name': name}).scalar_one()
                connection.execute(text("INSERT INTO saved_schedule(id,user_id,snapshot_id,name,origin) "
                                        "VALUES (:id,:user,:snap,'Prueba','manual')"),
                                   {'id': historical_id, 'user': user, 'snap': old_id})
                connection.execute(text("INSERT INTO saved_schedule_offering(schedule_id,snapshot_id,nrc) "
                                        "VALUES (:id,:snap,'001')"), {'id': historical_id, 'snap': old_id})

            app = create_app(engine, ORIGIN, secret, catalog_source='authorized', academic_term=term)
            with TestClient(app, **client_args, cookies=test_client.cookies) as functional:
                for url in ('/ready', '/api/v1/careers', '/api/v1/offerings'):
                    self.assertEqual(functional.get(url).status_code, 503)
                replacement = deepcopy(malla)
                replacement.update(source='https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/Malla',
                                   retrieved='2026-12-01')
                replacement['careers']['1CMP']['courses'] = replacement['careers']['1CMP']['courses'][:1]
                second = deepcopy(replacement['careers']['1CMP'])
                second['career'] = '1MAC'
                replacement['careers']['1MAC'] = second
                official = deepcopy(oferta)
                official['fuente'] = 'https://catalogodecursos.usfq.edu.ec'
                for row in official['ofertas']:
                    row.update(docente='Persona de Prueba', docentes=['Persona de Prueba'])
                counts = {'1CMP': 1, '1MAC': 1}
                options = dict(expected_offerings=2, expected_courses=counts, teacher_names='authorized',
                               catalog_source='authorized')
                new_id = import_catalog(engine, replacement, official, **options)
                self.assertEqual(import_catalog(engine, replacement, official, **options), new_id)
                self.assertNotEqual(new_id, old_id)
                with self.assertRaises(InvalidCatalog):
                    import_catalog(engine, malla, oferta, expected_offerings=2, expected_courses={'1CMP': 2})
                self.assertEqual(CatalogRepository(engine).published_snapshot(term)['id'], new_id)
                self.assertEqual(functional.get('/ready').status_code, 200)
                progress = functional.get('/api/v1/me/passed-courses').json()
                self.assertEqual(progress['aprobadas'], ['SYN 1001'])
                self.assertEqual(progress['historial']['aprobadas'], ['SYN 1002'])
                self.assertEqual(functional.get('/api/v1/me/eligibility').status_code, 200)
                prefs=functional.get('/api/v1/me/preferences').json()
                self.assertEqual(prefs['free_day'], 4)
                self.assertEqual(prefs['profesores_preferidos'], [])
                self.assertEqual(functional.put('/api/v1/me/preferences', json=prefs, headers=headers).status_code, 200)
                self.assertEqual(test_client.get('/api/v1/me/preferences').json()['profesores_preferidos'],
                                 ['Docente Sintético 001'])
                item = functional.get(f'/api/v1/me/schedules/{historical_id}').json()
                self.assertTrue(item['historico'])
                self.assertEqual(item['nrcs'], ['001'])
                self.assertIsNone(item['detalle'])
                updated = functional.put('/api/v1/me/passed-courses', headers=headers,
                                         json={'aprobadas': ['SYN 1001'], 'equivalencias': {}})
                self.assertEqual(updated.status_code, 200, updated.text)
                self.assertEqual(functional.get('/api/v1/me/passed-courses').json(), progress)
