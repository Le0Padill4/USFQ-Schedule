"""Bloque 1 contra PostgreSQL desechable: preview de solo lectura, RLS, roles, caché y consultas.

Datos y credenciales sintéticos. Requiere USFQ_TEST_DATABASE_URL (dueño del esquema); las pruebas de
roles requieren además psql, igual que test_rol_api.
"""
import importlib.util
import json
import os
import secrets
import shutil
import subprocess
import unittest
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from api.app import create_app
from api.entorno import Entorno, motor
from persistence import repository
from persistence.catalog_import import import_catalog

URL = os.environ.get('USFQ_TEST_DATABASE_URL')
ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / 'fixtures'
ORIGIN = 'https://schedule.test'
SECRET = b'synthetic-test-secret-at-least-32bytes'
CRON = 'synthetic-cron-secret-' + 'x' * 20


def catalogo(engine):
    m = json.loads((FIXTURES / 'mallas.json').read_text(encoding='utf-8'))
    o = json.loads((FIXTURES / 'oferta.json').read_text(encoding='utf-8'))
    return import_catalog(engine, m, o, expected_offerings=2, expected_courses={'1CMP': 2})


def cliente(engine, **kw):
    ip = '198.51.100.' + str(1 + uuid.uuid4().int % 200)
    return TestClient(create_app(engine, ORIGIN, SECRET, **kw), base_url=ORIGIN, headers={'origin': ORIGIN},
                      client=(ip, 1234))


def migracion_0005():
    ruta = ROOT / 'persistence/migrations/versions/0005_rls_supabase.py'
    spec = importlib.util.spec_from_file_location('m0005', ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def psql(admin_url, script, **variables):
    libpq = make_url(admin_url).set(drivername='postgresql').render_as_string(hide_password=False)
    args = ['psql', libpq, '-q', '-v', 'ON_ERROR_STOP=1']
    for k, v in variables.items():
        args += ['-v', f'{k}={v}']
    subprocess.run(args + ['-f', str(ROOT / script)], check=True, capture_output=True, text=True)


class MotorTest(unittest.TestCase):
    """Sin base de datos: solo la configuración del engine (no abre conexiones)."""

    def test_motor_de_solo_lectura_inicia_transacciones_read_only(self):
        prod = 'postgresql+psycopg://usfq_api:x@prod.example:6543/postgres'
        lectura = motor(Entorno('preview', prod, True, True))
        escritura = motor(Entorno('production', prod, False, True))
        self.assertEqual(len(lectura.dispatch.begin), 1)
        self.assertEqual(len(escritura.dispatch.begin), 0)
        self.assertEqual(type(lectura.pool).__name__, 'NullPool')
        lectura.dispose()
        escritura.dispose()


@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class ObservabilidadYSeguridadHttpTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        catalogo(self.engine)
        self.client = cliente(self.engine, cron_secret=CRON, environment='test')

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def test_encabezados_id_de_solicitud_y_ready(self):
        r = self.client.get('/ready')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['entorno'], 'test')
        self.assertIn('snapshot', r.json())
        for clave in ('Content-Security-Policy', 'X-Content-Type-Options', 'X-Frame-Options', 'X-Request-ID'):
            self.assertIn(clave, r.headers)
        self.assertNotIn('X-Error-Code', self.client.get('/api/v1/me/profile').headers)
        propio = self.client.get('/health', headers={'x-request-id': 'prueba-correlacion-01'})
        self.assertEqual(propio.headers['X-Request-ID'], 'prueba-correlacion-01')

    def test_purga_protegida_por_secreto(self):
        self.assertEqual(self.client.get('/api/v1/internal/maintenance/purge').status_code, 404)
        malo = self.client.get('/api/v1/internal/maintenance/purge', headers={'Authorization': 'Bearer otro'})
        self.assertEqual(malo.status_code, 404)
        bueno = self.client.get('/api/v1/internal/maintenance/purge', headers={'Authorization': 'Bearer ' + CRON})
        self.assertEqual(bueno.status_code, 200, bueno.text)
        self.assertEqual(set(bueno.json()), {'sesiones', 'intentos'})

    def test_purga_sin_secreto_configurado_no_existe(self):
        with cliente(self.engine) as sin_secreto:
            r = sin_secreto.get('/api/v1/internal/maintenance/purge', headers={'Authorization': 'Bearer '})
            self.assertEqual(r.status_code, 404)


@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class PreviewSoloLecturaTest(unittest.TestCase):
    def setUp(self):
        admin = create_engine(URL)
        catalogo(admin)
        admin.dispose()
        self.engine = motor(Entorno('preview', URL, True, False))
        self.client = cliente(self.engine, environment='preview', read_only=True)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def test_lee_el_catalogo_pero_no_escribe_usuarios(self):
        self.assertEqual(self.client.get('/api/v1/careers').status_code, 200)
        r = self.client.post('/api/v1/auth/register', json={
            'usuario': 'pre' + uuid.uuid4().hex[:10], 'password': 'synthetic-password-123', 'nickname': 'Preview'})
        self.assertEqual(r.status_code, 503, r.text)
        self.assertEqual(r.json()['error']['codigo'], 'PREVIEW_READ_ONLY')
        with self.engine.connect() as c:
            with self.assertRaises(DBAPIError):
                c.execute(text("INSERT INTO login_attempt(scope_hash) VALUES ('x')"))

    def test_gaston_sin_sesion_funciona_con_limite_en_memoria(self):
        r = self.client.post('/api/v1/assistant/messages', json={'mensaje': 'hola'})
        self.assertEqual(r.status_code, 200, r.text)


@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class CacheYConsultasTest(unittest.TestCase):
    def setUp(self):
        repository.limpiar_cache()
        self.engine = create_engine(URL)
        catalogo(self.engine)
        self.sentencias = []
        event.listen(self.engine, 'before_cursor_execute', self._contar)
        self.client = cliente(self.engine)

    def _contar(self, conn, cursor, statement, *args):
        self.sentencias.append(statement)

    def tearDown(self):
        self.client.close()
        event.remove(self.engine, 'before_cursor_execute', self._contar)
        self.engine.dispose()

    def test_el_catalogo_se_construye_una_sola_vez_por_snapshot(self):
        for _ in range(3):
            self.assertEqual(self.client.get('/api/v1/careers').status_code, 200)
        cargas = [s for s in self.sentencias if 'c.raw AS mallas' in s]
        self.assertEqual(len(cargas), 1)

    def test_listar_horarios_usa_una_consulta(self):
        usuario = {'usuario': 'n1' + uuid.uuid4().hex[:10], 'password': 'synthetic-password-123', 'nickname': 'Lista'}
        self.assertEqual(self.client.post('/api/v1/auth/register', json=usuario).status_code, 201)
        hdr = {'X-CSRF-Token': self.client.get('/api/v1/auth/session').json()['csrf']}
        perfil = self.client.patch('/api/v1/me/profile', headers=hdr, json={'carrera': '1CMP'})
        self.assertEqual(perfil.status_code, 200, perfil.text)
        self.sentencias.clear()
        r = self.client.get('/api/v1/me/schedules')
        self.assertEqual(r.status_code, 200, r.text)
        consultas = [s for s in self.sentencias if 'saved_schedule' in s]
        self.assertEqual(len(consultas), 1, consultas)


@unittest.skipUnless(URL and shutil.which('psql'), 'USFQ_TEST_DATABASE_URL y psql requeridos')
class RlsYRolesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admin = create_engine(URL)
        with cls.admin.begin() as c:
            for rol in ('anon', 'authenticated'):
                c.execute(text(f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{rol}') "
                               f"THEN CREATE ROLE {rol} NOLOGIN; END IF; END $$"))
                c.execute(text(f'GRANT USAGE ON SCHEMA public TO {rol}'))
                c.execute(text(f'GRANT SELECT ON app_user, user_session TO {rol}'))  # como los defaults de Supabase
            c.execute(text(migracion_0005().ENDURECER))

    @classmethod
    def tearDownClass(cls):
        with cls.admin.begin() as c:
            for rol in ('anon', 'authenticated'):
                c.execute(text(f'DROP OWNED BY {rol}'))
                c.execute(text(f'DROP ROLE IF EXISTS {rol}'))
        cls.admin.dispose()

    def test_todas_las_tablas_tienen_rls_y_politica(self):
        with self.admin.connect() as c:
            sin = c.execute(text("SELECT relname FROM pg_class WHERE relnamespace='public'::regnamespace "
                                 "AND relkind='r' AND NOT relrowsecurity")).scalars().all()
            self.assertEqual(sin, [])
            politicas = c.execute(text("SELECT count(DISTINCT tablename) FROM pg_policies "
                                       "WHERE policyname='usfq_roles_de_aplicacion'")).scalar_one()
            tablas = c.execute(text("SELECT count(*) FROM pg_tables WHERE schemaname='public'")).scalar_one()
            self.assertEqual(politicas, tablas)

    def test_roles_de_la_data_api_no_leen_usuarios(self):
        with self.admin.begin() as c:
            c.execute(text("INSERT INTO app_user(id,username,password_hash) VALUES (:id,:u,'x')"),
                      {'id': uuid.uuid4(), 'u': 'rls' + uuid.uuid4().hex[:10]})
        with self.admin.connect() as c:
            c.execute(text('SET ROLE anon'))
            with self.assertRaises(DBAPIError):  # sin privilegios tras la revocación
                c.execute(text('SELECT count(*) FROM app_user')).scalar_one()
            c.rollback()
        with self.admin.begin() as c:  # alguien vuelve a conceder por error: la política sigue negando filas
            c.execute(text('GRANT SELECT ON app_user TO authenticated'))
        with self.admin.connect() as c:
            c.execute(text('SET ROLE authenticated'))
            self.assertEqual(c.execute(text('SELECT count(*) FROM app_user')).scalar_one(), 0)
            c.rollback()

    def test_importador_escribe_catalogo_pero_no_usuarios(self):
        clave = secrets.token_urlsafe(24)
        psql(URL, 'persistence/sql/rol_importador.sql', clave=clave)
        importador = create_engine(make_url(URL).set(username='usfq_importador', password=clave))
        try:
            self.assertIsInstance(catalogo(importador), int)
            with importador.connect() as c:
                c.execute(text('SELECT DISTINCT career_code FROM user_profile'))  # solo esa columna
                for sql in ('SELECT count(*) FROM app_user', 'SELECT count(*) FROM user_session',
                            'SELECT user_id FROM user_profile', 'SELECT * FROM user_passed_course',
                            'CREATE TABLE intruso(id int)', 'TRUNCATE offering'):
                    with self.assertRaises(DBAPIError, msg=sql):
                        c.execute(text(sql))
                    c.rollback()
        finally:
            importador.dispose()


if __name__ == '__main__':
    unittest.main()
