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
        self.client=TestClient(create_app(self.engine, 'https://schedule.test', b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'},client=('192.0.2.'+str(1+(uuid.uuid4().int%180)),1234))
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
        self.assertEqual(r.json()['ignoradas'],['SYN 1001','SYN 1002'])
        self.assertEqual(self.client.get('/api/v1/me/passed-courses').json(),{'aprobadas':[],'equivalencias':{}})
    def test_expired_session(self):
        self.assertEqual(self.client.post('/api/v1/auth/register',json={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'}).status_code,201)
        with self.engine.begin() as c:
            c.execute(text("UPDATE user_session SET expires_at=now()-interval '1 second' WHERE user_id=(SELECT id FROM app_user WHERE username=:u)"),{'u':self.username})
        self.assertEqual(self.client.get('/api/v1/auth/session').status_code,401)
    def test_contract_errors_and_allow_header(self):
        for method, path, expected in [('get','/api/v1/no-existe',404),('get','/api/v1/auth/login',405),('post','/api/v1/auth/login',422)]:
            response=getattr(self.client,method)(path)
            self.assertEqual(response.status_code,expected)
            err=response.json()['error']
            self.assertTrue(err['codigo'] and err['mensaje'])
            self.assertNotEqual(err['codigo'],err['mensaje'])
            if expected==405: self.assertIn('POST',response.headers['allow'])
    def test_shared_ip_and_normalized_login(self):
        password='synthetic-password-123'
        for i in range(12):
            username=f'{self.username}.{i}'
            response=self.client.post('/api/v1/auth/register',json={'usuario':username.upper(),'password':password,'nickname':'Demo'})
            self.assertEqual(response.status_code,201,response.text)
            response=self.client.post('/api/v1/auth/login',json={'usuario':username.upper(),'password':password})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['usuario'],username)
    def test_login_rate_limit(self):
        other=TestClient(create_app(self.engine,'https://schedule.test',b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'},client=('192.0.2.222', 1234))
        try:
            for _ in range(10):
                self.assertEqual(other.post('/api/v1/auth/login',json={'usuario':self.username,'password':'wrong-password'}).status_code,401)
            self.assertEqual(other.post('/api/v1/auth/login',json={'usuario':self.username,'password':'wrong-password'}).status_code,429)
        finally: other.close()
    def test_malformed_csrf_is_rejected(self):
        p={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'}
        self.assertEqual(self.client.post('/api/v1/auth/register',json=p).status_code,201)
        response=self.client.patch('/api/v1/me/profile',json={'nickname':'Alterado'},headers=[(b'X-CSRF-Token',b'\xff')])
        self.assertEqual(response.status_code,403)
        self.assertEqual(self.client.get('/api/v1/me/profile').json()['nickname'],'Demo')
    def test_password_change_revokes_all_sessions(self):
        p={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'}
        self.assertEqual(self.client.post('/api/v1/auth/register',json=p).status_code,201)
        csrf=self.client.get('/api/v1/auth/session').json()['csrf']
        other=TestClient(create_app(self.engine,'https://schedule.test',b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'},client=('192.0.2.99',1234))
        try:
            self.assertEqual(other.post('/api/v1/auth/login',json={'usuario':self.username,'password':p['password']}).status_code,200)
            r=self.client.post('/api/v1/auth/change-password',headers={'X-CSRF-Token':csrf},json={'actual':p['password'],'nueva':'new-synthetic-password'})
            self.assertEqual(r.status_code,204,r.text)
            self.assertEqual(other.get('/api/v1/auth/session').status_code,401)
            self.assertEqual(self.client.get('/api/v1/auth/session').status_code,401)
            self.assertEqual(self.client.post('/api/v1/auth/login',json={'usuario':self.username,'password':p['password']}).status_code,401)
            self.assertEqual(self.client.post('/api/v1/auth/login',json={'usuario':self.username,'password':'new-synthetic-password'}).status_code,200)
        finally: other.close()
    def test_explicit_external_prerequisite_can_be_declared(self):
        import json
        from pathlib import Path
        from persistence.catalog_import import import_catalog
        root=Path(__file__).parent/'fixtures'
        m=json.loads((root/'mallas.json').read_text()); o=json.loads((root/'oferta.json').read_text())
        o['periodo']='EXT'+uuid.uuid4().hex[:8]
        import_catalog(self.engine,m,o,expected_offerings=2,expected_courses={'1CMP':2})
        self.assertEqual(self.client.post('/api/v1/auth/register',json={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'}).status_code,201)
        csrf=self.client.get('/api/v1/auth/session').json()['csrf']; h={'X-CSRF-Token':csrf}
        self.assertEqual(self.client.patch('/api/v1/me/profile',json={'carrera':'1CMP'},headers=h).status_code,200)
        result=self.client.put('/api/v1/me/passed-courses',json={'aprobadas':['SYN 1003'],'equivalencias':{}},headers=h)
        self.assertEqual(result.status_code,200,result.text)
    def test_select_historical_curriculum(self):
        import copy, json
        from pathlib import Path
        from persistence.catalog_import import import_catalog
        root=Path(__file__).parent/'fixtures'
        m=json.loads((root/'mallas.json').read_text()); o=json.loads((root/'oferta.json').read_text())
        o['periodo']='HIST'+uuid.uuid4().hex[:8]
        from datetime import datetime, timezone
        m['retrieved']=datetime.now(timezone.utc).isoformat()
        import_catalog(self.engine,m,o,expected_offerings=2,expected_courses={'1CMP':2})
        previous='malla-publica@'+m['retrieved']
        later=copy.deepcopy(m); later['retrieved']='2026-02-01T00:00:00Z'
        import_catalog(self.engine,later,o,expected_offerings=2,expected_courses={'1CMP':2})
        self.assertEqual(self.client.post('/api/v1/auth/register',json={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'}).status_code,201)
        csrf=self.client.get('/api/v1/auth/session').json()['csrf']
        r=self.client.patch('/api/v1/me/profile',json={'carrera':'1CMP','version_malla':previous},headers={'X-CSRF-Token':csrf})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['version_malla'],previous)
    def test_cleanup_retains_active_records(self):
        from api.maintenance import purge_expired
        scopes = {'old': self.username+'-old', 'recent': self.username+'-recent'}
        self.assertEqual(self.client.post('/api/v1/auth/register',json={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'}).status_code,201)
        with self.engine.begin() as c:
            c.execute(text("INSERT INTO login_attempt(scope_hash,attempted_at) VALUES (:old,now()-interval '3 days')"), scopes)
            c.execute(text("INSERT INTO login_attempt(scope_hash,attempted_at) VALUES (:recent,now())"), scopes)
        purge_expired(self.engine)
        with self.engine.connect() as c:
            self.assertEqual(c.execute(text("SELECT count(*) FROM login_attempt WHERE scope_hash=:old"), scopes).scalar_one(),0)
            self.assertEqual(c.execute(text("SELECT count(*) FROM login_attempt WHERE scope_hash=:recent"), scopes).scalar_one(),1)
        self.assertEqual(self.client.get('/api/v1/auth/session').status_code,200)
    def test_concurrent_profile_updates_preserve_both_fields(self):
        import threading
        self.assertEqual(self.client.post('/api/v1/auth/register',json={'usuario':self.username,'password':'synthetic-password','nickname':'Demo'}).status_code,201)
        csrf=self.client.get('/api/v1/auth/session').json()['csrf']
        barrier=threading.Barrier(2); results=[]
        cookie=self.client.cookies.get('usfq_session')
        def worker(payload):
            with TestClient(create_app(self.engine,'https://schedule.test',b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'}) as client:
                client.cookies.set('usfq_session',cookie,domain='schedule.test',path='/')
                barrier.wait()
                results.append(client.patch('/api/v1/me/profile',json=payload,headers={'X-CSRF-Token':csrf}).status_code)
        threads=[threading.Thread(target=worker,args=(x,)) for x in ({'nickname':'Concurrente'},{'ingles_exonerado':3})]
        for t in threads: t.start()
        for t in threads: t.join(15)
        self.assertEqual(sorted(results),[200,200])
        profile=self.client.get('/api/v1/me/profile').json()
        self.assertEqual((profile['nickname'],profile['ingles_exonerado']),('Concurrente',3))
