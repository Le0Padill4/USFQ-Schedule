"""Compare the actual U1 service over synthetic JSON and PostgreSQL."""
import json
import os
from pathlib import Path
import tempfile
import unittest
import uuid
from sqlalchemy import create_engine
from persistence.catalog_import import import_catalog
from persistence.repository import CatalogRepository
from services import ServicioAcademico
from services.catalogo import cargar_json

URL = os.environ.get('USFQ_TEST_DATABASE_URL')

def sin_tiempo(r):
    """El resultado sin `duracion_ms` (bloque 3): es una medición del reloj, no parte del resultado académico."""
    return {k:v for k,v in r.items() if k!='duracion_ms'}

@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class ServiceEquivalenceTest(unittest.TestCase):
    def test_synthetic_full_flow(self):
        term='SYN-'+uuid.uuid4().hex
        codes=[f'SYN 100{i}' for i in range(1,5)]+['ZER 0001']
        courses=[{'code':c,'name':'Materia Sintética '+c,'credits':0 if c.startswith('ZER') else 3,'sem':1,'req':''} for c in codes]
        courses.append({'code':'SYN 2001','name':'Materia Avanzada','credits':3,'sem':2,'req':'SYN 1001 | SYN 1002'})
        mallas={'source':'synthetic','retrieved':'2026-01-01','names':{},'careers':{'1CMP':{'career':'1CMP','title':'Carrera Sintética','modality':'Presencial','courses':courses}}}
        days=['L','M','X','J','V']
        rows=[]
        for i,(code,day) in enumerate(zip(codes,days),1):
            teachers=[f'Docente Sintético {i:03d}']
            rows.append({'nrc':f'00{i}','codigo':code,'nombre':'Materia Sintética '+code,'tipo':'Teoría','paralelo':'1','creditos':0 if code.startswith('ZER') else 3,'cupos':20,'inscritos':0,'docentes':teachers,'docente':' / '.join(teachers),'horarios':[{'dias':day,'inicio':'08:00','fin':'09:00'}],'vinculos':['AA'] if i==1 else [],'liga':'| AA |' if i==1 else '', 'restricciones':{'clases_excluidos':['Nivel Sintético']} if i==2 else {},'lugar':'Aula Sintética'})
        laboratory=dict(rows[0],nrc='010',tipo='Laboratorio',creditos=0,horarios=[{'dias':'L','inicio':'09:00','fin':'10:00'}])
        rows.append(laboratory)
        alt=dict(rows[0],nrc='011',horarios=[{'dias':'L','inicio':'10:00','fin':'11:00'}])
        rows.append(alt)
        oferta={'periodo':term,'periodo_nombre':'Período Sintético','fuente':'synthetic','consultado':'2026-01-01','ofertas':rows}
        engine=create_engine(URL)
        try:
            import_catalog(engine,mallas,oferta,expected_offerings=len(rows),expected_courses={'1CMP':len(courses)})
            with tempfile.TemporaryDirectory() as tmp:
                m=Path(tmp)/'m.json'; o=Path(tmp)/'o.json'
                m.write_text(json.dumps(mallas,ensure_ascii=False)); o.write_text(json.dumps(oferta,ensure_ascii=False))
                a=ServicioAcademico(cargar_json(m,[o]))
                b=ServicioAcademico(CatalogRepository(engine).service_catalog(term))
            calls=[('carreras',(),{}),('malla',('1CMP',),{}),('prerrequisitos',('1CMP','SYN 2001'),{}),('oferta',(term,),{}),('profesores',(term,),{}),('elegibilidad',('1CMP',),{}),('componentes',(term,'1CMP','001'),{}),('validar_horario',(term,'1CMP',['001','010','002','003','004','005']),{})]
            for method,args,kw in calls:
                with self.subTest(method=method): self.assertEqual(getattr(a,method)(*args,**kw),getattr(b,method)(*args,**kw))
            for method in ('branch_and_bound','backtracking'):
                kw={'requeridas':codes,'k':3,'metodo':method}
                expected=a.generar_horarios(term,'1CMP',[],**kw)
                actual=b.generar_horarios(term,'1CMP',[],**kw)
                self.assertIsInstance(actual['duracion_ms'],int)
                self.assertEqual(sin_tiempo(expected),sin_tiempo(actual))
                self.assertTrue(actual['horarios'])
                self.assertEqual(actual['horarios'][0]['creditos'],12)
                self.assertIn('ZER 0001',[x['codigo'] for x in actual['horarios'][0]['materias']])
        finally: engine.dispose()
