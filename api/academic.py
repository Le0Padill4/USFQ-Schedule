"""HTTP adaptation of the academic services; PostgreSQL owns all catalog state."""
import hashlib
import hmac
import json
import uuid
import threading
from typing import Annotated, Literal
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import text
from services import ErrorServicio, ServicioAcademico
from api.app import TimeRange
from api.client_ip import client_ip
from api.cuentas import contexto_horario_privado
from services.asistente.asistente import Asistente, contexto_desde_perfil, preguntas_frecuentes
from persistence.repository import CatalogRepository
from api import observabilidad as obs

class Input(BaseModel):
    model_config=ConfigDict(extra='forbid')


class PrimarySchedule(Input):
    id: uuid.UUID | None


class DualFields(Input):
    segunda_carrera: str | None = Field(default=None, pattern=r'^[0-9][A-Z0-9]{2,5}$')
    aprobadas_segunda: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(
        default_factory=list, max_length=300
    )

    @model_validator(mode='after')
    def require_second(self):
        if self.aprobadas_segunda and not self.segunda_carrera:
            raise ValueError('Las aprobadas adicionales requieren una segunda carrera.')
        return self

    def dual(self):
        if not self.segunda_carrera:
            return {}
        return {'segunda_carrera': self.segunda_carrera, 'aprobadas_segunda': sorted(set(self.aprobadas_segunda))}


class Eligibility(DualFields):
    periodo: str = Field(min_length=1,max_length=40)


class Selection(Eligibility):
    nrcs: list[Annotated[str,Field(min_length=1,max_length=40)]] = Field(max_length=100)
class SaveSelection(Selection):
    simulacion: bool = Field(default=False, strict=True)
    nombre: str = Field(min_length=1,max_length=60)
    origen: Literal['manual','generado']
    puntaje: int | None = None
    comprobante_puntaje: str | None = Field(default=None,pattern=r'^[0-9a-f]{64}$')
class TeacherModes(Input):
    preferidos: Literal['obligatorio','preferencia']='obligatorio'
    evitar: Literal['obligatorio','preferencia']='obligatorio'
class Generation(Eligibility):
    requeridas: list[str] = Field(default_factory=list,max_length=8)
    opcionales: list[tuple[str,int]] = Field(default_factory=list,max_length=8)
    fijados: list[str] = Field(default_factory=list,max_length=30)
    excluidos: list[Annotated[str,Field(min_length=1,max_length=40)]] = Field(default_factory=list,max_length=30)
    franjas_bloqueadas: list[TimeRange] = Field(default_factory=list,max_length=28)
    metodo: Literal['branch_and_bound','backtracking']='branch_and_bound'
    incluir_llenas: bool=False
    free_day: int | None=Field(default=None,ge=0,le=6)
    minimize_days: bool=False
    minimize_gaps: bool=False
    preferred_ranges: list[TimeRange] = Field(default_factory=list,max_length=50)
    avoided_ranges: list[TimeRange] = Field(default_factory=list,max_length=50)
    dias_bloqueados: list[Annotated[int,Field(ge=0,le=6)]] = Field(default_factory=list,max_length=7)
    profesores_preferidos: list[str] = Field(default_factory=list,max_length=50)
    profesores_evitar: list[str] = Field(default_factory=list,max_length=50)
    creditos_min: int=Field(default=12,ge=12,le=16)
    creditos_max: int=Field(default=16,ge=12,le=16)
    k: int=Field(default=10,ge=1,le=50)
    # Bloque 3: hora de entrada/salida (dura o preferencia), modo de profesores, diversidad y tiempo máximo.
    hora_entrada: str | None=Field(default=None,pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    hora_salida: str | None=Field(default=None,pattern=r'^([01][0-9]|2[0-4]):[0-5][0-9]$')
    modo_horario: Literal['obligatorio','preferencia']='obligatorio'
    modo_profesores: TeacherModes | None=None
    diversidad: bool=False
    tiempo_maximo_ms: int=Field(default=8000,ge=500,le=10000)
class Message(Input):
    mensaje: str = Field(min_length=1,max_length=500)
    # Referencias de la conversación en curso (última materia, profesor, horario); Asistente las valida y descarta lo inválido.
    conversacion: dict | None = None

    @field_validator('conversacion')
    @classmethod
    def conversacion_acotada(cls,v):
        if v is not None and len(json.dumps(v,default=str))>4000: raise ValueError('conversacion demasiado grande')
        return v

class ApiFailure(Exception):
    def __init__(self,code,status=400,details=None): self.code,self.status,self.details=code,status,details

class _LimiteMemoria:
    """Ventana de 1 minuto por instancia; solo para previews de solo lectura (no pueden escribir en PostgreSQL)."""
    def __init__(self): self._lock=threading.Lock(); self._eventos={}
    def permitir(self,clave,maximo):
        import time
        ahora=time.monotonic()
        with self._lock:
            recientes=[t for t in self._eventos.get(clave,[]) if ahora-t<60]
            if len(recientes)>=maximo:
                self._eventos[clave]=recientes; return False
            recientes.append(ahora); self._eventos[clave]=recientes
            if len(self._eventos)>10000: self._eventos.clear()
            return True

def install_academic(app,engine,session,check_csrf,rate_secret,*,vercel_proxy=False,catalog_source,academic_term,read_only=False):
    router=APIRouter(prefix='/api/v1'); repo=CatalogRepository(engine)
    generation_slots=threading.BoundedSemaphore(2)
    espera=threading.BoundedSemaphore(6)

    def reservar_motor():
        # No retener conexiones de PostgreSQL durante la espera ni ocupar todo el pool de hilos.
        if not espera.acquire(blocking=False):
            raise ApiFailure('SERVER_BUSY',429)
        try:
            if not generation_slots.acquire(timeout=0.75):
                raise ApiFailure('SERVER_BUSY',429)
        finally:
            espera.release()
    memoria=_LimiteMemoria()
    @app.exception_handler(ApiFailure)
    async def api_failure(request,exc):
        from api.app import error
        return error(exc.code,exc.status,details=exc.details,
                     headers={'Retry-After':'2'} if exc.code=='SERVER_BUSY' else None)
    @app.exception_handler(ErrorServicio)
    async def service_failure(request,exc):
        return JSONResponse({'error':exc.como_dict()},status_code=exc.estado_http)

    def rate_limit(principal,maximum):
        key=hmac.new(rate_secret,principal.encode(),hashlib.sha256).hexdigest()
        if read_only:
            if not memoria.permitir(key,maximum): raise ApiFailure('TOO_MANY_ATTEMPTS',429)
            return
        with engine.begin() as c:
            c.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:key,2))'),{'key':key})
            count=c.execute(text("SELECT count(*) FROM login_attempt WHERE scope_hash=:key AND attempted_at>now()-interval '1 minute'"),{'key':key}).scalar_one()
            if count>=maximum: raise ApiFailure('TOO_MANY_ATTEMPTS',429)
            c.execute(text('INSERT INTO login_attempt(scope_hash) VALUES (:key)'),{'key':key})

    def identity(request,write=False):
        found=session(request)
        if not found: raise ApiFailure('NO_SESSION',401)
        if write and not check_csrf(request,found[1]): raise ApiFailure('CSRF',403)
        return found[1]['user_id']

    def snapshot(term=None,connection=None):
        if academic_term and term and term != academic_term:
            raise ApiFailure('UNKNOWN_TERM',404)
        row=repo.published_snapshot(term or academic_term,catalog_source,connection)
        if not row:
            if term and not academic_term and repo.published_snapshot(source=catalog_source,connection=connection):
                raise ApiFailure('UNKNOWN_TERM',404)
            raise ApiFailure('CATALOG_NOT_READY',503)
        return row

    def service(snap):
        return ServicioAcademico(repo.service_catalog_snapshot(snap['id'], published_digest=snap.get('digest')))

    def user_state(uid,conn=None,lock=False):
        def read(c):
            sql='SELECT p.career_code,p.curriculum_id,p.english_exempt_level,p.postgrad_exemption,p.class_standing,p.nickname,p.onboarding_completed FROM user_profile p WHERE p.user_id=:uid'+(' FOR UPDATE' if lock else ' FOR SHARE')
            p=c.execute(text(sql),{'uid':uid}).mappings().one()
            if not p['career_code']: raise ApiFailure('NO_CAREER',409)
            passed=c.execute(text('SELECT course_code FROM user_passed_course WHERE user_id=:uid ORDER BY course_code'),{'uid':uid}).scalars().all()
            eq=dict(c.execute(text('SELECT course_code,description FROM user_equivalence WHERE user_id=:uid'),{'uid':uid}).all())
            prefs=c.execute(text("SELECT data - 'horario_principal' FROM user_preference WHERE user_id=:uid"),{'uid':uid}).scalar_one_or_none() or {}
            return dict(p),passed,eq,prefs
        if conn is not None: return read(conn)
        with engine.begin() as c: return read(c)

    def state_for(uid,snap,conn=None,lock=False):
        p,passed,eq,prefs=user_state(uid,conn,lock)
        if p['curriculum_id'] != snap['curriculum_id']:
            def compatible(connection):
                curriculum=snap['curriculum_id']
                if catalog_source != 'authorized' or not repo.curriculum_has_career(connection,curriculum,p['career_code']):
                    raise ApiFailure('CURRICULUM_MISMATCH',409)
                return repo.progress_codes(connection,curriculum,p['career_code'])
            if conn is not None:
                allowed=compatible(conn)
            else:
                with engine.connect() as connection:
                    allowed=compatible(connection)
            passed=[code for code in passed if code in allowed]
            eq={code:description for code,description in eq.items() if code in allowed}
        return p,passed,eq,prefs

    def score_proof(uid,snap,nrcs,score,primary=None,dual=None):
        payload=[str(uid),snap['id'],sorted(nrcs),score]
        # Conservar los comprobantes de una sola carrera. Los dobles incluyen ambas mallas y las aprobadas locales.
        if dual:
            payload.extend([primary,dual['segunda_carrera'],dual['aprobadas_segunda']])
        data=json.dumps(payload,separators=(',',':')).encode()
        return hmac.new(rate_secret,b'schedule-score-v1:'+data,hashlib.sha256).hexdigest()

    def valid(svc,snap,state,nrcs,**dual):
        p,passed,eq,_=state
        return svc.validar_horario(snap['term_id'],p['career_code'],nrcs,passed,p['english_exempt_level'],
                                    p['postgrad_exemption'],eq,p['class_standing'],**dual)

    @router.get('/careers')
    def careers(): return service(snapshot()).carreras()
    @router.get('/careers/coverage')
    def coverage(term:str|None=None):
        from services.cohortes import cobertura
        snap=snapshot(term)
        return cobertura(service(snap).catalogo, snap['term_id'])
    @router.get('/careers/{career}/curriculum')
    def curriculum(career:str): return service(snapshot()).malla(career)
    @router.get('/careers/{career}/curriculum/cohorts/{year}')
    def cohort(career:str, year:str):
        from api.cohortes import consultar
        snap = snapshot()
        return consultar(service(snap), career, year, engine, snap)
    @router.get('/careers/{career}/courses/{code}/prerequisites')
    def prerequisites(career:str,code:str): return service(snapshot()).prerrequisitos(career,code)
    @router.get('/offerings')
    def offerings(term:str|None=None,course_code:str|None=None,career:str|None=None,instructor:str|None=None):
        snap=snapshot(term); return service(snap).oferta(snap['term_id'],course_code,career,instructor)
    @router.get('/instructors')
    def instructors(term:str|None=None,q:str|None=None,course_code:str|None=None):
        snap=snapshot(term); return service(snap).profesores(snap['term_id'],q,course_code)
    @router.get('/offerings/{term}/{nrc}/components')
    def components(term:str,nrc:str,request:Request,career:str|None=None,selected:str=''):
        snap=snapshot(term); svc=service(snap); selected_list=[x for x in selected.split(',') if x]
        if len(selected_list)>100: raise ApiFailure('INVALID_INPUT',422)
        found=session(request)
        if not found:
            # Sin sesión la carrera es obligatoria: antes se asumía 1CMP para cualquier visitante.
            if not career: raise ApiFailure('UNKNOWN_CAREER',422)
            return svc.componentes(term,career,nrc,selected_list)
        p,passed,eq,_=state_for(found[1]['user_id'],snap)
        return svc.componentes(term,p['career_code'],nrc,selected_list,nivel=p['class_standing'],aprobadas=passed,ingles_exonerado=p['english_exempt_level'],exoneracion_posgrado=p['postgrad_exemption'],equivalencias=eq)
    @router.get('/me/eligibility')
    def eligibility(request:Request,term:str|None=None):
        uid=identity(request); snap=snapshot(term); p,passed,eq,_=state_for(uid,snap)
        return service(snap).elegibilidad(p['career_code'],passed,p['english_exempt_level'],p['postgrad_exemption'],eq,snap['term_id'])
    @router.post('/schedules/eligibility')
    def schedule_eligibility(body:Eligibility,request:Request):
        uid=identity(request,True)
        snap=snapshot(body.periodo)
        p,passed,eq,_=state_for(uid,snap)
        return service(snap).elegibilidad(p['career_code'],passed,p['english_exempt_level'],
                                          p['postgrad_exemption'],eq,snap['term_id'],**body.dual())
    @router.post('/schedules/validate')
    def validate(body:Selection,request:Request):
        uid=identity(request,True)
        snap=snapshot(body.periodo)
        return valid(service(snap),snap,state_for(uid,snap),body.nrcs,**body.dual())
    @router.post('/schedules/generate')
    def generate(body:Generation,request:Request):
        uid=identity(request,True); snap=snapshot(body.periodo); p,passed,eq,prefs=state_for(uid,snap)
        rate_limit('generate:'+str(uid),5)
        return generar(body,request,uid,snap,p,passed,eq,prefs)

    def generar(body, request, uid, snap, p, passed, eq, prefs):
        values=dict(prefs); values.update(body.model_dump(exclude_unset=True))
        dual=body.dual()
        pref={k:values[k] for k in ('free_day','minimize_days','minimize_gaps','preferred_ranges','avoided_ranges') if values.get(k) is not None}
        reservar_motor()
        reloj=obs.Cronometro()
        try:
            result=service(snap).generar_horarios(snap['term_id'],p['career_code'],passed,requeridas=values.get('requeridas',[]),opcionales=values.get('opcionales',[]),fijados=values.get('fijados',[]),dias_bloqueados=values.get('dias_bloqueados',[]),preferencias=pref,profesores_preferidos=values.get('profesores_preferidos',[]),profesores_evitar=values.get('profesores_evitar',[]),creditos_min=values.get('creditos_min',12),creditos_max=values.get('creditos_max',16),k=values.get('k',10),metodo=values.get('metodo','branch_and_bound'),incluir_llenas=values.get('incluir_llenas',False),ingles_exonerado=p['english_exempt_level'],exoneracion_posgrado=p['postgrad_exemption'],equivalencias=eq,nivel=p['class_standing'],
                excluidos=body.excluidos,franjas_bloqueadas=[f.model_dump() for f in body.franjas_bloqueadas],
                hora_entrada=body.hora_entrada,hora_salida=body.hora_salida,modo_horario=body.modo_horario,
                modo_profesores=body.modo_profesores.model_dump() if body.modo_profesores else None,
                diversidad=body.diversidad,tiempo_maximo_ms=body.tiempo_maximo_ms,**dual)
            for result_schedule in (result['horarios'] if uid is not None else ()):
                result_schedule['comprobante_puntaje']=score_proof(
                    uid,snap,result_schedule['nrcs'],result_schedule['puntaje'],p['career_code'],dual
                )
            obs.registrar('generacion',id_solicitud=getattr(request.state,'request_id',None),duracion_ms=reloj.ms,
                          metodo_busqueda=result['metodo'],resultado=result['estado'],horarios=len(result['horarios']),
                          materias=len(result['pedidas']['requeridas'])+len(result['pedidas']['opcionales']),
                          nodos=result['estadisticas']['nodos'],sugerencias=len(result.get('sugerencias',[])),
                          motivo_parcial=result.get('motivo_parcial'))
            return result
        except ErrorServicio as exc:
            obs.registrar('generacion',id_solicitud=getattr(request.state,'request_id',None),duracion_ms=reloj.ms,resultado='error',codigo=exc.codigo)
            raise
        finally:
            generation_slots.release()

    def list_schedules(uid,schedule_id=None):
        # Una sola consulta (sin N+1): los NRC de cada horario se agregan en PostgreSQL.
        with engine.connect() as c:
            rows=c.execute(text("SELECT h.id,h.name,h.origin,h.score,h.created_at,s.term_id, "
                                "d.primary_career,d.second_career,d.second_passed, "
                                "EXISTS(SELECT 1 FROM schedule_simulation m WHERE m.schedule_id=h.id) AS simulated, "
                                # Una doble solo se puede validar con su principal original. Mantener la comparación
                                # por offer_digest al republicar las mallas sin cambios en la oferta.
                                "((d.primary_career IS NOT NULL AND d.primary_career IS DISTINCT FROM u.career_code) OR "
                                "s.source<>:source OR (CAST(:term AS text) IS NOT NULL AND s.term_id<>:term) OR NOT EXISTS ("
                                "SELECT 1 FROM catalog_snapshot p WHERE p.status='published' AND p.source=s.source "
                                "AND p.term_id=s.term_id AND (p.id=s.id OR p.offer_digest=s.offer_digest))) AS historical, "
                                "COALESCE(array_agg(o.nrc ORDER BY o.nrc) FILTER (WHERE o.nrc IS NOT NULL), CAST(ARRAY[] AS text[])) AS nrcs "
                                "FROM saved_schedule h JOIN catalog_snapshot s ON s.id=h.snapshot_id "
                                "LEFT JOIN schedule_dual d ON d.schedule_id=h.id "
                                "LEFT JOIN user_profile u ON u.user_id=h.user_id "
                                "LEFT JOIN saved_schedule_offering o ON o.schedule_id=h.id "
                                "WHERE h.user_id=:uid AND (CAST(:sid AS uuid) IS NULL OR h.id=CAST(:sid AS uuid)) "
                                "GROUP BY h.id,s.id,d.schedule_id,u.career_code ORDER BY h.created_at DESC"),
                           {'uid':uid,'source':catalog_source,'term':academic_term,'sid':schedule_id}).mappings().all()
            return [{'id':str(row['id']),'nombre':row['name'],'periodo':row['term_id'],'nrcs':list(row['nrcs']),'origen':row['origin'],
                     'puntaje':row['score'],'creado':row['created_at'].isoformat(),'historico':row['historical'],
                     'simulacion':row['simulated'],**contexto_horario_privado(row)} for row in rows]
    @router.get('/me/primary-schedule')
    def get_primary_schedule(request: Request):
        uid = identity(request)
        with engine.connect() as c:
            return {"id": c.scalar(text("SELECT data->>'horario_principal' FROM user_preference WHERE user_id=:uid"),
                                   {"uid": uid})}

    @router.put('/me/primary-schedule')
    def set_primary_schedule(body: PrimarySchedule, request: Request):
        uid = identity(request, True)
        with engine.begin() as c:
            if body.id is None:
                c.execute(text("UPDATE user_preference SET data=data - 'horario_principal' WHERE user_id=:uid"),
                          {"uid": uid})
            else:
                # Bloquear el horario antes de la preferencia, en el mismo orden que al borrar.
                if not c.scalar(text("SELECT 1 FROM saved_schedule WHERE id=:id AND user_id=:uid FOR KEY SHARE"),
                                {"uid": uid, "id": body.id}):
                    raise ApiFailure('NOT_FOUND', 404)
                c.execute(text("""
                    INSERT INTO user_preference(user_id,data)
                    VALUES (:uid, jsonb_build_object('horario_principal', CAST(:id AS text)))
                    ON CONFLICT (user_id) DO UPDATE SET data=user_preference.data || EXCLUDED.data
                """), {"uid": uid, "id": str(body.id)})
        return {"id": body.id}

    @router.get('/me/schedules')
    def schedules(request:Request): return list_schedules(identity(request))
    @router.post('/me/schedules',status_code=201)
    def save(body:SaveSelection,request:Request):
        uid=identity(request,True)
        if not body.nombre.strip(): raise ApiFailure('INVALID_INPUT',422)
        with engine.begin() as c:
            c.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:term,0))'),{'term':body.periodo})
            snap=snapshot(body.periodo,connection=c); state=state_for(uid,snap,c,True)
            dual=body.dual()
            primary=state[0]['career_code']
            outcome=valid(service(snap),snap,state,body.nrcs,**dual)
            simulado = body.simulacion and bool(outcome['problemas']) and all(
                e['tipo']=='sin_cupo' for e in outcome['problemas'])
            if not outcome['valido'] and not simulado:
                raise ApiFailure('INVALID_SCHEDULE',422,outcome['problemas'])
            score=None
            if body.comprobante_puntaje is not None:
                expected=score_proof(uid,snap,body.nrcs,body.puntaje,primary,dual)
                if body.origen!='generado' or body.puntaje is None or not hmac.compare_digest(body.comprobante_puntaje,expected): raise ApiFailure('INVALID_INPUT',422)
                score=body.puntaje
            schedule_id=uuid.uuid4()
            c.execute(text('INSERT INTO saved_schedule(id,user_id,snapshot_id,name,origin,score) VALUES (:id,:uid,:sid,:name,:origin,:score)'),{'id':schedule_id,'uid':uid,'sid':snap['id'],'name':body.nombre.strip(),'origin':body.origen,'score':score})
            if dual:
                c.execute(text("INSERT INTO schedule_dual(schedule_id,primary_career,second_career,second_passed) "
                               "VALUES (:id,:first,:second,CAST(:passed AS jsonb))"),
                          {'id':schedule_id,'first':primary,'second':dual['segunda_carrera'],
                           'passed':json.dumps(dual['aprobadas_segunda'])})
            if simulado:
                c.execute(text('INSERT INTO schedule_simulation(schedule_id) VALUES (:id)'),{'id':schedule_id})
            for nrc in body.nrcs: c.execute(text('INSERT INTO saved_schedule_offering(schedule_id,snapshot_id,nrc) VALUES (:id,:sid,:nrc)'),{'id':schedule_id,'sid':snap['id'],'nrc':nrc})
        return list_schedules(uid,schedule_id)[0]
    @router.get('/me/schedules/{schedule_id}')
    def get_schedule(schedule_id:uuid.UUID,request:Request):
        uid=identity(request)
        with engine.connect() as c:
            sid=c.execute(text('SELECT snapshot_id FROM saved_schedule WHERE id=:id AND user_id=:uid'),{'id':schedule_id,'uid':uid}).scalar_one_or_none()
        if sid is None: raise ApiFailure('NOT_FOUND',404)
        item=list_schedules(uid,schedule_id)[0]
        active=repo.published_snapshot(item['periodo'],catalog_source)
        item['historico']=item['historico'] or active is None
        if item['historico']:
            item['detalle']=None
            if catalog_source == 'synthetic' and 'segunda_carrera' not in item:
                with engine.connect() as connection:
                    archived=connection.execute(text(
                        "SELECT id,term_id,curriculum_id FROM catalog_snapshot WHERE id=:id AND source='synthetic'"
                    ), {'id':sid}).mappings().first()
                if archived:
                    item['detalle']=valid(service(archived),archived,state_for(uid,archived),item['nrcs'])
        else:
            state=state_for(uid,active)
            dual={key:item[key] for key in ('segunda_carrera','aprobadas_segunda') if key in item}
            # El perfil también puede cambiar entre el listado y esta lectura.
            if dual and state[0]['career_code'] != item['carrera']:
                return dict(item,historico=True,detalle=None)
            try:
                item['detalle']=valid(service(active),active,state,item['nrcs'],**dual)
            except ErrorServicio as exc:
                # Una revisión de mallas puede retirar la segunda carrera o una de sus materias exclusivas.
                if not dual or exc.codigo not in ('CAREER_NOT_SUPPORTED','INCOMPATIBLE_CAREERS','INVALID_PASSED'):
                    raise
                return dict(item,historico=True,detalle=None)
        return item
    @router.delete('/me/schedules/{schedule_id}',status_code=204)
    def delete_schedule(schedule_id:uuid.UUID,request:Request):
        uid=identity(request,True)
        with engine.begin() as c:
            c.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:sid,3))'), {'sid':str(schedule_id)})
            deleted=c.execute(text('DELETE FROM saved_schedule WHERE id=:id AND user_id=:uid RETURNING id'),{'id':schedule_id,'uid':uid}).scalar_one_or_none()
            if deleted is None:
                raise ApiFailure('NOT_FOUND', 404)
            c.execute(text("UPDATE user_preference SET data=data - 'horario_principal' "
                           "WHERE user_id=:uid AND data->>'horario_principal'=:id"),
                      {"uid": uid, "id": str(schedule_id)})
        return Response(status_code=204)

    @router.get('/assistant/faq')
    def faq(): return {'preguntas':preguntas_frecuentes()}
    @router.post('/assistant/messages')
    def assistant(body:Message,request:Request):
        found=session(request)
        if found and not check_csrf(request,found[1]): raise ApiFailure('CSRF',403)
        principal=('user:'+str(found[1]['user_id'])) if found else ('ip:'+client_ip(request,vercel=vercel_proxy))
        rate_limit('assistant:'+principal,30)
        snap=snapshot(); svc=service(snap); ctx=None
        if found:
            try:
                p,passed,eq,prefs=state_for(found[1]['user_id'],snap)
                profile={'carrera':p['career_code'],'ingles_exonerado':p['english_exempt_level'],'exoneracion_posgrado':p['postgrad_exemption'],'nivel':p['class_standing'],'nickname':p['nickname']}
                horarios=[h for h in list_schedules(found[1]['user_id'])
                          if 'segunda_carrera' not in h and not h['historico']
                          and not h['simulacion'] and h['periodo']==snap['term_id']]
                ctx=contexto_desde_perfil(profile,passed,eq,prefs,horarios,snap['term_id'])
            except ApiFailure as exc:
                if exc.code!='NO_CAREER': raise
        reservar_motor()
        try:
            answer=Asistente(svc).responder(body.mensaje,ctx,body.conversacion)
            generation=(answer.get('datos') or {}).get('generacion')
            if found and generation and generation.get('periodo')==snap['term_id']:
                for schedule in generation.get('horarios',[]):
                    schedule['comprobante_puntaje']=score_proof(found[1]['user_id'],snap,schedule['nrcs'],schedule['puntaje'])
            return {'respuesta':answer}
        finally:
            generation_slots.release()
    from api.planes import install_planes
    install_planes(router,engine=engine,identity=identity,snapshot=snapshot,service=service,state_for=state_for,
                   rate_limit=rate_limit,funciones=app.state.funciones,ApiFailure=ApiFailure)
    from api.admin import install_admin
    install_admin(router,engine=engine,identity=identity,rate_limit=rate_limit,funciones=app.state.funciones,
                  ApiFailure=ApiFailure,catalog_source=catalog_source,academic_term=academic_term)
    from api import compartir, visitante
    compartir.instalar(router,engine,identity,rate_limit,service,ApiFailure,catalog_source,vercel_proxy)
    visitante.instalar(router,snapshot,service,rate_limit,generar,vercel_proxy)
    from api import semestre, perfil_doble
    perfil_doble.instalar(router,engine,identity,rate_limit,snapshot,service,ApiFailure)
    semestre.instalar(router,engine,identity,rate_limit,snapshot,ApiFailure)
    app.include_router(router)
