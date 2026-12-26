"""Panel de administración por HTTP: autorización real, reportes, métricas agregadas, validación en seco,
restauración auditada de un snapshot anterior. Datos y cuentas desechables."""
import os
import unittest
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.app import create_app
from integration_tests.test_mallas_multicarrera import catalogo_autorizado
from persistence.catalog_import import import_catalog

URL = os.environ.get('USFQ_TEST_DATABASE_URL')
ORIGIN = 'https://schedule.test'


@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class FuentesDeCatalogoTest(unittest.TestCase):
    def test_importador_y_repositorio_comparten_fuentes(self):
        from persistence import catalog_import, repository
        self.assertEqual(catalog_import.CATALOG_SOURCES, repository.CATALOG_SOURCES)


class AdminTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        self.term = 'ADM-T' + uuid.uuid4().hex[:10]
        self.malla, self.oferta = catalogo_autorizado(self.term)
        opciones = dict(expected_offerings=2, teacher_names='authorized', catalog_source='authorized',
                        expected_courses={'1CMP': 2, '1MAC': 2})
        self.primero = import_catalog(self.engine, self.malla, self.oferta, **opciones)
        otra = dict(self.oferta, ofertas=[dict(o, cupos=(o.get('cupos') or 0) + 1) for o in self.oferta['ofertas']])
        self.segundo = import_catalog(self.engine, self.malla, otra, **opciones)
        self.app = create_app(self.engine, ORIGIN, b'synthetic-test-secret-at-least-32bytes',
                              catalog_source='authorized', academic_term=self.term)
        self.nombres = []

    def tearDown(self):
        with self.engine.begin() as c:
            for n in self.nombres:
                c.execute(text('DELETE FROM app_user WHERE username=:u'), {'u': n})
        self.engine.dispose()

    def cliente(self, admin=False):
        ip = '198.51.100.' + str(1 + uuid.uuid4().int % 250)
        c = TestClient(self.app, base_url=ORIGIN, headers={'origin': ORIGIN}, client=(ip, 1234))
        self.addCleanup(c.close)
        nombre = 'adm' + uuid.uuid4().hex[:12]
        self.nombres.append(nombre)
        r = c.post('/api/v1/auth/register',
                   json={'usuario': nombre, 'password': 'synthetic-password', 'nickname': 'Adm'})
        self.assertEqual(r.status_code, 201, r.text)
        c.headers['X-CSRF-Token'] = c.get('/api/v1/auth/session').json()['csrf']
        c.patch('/api/v1/me/profile', json={'carrera': '1CMP'})
        if admin:
            with self.engine.begin() as cx:
                cx.execute(text("INSERT INTO app_role(user_id, role) "
                                "SELECT id, 'admin' FROM app_user WHERE username=:u"), {'u': nombre})
        return c

    def test_panel(self):
        estudiante = self.cliente()
        if not self.app.state.funciones.plataforma():
            self.assertEqual(estudiante.get('/api/v1/admin/overview').json()['error']['codigo'], 'FEATURE_NOT_READY')
            return
        admin = self.cliente(admin=True)
        # Autorización en el backend, no solo en la interfaz.
        self.assertEqual(estudiante.get('/api/v1/admin/status').json(), {'admin': False, 'disponible': True})
        for metodo, ruta in (('get', '/api/v1/admin/overview'), ('get', '/api/v1/admin/reports'),
                             ('get', '/api/v1/admin/audit'),
                             ('post', f'/api/v1/admin/snapshots/{self.primero}/publish')):
            with self.subTest(ruta=ruta):
                self.assertEqual(getattr(estudiante, metodo)(ruta).status_code, 403)
        sin_sesion = TestClient(self.app, base_url=ORIGIN, headers={'origin': ORIGIN})
        self.assertEqual(sin_sesion.get('/api/v1/admin/overview').status_code, 401)
        sin_sesion.close()
        self.assertEqual(admin.get('/api/v1/admin/status').json()['admin'], True)

        # Reportes: el estudiante crea y ve el suyo; el administrador lo ve sin usuario y cambia su estado.
        r = estudiante.post('/api/v1/me/reports', json={'tipo': 'requisito', 'mensaje': 'El requisito no coincide',
                                                        'carrera': '1CMP', 'materia': 'CMP 1001'})
        self.assertEqual(r.status_code, 201, r.text)
        rid = r.json()['id']
        self.assertEqual(estudiante.get('/api/v1/me/reports').json()['reportes'][0]['id'], rid)
        listado = admin.get('/api/v1/admin/reports?estado=abierto').json()['reportes']
        mio = next(x for x in listado if x['id'] == rid)
        self.assertFalse({'usuario', 'user_id', 'username'} & set(mio))
        r = admin.patch(f'/api/v1/admin/reports/{rid}', json={'estado': 'resuelto', 'nota': 'Corregido'})
        self.assertEqual(r.json()['estado'], 'resuelto')
        self.assertEqual(estudiante.get('/api/v1/me/reports').json()['reportes'][0]['nota'], 'Corregido')
        self.assertEqual(admin.patch(f'/api/v1/admin/reports/{rid}', json={'estado': 'x'}).status_code, 422)

        # Métricas agregadas con k-anonimato.
        o = admin.get('/api/v1/admin/overview').json()
        self.assertTrue(all(x['estudiantes'] >= o['metricas']['k_anonimato'] or x['carrera'] == 'otras'
                            for x in o['metricas']['por_carrera']))
        self.assertIn(self.term, [p['id'] for p in o['periodos']])
        self.assertIn('cron_secret', o['configuracion'])
        estados = {s['id']: s['estado'] for s in o['snapshots']}
        self.assertEqual((estados[self.primero], estados[self.segundo]), ('retired', 'published'))

        # Validación en seco: no escribe nada.
        antes = admin.get('/api/v1/admin/overview').json()['snapshots']
        v = admin.post('/api/v1/admin/imports/validate', json={'mallas': self.malla, 'oferta': self.oferta}).json()
        self.assertTrue(v['valido'], v)
        self.assertEqual(v['resumen']['carreras'], 2)
        roto = dict(self.oferta, ofertas=[dict(self.oferta['ofertas'][0], nrc='')])
        self.assertFalse(admin.post('/api/v1/admin/imports/validate',
                                    json={'mallas': self.malla, 'oferta': roto}).json()['valido'])
        self.assertEqual(admin.get('/api/v1/admin/overview').json()['snapshots'], antes)

        # Restaurar la versión anterior, auditado; publicar lo ya publicado es idempotente.
        r = admin.post(f'/api/v1/admin/snapshots/{self.primero}/publish')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['anterior'], self.segundo)
        self.assertEqual(self.app.state.funciones.plataforma(), True)
        eventos = admin.get('/api/v1/admin/audit').json()['eventos']
        acciones = [(e['accion'], e['objetivo']) for e in eventos[:5]]
        self.assertTrue(any(a == 'reporte_estado' for a, _ in acciones), acciones)
        self.assertTrue(any(str(self.primero) in (t or '') for _, t in acciones), acciones)
        self.assertEqual(admin.post('/api/v1/admin/snapshots/999999999/publish').status_code, 409)


if __name__ == '__main__':
    unittest.main()
