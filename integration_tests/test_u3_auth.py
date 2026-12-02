"""U3 HTTP integration against disposable PostgreSQL."""
import os
import unittest
import uuid
from sqlalchemy import create_engine, text
from fastapi.testclient import TestClient
from api.app import create_app

URL=os.environ.get('USFQ_TEST_DATABASE_URL')
@unittest.skipUnless(URL,'USFQ_TEST_DATABASE_URL required')
class AuthTest(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine(URL)
        self.client=TestClient(create_app(self.engine, 'https://schedule.test', b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'})
        self.username='syn'+uuid.uuid4().hex[:12]
    def tearDown(self):
        self.client.close(); self.engine.dispose()
    def test_session_logout_csrf_password_hash(self):
        body={'usuario':self.username,'password':'synthetic-password-123','nickname':'Sintético'}
        r=self.client.post('/api/v1/auth/register',json=body); self.assertEqual(r.status_code,201,r.text)
        self.assertIn('HttpOnly',r.headers['set-cookie']); self.assertIn('Secure',r.headers['set-cookie']); self.assertIn('SameSite=lax',r.headers['set-cookie'])
        session=self.client.get('/api/v1/auth/session'); self.assertEqual(session.status_code,200)
        csrf=session.json()['csrf']
        self.assertEqual(self.client.patch('/api/v1/me/profile',json={'nickname':'Otro'}).status_code,403)
        r=self.client.patch('/api/v1/me/profile',json={'nickname':'Otro'},headers={'X-CSRF-Token':csrf}); self.assertEqual(r.status_code,200,r.text)
        with self.engine.connect() as c:
            h=c.execute(text('SELECT password_hash FROM app_user WHERE username=:u'),{'u':self.username}).scalar_one()
            self.assertTrue(h.startswith('$argon2id$')); self.assertNotIn(body['password'],h)
        old_cookie=self.client.cookies.get('usfq_session')
        self.assertEqual(self.client.post('/api/v1/auth/logout',headers={'X-CSRF-Token':csrf}).status_code,204)
        self.assertEqual(self.client.get('/api/v1/auth/session').status_code,401)
        self.client.cookies.set('usfq_session',old_cookie,domain='schedule.test',path='/')
        self.assertEqual(self.client.get('/api/v1/auth/session').status_code,401)
        self.client.cookies.clear()
        self.assertEqual(self.client.post('/api/v1/auth/login',json={'usuario':self.username,'password':'wrong-password'}).status_code,401)
        self.assertEqual(self.client.post('/api/v1/auth/login',json={'usuario':self.username,'password':body['password']}).status_code,200)
        self.assertEqual(self.client.get('/api/v1/me/profile').json()['nickname'],'Otro')
    def test_origin_rejection(self):
        r=self.client.post('/api/v1/auth/register',json={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'},headers={'origin':'https://evil.invalid'})
        self.assertEqual(r.status_code,403)
    def test_progress_preferences_and_user_isolation(self):
        import json
        from pathlib import Path
        from persistence.catalog_import import import_catalog
        root=Path(__file__).parent/'fixtures'
        m=json.loads((root/'mallas.json').read_text()); o=json.loads((root/'oferta.json').read_text())
        import_catalog(self.engine,m,o,expected_offerings=2,expected_courses={'1CMP':2})
        p={'usuario':self.username,'password':'synthetic-password-123','nickname':'Demo'}
        self.assertEqual(self.client.post('/api/v1/auth/register',json=p).status_code,201)
        csrf=self.client.get('/api/v1/auth/session').json()['csrf']; hdr={'X-CSRF-Token':csrf}
        r=self.client.patch('/api/v1/me/profile',headers=hdr,json={'carrera':'1CMP','onboarding_completo':True}); self.assertEqual(r.status_code,200,r.text)
        r=self.client.put('/api/v1/me/passed-courses',headers=hdr,json={'aprobadas':['SYN 1001'],'equivalencias':{'SYN 1002':'Declaración sintética'}}); self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.put('/api/v1/me/passed-courses',headers=hdr,json={'aprobadas':['BAD 9999'],'equivalencias':{}}).status_code,400)
        r=self.client.put('/api/v1/me/preferences',headers=hdr,json={'free_day':4,'k':4}); self.assertEqual(r.status_code,200,r.text)
        other=TestClient(create_app(self.engine,'https://schedule.test',b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'})
        try:
            p['usuario']='oth'+uuid.uuid4().hex[:12]
            self.assertEqual(other.post('/api/v1/auth/register',json=p).status_code,201)
            self.assertEqual(other.get('/api/v1/me/passed-courses').json()['aprobadas'],[])
            self.assertEqual(other.get('/api/v1/me/preferences').json()['free_day'],None)
        finally: other.close()
        self.assertEqual(self.client.post('/api/v1/auth/logout',headers=hdr).status_code,204)
        self.assertEqual(self.client.post('/api/v1/auth/login',json={'usuario':self.username,'password':p['password']}).status_code,200)
        self.assertEqual(self.client.get('/api/v1/me/passed-courses').json()['aprobadas'],['SYN 1001'])
        self.assertEqual(self.client.get('/api/v1/me/preferences').json()['free_day'],4)
        csrf2=self.client.get('/api/v1/auth/session').json()['csrf']
        r=self.client.patch('/api/v1/me/profile',json={'carrera':None},headers={'X-CSRF-Token':csrf2})
        self.assertEqual(r.status_code,200,r.text)
        self.assertIsNone(r.json()['carrera'])
        self.assertFalse(r.json()['onboarding_completo'])
    def test_expired_session(self):
        self.assertEqual(self.client.post('/api/v1/auth/register',json={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'}).status_code,201)
        with self.engine.begin() as c:
            c.execute(text("UPDATE user_session SET expires_at=now()-interval '1 second' WHERE user_id=(SELECT id FROM app_user WHERE username=:u)"),{'u':self.username})
        self.assertEqual(self.client.get('/api/v1/auth/session').status_code,401)
    def test_login_rate_limit(self):
        other=TestClient(create_app(self.engine,'https://schedule.test',b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'},client=('192.0.2.222', 1234))
        try:
            for _ in range(10):
                self.assertEqual(other.post('/api/v1/auth/login',json={'usuario':self.username,'password':'wrong-password'}).status_code,401)
            self.assertEqual(other.post('/api/v1/auth/login',json={'usuario':self.username,'password':'wrong-password'}).status_code,429)
        finally: other.close()
