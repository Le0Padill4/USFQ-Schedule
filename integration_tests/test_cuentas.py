"""Cuentas completas contra PostgreSQL desechable: sesiones, exportación, recuperación y eliminación.

Cuentas sintéticas; cada prueba usa una IP de documentación distinta para no compartir límites.
"""
import os
import unittest
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from api.app import create_app

URL = os.environ.get('USFQ_TEST_DATABASE_URL')
ORIGIN = 'https://schedule.test'
SECRET = b'synthetic-test-secret-at-least-32bytes'
CLAVE = 'synthetic-password-123'


@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class CuentasTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        self.app = create_app(self.engine, ORIGIN, SECRET)
        self.usuario = 'cta' + uuid.uuid4().hex[:12]

    def tearDown(self):
        with self.engine.begin() as c:
            c.execute(text('DELETE FROM app_user WHERE username=:u'), {'u': self.usuario})
        self.engine.dispose()

    def cliente(self):
        ip = '198.51.100.' + str(1 + uuid.uuid4().int % 250)
        c = TestClient(self.app, base_url=ORIGIN, headers={'origin': ORIGIN}, client=(ip, 1234))
        self.addCleanup(c.close)
        return c

    def registrar(self):
        c = self.cliente()
        r = c.post('/api/v1/auth/register', json={'usuario': self.usuario, 'password': CLAVE, 'nickname': 'Cuenta'})
        self.assertEqual(r.status_code, 201, r.text)
        return c, {'X-CSRF-Token': c.get('/api/v1/auth/session').json()['csrf']}

    def entrar(self, password=CLAVE):
        c = self.cliente()
        r = c.post('/api/v1/auth/login', json={'usuario': self.usuario, 'password': password})
        return c, r

    def test_sesiones_listar_y_revocar(self):
        a, ha = self.registrar()
        b, r = self.entrar()
        self.assertEqual(r.status_code, 200)
        sesiones = a.get('/api/v1/me/sessions').json()['sesiones']
        self.assertEqual(len(sesiones), 2)
        self.assertEqual(sum(s['actual'] for s in sesiones), 1)
        self.assertTrue(all(len(s['id']) == 20 for s in sesiones))
        with self.engine.connect() as c:
            hashes = c.execute(text('SELECT token_hash FROM user_session s JOIN app_user u ON u.id=s.user_id '
                                    'WHERE u.username=:u'), {'u': self.usuario}).scalars().all()
        self.assertFalse({s['id'] for s in sesiones} & {h[:20] for h in hashes})  # no expone el hash
        otra = next(s['id'] for s in sesiones if not s['actual'])
        self.assertEqual(a.delete('/api/v1/me/sessions/' + otra).status_code, 403)  # sin CSRF
        self.assertEqual(a.delete('/api/v1/me/sessions/' + otra, headers=ha).status_code, 204)
        self.assertEqual(b.get('/api/v1/auth/session').status_code, 401)
        self.assertEqual(a.delete('/api/v1/me/sessions/' + otra, headers=ha).status_code, 404)
        c, _ = self.entrar()
        self.assertEqual(a.post('/api/v1/me/sessions/revoke-others', headers=ha).json(), {'cerradas': 1})
        self.assertEqual(c.get('/api/v1/auth/session').status_code, 401)
        self.assertEqual(a.get('/api/v1/auth/session').status_code, 200)

    def test_exportacion_sin_secretos(self):
        a, _ = self.registrar()
        r = a.get('/api/v1/me/export')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn('attachment', r.headers['content-disposition'])
        doc = r.json()
        self.assertEqual(doc['formato'], 'usfq-schedule-exportacion@1')
        self.assertEqual(doc['cuenta']['usuario'], self.usuario)
        self.assertEqual(doc['perfil']['nickname'], 'Cuenta')
        texto = r.text
        with self.engine.connect() as c:
            h = c.execute(text('SELECT password_hash FROM app_user WHERE username=:u'),
                          {'u': self.usuario}).scalar_one()
        self.assertNotIn(h, texto)
        self.assertNotIn('argon2', texto)
        self.assertNotIn(a.get('/api/v1/auth/session').json()['csrf'], texto)

    def test_eliminar_cuenta_exige_clave_y_confirmacion(self):
        a, ha = self.registrar()
        r = a.post('/api/v1/me/account/delete', headers=ha, json={'password': CLAVE, 'confirmacion': 'otro'})
        self.assertEqual(r.json()['error']['codigo'], 'CONFIRMATION_MISMATCH')
        r = a.post('/api/v1/me/account/delete', headers=ha,
                   json={'password': 'incorrecta', 'confirmacion': self.usuario})
        self.assertEqual(r.status_code, 401)
        r = a.post('/api/v1/me/account/delete', headers=ha, json={'password': CLAVE, 'confirmacion': self.usuario})
        self.assertEqual(r.status_code, 204, r.text)
        with self.engine.connect() as c:
            self.assertEqual(c.execute(text('SELECT count(*) FROM app_user WHERE username=:u'),
                                       {'u': self.usuario}).scalar_one(), 0)
        self.assertEqual(a.get('/api/v1/auth/session').status_code, 401)
        self.assertEqual(self.entrar()[1].status_code, 401)

    def test_recuperacion_con_codigos_verificados(self):
        a, ha = self.registrar()
        plataforma = self.app.state.funciones.plataforma()
        estado = a.get('/api/v1/me/recovery').json()
        self.assertEqual(estado['disponible'], plataforma)
        if not plataforma:  # base sin la 0007: la función se apaga sin romper nada
            r = a.post('/api/v1/me/recovery/codes', headers=ha, json={'password': CLAVE})
            self.assertEqual((r.status_code, r.json()['error']['codigo']), (503, 'FEATURE_NOT_READY'))
            return
        self.assertEqual(a.post('/api/v1/me/recovery/codes', headers=ha, json={'password': 'mal'}).status_code, 401)
        codigos = a.post('/api/v1/me/recovery/codes', headers=ha, json={'password': CLAVE}).json()['codigos']
        self.assertEqual(len(set(codigos)), 10)
        sin_verificar = self.cliente().post('/api/v1/auth/recover', json={
            'usuario': self.usuario, 'codigo': codigos[0], 'nueva': 'nueva-clave-sintetica'})
        self.assertEqual(sin_verificar.status_code, 401)  # el canal aún no está verificado
        self.assertEqual(a.post('/api/v1/me/recovery/confirm', headers=ha,
                                json={'codigo': 'AAAA-AAAA-AAAA'}).status_code, 422)
        r = a.post('/api/v1/me/recovery/confirm', headers=ha, json={'codigo': codigos[1].lower().replace('-', ' ')})
        self.assertEqual(r.json(), {'verificada': True})
        with self.engine.connect() as c:
            guardados = c.execute(text('SELECT k.code_hash FROM user_recovery_code k JOIN app_user u ON u.id=k.user_id '
                                       'WHERE u.username=:u'), {'u': self.usuario}).scalars().all()
        self.assertTrue(all(h.startswith('$argon2id$') and codigos[0] not in h for h in guardados))

        nuevo = self.cliente()
        r = nuevo.post('/api/v1/auth/recover', json={'usuario': self.usuario, 'codigo': codigos[2],
                                                     'nueva': 'nueva-clave-sintetica'})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['codigos_restantes'], 9)
        self.assertEqual(nuevo.get('/api/v1/auth/session').status_code, 200)
        self.assertEqual(a.get('/api/v1/auth/session').status_code, 401)  # se cerraron las demás sesiones
        reuso = self.cliente().post('/api/v1/auth/recover', json={'usuario': self.usuario, 'codigo': codigos[2],
                                                                  'nueva': 'otra-clave-sintetica'})
        self.assertEqual(reuso.status_code, 401)  # un solo uso
        self.assertEqual(self.entrar(CLAVE)[1].status_code, 401)
        self.assertEqual(self.entrar('nueva-clave-sintetica')[1].status_code, 200)


if __name__ == '__main__':
    unittest.main()
