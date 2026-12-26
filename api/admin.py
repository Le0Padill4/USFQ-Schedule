"""Panel de administración protegido y reportes de estudiantes (requieren la migración 0007).

Autorización real en el backend: cada ruta /admin exige sesión + fila ``app_role(role='admin')``; la web solo
oculta el enlace. Las acciones con efecto (publicar o restaurar un snapshot, cambiar el estado de un reporte)
quedan en ``admin_audit``. Publicar pasa por ``usfq_publicar_snapshot`` (SECURITY DEFINER): el rol de la API no
puede cambiar ``catalog_snapshot`` por su cuenta.

Privacidad: las métricas son agregadas y cualquier grupo con menos de ``K_ANONIMATO`` estudiantes se agrupa
como «otras»; los reportes se muestran sin usuario. Validar una importación no escribe nada.
"""
from __future__ import annotations

import json
import os
from typing import Literal

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from api.actividad import resumen as actividad_agregada

K_ANONIMATO = 5
TIPOS = Literal['materia', 'requisito', 'horario', 'experiencia', 'otro']
ESTADOS = Literal['abierto', 'en_revision', 'resuelto', 'descartado']


class NuevoReporte(BaseModel):
    model_config = ConfigDict(extra='forbid')
    tipo: TIPOS
    mensaje: str = Field(min_length=5, max_length=1000)
    carrera: str | None = Field(default=None, max_length=10)
    materia: str | None = Field(default=None, max_length=40)
    nrc: str | None = Field(default=None, max_length=40)


class CambioReporte(BaseModel):
    model_config = ConfigDict(extra='forbid')
    estado: ESTADOS
    nota: str = Field(default='', max_length=1000)


class Validacion(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mallas: dict
    oferta: dict


def _reporte(r, propio=False):
    d = {'id': r['id'], 'tipo': r['kind'], 'carrera': r['career_code'], 'materia': r['course_code'], 'nrc': r['nrc'],
         'mensaje': r['message'], 'estado': r['status'], 'creado': r['created_at'].isoformat(),
         'actualizado': r['updated_at'].isoformat()}
    if propio or r.get('admin_note'):
        d['nota'] = r.get('admin_note') or ''
    return d


def install_admin(router, *, engine, identity, rate_limit, funciones, ApiFailure, catalog_source, academic_term):
    def plataforma():
        if not funciones.plataforma():
            raise ApiFailure('FEATURE_NOT_READY', 503)

    def administrador(request, write=False):
        uid = identity(request, write)
        plataforma()
        with engine.connect() as c:
            fila = c.execute(text("SELECT u.username FROM app_role r JOIN app_user u ON u.id=r.user_id "
                                  "WHERE r.user_id=:u AND r.role='admin'"), {'u': uid}).first()
        if fila is None:
            raise ApiFailure('FORBIDDEN', 403)
        return uid, fila[0]

    def auditar(c, uid, nombre, accion, objetivo, detalle):
        c.execute(text('INSERT INTO admin_audit(actor_id, actor_name, action, target, detail) '
                       'VALUES (:u, :n, :a, :t, CAST(:d AS jsonb))'),
                  {'u': uid, 'n': nombre, 'a': accion, 't': objetivo, 'd': json.dumps(detalle)})

    # ------------------------------------------------------------ reportes de estudiantes
    @router.post('/me/reports', status_code=201)
    def crear_reporte(body: NuevoReporte, request: Request):
        uid = identity(request, True)
        plataforma()
        rate_limit('reporte:' + str(uid), 3)
        with engine.begin() as c:
            r = c.execute(text('INSERT INTO feedback_report(user_id, kind, career_code, course_code, nrc, message) '
                               'VALUES (:u, :k, :c, :m, :n, :t) RETURNING *'),
                          {'u': uid, 'k': body.tipo, 'c': body.carrera or None, 'm': body.materia or None,
                           'n': body.nrc or None, 't': body.mensaje.strip()}).mappings().one()
        return _reporte(r, propio=True)

    @router.get('/me/reports')
    def mis_reportes(request: Request):
        uid = identity(request)
        if not funciones.plataforma():
            return {'disponible': False, 'reportes': []}
        with engine.connect() as c:
            filas = c.execute(text('SELECT * FROM feedback_report WHERE user_id=:u ORDER BY created_at DESC LIMIT 50'),
                              {'u': uid}).mappings().all()
        return {'disponible': True, 'reportes': [_reporte(r, propio=True) for r in filas]}

    # ------------------------------------------------------------ panel
    @router.get('/admin/status')
    def estado(request: Request):
        uid = identity(request)
        if not funciones.plataforma():
            return {'admin': False, 'disponible': False}
        with engine.connect() as c:
            es = c.execute(text("SELECT 1 FROM app_role WHERE user_id=:u AND role='admin'"), {'u': uid}).first()
        return {'admin': es is not None, 'disponible': True}

    @router.get('/admin/overview')
    def resumen(request: Request):
        uid, _ = administrador(request)
        with engine.connect() as c:
            snaps = c.execute(text(
                'SELECT s.id, s.term_id, s.source, s.status, s.created_at, s.curriculum_id, '
                '(SELECT count(*) FROM offering o WHERE o.snapshot_id=s.id) AS ofertas, '
                '(SELECT count(*) FROM career k WHERE k.snapshot_id=s.curriculum_id) AS carreras '
                'FROM catalog_snapshot s ORDER BY s.created_at DESC, s.id DESC LIMIT 20')).mappings().all()
            periodos = c.execute(text(
                "SELECT t.id, count(s.id) AS snapshots, bool_or(s.status='published') AS publicado "
                'FROM academic_term t LEFT JOIN catalog_snapshot s ON s.term_id=t.id GROUP BY t.id ORDER BY t.id DESC'
            )).mappings().all()
            actividad = actividad_agregada(c)
            usuarios = c.execute(text('SELECT count(*) FROM app_user')).scalar_one()
            con_carrera = c.execute(text('SELECT career_code, count(*) AS n FROM user_profile '
                                         'WHERE career_code IS NOT NULL GROUP BY career_code')).all()
            horarios = c.execute(text('SELECT count(*) FROM saved_schedule')).scalar_one()
            planes = c.execute(text('SELECT count(*) FROM career_plan')).scalar_one()
            reportes = dict(c.execute(text('SELECT status, count(*) FROM feedback_report GROUP BY status')).all())
            try:
                fallos = [dict(r) for r in c.execute(text('SELECT * FROM usfq_admin_fallos_importacion(:u)'),
                                                    {'u': uid}).mappings().all()]
            except DBAPIError:
                fallos = None
        visibles = sorted(((k, n) for k, n in con_carrera if n >= K_ANONIMATO), key=lambda x: (-x[1], x[0]))
        otras = sum(n for _, n in con_carrera if n < K_ANONIMATO)
        return {
            'entorno': os.environ.get('VERCEL_ENV') or os.environ.get('USFQ_ENV') or 'local',
            'version': (os.environ.get('VERCEL_GIT_COMMIT_SHA') or '')[:7] or None,
            'periodo_configurado': academic_term, 'fuente_catalogo': catalog_source,
            'configuracion': {'cron_secret': bool(os.environ.get('CRON_SECRET')), 'plataforma': True},
            'snapshots': [{'id': s['id'], 'periodo': s['term_id'], 'fuente': s['source'], 'estado': s['status'],
                           'creado': s['created_at'].isoformat(), 'ofertas': s['ofertas'], 'carreras': s['carreras']}
                          for s in snaps],
            'periodos': [{'id': p['id'], 'snapshots': p['snapshots'], 'publicado': bool(p['publicado'])}
                         for p in periodos],
            'actividad': actividad,
            'metricas': {'usuarios': usuarios, 'horarios_guardados': horarios, 'planes': planes,
                         'k_anonimato': K_ANONIMATO,
                         'por_carrera': [{'carrera': k, 'estudiantes': n} for k, n in visibles] +
                                        ([{'carrera': 'otras', 'estudiantes': otras}] if otras else [])},
            'reportes': {e: reportes.get(e, 0) for e in ('abierto', 'en_revision', 'resuelto', 'descartado')},
            'fallos_importacion': fallos,
        }

    @router.get('/admin/reports')
    def reportes(request: Request, estado: ESTADOS | None = None):
        administrador(request)
        with engine.connect() as c:
            filas = c.execute(text('SELECT * FROM feedback_report WHERE (CAST(:e AS text) IS NULL OR status=:e) '
                                   'ORDER BY created_at DESC LIMIT 200'), {'e': estado}).mappings().all()
        return {'reportes': [_reporte(r) for r in filas]}

    @router.patch('/admin/reports/{rid}')
    def cambiar_reporte(rid: int, body: CambioReporte, request: Request):
        uid, nombre = administrador(request, True)
        with engine.begin() as c:
            previo = c.execute(text('SELECT status FROM feedback_report WHERE id=:id FOR UPDATE'),
                               {'id': rid}).scalar_one_or_none()
            if previo is None:
                raise ApiFailure('NOT_FOUND', 404)
            r = c.execute(text('UPDATE feedback_report SET status=:e, admin_note=:n, updated_at=now() WHERE id=:id '
                               'RETURNING *'), {'id': rid, 'e': body.estado, 'n': body.nota or None}).mappings().one()
            auditar(c, uid, nombre, 'reporte_estado', f'feedback_report:{rid}', {'de': previo, 'a': body.estado})
        return _reporte(r)

    @router.get('/admin/audit')
    def auditoria(request: Request):
        administrador(request)
        with engine.connect() as c:
            filas = c.execute(text('SELECT id, actor_name, action, target, detail, created_at FROM admin_audit '
                                   'ORDER BY created_at DESC, id DESC LIMIT 100')).mappings().all()
        return {'eventos': [{'id': r['id'], 'actor': r['actor_name'], 'accion': r['action'], 'objetivo': r['target'],
                             'detalle': r['detail'], 'fecha': r['created_at'].isoformat()} for r in filas]}

    @router.post('/admin/snapshots/{sid}/publish')
    def publicar(sid: int, request: Request):
        """Publica un snapshot preparado o RESTAURA uno retirado. Nunca deja sin carrera a un estudiante."""
        uid, _ = administrador(request, True)
        try:
            with engine.begin() as c:
                anterior = c.execute(text('SELECT usfq_publicar_snapshot(:s, :u)'), {'s': sid, 'u': uid}).scalar_one()
        except DBAPIError as exc:
            mensaje = str(getattr(exc, 'orig', exc))
            for codigo, estado_http in (('NO_ADMIN', 403), ('SNAPSHOT_NO_PUBLICABLE', 409),
                                        ('CARRERA_EN_USO', 409)):
                if codigo in mensaje:
                    raise ApiFailure('FORBIDDEN' if codigo == 'NO_ADMIN' else codigo, estado_http) from None
            raise
        return {'publicado': sid, 'anterior': anterior}

    @router.post('/admin/imports/validate')
    def validar_importacion(body: Validacion, request: Request):
        """Revisión en seco de un catálogo autorizado: no escribe nada, solo dice qué cambiaría."""
        administrador(request, True)
        from persistence.catalog_import import InvalidCatalog, validate
        try:
            validate(body.mallas, body.oferta, teacher_names='authorized')
        except InvalidCatalog as exc:
            return {'valido': False, 'codigo': str(exc)}
        lista = body.mallas.get('careers') or {}
        lista = list(lista.values()) if isinstance(lista, dict) else list(lista)
        carreras = {c['career'] for c in lista}
        nrcs = {str(o['nrc']) for o in body.oferta.get('ofertas', [])}
        with engine.connect() as c:
            pub = c.execute(text("SELECT id, curriculum_id, term_id FROM catalog_snapshot WHERE status='published' "
                                 'AND term_id=:t ORDER BY created_at DESC LIMIT 1'),
                            {'t': body.oferta.get('periodo')}).mappings().first()
            antes_carreras, antes_nrcs = set(), set()
            if pub:
                antes_carreras = set(c.execute(text('SELECT code FROM career WHERE snapshot_id=:s'),
                                               {'s': pub['curriculum_id']}).scalars())
                antes_nrcs = set(c.execute(text('SELECT nrc FROM offering WHERE snapshot_id=:s'),
                                           {'s': pub['id']}).scalars())
            en_uso = set(c.execute(text('SELECT DISTINCT career_code FROM user_profile '
                                        'WHERE career_code IS NOT NULL')).scalars())
        quitadas = sorted(antes_carreras - carreras)
        return {
            'valido': True, 'periodo': body.oferta.get('periodo'), 'hay_publicado': pub is not None,
            'resumen': {'carreras': len(carreras), 'materias': sum(len(c.get('courses', [])) for c in lista),
                        'ofertas': len(nrcs)},
            'cambios': {'carreras_nuevas': sorted(carreras - antes_carreras), 'carreras_quitadas': quitadas,
                        'carreras_quitadas_en_uso': len(set(quitadas) & en_uso),
                        'nrc_nuevos': len(nrcs - antes_nrcs), 'nrc_retirados': len(antes_nrcs - nrcs)},
            'aviso': 'Validación en seco: no se importó ni publicó nada. La importación se hace con la CLI autorizada.',
        }
