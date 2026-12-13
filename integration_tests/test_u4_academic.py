"""HTTP and PostgreSQL contract tests with generated synthetic data."""
import os, unittest, uuid
from pathlib import Path
import json
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from api.app import create_app
from persistence.catalog_import import import_catalog

URL=os.environ.get('USFQ_TEST_DATABASE_URL')
@unittest.skipUnless(URL,'USFQ_TEST_DATABASE_URL required')
class AcademicHttpTest(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine(URL)
        root=Path(__file__).parent/'fixtures'
        self.m=json.loads((root/'mallas.json').read_text()); self.o=json.loads((root/'oferta.json').read_text())
        self.o['periodo']='T'+uuid.uuid4().hex[:10]
        import_catalog(self.engine,self.m,self.o,expected_offerings=2,expected_courses={'1CMP':2})
        self.client=TestClient(create_app(self.engine,'https://schedule.test',b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'},client=('192.0.2.'+str(1+uuid.uuid4().int%180),1234))
        name='syn'+uuid.uuid4().hex[:12]
        self.assertEqual(self.client.post('/api/v1/auth/register',json={'usuario':name,'password':'synthetic-password','nickname':'Demo'}).status_code,201)
        self.csrf=self.client.get('/api/v1/auth/session').json()['csrf']; self.h={'X-CSRF-Token':self.csrf}
        self.assertEqual(self.client.patch('/api/v1/me/profile',json={'carrera':'1CMP'},headers=self.h).status_code,200)
    def tearDown(self): self.client.close(); self.engine.dispose()
    def test_catalog_and_invalid_schedule(self):
        t=self.o['periodo']
        self.assertEqual(self.client.get('/api/v1/careers').status_code,200)
        self.assertEqual(self.client.get('/api/v1/careers/1CMP/curriculum').status_code,200)
        self.assertEqual(self.client.get('/api/v1/offerings',params={'term':t}).status_code,200)
        self.assertEqual(self.client.get('/api/v1/me/eligibility',params={'term':t}).status_code,200)
        self.assertEqual(self.client.get('/api/v1/offerings/'+t+'/001/components').status_code,200)
        self.assertEqual(self.client.get('/api/v1/assistant/faq').status_code,200)
        self.assertEqual(self.client.post('/api/v1/assistant/messages',json={'mensaje':'hola'},headers=self.h).status_code,200)
        r=self.client.post('/api/v1/me/schedules',json={'nombre':'Inválido','periodo':t,'nrcs':['unknown'],'origen':'manual'},headers=self.h)
        self.assertEqual(r.status_code,422,r.text)
        self.assertEqual(self.client.get('/api/v1/me/schedules').json(),[])
    def test_generate_save_owner_and_catalog_version(self):
        from copy import deepcopy
        from sqlalchemy import text
        t=self.o['periodo']
        courses=[{'code':f'SYN 100{i}','name':f'Curso Sintético {i}','credits':3,'sem':1,'req':''} for i in range(1,5)]
        courses.append({'code':'ZER 0001','name':'Curso Cero Sintético','credits':0,'sem':1,'req':''})
        m=deepcopy(self.m); m['careers']['1CMP']['courses']=courses
        rows=[]
        for i,course in enumerate(courses):
            instructor=f'Docente Sintético {i+1:03d}'
            rows.append({'codigo':course['code'],'nombre':course['name'],'creditos':course['credits'],'cupos':20,'inscritos':0,'docente':instructor,'docentes':[instructor],'horarios':[{'dias':'LMXJV'[i],'inicio':'08:00','fin':'09:00'}],'liga':'| A |' if i==0 else '', 'vinculos':['A'] if i==0 else [],'restricciones':{},'tipo':'Teoría','nrc':f'{i+1:03d}'})
        lab=deepcopy(rows[0]); lab.update({'nrc':'010','tipo':'Laboratorio','creditos':0,'horarios':[{'dias':'L','inicio':'09:00','fin':'10:00'}]}); rows.append(lab)
        o=deepcopy(self.o); o['ofertas']=rows
        import_catalog(self.engine,m,o,expected_offerings=6,expected_courses={'1CMP':5})
        r=self.client.patch('/api/v1/me/profile',json={'carrera':'1CMP'},headers=self.h); self.assertEqual(r.status_code,200,r.text)
        generation=self.client.post('/api/v1/schedules/generate',json={'periodo':t,'requeridas':[x['code'] for x in courses],'k':3},headers=self.h)
        self.assertEqual(generation.status_code,200,generation.text)
        schedules=generation.json()['horarios']; self.assertTrue(schedules)
        nrcs=schedules[0]['nrcs']; self.assertIn('005',nrcs)
        from unittest.mock import patch
        simulated={'tipo':'motor','texto':'resultado sintético','datos':{'generacion':{'periodo':t,'horarios':[dict(schedules[0])]}}}
        simulated['datos']['generacion']['horarios'][0].pop('comprobante_puntaje')
        with patch('api.academic.Asistente.responder',return_value=simulated):
            assistant=self.client.post('/api/v1/assistant/messages',json={'mensaje':'genera un horario'},headers=self.h)
        self.assertEqual(assistant.status_code,200,assistant.text)
        assistant_schedule=assistant.json()['respuesta']['datos']['generacion']['horarios'][0]
        assistant_saved=self.client.post('/api/v1/me/schedules',json={'nombre':'Asistente','periodo':t,'nrcs':nrcs,'origen':'generado','puntaje':assistant_schedule['puntaje'],'comprobante_puntaje':assistant_schedule['comprobante_puntaje']},headers=self.h)
        self.assertEqual(assistant_saved.status_code,201,assistant_saved.text)
        self.assertEqual(assistant_saved.json()['puntaje'],assistant_schedule['puntaje'])
        proof=schedules[0]['comprobante_puntaje']
        verified=self.client.post('/api/v1/me/schedules',json={'nombre':'Verificado','periodo':t,'nrcs':nrcs,'origen':'generado','puntaje':schedules[0]['puntaje'],'comprobante_puntaje':proof},headers=self.h)
        self.assertEqual(verified.status_code,201,verified.text)
        self.assertEqual(verified.json()['puntaje'],schedules[0]['puntaje'])
        altered=self.client.post('/api/v1/me/schedules',json={'nombre':'Alterado','periodo':t,'nrcs':nrcs,'origen':'generado','puntaje':999999,'comprobante_puntaje':proof},headers=self.h)
        self.assertEqual(altered.status_code,422,altered.text)
        saved=self.client.post('/api/v1/me/schedules',json={'nombre':'Sintético','periodo':t,'nrcs':nrcs,'origen':'generado','puntaje':999999},headers=self.h)
        self.assertEqual(saved.status_code,201,saved.text); item=saved.json(); self.assertIsNone(item['puntaje'])
        other=TestClient(create_app(self.engine,'https://schedule.test',b'synthetic-test-secret-at-least-32bytes'),base_url='https://schedule.test',headers={'origin':'https://schedule.test'},client=('192.0.2.241',1234))
        try:
            name='oth'+uuid.uuid4().hex[:10]
            self.assertEqual(other.post('/api/v1/auth/register',json={'usuario':name,'password':'synthetic-password','nickname':'Otro'}).status_code,201)
            token=other.get('/api/v1/auth/session').json()['csrf']
            other_headers={'X-CSRF-Token':token}
            self.assertEqual(other.patch('/api/v1/me/profile',json={'carrera':'1CMP'},headers=other_headers).status_code,200)
            stolen=other.post('/api/v1/me/schedules',json={'nombre':'Otro','periodo':t,'nrcs':nrcs,'origen':'generado','puntaje':schedules[0]['puntaje'],'comprobante_puntaje':proof},headers=other_headers)
            self.assertEqual(stolen.status_code,422,stolen.text)
            self.assertEqual(other.get('/api/v1/me/schedules/'+item['id']).status_code,404)
            self.assertEqual(other.delete('/api/v1/me/schedules/'+item['id'],headers={'X-CSRF-Token':token}).status_code,404)
        finally: other.close()
        changed=deepcopy(o); changed['ofertas'][0]['cupos']=21
        import_catalog(self.engine,m,changed,expected_offerings=6,expected_courses={'1CMP':5})
        reread=self.client.get('/api/v1/me/schedules/'+item['id'])
        self.assertEqual(reread.status_code,200,reread.text); self.assertTrue(reread.json()['detalle']['valido'])
        with self.engine.connect() as c:
            status=c.execute(text('SELECT s.status FROM saved_schedule h JOIN catalog_snapshot s ON s.id=h.snapshot_id WHERE h.id=:id'),{'id':uuid.UUID(item['id'])}).scalar_one()
            self.assertEqual(status,'retired')
    def test_generation_rate_limit(self):
        t=self.o['periodo']
        for _ in range(5):
            r=self.client.post('/api/v1/schedules/generate',json={'periodo':t,'requeridas':['SYN 1001']},headers=self.h)
            self.assertEqual(r.status_code,200,r.text)
        r=self.client.post('/api/v1/schedules/generate',json={'periodo':t,'requeridas':['SYN 1001']},headers=self.h)
        self.assertEqual(r.status_code,429,r.text)
    def test_generation_rejects_malformed_ranges(self):
        result=self.client.post('/api/v1/schedules/generate',json={'periodo':self.o['periodo'],'requeridas':['SYN 1001'],'preferred_ranges':[{'wrong':1}]},headers=self.h)
        self.assertEqual(result.status_code,422)
    def test_assistant_length_and_csrf(self):
        self.assertEqual(self.client.post('/api/v1/assistant/messages',json={'mensaje':'x'*501},headers=self.h).status_code,413)
        self.assertEqual(self.client.post('/api/v1/assistant/messages',json={'mensaje':'hola'}).status_code,403)
    def test_assistant_context_only_from_session(self):
        # Bloque 4: el cuerpo no puede traer contexto académico; `conversacion` solo aporta referencias validadas.
        forjado=self.client.post('/api/v1/assistant/messages',headers=self.h,
                                 json={'mensaje':'¿qué materias puedo tomar?','contexto':{'carrera':'1MED','aprobadas':['MAT 1202']}})
        self.assertEqual(forjado.status_code,422,forjado.text)
        r=self.client.post('/api/v1/assistant/messages',headers=self.h,
                           json={'mensaje':'hola','conversacion':{'ultima_carrera':'1MED; drop','aprobadas':['MAT 1202']}})
        self.assertEqual(r.status_code,200,r.text)
        conv=r.json()['respuesta']['conversacion']
        self.assertIsNone(conv.get('ultima_carrera'))
        self.assertNotIn('aprobadas',conv)
