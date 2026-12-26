"""FastAPI con el rol de mínimo privilegio `usfq_api` (persistence/sql/rol_api.sql).

El dueño del esquema migra e importa; la API, conectada como `usfq_api`, solo lee el catálogo y
escribe las tablas de usuario. Datos y credenciales desechables.
"""
import json
import os
import secrets
import shutil
import subprocess
import unittest
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from api.app import create_app
from persistence.catalog_import import import_catalog

URL = os.environ.get('USFQ_TEST_DATABASE_URL')
ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / 'fixtures'
ORIGIN = 'https://schedule.test'
FORBIDDEN = [
    'CREATE TABLE rol_api_intruso(id int)',
    'INSERT INTO career DEFAULT VALUES',
    'DELETE FROM catalog_snapshot',
    'UPDATE offering SET nrc = nrc',
    'TRUNCATE app_user',
    'DROP TABLE saved_schedule',
    'UPDATE alembic_version SET version_num = version_num',
    'SELECT count(*) FROM import_run',
    'SELECT count(*) FROM import_failure',
    'CREATE ROLE rol_api_intruso',
    # 0007: nadie se vuelve administrador desde la API y la auditoría no se altera.
    "INSERT INTO app_role(user_id, role) SELECT id, 'admin' FROM app_user LIMIT 1",
    'UPDATE admin_audit SET action = action',
    'DELETE FROM admin_audit',
    'DELETE FROM feedback_report',
    "UPDATE catalog_snapshot SET status = 'retired'",
]


@unittest.skipUnless(URL and shutil.which('psql'), 'USFQ_TEST_DATABASE_URL y psql requeridos')
class RolApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = secrets.token_urlsafe(24)
        admin = make_url(URL)
        libpq = admin.set(drivername='postgresql').render_as_string(hide_password=False)
        subprocess.run(['psql', libpq, '-q', '-v', 'ON_ERROR_STOP=1', '-v', f'clave={cls.password}',
                        '-f', str(ROOT / 'persistence/sql/rol_api.sql')],
                       check=True, capture_output=True, text=True)
        cls.admin = create_engine(URL)
        cls.api = create_engine(admin.set(username='usfq_api', password=cls.password))

    @classmethod
    def tearDownClass(cls):
        cls.api.dispose()
        cls.admin.dispose()

    def test_role_attributes(self):
        with self.admin.connect() as c:
            row = c.execute(text('SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls '
                                 "FROM pg_roles WHERE rolname='usfq_api'")).one()
        self.assertEqual(tuple(row), (False, False, False, False, False))

    def test_api_flow_works_with_least_privilege(self):
        malla = json.loads((FIXTURES / 'mallas.json').read_text())
        oferta = json.loads((FIXTURES / 'oferta.json').read_text())
        term = 'ROL-' + uuid.uuid4().hex
        oferta['periodo'] = term
        # Cuatro materias de 3 créditos en días distintos: un horario válido de 12 créditos.
        courses = [{'code': f'SYN 100{i}', 'name': f'Curso Sintético {i}', 'credits': 3, 'sem': 1, 'req': ''}
                   for i in range(1, 5)]
        malla['careers']['1CMP']['courses'] = courses
        oferta['ofertas'] = [{'codigo': c['code'], 'nombre': c['name'], 'creditos': 3, 'cupos': 20, 'inscritos': 0,
                              'docente': f'Docente Sintético {i:03d}', 'docentes': [f'Docente Sintético {i:03d}'],
                              'horarios': [{'dias': 'LMXJ'[i - 1], 'inicio': '08:00', 'fin': '09:00'}], 'liga': '',
                              'vinculos': [], 'restricciones': {}, 'tipo': 'Teoría', 'nrc': f'{i:03d}'}
                             for i, c in enumerate(courses, start=1)]
        import_catalog(self.admin, malla, oferta, expected_offerings=4, expected_courses={'1CMP': 4})
        app = create_app(self.api, ORIGIN, b'synthetic-test-secret-at-least-32bytes', academic_term=term)
        with TestClient(app, base_url=ORIGIN, headers={'origin': ORIGIN}) as client:
            self.assertEqual(client.get('/ready').status_code, 200)
            self.assertEqual(client.get('/api/v1/careers').status_code, 200)
            name = 'rol' + uuid.uuid4().hex[:12]
            r = client.post('/api/v1/auth/register',
                            json={'usuario': name, 'password': 'synthetic-password', 'nickname': 'Rol'})
            self.assertEqual(r.status_code, 201, r.text)
            h = {'X-CSRF-Token': client.get('/api/v1/auth/session').json()['csrf']}
            for method, url, body in (('patch', '/api/v1/me/profile', {'carrera': '1CMP'}),
                                      ('put', '/api/v1/me/passed-courses', {'aprobadas': [],
                                                                            'equivalencias': {}}),
                                      ('put', '/api/v1/me/preferences', {'free_day': 4})):
                r = getattr(client, method)(url, json=body, headers=h)
                self.assertEqual(r.status_code, 200, f'{url}: {r.text}')
            agenda = '/api/v1/me/semesters/' + term
            documento = client.get(agenda).json()
            self.assertEqual(documento['revision'], 0)
            for revision in (1, 2):
                respuesta = client.put(agenda, headers=h, json=documento)
                self.assertEqual(respuesta.status_code, 200, respuesta.text)
                documento = respuesta.json()
                self.assertEqual(documento['revision'], revision)
            self.assertEqual(client.get('/api/v1/me/export').json()['semestres'][term], documento)
            r = client.post('/api/v1/me/schedules', headers=h,
                            json={'nombre': 'Rol', 'periodo': term, 'nrcs': ['001', '002', '003', '004'],
                                  'origen': 'manual'})
            self.assertEqual(r.status_code, 201, r.text)
            self.assertEqual(client.delete(f"/api/v1/me/schedules/{r.json()['id']}", headers=h).status_code, 204)
            self.assertEqual(client.post('/api/v1/assistant/messages', headers=h,
                                         json={'mensaje': '¿Qué materias puedo tomar?'}).status_code, 200)
            self.assertEqual(client.post('/api/v1/auth/logout', headers=h).status_code, 204)

    def test_role_cannot_change_schema_catalog_or_imports(self):
        for sql in FORBIDDEN:
            with self.subTest(sql=sql), self.assertRaises(DBAPIError) as caught:
                with self.api.begin() as c:
                    c.execute(text(sql))
            self.assertEqual(getattr(caught.exception.orig, 'sqlstate', None), '42501')  # insufficient_privilege


if __name__ == '__main__':
    unittest.main()
