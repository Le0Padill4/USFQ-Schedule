"""Cuentas completas: sesiones, exportación, eliminación y recuperación con códigos de un solo uso.

- Nunca se devuelve un hash, un token de sesión ni un código ya generado.
- La recuperación no usa correo (no se inventan correos para cuentas existentes ni se contrata un
  servicio): el estudiante genera 10 códigos de un solo uso y **verifica el canal** escribiendo uno
  de vuelta. Recuperar exige usuario + código; usa el mismo límite de intentos que el inicio de sesión.
- Eliminar exige la contraseña y escribir el usuario. Borra la cuenta y todo lo suyo (cascada); los
  reportes enviados quedan anónimos (``ON DELETE SET NULL``) para no perder la corrección del catálogo.
"""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import UTC, datetime

from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from api.client_ip import client_ip

ALFABETO = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # sin 0/O ni 1/I
CODIGOS = 10
SESION_ID = re.compile(r'^[0-9a-f]{20}$')


def contexto_horario_privado(fila):
    if fila['second_career'] is None:
        return {}
    return {'carrera': fila['primary_career'], 'segunda_carrera': fila['second_career'],
            'aprobadas_segunda': fila['second_passed']}


class _Entrada(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Clave(_Entrada):
    password: str = Field(min_length=1, max_length=128)


class Eliminar(Clave):
    confirmacion: str = Field(min_length=3, max_length=40)


class Codigo(_Entrada):
    codigo: str = Field(min_length=12, max_length=20)


class Recuperar(_Entrada):
    usuario: str = Field(min_length=3, max_length=40)
    codigo: str = Field(min_length=12, max_length=20)
    nueva: str = Field(min_length=10, max_length=128)


def nuevo_codigo() -> str:
    c = ''.join(secrets.choice(ALFABETO) for _ in range(12))
    return f'{c[:4]}-{c[4:8]}-{c[8:]}'


def normalizar(codigo: str) -> str:
    return re.sub(r'[\s-]', '', codigo).upper()


def sesion_id(token_hash: str) -> str:
    """Identificador público de una sesión: no permite reconstruir el token ni su hash."""
    return hashlib.sha256(('sesion:' + token_hash).encode('ascii')).hexdigest()[:20]


def install_cuentas(app, engine, *, session, check_csrf, hasher, dummy, error, token_hash, rate_keys,
                    lock_and_check, record_attempt, new_session, set_session, cookie, funciones,
                    profile_data, vercel_proxy, rate_limit_simple):

    def autenticado(request, escribir=False):
        found = session(request)
        if not found:
            return None, error('NO_SESSION', 401)
        if escribir and not check_csrf(request, found[1]):
            return None, error('CSRF', 403)
        return found, None

    def verificar_clave(c, data, password, ip):
        keys = rate_keys(data['username'], ip)
        if lock_and_check(c, keys):
            return error('TOO_MANY_ATTEMPTS', 429)
        actual = c.execute(text('SELECT password_hash FROM app_user WHERE id=:uid FOR UPDATE'),
                           {'uid': data['user_id']}).scalar_one()
        try:
            valida = hasher.verify(actual, password)
        except (VerifyMismatchError, InvalidHashError):
            valida = False
        if not valida:
            record_attempt(c, keys)
            return error('INVALID_CREDENTIALS', 401)
        return None

    def borrar_cookie(response):
        response.delete_cookie(cookie, path='/', secure=True, httponly=True, samesite='lax')
        return response

    # ------------------------------------------------------------------ sesiones
    @app.get('/api/v1/me/sessions')
    def sesiones(request: Request):
        found, fallo = autenticado(request)
        if fallo:
            return fallo
        raw, data = found
        actual = token_hash(raw)
        with engine.connect() as c:
            filas = c.execute(text('SELECT token_hash, created_at, expires_at FROM user_session '
                                   'WHERE user_id=:uid AND expires_at>now() ORDER BY created_at DESC'),
                              {'uid': data['user_id']}).mappings().all()
        return {'sesiones': [{'id': sesion_id(f['token_hash']), 'creada': f['created_at'].isoformat(),
                              'expira': f['expires_at'].isoformat(), 'actual': f['token_hash'] == actual}
                             for f in filas]}

    @app.delete('/api/v1/me/sessions/{sid}')
    def cerrar_sesion(sid: str, request: Request):
        found, fallo = autenticado(request, True)
        if fallo:
            return fallo
        if not SESION_ID.fullmatch(sid):
            return error('NOT_FOUND', 404)
        raw, data = found
        with engine.begin() as c:
            hashes = c.execute(text('SELECT token_hash FROM user_session WHERE user_id=:uid'),
                               {'uid': data['user_id']}).scalars().all()
            objetivo = next((h for h in hashes if sesion_id(h) == sid), None)
            if objetivo is None:
                return error('NOT_FOUND', 404)
            c.execute(text('DELETE FROM user_session WHERE token_hash=:h AND user_id=:uid'),
                      {'h': objetivo, 'uid': data['user_id']})
        response = Response(status_code=204)
        return borrar_cookie(response) if objetivo == token_hash(raw) else response

    @app.post('/api/v1/me/sessions/revoke-others')
    def cerrar_otras(request: Request):
        found, fallo = autenticado(request, True)
        if fallo:
            return fallo
        raw, data = found
        with engine.begin() as c:
            n = c.execute(text('DELETE FROM user_session WHERE user_id=:uid AND token_hash<>:h'),
                          {'uid': data['user_id'], 'h': token_hash(raw)}).rowcount
        return {'cerradas': n}

    # ------------------------------------------------------------------ exportación
    @app.get('/api/v1/me/export')
    def exportar(request: Request):
        found, fallo = autenticado(request)
        if fallo:
            return fallo
        data = found[1]
        uid = data['user_id']
        if rate_limit_simple('export:' + str(uid), 5):
            return error('TOO_MANY_ATTEMPTS', 429)
        with engine.connect() as c:
            creada = c.execute(text('SELECT created_at FROM app_user WHERE id=:uid'), {'uid': uid}).scalar_one()
            aprobadas = c.execute(text('SELECT course_code FROM user_passed_course WHERE user_id=:uid '
                                       'ORDER BY course_code'), {'uid': uid}).scalars().all()
            equivalencias = dict(c.execute(text('SELECT course_code, description FROM user_equivalence '
                                                'WHERE user_id=:uid ORDER BY course_code'), {'uid': uid}).all())
            preferencias = c.execute(text('SELECT data FROM user_preference WHERE user_id=:uid'),
                                     {'uid': uid}).scalar_one_or_none()
            horarios = c.execute(text(
                "SELECT h.id, h.name, h.origin, h.score, h.created_at, s.term_id, "
                "d.primary_career, d.second_career, d.second_passed, "
                "EXISTS (SELECT 1 FROM schedule_simulation m WHERE m.schedule_id=h.id) AS simulated, "
                "COALESCE(array_agg(o.nrc ORDER BY o.nrc) FILTER (WHERE o.nrc IS NOT NULL), CAST(ARRAY[] AS text[])) "
                "AS nrcs FROM saved_schedule h JOIN catalog_snapshot s ON s.id=h.snapshot_id "
                "LEFT JOIN schedule_dual d ON d.schedule_id=h.id "
                "LEFT JOIN saved_schedule_offering o ON o.schedule_id=h.id WHERE h.user_id=:uid "
                "GROUP BY h.id, s.term_id, d.schedule_id ORDER BY h.created_at"), {'uid': uid}).mappings().all()
            semestres = {t: dict(d, revision=v) for t, v, d in c.execute(text(
                'SELECT term_id, revision, data FROM semester_workspace WHERE user_id=:uid'), {'uid': uid})}
            extra = {'semestres': semestres}
            from api import perfil_doble
            if perfil_doble.disponible(c):
                carrera, doble = perfil_doble.leer(c, uid)
                extra['perfil_doble'] = perfil_doble.consultar(carrera, doble, exportar=True)
            if funciones.plataforma():
                extra['planes'] = [dict(nombre=p['name'], carrera=p['career_code'], datos=p['data'],
                                        creado=p['created_at'].isoformat(), actualizado=p['updated_at'].isoformat())
                                   for p in c.execute(text('SELECT name, career_code, data, created_at, updated_at '
                                                           'FROM career_plan WHERE user_id=:uid ORDER BY created_at'),
                                                      {'uid': uid}).mappings()]
                extra['reportes'] = [dict(tipo=r['kind'], carrera=r['career_code'], materia=r['course_code'],
                                          nrc=r['nrc'], mensaje=r['message'], estado=r['status'],
                                          creado=r['created_at'].isoformat())
                                     for r in c.execute(text('SELECT kind, career_code, course_code, nrc, message, '
                                                             'status, created_at FROM feedback_report '
                                                             'WHERE user_id=:uid ORDER BY created_at'),
                                                        {'uid': uid}).mappings()]
                rec = c.execute(text('SELECT r.confirmed_at, count(k.position) FILTER (WHERE k.used_at IS NULL) '
                                     'AS restantes FROM user_recovery r LEFT JOIN user_recovery_code k '
                                     'ON k.user_id=r.user_id WHERE r.user_id=:uid GROUP BY r.confirmed_at'),
                                {'uid': uid}).mappings().first()
                extra['recuperacion'] = {'activa': bool(rec), 'verificada': bool(rec and rec['confirmed_at']),
                                         'codigos_restantes': rec['restantes'] if rec else 0}
        documento = {
            'formato': 'usfq-schedule-exportacion@1',
            'exportado': datetime.now(UTC).isoformat(),
            'cuenta': {'usuario': data['username'], 'creada': creada.isoformat()},
            'perfil': profile_data(uid),
            'progreso': {'aprobadas': aprobadas, 'equivalencias': equivalencias},
            'preferencias': preferencias or {},
            'horarios': [{'nombre': h['name'], 'periodo': h['term_id'], 'nrcs': list(h['nrcs']),
                          'origen': h['origin'], 'simulacion': h['simulated'], 'puntaje': h['score'],
                          'creado': h['created_at'].isoformat(), **contexto_horario_privado(h)}
                         for h in horarios],
            **extra,
        }
        nombre = f"usfq-schedule-{data['username']}.json"
        return JSONResponse(documento, headers={'Content-Disposition': f'attachment; filename="{nombre}"'})

    # ------------------------------------------------------------------ eliminación
    @app.post('/api/v1/me/account/delete')
    def eliminar(body: Eliminar, request: Request):
        found, fallo = autenticado(request, True)
        if fallo:
            return fallo
        data = found[1]
        if body.confirmacion.strip().lower() != data['username']:
            return error('CONFIRMATION_MISMATCH', 422)
        with engine.begin() as c:
            fallo = verificar_clave(c, data, body.password, client_ip(request, vercel=vercel_proxy))
            if fallo:
                return fallo
            c.execute(text('DELETE FROM app_user WHERE id=:uid'), {'uid': data['user_id']})
        return borrar_cookie(Response(status_code=204))

    # ------------------------------------------------------------------ recuperación
    def plataforma_lista():
        return None if funciones.plataforma() else error('FEATURE_NOT_READY', 503)

    @app.get('/api/v1/me/recovery')
    def estado_recuperacion(request: Request):
        found, fallo = autenticado(request)
        if fallo:
            return fallo
        if not funciones.plataforma():
            return {'disponible': False, 'activa': False, 'verificada': False, 'restantes': 0}
        with engine.connect() as c:
            rec = c.execute(text('SELECT r.confirmed_at, count(k.position) FILTER (WHERE k.used_at IS NULL) AS n '
                                 'FROM user_recovery r LEFT JOIN user_recovery_code k ON k.user_id=r.user_id '
                                 'WHERE r.user_id=:uid GROUP BY r.confirmed_at'),
                            {'uid': found[1]['user_id']}).mappings().first()
        return {'disponible': True, 'activa': bool(rec), 'verificada': bool(rec and rec['confirmed_at']),
                'restantes': rec['n'] if rec else 0}

    @app.post('/api/v1/me/recovery/codes')
    def generar_codigos(body: Clave, request: Request):
        found, fallo = autenticado(request, True)
        if fallo or (fallo := plataforma_lista()):
            return fallo
        data = found[1]
        codigos = [nuevo_codigo() for _ in range(CODIGOS)]
        hashes = [hasher.hash(normalizar(x)) for x in codigos]
        with engine.begin() as c:
            fallo = verificar_clave(c, data, body.password, client_ip(request, vercel=vercel_proxy))
            if fallo:
                return fallo
            uid = data['user_id']
            c.execute(text('DELETE FROM user_recovery WHERE user_id=:uid'), {'uid': uid})
            c.execute(text('INSERT INTO user_recovery(user_id) VALUES (:uid)'), {'uid': uid})
            for i, h in enumerate(hashes, start=1):
                c.execute(text('INSERT INTO user_recovery_code(user_id, position, code_hash) VALUES (:u, :p, :h)'),
                          {'u': uid, 'p': i, 'h': h})
        return {'codigos': codigos, 'verificada': False}

    def buscar_codigo(c, uid, codigo):
        """Posición del código sin usar que coincide (o None). Siempre recorre los 10 hashes."""
        filas = c.execute(text('SELECT position, code_hash FROM user_recovery_code WHERE user_id=:uid '
                               'AND used_at IS NULL ORDER BY position'), {'uid': uid}).all() if uid else []
        encontrado = None
        for i in range(CODIGOS):
            pos, h = filas[i] if i < len(filas) else (None, dummy)
            try:
                if hasher.verify(h, normalizar(codigo)) and pos is not None and encontrado is None:
                    encontrado = pos
            except (VerifyMismatchError, InvalidHashError):
                pass
        return encontrado

    @app.post('/api/v1/me/recovery/confirm')
    def confirmar_canal(body: Codigo, request: Request):
        found, fallo = autenticado(request, True)
        if fallo or (fallo := plataforma_lista()):
            return fallo
        data = found[1]
        with engine.begin() as c:
            keys = rate_keys(data['username'], client_ip(request, vercel=vercel_proxy))
            if lock_and_check(c, keys):
                return error('TOO_MANY_ATTEMPTS', 429)
            if buscar_codigo(c, data['user_id'], body.codigo) is None:
                record_attempt(c, keys)
                return error('INVALID_RECOVERY_CODE', 422)
            c.execute(text('UPDATE user_recovery SET confirmed_at=now() WHERE user_id=:uid'),
                      {'uid': data['user_id']})
        return {'verificada': True}

    @app.post('/api/v1/auth/recover')
    def recuperar(body: Recuperar, request: Request):
        if fallo := plataforma_lista():
            return fallo
        usuario = body.usuario.strip().lower()
        with engine.begin() as c:
            keys = rate_keys(usuario, client_ip(request, vercel=vercel_proxy))
            if lock_and_check(c, keys):
                return error('TOO_MANY_ATTEMPTS', 429)
            fila = c.execute(text('SELECT u.id, p.nickname FROM app_user u JOIN user_profile p ON p.user_id=u.id '
                                  'JOIN user_recovery r ON r.user_id=u.id '
                                  'WHERE u.username=:u AND r.confirmed_at IS NOT NULL FOR UPDATE OF u'),
                             {'u': usuario}).mappings().first()
            pos = buscar_codigo(c, fila['id'] if fila else None, body.codigo)
            if not fila or pos is None:
                record_attempt(c, keys)
                return error('INVALID_RECOVERY', 401)
            uid = fila['id']
            c.execute(text('UPDATE user_recovery_code SET used_at=now() WHERE user_id=:u AND position=:p'),
                      {'u': uid, 'p': pos})
            c.execute(text('UPDATE app_user SET password_hash=:h WHERE id=:u'),
                      {'h': hasher.hash(body.nueva), 'u': uid})
            c.execute(text('DELETE FROM user_session WHERE user_id=:u'), {'u': uid})
            restantes = c.execute(text('SELECT count(*) FROM user_recovery_code WHERE user_id=:u AND used_at IS NULL'),
                                  {'u': uid}).scalar_one()
            raw = new_session(c, uid)
        response = JSONResponse({'usuario': usuario, 'nickname': fila['nickname'], 'codigos_restantes': restantes})
        set_session(response, raw)
        return response
