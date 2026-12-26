"""Atomic import of academic JSON catalogs with explicit provenance."""
import hashlib
import json
import re
from urllib.parse import urlsplit
from datetime import date
from services.requisitos import analizar, a_grupos, mezcla_sin_parentesis, RequisitoInvalido

# Copia de persistence.repository.CATALOG_SOURCES (sin importarlo: necesita SQLAlchemy y el contenedor MCP no
# incluye este módulo). integration_tests/test_admin.py comprueba que sean iguales.
CATALOG_SOURCES = ('synthetic', 'authorized')


def text(sql):
    """SQLAlchemy solo hace falta para escribir: ``validate`` funciona sin dependencias (adaptador de desarrollo)."""
    from sqlalchemy import text as sql_text
    return sql_text(sql)


class InvalidCatalog(ValueError):
    """Invalid input; errors deliberately omit input values."""

TEACHER = re.compile(r'Docente Sintético [0-9]{3,}')
# Catálogo funcional autorizado (solicitud del profesor del curso, 2026-12-02): nombres de docentes tal como
# los publica el catálogo de cursos. Solo letras, espacios y puntuación de nombres; nunca correos ni números.
TEACHER_AUTHORIZED = re.compile(r"[^\W\d_](?:[^\W\d_]|[ .,'’-]){1,118}[^\W\d_.]?", re.UNICODE)
OFFICIAL_OFFERING_URL = 'https://catalogodecursos.usfq.edu.ec'
OFFICIAL_CURRICULUM_URL = 'https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/'
DAYS = 'LMXJVSD'
MROOT = {'source','retrieved','note','careers','names'}
# Metadatos opcionales de procedencia por carrera (scripts/mallas): no cambian las reglas.
CROOT_INFO = {'colegio','nombre_banner','titulos_otorgados','titulo_publicado','creditos_totales_publicados',
              'guia_especializacion','fuente','consultado','verificacion','avisos','cohortes'}
CROOT = {'career','title','modality','courses'} | CROOT_INFO
COURSE_INFO = {'name_en','anio','estado_requisito','req_original','notas_minimas','creditos_publicados','estado_creditos'}
# Filas originales de la tabla de prerrequisitos de la malla digital (scripts/mallas/parsear.py): sus 7 columnas.
REQ_ORIGINAL_COLS = {'abre','conector','materia','curso','descripcion','nota','cierra'}
COURSE = {'code','name','credits','sem','req','placeholder'} | COURSE_INFO
CAREER_CODE = re.compile(r'[0-9][A-Z0-9]{2,5}')
REQ_STATES = {'verificado','publicado','sin_requisitos','casilla','no_interpretable','no_consultado'}
VERIFICATION = {'verificada_manualmente','extraida_automaticamente'}
# Carreras verificadas en v1.0: un catálogo autorizado nunca las pierde.
# Límite de tamaño de una expresión: acota la conversión a forma Y-de-O (CNF).
REQ_MAX_LEN, REQ_MAX_OPERATORS, REQ_MAX_GROUPS, REQ_MAX_ALTERNATIVES = 512, 40, 24, 40
OROOT = {'periodo','periodo_nombre','docentes','fuente','consultado','metodo','campos','ofertas'}
OFFER = {'codigo','codigo_catalogo','creditos','cupos','docente','docentes','horarios','inscritos','liga','lugar','nombre','nrc','paralelo','restricciones','tipo','vinculos','ubicaciones','campus','modalidad','sesion','bloques_publicados','cupos_desglose'}

def check(condition, code):
    if not condition: raise InvalidCatalog(code)

def mapping(obj, allowed, required):
    check(isinstance(obj,dict) and not (set(obj)-allowed) and required <= set(obj), 'FORMATO')

def string(value):
    return isinstance(value,str) and bool(value.strip()) and value == value.strip()

def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)

def reject_obvious_personal_data(value):
    """Conservative checks for obvious identifiers; not a privacy certification."""
    if isinstance(value,str):
        check(not re.search(r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b',value), 'DATO_PERSONAL')
        check(not re.search(r'(?<![A-Za-z0-9])\d{10}(?![A-Za-z0-9])',value), 'DATO_PERSONAL')
        check(not re.search(r'(?i)(?:password|passwd|token|api[_-]?key)\s*[=:]',value), 'DATO_PERSONAL')
    elif isinstance(value,dict):
        for key,item in value.items():
            reject_obvious_personal_data(key)
            reject_obvious_personal_data(item)
    elif isinstance(value,list):
        for item in value: reject_obvious_personal_data(item)


def short_text(value, limit=500):
    return string(value) and len(value) <= limit and '<' not in value and '>' not in value


def validate_cohorts(career, cohorts):
    """Una descarga no determina el año de ingreso. Solo se aceptan vínculos documentados."""
    check(isinstance(cohorts, dict) and len(cohorts) <= 300, 'COHORTE')
    fields = {'version', 'fuente', 'consultado'}
    for year, link in cohorts.items():
        check(isinstance(year, str) and re.fullmatch(r'(?:19|20|21)[0-9]{2}', year), 'COHORTE')
        mapping(link, fields, fields)
        version = link['version']
        check(version == 'actual' or (string(version) and re.fullmatch(r'[0-9a-f]{64}', version)), 'COHORTE')
        source = link['fuente']
        check(short_text(source) and not re.search(r'[\s\\\x00-\x1f]', source), 'COHORTE_FUENTE')
        try:
            url = urlsplit(source)
            day = date.fromisoformat(link['consultado'])
        except (TypeError, ValueError):
            raise InvalidCatalog('COHORTE') from None
        check(day.isoformat() == link['consultado'], 'COHORTE')
        official = OFFICIAL_CURRICULUM_URL + 'DetalleMallaCurricular/DetalleMalla?codigoCarrera=' + career
        check(source == official or (url.scheme == 'https' and url.netloc in ('usfq.edu.ec', 'www.usfq.edu.ec')
              and len(url.path) > 1 and not url.query and not url.fragment), 'COHORTE_FUENTE')


def validate_cohort_versions(connection, mallas, term, source):
    """Validar bajo el bloqueo del período. Ningún enlace puede leer un snapshot de otro origen."""
    references = {(career, link['version']) for career, data in mallas['careers'].items()
                  for link in data.get('cohortes', {}).values() if link['version'] != 'actual'}
    if not references:
        return
    rows = connection.execute(text(
        "SELECT DISTINCT c.code, cv.digest FROM catalog_snapshot s "
        "JOIN curriculum_snapshot cv ON cv.id=s.curriculum_id JOIN career c ON c.snapshot_id=cv.id "
        "WHERE s.term_id=:term AND s.source=:source AND s.status IN ('published','retired') "
        "AND cv.digest=ANY(:digests)"
    ), {'term': term, 'source': source, 'digests': sorted({digest for _, digest in references})})
    check(references <= {tuple(row) for row in rows}, 'COHORTE_VERSION')


def validate_career_info(v):
    validate_cohorts(v['career'], v.get('cohortes', {}))
    for key in ('colegio','nombre_banner','titulo_publicado','fuente','consultado'):
        check(key not in v or short_text(v[key]), 'CARRERA_INFO')
    check('fuente' not in v or v['fuente'].startswith(OFFICIAL_CURRICULUM_URL), 'PROCEDENCIA')
    check('verificacion' not in v or v['verificacion'] in VERIFICATION, 'CARRERA_INFO')
    check('creditos_totales_publicados' not in v or v['creditos_totales_publicados'] is None
          or (type(v['creditos_totales_publicados']) is int and v['creditos_totales_publicados'] >= 0), 'CARRERA_INFO')
    for key in ('titulos_otorgados','guia_especializacion','avisos'):
        check(key not in v or (isinstance(v[key],list) and len(v[key]) <= 200
                               and all(short_text(x, 1000) for x in v[key])), 'CARRERA_INFO')


def validate_course_info(course):
    state = course.get('estado_requisito', 'verificado')
    check(isinstance(state, str) and state in REQ_STATES, 'MATERIA_INFO')
    if state != 'verificado':
        check((state == 'casilla') == bool(course.get('placeholder')), 'MATERIA_INFO')
        check((state == 'publicado') == bool(course['req'].strip()), 'MATERIA_INFO')
    unknown = course.get('estado_requisito') in ('no_interpretable','no_consultado')
    check(not unknown or course['req'] == '', 'MATERIA_INFO')  # nunca se mezclan reglas y desconocimiento
    check('name_en' not in course or short_text(course['name_en']), 'MATERIA_INFO')
    check('anio' not in course or (type(course['anio']) is int and 1 <= course['anio'] <= 10), 'MATERIA_INFO')
    check('creditos_publicados' not in course or short_text(course['creditos_publicados'], 20), 'MATERIA_INFO')
    check('estado_creditos' not in course or course['estado_creditos'] == 'no_entero', 'MATERIA_INFO')
    if 'notas_minimas' in course:
        grades = course['notas_minimas']
        check(isinstance(grades,dict) and len(grades) <= 40
              and all(short_text(k, 40) and short_text(x, 10) for k,x in grades.items()), 'MATERIA_INFO')
    if 'req_original' in course:
        rows = course['req_original']
        check(isinstance(rows,list) and len(rows) <= 60 and all(isinstance(r,dict) and set(r) <= REQ_ORIGINAL_COLS
              and all(isinstance(x,str) and len(x) <= 200 and '<' not in x for x in r.values()) for r in rows),
              'MATERIA_INFO')


def validate_requirement(req):
    check(len(req) <= REQ_MAX_LEN and req.count('|') + req.count('&') <= REQ_MAX_OPERATORS, 'PRERREQUISITO_LIMITE')
    # El parser acepta precedencia implícita. La fuente pública no la documenta.
    check(not mezcla_sin_parentesis(list(req)), 'PRERREQUISITO_AMBIGUO')
    try: groups = a_grupos(analizar(req))
    except RequisitoInvalido: raise InvalidCatalog('PRERREQUISITO') from None
    check(len(groups) <= REQ_MAX_GROUPS and all(len(g) <= REQ_MAX_ALTERNATIVES for g in groups), 'PRERREQUISITO_LIMITE')


def validate(mallas, oferta, *, teacher_names='pseudonyms'):
    check(teacher_names in ('pseudonyms','authorized'), 'FORMATO')
    def teacher_ok(label):
        return bool(TEACHER.fullmatch(label) or (teacher_names=='authorized' and TEACHER_AUTHORIZED.fullmatch(label)))
    reject_obvious_personal_data(oferta)
    validate_curriculum(mallas)
    validate_offerings(oferta, teacher_ok)


def validate_curriculum(mallas):
    reject_obvious_personal_data(mallas)
    mapping(mallas,MROOT,{'source','retrieved','careers','names'})
    check(isinstance(mallas['careers'],dict) and mallas['careers'] and isinstance(mallas['names'],dict), 'MALLAS')
    for car, v in mallas['careers'].items():
        mapping(v,CROOT,{'career','title','modality','courses'})
        check(string(car) and CAREER_CODE.fullmatch(car) is not None and v['career']==car
              and isinstance(v['courses'],list) and v['courses'], 'CARRERA')
        validate_career_info(v)
        seen=set()
        for course in v['courses']:
            mapping(course,COURSE,{'code','name','credits','sem','req'})
            code=course['code']; check(string(code) and code not in seen and string(course['name']), 'MATERIA')
            check(type(course['credits']) is int and course['credits'] >= 0 and isinstance(course['req'],str), 'MATERIA')
            check(type(course['sem']) in (str,int) and re.fullmatch(r'(?:[1-9][0-9]?|V)', str(course['sem']))
                  and type(course.get('placeholder',False)) is bool, 'MATERIA')
            validate_requirement(course['req'])
            validate_course_info(course)
            seen.add(code)
    try: json_text(mallas)
    except (TypeError, ValueError): raise InvalidCatalog('FORMATO') from None


def validate_offerings(oferta, teacher_ok):
    mapping(oferta,OROOT,{'periodo','fuente','consultado','ofertas'})
    check(string(oferta['periodo']) and string(oferta['fuente']) and string(oferta['consultado']), 'PROCEDENCIA')
    check(isinstance(oferta['ofertas'],list) and bool(oferta['ofertas']), 'OFERTA_VACIA')
    seen=set()
    for row in oferta['ofertas']:
        mapping(row,OFFER,{'codigo','creditos','cupos','docente','docentes','horarios','inscritos','liga','nombre','nrc','restricciones','tipo','vinculos'})
        nrc=row['nrc']; check(string(nrc) and nrc not in seen and string(row['codigo']) and string(row['nombre']), 'NRC')
        seen.add(nrc)
        check(type(row['creditos']) is int and row['creditos']>=0, 'CREDITOS')
        check(all(row[k] is None or (type(row[k]) is int and row[k]>=0) for k in ('cupos','inscritos')), 'CUPOS')
        teachers=row['docentes']; check(isinstance(teachers,list) and all(isinstance(t,str) and teacher_ok(t) for t in teachers), 'DATO_PERSONAL')
        check(row['docente']==' / '.join(teachers), 'DATO_PERSONAL')
        check(isinstance(row['horarios'],list) and isinstance(row['vinculos'],list) and isinstance(row['restricciones'],dict), 'FORMATO')
        check(all(string(x) for x in row['vinculos']) and len(set(row['vinculos']))==len(row['vinculos']), 'VINCULO')
        check(all(string(k) and isinstance(v,list) and all(string(x) for x in v) for k,v in row['restricciones'].items()), 'RESTRICCION')
        check(isinstance(row['liga'],str) and isinstance(row['tipo'],str), 'FORMATO')
        check([part.strip() for part in row['liga'].split('|') if part.strip()] == row['vinculos'], 'VINCULO_INCONSISTENTE')
        if 'cupos_desglose' in row:
            seats=row['cupos_desglose']
            keys={'abiertos','abiertos_usados','reservados','reservados_usados'}
            mapping(seats,keys,keys)
            check(all(type(value) is int and value>=0 for value in seats.values()), 'CUPOS')
            check(seats['abiertos']+seats['reservados']==row['cupos'] and
                  seats['abiertos_usados']+seats['reservados_usados']==row['inscritos'], 'CUPOS_INCONSISTENTES')
        if 'bloques_publicados' in row:
            check(isinstance(row['bloques_publicados'],list), 'HORARIO')
            for block in row['bloques_publicados']:
                mapping(block,{'dias','inicio','fin','campus','edificio','aula','fecha_inicio','fecha_fin'},{'dias'})
                days=block['dias']
                check(isinstance(days,str) and all(day in DAYS for day in days), 'HORARIO')
                available_times=('inicio' in block and 'fin' in block)
                check(not days or available_times, 'HORARIO')
                if available_times:
                    check(0<=minute(block['inicio'])<minute(block['fin'])<=1440, 'HORARIO')
                try:
                    dates=[date.fromisoformat(block[key]) for key in ('fecha_inicio','fecha_fin') if key in block]
                    check(dates==sorted(dates), 'FECHAS_BLOQUE')
                except (TypeError,ValueError):
                    raise InvalidCatalog('FECHAS_BLOQUE') from None
                check(all(string(block[key]) for key in ('campus','edificio','aula') if key in block), 'UBICACION')
        for key in ('campus','modalidad','sesion'):
            check(key not in row or string(row[key]), 'UBICACION')
        if 'ubicaciones' in row:
            locations=row['ubicaciones']
            check(isinstance(locations,list) and len(locations)==len(row['horarios']), 'UBICACION')
            for location in locations:
                mapping(location,{'campus','edificio','aula'},set())
                check(all(string(value) for value in location.values()), 'UBICACION')
        intervals = []
        for meeting in row['horarios']:
            mapping(meeting,{'dias','inicio','fin'},{'dias','inicio','fin'})
            check(string(meeting['dias']) and all(d in DAYS for d in meeting['dias']) and len(set(meeting['dias']))==len(meeting['dias']), 'HORARIO')
            start,end=minute(meeting['inicio']),minute(meeting['fin'])
            check(0<=start<end<=1440, 'HORARIO')
            for day in meeting['dias']:
                check(all(day != d or start >= e or s >= end for d,s,e in intervals), 'HORARIO_SOLAPADO')
                intervals.append((day,start,end))
    try: json_text(oferta)
    except (TypeError,ValueError): raise InvalidCatalog('FORMATO') from None

def insert_offerings(c, sid, term, oferta):
    """Oferta normalizada en lotes (executemany con pipeline de psycopg)."""
    offerings, instructors, links, restrictions, meetings = [], [], [], [], []
    for row in oferta['ofertas']:
        nrc=row['nrc']
        offerings.append({'sid':sid,'term':term,'nrc':nrc,'code':row['codigo'],'raw':json_text(row),'credits':row['creditos'],
                          'capacity':row['cupos'],'enrolled':row['inscritos'],'component':row['tipo'],'link':row['liga'],
                          'state':'known' if row['horarios'] else 'unknown',
                          'restriction_state':'known' if row['restricciones'] else 'unknown'})
        instructors.extend({'sid':sid,'nrc':nrc,'pos':pos,'label':t} for pos,t in enumerate(row['docentes'],1))
        links.extend({'sid':sid,'nrc':nrc,'pos':pos,'code':link} for pos,link in enumerate(row['vinculos'],1))
        for kind,values in row['restricciones'].items():
            restrictions.extend({'sid':sid,'nrc':nrc,'kind':kind,'pos':pos,'value':v} for pos,v in enumerate(values,1))
        for meeting in row['horarios']:
            meetings.extend({'sid':sid,'nrc':nrc,'day':DAYS.index(day),'start':minute(meeting['inicio']),'end':minute(meeting['fin'])}
                            for day in meeting['dias'])
    statements=(
        ('INSERT INTO offering(snapshot_id,term_id,nrc,course_code,raw,credits,capacity,enrolled,component,link_raw,meeting_state,restriction_state) VALUES (:sid,:term,:nrc,:code,CAST(:raw AS jsonb),:credits,:capacity,:enrolled,:component,:link,:state,:restriction_state)',offerings),
        ('INSERT INTO offering_instructor(snapshot_id,nrc,position,label) VALUES (:sid,:nrc,:pos,:label)',instructors),
        ('INSERT INTO offering_link(snapshot_id,nrc,position,code) VALUES (:sid,:nrc,:pos,:code)',links),
        ('INSERT INTO offering_restriction(snapshot_id,nrc,kind,position,value) VALUES (:sid,:nrc,:kind,:pos,:value)',restrictions),
        ('INSERT INTO meeting(snapshot_id,nrc,day,start_minute,end_minute) VALUES (:sid,:nrc,:day,:start,:end)',meetings),
    )
    for sql,rows in statements:
        if rows: c.execute(text(sql),rows)


def insert_curriculum(c, mid, mallas):
    """Filas normalizadas de la malla en lotes (executemany): ~70 carreras en pocas idas a la base."""
    careers, courses, groups, alternatives = [], [], [], []
    for car,v in mallas['careers'].items():
        careers.append({'id':mid,'code':car,'title':v['title'],'modality':v['modality']})
        for course in v['courses']:
            courses.append({'id':mid,'career':car,'code':course['code'],'name':course['name'],'credits':course['credits'],
                            'semester':str(course['sem']),'requirement':course['req'],'placeholder':course.get('placeholder',False)})
            for group_pos, group in enumerate(a_grupos(analizar(course['req'])),1):
                params={'id':mid,'career':car,'course':course['code'],'group':group_pos}
                groups.append(params)
                alternatives.extend(dict(params,position=pos,code=code) for pos,code in enumerate(group,1))
    statements=(
        ('INSERT INTO career(snapshot_id,code,title,modality) VALUES (:id,:code,:title,:modality) ON CONFLICT DO NOTHING',careers),
        ('INSERT INTO curriculum_course(snapshot_id,career_code,code,name,credits,semester,requirement,placeholder) VALUES (:id,:career,:code,:name,:credits,:semester,:requirement,:placeholder) ON CONFLICT DO NOTHING',courses),
        ('INSERT INTO requirement_group(snapshot_id,career_code,course_code,position) VALUES (:id,:career,:course,:group) ON CONFLICT DO NOTHING',groups),
        ('INSERT INTO requirement_alternative(snapshot_id,career_code,course_code,group_position,position,code) VALUES (:id,:career,:course,:group,:position,:code) ON CONFLICT DO NOTHING',alternatives),
    )
    for sql,rows in statements:
        if rows: c.execute(text(sql),rows)


def minute(value):
    check(isinstance(value,str) and re.fullmatch(r'\d{1,2}:\d{2}',value) is not None, 'HORARIO')
    hour, minute_part=map(int,value.split(':'))
    check(minute_part < 60 and hour <= 24, 'HORARIO')
    return hour*60+minute_part

def _import_catalog(engine,mallas,oferta,*,expected_offerings,expected_courses,teacher_names='pseudonyms',catalog_source='synthetic',base_snapshot=None):
    check(catalog_source in CATALOG_SOURCES, 'PROCEDENCIA')
    validate(mallas,oferta,teacher_names=teacher_names)
    if catalog_source == 'authorized':
        check(teacher_names == 'authorized', 'PROCEDENCIA')
        check(oferta['fuente'].split()[0].rstrip('/') == OFFICIAL_OFFERING_URL, 'PROCEDENCIA')
        check(mallas['source'].startswith(OFFICIAL_CURRICULUM_URL) and string(mallas['retrieved']), 'PROCEDENCIA')
        check(not any(TEACHER.fullmatch(name) for row in oferta['ofertas'] for name in row['docentes']),
              'DOCENTE_SINTETICO')
    check(type(expected_offerings) is int and expected_offerings > 0 and len(oferta['ofertas']) == expected_offerings, 'CONTEO_OFERTAS')
    check(isinstance(expected_courses,dict) and set(expected_courses) == set(mallas['careers']) and all(type(n) is int and n > 0 and len(mallas['careers'][career]['courses']) == n for career,n in expected_courses.items()), 'CONTEO_MALLAS')
    mraw,oraw=json_text(mallas),json_text(oferta)
    mh=hashlib.sha256(mraw.encode()).hexdigest()
    digest=hashlib.sha256((mraw+'\n'+oraw).encode()).hexdigest()
    term=oferta['periodo']
    with engine.begin() as c:
        c.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:term, 0))'),{'term':term})
        c.execute(text('INSERT INTO academic_term(id) VALUES (:term) ON CONFLICT DO NOTHING'),{'term':term})
        if base_snapshot is not None:  # republicación de mallas: la oferta publicada no cambió mientras tanto
            current=c.execute(text("SELECT id FROM catalog_snapshot WHERE term_id=:term AND source=:source AND status='published'"),
                              {'term':term,'source':catalog_source}).scalar_one_or_none()
            check(current == base_snapshot, 'CATALOGO_CAMBIO')
        validate_cohort_versions(c, mallas, term, catalog_source)
        # Ninguna carrera elegida por un usuario puede desaparecer del catálogo (antes: 1CMP y 1MAC fijas).
        in_use=set(c.execute(text('SELECT DISTINCT career_code FROM user_profile WHERE career_code IS NOT NULL')).scalars())
        check(in_use <= set(mallas['careers']), 'CARRERA_EN_USO')
        mid,created=c.execute(text('INSERT INTO curriculum_snapshot(digest,raw) VALUES (:digest,CAST(:raw AS jsonb)) ON CONFLICT (digest) DO UPDATE SET digest=EXCLUDED.digest RETURNING id, (xmax = 0) AS created'),{'digest':mh,'raw':mraw}).one()
        if created:  # una malla ya importada (mismo digest) no se vuelve a escribir: idempotente
            insert_curriculum(c,mid,mallas)
        existing=c.execute(text("SELECT id FROM catalog_snapshot WHERE term_id=:term AND source=:source AND digest=:digest"),{'term':term,'source':catalog_source,'digest':digest}).scalar_one_or_none()
        if existing is None:
            sid=c.execute(text("INSERT INTO catalog_snapshot(term_id,source,digest,curriculum_id,raw) VALUES (:term,:source,:digest,:mid,CAST(:raw AS jsonb)) RETURNING id"),{'term':term,'source':catalog_source,'digest':digest,'mid':mid,'raw':oraw}).scalar_one()
            insert_offerings(c,sid,term,oferta)
            c.execute(text('INSERT INTO import_run(snapshot_id,source,offering_count) VALUES (:id,:source,:count)'),{'id':sid,'source':oferta['fuente'],'count':len(oferta['ofertas'])})
        else: sid=existing
        if catalog_source == 'synthetic':
            authorized = c.execute(text(
                "SELECT 1 FROM catalog_snapshot WHERE term_id=:term AND status='published' AND source='authorized'"
            ), {'term':term}).scalar()
            check(not authorized, 'CATALOGO_AUTORIZADO_PUBLICADO')
        c.execute(text("UPDATE catalog_snapshot SET status='retired' WHERE term_id=:term AND status='published' AND id<>:id"),{'term':term,'id':sid})
        c.execute(text("UPDATE catalog_snapshot SET status='published' WHERE id=:id"),{'id':sid})
        return sid


def published_offer(engine, term, catalog_source):
    """Oferta (raw) del snapshot publicado de ``term``; ``(None, None)`` si no hay."""
    with engine.connect() as c:
        row=c.execute(text("SELECT id, raw FROM catalog_snapshot WHERE term_id=:term AND source=:source AND status='published'"),
                      {'term':term,'source':catalog_source}).mappings().first()
    return (row['id'], row['raw']) if row else (None, None)


def republish_curriculum(engine, mallas, *, term, expected_courses, catalog_source='authorized', expected_offerings=None):
    """Publica mallas nuevas reutilizando la oferta ya publicada del período.

    No vuelve a leer la oferta de ninguna fuente externa ni de archivos privados:
    copia la del snapshot publicado. Si la oferta publicada cambia durante la
    operación, se rechaza (``CATALOGO_CAMBIO``) y no se publica nada.
    """
    check(catalog_source in CATALOG_SOURCES, 'PROCEDENCIA')
    base, oferta = published_offer(engine, term, catalog_source)
    check(base is not None, 'SIN_OFERTA_PUBLICADA')
    count = len(oferta['ofertas']) if expected_offerings is None else expected_offerings
    sid = import_catalog(engine, mallas, oferta, expected_offerings=count, expected_courses=expected_courses,
                         teacher_names='authorized' if catalog_source == 'authorized' else 'pseudonyms',
                         catalog_source=catalog_source, base_snapshot=base)
    return sid, base, len(oferta['ofertas'])


def import_catalog(engine,mallas,oferta,*,expected_offerings,expected_courses,teacher_names='pseudonyms',catalog_source='synthetic',base_snapshot=None):
    """Record only an allowlisted failure category, separately from the import."""
    try:
        return _import_catalog(engine,mallas,oferta,expected_offerings=expected_offerings,expected_courses=expected_courses,teacher_names=teacher_names,catalog_source=catalog_source,base_snapshot=base_snapshot)
    except Exception as exc:
        category = 'validation' if isinstance(exc, InvalidCatalog) else 'storage'
        try:
            with engine.begin() as connection:
                connection.execute(text('INSERT INTO import_failure(category) VALUES (:category)'), {'category': category})
        except Exception:
            # A database outage cannot be recorded in the unavailable database.
            pass
        raise
