"""Initial U3 authentication; construct explicitly with a private PostgreSQL engine."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
import uuid
import json
from urllib.parse import urlsplit
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError
from api.client_ip import client_ip
from api import observabilidad as obs
from api import seguridad_http, actividad
from starlette.concurrency import run_in_threadpool

COOKIE='usfq_session'
USERNAME=re.compile(r'^[a-z0-9._-]{3,40}$')

class Register(BaseModel):
    model_config=ConfigDict(extra='forbid')
    usuario: str
    password: str = Field(min_length=10,max_length=128)
    nickname: str = Field(min_length=3,max_length=20)

class Login(BaseModel):
    model_config=ConfigDict(extra='forbid')
    usuario: str = Field(min_length=3,max_length=40)
    password: str = Field(min_length=1,max_length=128)

class PasswordChange(BaseModel):
    model_config=ConfigDict(extra='forbid')
    actual: str = Field(min_length=1,max_length=128)
    nueva: str = Field(min_length=10,max_length=128)

class ProfilePatch(BaseModel):
    model_config=ConfigDict(extra='forbid')
    nickname: str | None = Field(default=None,min_length=3,max_length=20)
    carrera: str | None = None
    version_malla: str | None = None
    ingles_exonerado: int | None = Field(default=None,ge=0,le=7)
    exoneracion_posgrado: bool | None = None
    nivel: str | None = Field(default=None,max_length=100)
    onboarding_completo: bool | None = None

class Progress(BaseModel):
    model_config=ConfigDict(extra='forbid')
    aprobadas: list[str] = Field(max_length=300)
    equivalencias: dict[str,str] = Field(max_length=300)

class ProgressImport(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    carrera: str = Field(pattern=r"^[0-9][A-Z0-9]{2,5}$")
    aprobadas: list[str] = Field(min_length=1, max_length=300)

class TimeRange(BaseModel):
    model_config=ConfigDict(extra='forbid')
    dia: int = Field(ge=0,le=6)
    inicio: str = Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    fin: str = Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')

class Preferences(BaseModel):
    model_config=ConfigDict(extra='forbid')
    free_day: int | None = Field(default=None,ge=0,le=6)
    minimize_days: bool = False
    minimize_gaps: bool = False
    preferred_ranges: list[TimeRange] = Field(default_factory=list,max_length=50)
    avoided_ranges: list[TimeRange] = Field(default_factory=list,max_length=50)
    dias_bloqueados: list[int] = Field(default_factory=list,max_length=7)
    profesores_preferidos: list[str] = Field(default_factory=list,max_length=50)
    profesores_evitar: list[str] = Field(default_factory=list,max_length=50)
    creditos_min: int = Field(default=12,ge=12,le=16)
    creditos_max: int = Field(default=16,ge=12,le=16)
    k: int = Field(default=10,ge=1,le=50)

MESSAGES={
    'SECOND_CAREER_CHANGED':'Tu perfil cambió. Recarga para revisar la última versión.',
    'SEMESTER_CHANGED':'El semestre cambió en otra pestaña. Recarga para ver la última versión.',
    'INVALID_INPUT':'Revisa los datos ingresados.', 'MESSAGE_TOO_LONG':'El mensaje es demasiado largo.',
    'ORIGIN':'El origen de la solicitud no está autorizado.', 'CSRF':'La solicitud no pudo verificarse; actualiza la página.',
    'TOO_MANY_ATTEMPTS':'Demasiados intentos. Espera un momento y vuelve a intentar.',
    'INVALID_CREDENTIALS':'Usuario o contraseña incorrectos.', 'USER_EXISTS':'El usuario ya existe.',
    'NO_SESSION':'Inicia sesión para continuar.', 'NO_CAREER':'Selecciona una carrera primero.',
    'UNKNOWN_CAREER':'La carrera no existe.', 'UNKNOWN_CURRICULUM':'La malla no existe.',
    'AMBIGUOUS_CURRICULUM':'La versión de malla es ambigua.', 'UNKNOWN_COURSE':'La materia no pertenece a la malla.',
    'UNKNOWN_TERM':'El período no existe.', 'CURRICULUM_MISMATCH':'La malla no coincide con el catálogo del período.',
    'NOT_FOUND':'El recurso no existe.', 'METHOD_NOT_ALLOWED':'El método no está permitido.',
    'SIMULATION_ONLY':'Una simulación de cupo no se puede compartir.',
    'INVALID_SCHEDULE':'El horario tiene problemas.', 'SERVER_BUSY':'El servicio está ocupado. Intenta más tarde.',
    'CATALOG_NOT_READY':'El catálogo aún no está disponible.', 'DATABASE_NOT_READY':'La base de datos no está disponible.',
    'PREVIEW_READ_ONLY':'Este despliegue de prueba es de solo lectura: no guarda cuentas ni datos.',
    'FEATURE_NOT_READY':'Esta función todavía no está disponible. Intenta más tarde.',
    'CONFIRMATION_MISMATCH':'Escribe tu usuario exactamente para confirmar.',
    'INVALID_RECOVERY_CODE':'Ese código no coincide con ninguno de los que generaste.',
    'INVALID_RECOVERY':'Usuario o código de recuperación incorrectos.',
    'PLAN_LIMIT':'Llegaste al máximo de planes guardados. Borra uno para crear otro.',
    'FORBIDDEN':'No tienes permiso para esta sección.',
    'SNAPSHOT_NO_PUBLICABLE':'Ese catálogo no se puede publicar: debe estar preparado o retirado.',
    'CARRERA_EN_USO':'No se publicó: algún estudiante perdería su carrera con ese catálogo.',
    'INTERNAL_ERROR':'Ocurrió un error inesperado. Intenta de nuevo.'}
def error(code,status,headers=None,details=None):
    data={'codigo':code,'mensaje':MESSAGES.get(code,'No se pudo completar la solicitud.')}
    if details is not None: data['problemas']=details
    response=JSONResponse({'error':data},status_code=status,headers=headers)
    response.headers['X-Error-Code']=code
    return response
def token_hash(raw): return hashlib.sha256(raw.encode('ascii')).hexdigest()

def create_app(engine, allowed_origin, rate_secret, *, vercel_proxy=False,
               catalog_source='synthetic', academic_term=None, environment='development',
               read_only=False, cron_secret=''):
    from persistence.catalog_import import TEACHER
    from persistence.repository import CATALOG_SOURCES, CatalogRepository
    if catalog_source not in CATALOG_SOURCES:
        raise ValueError('USFQ_CATALOG_MODE debe ser authorized o synthetic')
    repo = CatalogRepository(engine)
    from api.funciones import Funciones
    funciones = Funciones(engine)
    origin=urlsplit(allowed_origin)
    if origin.scheme!='https' or not origin.hostname or origin.username or origin.password or origin.path or origin.query or origin.fragment or len(rate_secret)<32:
        raise ValueError('HTTPS origin and at least 32 bytes of rate secret required')
    app=FastAPI()
    app.state.funciones=funciones
    hasher=PasswordHasher(time_cost=2,memory_cost=19456,parallelism=1)
    dummy=hasher.hash(secrets.token_urlsafe(32))

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        if request.url.path == '/api/v1/assistant/messages' and any(item.get('type')=='string_too_long' for item in exc.errors()): return error('MESSAGE_TOO_LONG',413)
        return error('INVALID_INPUT',422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request, exc):
        code={404:'NOT_FOUND',405:'METHOD_NOT_ALLOWED'}.get(exc.status_code,'HTTP_ERROR')
        return error(code,exc.status_code,headers=exc.headers)

    @app.exception_handler(DBAPIError)
    async def database_failure(request, exc):
        # Nunca se devuelve ni registra el texto de la excepción (puede incluir parámetros).
        if getattr(getattr(exc,'orig',None),'sqlstate',None)=='25006':
            return error('PREVIEW_READ_ONLY',503)
        if isinstance(exc,OperationalError):
            obs.registrar('base_de_datos_no_disponible',obs.logging.ERROR,excepcion=type(exc.orig).__name__ if exc.orig else type(exc).__name__)
            return error('DATABASE_NOT_READY',503)
        raise exc

    @app.middleware('http')
    async def edge(request, call_next):
        reloj=obs.Cronometro(); rid=obs.id_solicitud(request.headers.get('x-request-id') or request.headers.get('x-vercel-id','').split('::')[-1])
        request.state.request_id=rid
        if request.method in {'POST','PATCH','PUT','DELETE'} and request.headers.get('origin')!=allowed_origin:
            response=error('ORIGIN',403)
        else:
            try:
                response=await call_next(request)
            except Exception as exc:  # último recurso: sin detalles al cliente ni texto de la excepción en logs
                obs.registrar('error_no_controlado',obs.logging.ERROR,id_solicitud=rid,ruta=obs.plantilla_ruta(request),excepcion=type(exc).__name__)
                response=error('INTERNAL_ERROR',500)
        if not read_only and (request.url.path in actividad.CLASES or response.status_code>=500):
            await run_in_threadpool(actividad.contar,engine,request.url.path,response.status_code,reloj.ms)
        code=response.headers.get('X-Error-Code')
        if code: del response.headers['X-Error-Code']
        response.headers['Cache-Control']='no-store'
        response.headers['X-Request-ID']=rid
        response.headers['Server-Timing']=f'app;dur={reloj.ms}'
        seguridad_http.aplicar(response.headers)
        obs.registrar('solicitud',obs.logging.WARNING if response.status_code>=500 else obs.logging.INFO,id_solicitud=rid,metodo=request.method,ruta=obs.plantilla_ruta(request),estado=response.status_code,duracion_ms=reloj.ms,codigo=code,entorno=environment)
        return response

    def session(request):
        raw=request.cookies.get(COOKIE,'')
        if not re.fullmatch(r'[A-Za-z0-9_-]{40,64}',raw): return None
        with engine.connect() as c:
            row=c.execute(text('SELECT s.user_id,s.csrf,u.username,p.nickname FROM user_session s JOIN app_user u ON u.id=s.user_id JOIN user_profile p ON p.user_id=u.id WHERE s.token_hash=:h AND s.expires_at>now()'),{'h':token_hash(raw)}).mappings().first()
        return (raw,dict(row)) if row else None

    def check_csrf(request, data):
        supplied=request.headers.get('X-CSRF-Token','')
        return bool(re.fullmatch(r'[A-Za-z0-9_-]{40,64}',supplied)) and hmac.compare_digest(supplied,data['csrf'])

    def new_session(c,user_id):
        raw=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(32)
        c.execute(text('INSERT INTO user_session(token_hash,user_id,csrf,expires_at) VALUES (:h,:u,:c,:e)'),{'h':token_hash(raw),'u':user_id,'c':csrf,'e':datetime.now(timezone.utc)+timedelta(hours=12)})
        return raw

    def set_session(response,raw):
        response.set_cookie(COOKIE,raw,httponly=True,secure=True,samesite='lax',path='/',max_age=43200)

    def rate_keys(username,ip):
        scopes=[('failed-user:'+username,10),('failed-ip:'+ip,100)]
        return sorted((hmac.new(rate_secret,key.encode(),hashlib.sha256).hexdigest(),limit) for key,limit in scopes)

    def lock_and_check(c,keys):
        for key,_ in keys: c.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:key,1))'),{'key':key})
        return any(c.execute(text("SELECT count(*) FROM login_attempt WHERE scope_hash=:h AND attempted_at > now()-interval '1 minute'"),{'h':key}).scalar_one()>=limit for key,limit in keys)

    def record_attempt(c,keys):
        for key,_ in keys: c.execute(text('INSERT INTO login_attempt(scope_hash) VALUES (:h)'),{'h':key})

    def registration_limit(c,ip):
        key=hmac.new(rate_secret,('registration-ip:'+ip).encode(),hashlib.sha256).hexdigest()
        keys=[(key,30)]
        if lock_and_check(c,keys): return True
        record_attempt(c,keys)
        return False

    @app.post('/api/v1/auth/register')
    def register(body:Register,request:Request):
        body.usuario=body.usuario.strip().lower()
        if not USERNAME.fullmatch(body.usuario) or body.nickname != body.nickname.strip(): return error('INVALID_INPUT',400)
        ip=client_ip(request,vercel=vercel_proxy)
        with engine.begin() as c:
            if registration_limit(c,ip): return error('TOO_MANY_ATTEMPTS',429)
        hashed=hasher.hash(body.password); uid=uuid.uuid4()
        try:
            with engine.begin() as c:
                c.execute(text('INSERT INTO app_user(id,username,password_hash) VALUES (:id,:username,:hash)'),{'id':uid,'username':body.usuario,'hash':hashed})
                c.execute(text('INSERT INTO user_profile(user_id,nickname) VALUES (:id,:nickname)'),{'id':uid,'nickname':body.nickname})
                raw=new_session(c,uid)
        except IntegrityError: return error('USER_EXISTS',409)
        response=JSONResponse({'usuario':body.usuario,'nickname':body.nickname},status_code=201); set_session(response,raw); return response

    @app.post('/api/v1/auth/login')
    def login(body:Login,request:Request):
        body.usuario=body.usuario.strip().lower()
        ip=client_ip(request,vercel=vercel_proxy)
        with engine.begin() as c:
            keys=rate_keys(body.usuario,ip)
            if lock_and_check(c,keys): return error('TOO_MANY_ATTEMPTS',429)
            row=c.execute(text('SELECT u.id,u.password_hash,p.nickname FROM app_user u JOIN user_profile p ON p.user_id=u.id WHERE u.username=:username'),{'username':body.usuario}).mappings().first()
            try: valid=hasher.verify(row['password_hash'] if row else dummy,body.password)
            except (VerifyMismatchError,InvalidHashError): valid=False
            if not valid or not row:
                record_attempt(c,keys)
                return error('INVALID_CREDENTIALS',401)
            raw=new_session(c,row['id']); nickname=row['nickname']
        response=JSONResponse({'usuario':body.usuario,'nickname':nickname}); set_session(response,raw); return response

    @app.get('/api/v1/auth/session')
    def get_session(request:Request):
        found=session(request)
        if not found: return error('NO_SESSION',401)
        _,data=found; return {'usuario':data['username'],'nickname':data['nickname'],'csrf':data['csrf']}

    @app.post('/api/v1/auth/logout')
    def logout(request:Request):
        found=session(request)
        if not found: return error('NO_SESSION',401)
        raw,data=found
        if not check_csrf(request,data): return error('CSRF',403)
        with engine.begin() as c: c.execute(text('DELETE FROM user_session WHERE token_hash=:h'),{'h':token_hash(raw)})
        response=Response(status_code=204); response.delete_cookie(COOKIE,path='/',secure=True,httponly=True,samesite='lax'); return response

    @app.post('/api/v1/auth/change-password')
    def change_password(body:PasswordChange,request:Request):
        found=session(request)
        if not found: return error('NO_SESSION',401)
        _,data=found
        if not check_csrf(request,data): return error('CSRF',403)
        ip=client_ip(request,vercel=vercel_proxy)
        with engine.begin() as c:
            keys=rate_keys(data['username'],ip)
            if lock_and_check(c,keys): return error('TOO_MANY_ATTEMPTS',429)
            old=c.execute(text('SELECT password_hash FROM app_user WHERE id=:uid FOR UPDATE'),{'uid':data['user_id']}).scalar_one()
            try: valid=hasher.verify(old,body.actual)
            except (VerifyMismatchError,InvalidHashError): valid=False
            if not valid:
                record_attempt(c,keys)
                return error('INVALID_CREDENTIALS',401)
            c.execute(text('UPDATE app_user SET password_hash=:hash WHERE id=:uid'),{'hash':hasher.hash(body.nueva),'uid':data['user_id']})
            c.execute(text('DELETE FROM user_session WHERE user_id=:uid'),{'uid':data['user_id']})
        response=Response(status_code=204)
        response.delete_cookie(COOKIE,path='/',secure=True,httponly=True,samesite='lax')
        return response

    def profile_data(uid):
        with engine.connect() as c:
            row=c.execute(text('SELECT p.nickname,p.career_code AS carrera,p.english_exempt_level AS ingles_exonerado,p.postgrad_exemption AS exoneracion_posgrado,p.class_standing AS nivel,p.onboarding_completed AS onboarding_completo,p.curriculum_id FROM user_profile p WHERE p.user_id=:uid'),{'uid':uid}).mappings().one()
            value=dict(row)
            curriculum_id=active_curriculum(c,value.pop('curriculum_id'),value['carrera'])
            # El perfil solo necesita la fecha, nunca el JSON de las 66 mallas.
            value['version_malla'] = c.execute(text(
                "SELECT 'malla-publica@' || COALESCE(raw->>'retrieved','sin-fecha') "
                "FROM curriculum_snapshot WHERE id=:id"
            ), {'id':curriculum_id}).scalar_one_or_none() if curriculum_id is not None else None
            return value

    @app.get('/api/v1/me/profile')
    def profile(request:Request):
        found=session(request)
        return profile_data(found[1]['user_id']) if found else error('NO_SESSION',401)

    @app.patch('/api/v1/me/profile')
    def patch_profile(body:ProfilePatch,request:Request):
        found=session(request)
        if not found: return error('NO_SESSION',401)
        _,data=found
        if not check_csrf(request,data): return error('CSRF',403)
        values=body.model_dump(exclude_unset=True)
        if not values or any(v is None for k,v in values.items() if k not in ('nivel','carrera','version_malla')): return error('INVALID_INPUT',400)
        if 'nickname' in values and values['nickname'] != values['nickname'].strip(): return error('INVALID_INPUT',400)
        ignored=[]
        with engine.begin() as c:
            uid=data['user_id']
            current_career=c.execute(text('SELECT career_code FROM user_profile WHERE user_id=:uid FOR UPDATE'),{'uid':uid}).scalar_one()
            selected_career=values.get('carrera',current_career)
            if values.get('onboarding_completo') and not selected_career: return error('UNKNOWN_CAREER',422)
            if 'carrera' in values:
                career=values['carrera']
                if career is None:
                    if values.get('version_malla') is not None: return error('UNKNOWN_CURRICULUM',422)
                    c.execute(text('UPDATE user_profile SET career_code=NULL,curriculum_id=NULL,onboarding_completed=false WHERE user_id=:uid'),{'uid':uid})
                    ignored=c.execute(text('DELETE FROM user_passed_course WHERE user_id=:uid RETURNING course_code'),{'uid':uid}).scalars().all()
                    removed_equiv=c.execute(text('DELETE FROM user_equivalence WHERE user_id=:uid RETURNING course_code'),{'uid':uid}).scalars().all()
                    ignored=sorted(set(ignored).union(removed_equiv))
                else:
                    requested=values.get('version_malla')
                    if requested is None:
                        record=c.execute(text("SELECT s.curriculum_id FROM catalog_snapshot s JOIN curriculum_snapshot cv ON cv.id=s.curriculum_id JOIN career c ON c.snapshot_id=cv.id WHERE s.status='published' AND s.source=:source AND (CAST(:term AS text) IS NULL OR s.term_id=:term) AND c.code=:career ORDER BY s.created_at DESC LIMIT 1"),{'career':career,'source':catalog_source,'term':academic_term}).mappings().first()
                    else:
                        versions=c.execute(text("SELECT DISTINCT cv.id AS curriculum_id FROM curriculum_snapshot cv JOIN career c ON c.snapshot_id=cv.id JOIN catalog_snapshot s ON s.curriculum_id=cv.id WHERE s.status IN ('published','retired') AND c.code=:career AND s.source=:source AND ('malla-publica@' || COALESCE(cv.raw->>'retrieved','sin-fecha'))=:version LIMIT 2"),{'career':career,'version':requested,'source':catalog_source}).mappings().all()
                        if len(versions)>1: return error('AMBIGUOUS_CURRICULUM',409)
                        record=versions[0] if versions else None
                    if not record: return error('UNKNOWN_CURRICULUM' if requested is not None else 'UNKNOWN_CAREER',422)
                    c.execute(text('UPDATE user_profile SET career_code=:career,curriculum_id=:curriculum WHERE user_id=:uid'),{'career':career,'curriculum':record['curriculum_id'],'uid':uid})
                    if catalog_source == 'authorized' and career != current_career:
                        # Cambio de carrera: las aprobadas que no aplican a la nueva malla se CONSERVAN como
                        # historial (GET /me/passed-courses las devuelve aparte); no se asume equivalencia alguna.
                        allowed=repo.progress_codes(c,record['curriculum_id'],career)
                        stored=c.execute(text('SELECT course_code FROM user_passed_course WHERE user_id=:uid UNION SELECT course_code FROM user_equivalence WHERE user_id=:uid'),{'uid':uid}).scalars().all()
                        ignored=sorted(code for code in stored if code not in allowed)
                    elif career != current_career or catalog_source == 'synthetic':
                        ignored=c.execute(text('DELETE FROM user_passed_course p WHERE p.user_id=:uid AND NOT EXISTS (SELECT 1 FROM curriculum_course cc WHERE cc.snapshot_id=:curriculum AND cc.career_code=:career AND cc.code=p.course_code) AND NOT EXISTS (SELECT 1 FROM requirement_alternative a WHERE a.snapshot_id=:curriculum AND a.career_code=:career AND a.code=p.course_code) RETURNING course_code'),{'uid':uid,'curriculum':record['curriculum_id'],'career':career}).scalars().all()
                        removed_equiv=c.execute(text('DELETE FROM user_equivalence p WHERE p.user_id=:uid AND NOT EXISTS (SELECT 1 FROM curriculum_course cc WHERE cc.snapshot_id=:curriculum AND cc.career_code=:career AND cc.code=p.course_code) AND NOT EXISTS (SELECT 1 FROM requirement_alternative a WHERE a.snapshot_id=:curriculum AND a.career_code=:career AND a.code=p.course_code) RETURNING course_code'),{'uid':uid,'curriculum':record['curriculum_id'],'career':career}).scalars().all()
                        ignored=sorted(set(ignored).union(removed_equiv))
                if selected_career != current_career:
                    from api.perfil_doble import desactivar
                    desactivar(c,uid)
            elif 'version_malla' in values: return error('INVALID_INPUT',400)
            mapping={'nickname':'nickname','ingles_exonerado':'english_exempt_level','exoneracion_posgrado':'postgrad_exemption','nivel':'class_standing','onboarding_completo':'onboarding_completed'}
            for key,column in mapping.items():
                if key in values: c.execute(text('UPDATE user_profile SET '+column+'=:value WHERE user_id=:uid'),{'value':values[key],'uid':uid})
        result=profile_data(data['user_id'])
        if 'carrera' in values: result['ignoradas']=ignored
        return result

    def active_curriculum(connection, curriculum, career):
        if catalog_source != 'authorized':
            return curriculum
        published = repo.published_snapshot(academic_term,catalog_source,connection)
        if published is None:
            return curriculum
        target = published['curriculum_id']
        return target if repo.curriculum_has_career(connection,target,career) else curriculum

    @app.get('/api/v1/me/passed-courses')
    def get_progress(request:Request):
        found=session(request)
        if not found: return error('NO_SESSION',401)
        with engine.connect() as c:
            uid=found[1]['user_id']; passed=c.execute(text('SELECT course_code FROM user_passed_course WHERE user_id=:uid ORDER BY course_code'),{'uid':uid}).scalars().all()
            equivalents=c.execute(text('SELECT course_code,description FROM user_equivalence WHERE user_id=:uid ORDER BY course_code'),{'uid':uid}).all()
            profile=c.execute(text('SELECT curriculum_id,career_code FROM user_profile WHERE user_id=:uid'),
                              {'uid':uid}).mappings().one()
            curriculum=active_curriculum(c,profile['curriculum_id'],profile['career_code'])
            if catalog_source == 'authorized' and curriculum is not None:
                allowed=repo.progress_codes(c,curriculum,profile['career_code'])
                legacy=[code for code in passed if code not in allowed]
                legacy_equivalents={code:description for code,description in equivalents if code not in allowed}
                passed=[code for code in passed if code in allowed]
                equivalents=[(code,description) for code,description in equivalents if code in allowed]
                if legacy or legacy_equivalents:
                    return {'aprobadas':passed,'equivalencias':dict(equivalents),
                            'historial':{'aprobadas':legacy,'equivalencias':legacy_equivalents}}
        return {'aprobadas':passed,'equivalencias':dict(equivalents)}

    @app.patch("/api/v1/me/passed-courses")
    def add_progress(body: ProgressImport, request: Request):
        found = session(request)
        if not found:
            return error("NO_SESSION", 401)
        if not check_csrf(request, found[1]):
            return error("CSRF", 403)
        if read_only:
            return error("PREVIEW_READ_ONLY", 503)
        if any(not x or len(x) > 64 or "\x00" in x for x in body.aprobadas):
            return error("INVALID_INPUT", 422)
        uid = found[1]["user_id"]
        rate_key = hmac.new(rate_secret, f"import-progress:{uid}".encode(), hashlib.sha256).hexdigest()
        with engine.begin() as c:
            if lock_and_check(c, [(rate_key, 12)]):
                return error("TOO_MANY_ATTEMPTS", 429)
            record_attempt(c, [(rate_key, 12)])
            # The same row serializes profile changes, PUT and concurrent imports.
            profile = c.execute(text("SELECT curriculum_id,career_code FROM user_profile "
                                     "WHERE user_id=:uid FOR UPDATE"), {"uid": uid}).mappings().one()
            if profile["career_code"] != body.carrera:
                return error("CURRICULUM_MISMATCH", 409)
            curriculum = active_curriculum(c, profile["curriculum_id"], body.carrera)
            codes = sorted(set(body.aprobadas))
            allowed = c.execute(text("SELECT code FROM curriculum_course WHERE snapshot_id=:snap "
                                     "AND career_code=:career AND NOT placeholder AND code=ANY(:codes)"),
                                {"snap": curriculum, "career": body.carrera, "codes": codes}).scalars().all()
            if set(allowed) != set(codes):
                return error("UNKNOWN_COURSE", 400)
            added = c.execute(text("""
                INSERT INTO user_passed_course (user_id,course_code)
                  SELECT :uid, x.code FROM unnest(CAST(:codes AS text[])) AS x(code)
                  WHERE NOT EXISTS (SELECT 1 FROM user_equivalence e
                                    WHERE e.user_id=:uid AND e.course_code=x.code)
                ON CONFLICT (user_id,course_code) DO NOTHING RETURNING course_code
                """), {"uid": uid, "codes": codes}).scalars().all()
        return {"agregadas": len(added)}

    @app.put('/api/v1/me/passed-courses')
    def put_progress(body:Progress,request:Request):
        found=session(request)
        if not found: return error('NO_SESSION',401)
        uid=found[1]['user_id']
        if not check_csrf(request,found[1]): return error('CSRF',403)
        codes=body.aprobadas+list(body.equivalencias)
        if len(set(body.aprobadas))!=len(body.aprobadas) or any(not isinstance(x,str) or not x or len(x)>64 for x in codes) or any(not v or len(v)>500 for v in body.equivalencias.values()): return error('INVALID_INPUT',422)
        with engine.begin() as c:
            profile=c.execute(text('SELECT curriculum_id,career_code FROM user_profile WHERE user_id=:uid FOR UPDATE'),{'uid':uid}).mappings().one()
            if not profile['career_code']: return error('NO_CAREER',409)
            curriculum=active_curriculum(c,profile['curriculum_id'],profile['career_code'])
            allowed=repo.progress_codes(c,curriculum,profile['career_code'])
            if not set(codes)<=allowed: return error('UNKNOWN_COURSE',400)
            params={'uid':uid,'allowed':sorted(allowed),'preserve':catalog_source=='authorized'}
            c.execute(text('DELETE FROM user_passed_course WHERE user_id=:uid AND (NOT :preserve OR course_code=ANY(:allowed))'),params)
            c.execute(text('DELETE FROM user_equivalence WHERE user_id=:uid AND (NOT :preserve OR course_code=ANY(:allowed))'),params)
            for code in body.aprobadas: c.execute(text('INSERT INTO user_passed_course(user_id,course_code) VALUES (:uid,:code)'),{'uid':uid,'code':code})
            for code,description in body.equivalencias.items(): c.execute(text('INSERT INTO user_equivalence(user_id,course_code,description) VALUES (:uid,:code,:description)'),{'uid':uid,'code':code,'description':description})
        return {'aprobadas':sorted(body.aprobadas),'equivalencias':body.equivalencias}

    teacher_preferences=('profesores_preferidos','profesores_evitar')

    @app.get('/api/v1/me/preferences')
    def get_preferences(request:Request):
        found=session(request)
        if not found: return error('NO_SESSION',401)
        with engine.connect() as c:
            stored=c.execute(text("SELECT data - 'horario_principal' FROM user_preference WHERE user_id=:uid"),{'uid':found[1]['user_id']}).scalar_one_or_none()
        if stored and catalog_source == 'authorized':
            for field in teacher_preferences:
                stored[field]=[name for name in stored.get(field,[]) if not TEACHER.fullmatch(name)]
        return stored or {'free_day':None,'minimize_days':False,'minimize_gaps':False,'preferred_ranges':[],'avoided_ranges':[],'dias_bloqueados':[],'profesores_preferidos':[],'profesores_evitar':[],'creditos_min':12,'creditos_max':16,'k':10}

    @app.put('/api/v1/me/preferences')
    def put_preferences(body:Preferences,request:Request):
        found=session(request)
        if not found: return error('NO_SESSION',401)
        if not check_csrf(request,found[1]): return error('CSRF',403)
        data=body.model_dump()
        if data['creditos_min']>data['creditos_max'] or any(not 0<=d<=6 for d in data['dias_bloqueados']) or any(r['inicio']>=r['fin'] for r in data['preferred_ranges']+data['avoided_ranges']) or any(len(n)>120 for n in data['profesores_preferidos']+data['profesores_evitar']): return error('INVALID_INPUT',422)
        with engine.begin() as c:
            persisted=data
            if catalog_source == 'authorized':
                uid=found[1]['user_id']
                c.execute(text('SELECT user_id FROM user_profile WHERE user_id=:uid FOR UPDATE'),{'uid':uid})
                previous=c.execute(text('SELECT data FROM user_preference WHERE user_id=:uid'),{'uid':uid}).scalar() or {}
                persisted=dict(data)
                for field in teacher_preferences:
                    historic=[name for name in previous.get(field,[]) if TEACHER.fullmatch(name)]
                    data[field]=[name for name in data[field] if not TEACHER.fullmatch(name)]
                    persisted[field]=data[field]+historic
            # Fusionar en PostgreSQL para que un cambio simultáneo del principal no se pierda.
            c.execute(text("""
                INSERT INTO user_preference(user_id,data) VALUES (:uid,CAST(:data AS jsonb))
                ON CONFLICT (user_id) DO UPDATE SET data=user_preference.data || EXCLUDED.data
            """), {'uid':found[1]['user_id'],'data':json.dumps(persisted)})
        return data

    @app.get('/health')
    def health(): return {'status':'ok'}

    @app.get('/ready')
    def ready():
        try:
            active=repo.published_snapshot(academic_term,catalog_source)
        except Exception as exc:
            obs.registrar('disponibilidad',obs.logging.ERROR,resultado='base_no_disponible',excepcion=type(exc).__name__)
            return error('DATABASE_NOT_READY',503)
        if not active:
            obs.registrar('disponibilidad',obs.logging.WARNING,resultado='catalogo_no_publicado',periodo=academic_term)
            return error('CATALOG_NOT_READY',503)
        try:  # el código de este despliegue necesita la migración 0006 (horarios de snapshots equivalentes)
            repo.check_schema()
        except Exception as exc:
            obs.registrar('disponibilidad',obs.logging.ERROR,resultado='esquema_desactualizado',excepcion=type(exc).__name__)
            return error('SCHEMA_NOT_READY',503)
        # «plataforma»: migración 0007 aplicada (cuentas completas, planes, reportes y administración).
        return {'status':'ready','entorno':environment,'solo_lectura':read_only,'periodo':active['term_id'],
                'snapshot':active['id'],'fuente':catalog_source,'plataforma':funciones.plataforma()}

    @app.get('/api/v1/internal/maintenance/purge',include_in_schema=False)
    def purge(request:Request):
        # Vercel Cron envía «Authorization: Bearer $CRON_SECRET». Sin secreto configurado no existe.
        supplied=request.headers.get('authorization','')
        if len(cron_secret)<32 or not hmac.compare_digest(supplied.encode(),('Bearer '+cron_secret).encode()):
            return error('NOT_FOUND',404)
        if read_only: return {'sesiones':0,'intentos':0,'solo_lectura':True}
        from api.maintenance import purge_expired
        sessions,attempts=purge_expired(engine)
        obs.registrar('mantenimiento',resultado='purga',sesiones=sessions,intentos=attempts)
        return {'sesiones':sessions,'intentos':attempts}

    def limite_simple(principal,maximo):
        key=hmac.new(rate_secret,principal.encode(),hashlib.sha256).hexdigest()
        with engine.begin() as c:
            if lock_and_check(c,[(key,maximo)]): return True
            record_attempt(c,[(key,maximo)])
        return False

    from api.cuentas import install_cuentas
    install_cuentas(app,engine,session=session,check_csrf=check_csrf,hasher=hasher,dummy=dummy,error=error,
                    token_hash=token_hash,rate_keys=rate_keys,lock_and_check=lock_and_check,
                    record_attempt=record_attempt,new_session=new_session,set_session=set_session,cookie=COOKIE,
                    funciones=funciones,profile_data=profile_data,vercel_proxy=vercel_proxy,
                    rate_limit_simple=limite_simple)

    from api.academic import install_academic
    install_academic(app,engine,session,check_csrf,rate_secret,vercel_proxy=vercel_proxy,
                     catalog_source=catalog_source,academic_term=academic_term,read_only=read_only)
    return app
