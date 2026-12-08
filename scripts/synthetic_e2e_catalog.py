"""Generate artificial academic records for local browser tests, not USFQ data."""
import json
import sys
from pathlib import Path

out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
courses=[]
for i in range(1,6):
    courses.append({'code':f'ESL 000{i}','name':f'Inglés Nivel {i}','credits':0,'sem':i,'req':f'ESL 000{i-1}' if i>1 else ''})
for code,name in [('ESP 1001','Escritura sintética'),('CMP 1001','Computación sintética'),('MAT 1201','Matemática sintética'),('ECN 1001','Economía sintética'),('MAT 1401','Álgebra sintética')]:
    courses.append({'code':code,'name':name,'credits':3,'sem':1,'req':''})
courses.append({'code':'MAT 1202','name':'Matemática avanzada sintética','credits':3,'sem':2,'req':'MAT 1201'})
courses.append({'code':'CMP 5006','name':'Equivalencia sintética','credits':3,'sem':2,'req':''})
mallas={'source':'SYNTHETIC_TEST_ONLY','retrieved':'2026-01-01','note':'Datos sintéticos para pruebas','names':{},'careers':{}}
for career in ('1CMP','1MAC'):
    selected=courses if career=='1CMP' else [c for c in courses if c['code'] not in {'CMP 1001','CMP 5006'}]
    mallas['careers'][career]={'career':career,'title':'Carrera sintética '+career,'modality':'Prueba','courses':selected}
rows=[]
def add(nrc,code,typ,day,start,end,links=(),credits=3):
    d='Docente Sintético 001'
    rows.append({'nrc':nrc,'codigo':code,'nombre':next(c['name'] for c in courses if c['code']==code),'tipo':typ,'paralelo':'1','creditos':credits,'cupos':30,'inscritos':0,'docente':d,'docentes':[d],'horarios':[{'dias':day,'inicio':start,'fin':end}],'vinculos':list(links),'liga':''.join('| '+x+' ' for x in links)+'|' if links else '', 'restricciones':{},'lugar':'Aula sintética'})
add('4348','MAT 1201','Teoría','L','08:00','09:00',('AA',))
add('4355','MAT 1201','Ejercicios','L','09:00','10:00',('AA',),0)
for i,code in enumerate(['ESP 1001','CMP 1001','ECN 1001','MAT 1401']): add(str(5000+i),code,'Teoría','LMXJ'[i],'11:00','12:00')
add('6004','ESL 0004','Teoría','J','13:00','14:00',credits=0)
oferta={'periodo':'202620','periodo_nombre':'Período sintético','fuente':'SYNTHETIC_TEST_ONLY','consultado':'2026-01-01','ofertas':rows}
(out/'mallas.json').write_text(json.dumps(mallas,ensure_ascii=False),encoding='utf8')
(out/'oferta.json').write_text(json.dumps(oferta,ensure_ascii=False),encoding='utf8')
