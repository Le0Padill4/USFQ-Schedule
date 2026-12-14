"""«Mi plan de carrera» por HTTP: proyección con el progreso de la sesión y escenarios guardados.

La proyección no necesita la migración 0007; guardar escenarios sí (``career_plan``). Un escenario guarda
solo los parámetros (carga, cargas por semestre, materias fijadas y en curso): la proyección se recalcula
siempre con el progreso actual, así que nunca queda desactualizada.
"""
from __future__ import annotations

import json
import uuid
from typing import Annotated

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from services.plan_carrera import CREDITOS_MAX, CREDITOS_MIN, SEMESTRES_MAX, planificar

PLANES_MAX = 10
Codigo = Annotated[str, Field(min_length=1, max_length=40)]
Carga = Annotated[int, Field(ge=CREDITOS_MIN, le=CREDITOS_MAX)]
Semestre = Annotated[int, Field(ge=1, le=SEMESTRES_MAX)]


class Parametros(BaseModel):
    model_config = ConfigDict(extra='forbid')
    creditos_max: Carga | None = None
    cargas: dict[Annotated[str, Field(pattern=r'^\d{1,2}$')], Carga] = Field(default_factory=dict, max_length=16)
    fijadas: dict[Codigo, Semestre] = Field(default_factory=dict, max_length=80)
    en_curso: list[Codigo] = Field(default_factory=list, max_length=12)


class Plan(BaseModel):
    model_config = ConfigDict(extra='forbid')
    nombre: str = Field(min_length=1, max_length=60)
    parametros: Parametros = Field(default_factory=Parametros)
    notas: str = Field(default='', max_length=1000)


def install_planes(router, *, engine, identity, snapshot, service, state_for, rate_limit, funciones, ApiFailure):
    def proyectar(uid, snap, parametros: Parametros):
        p, passed, eq, _ = state_for(uid, snap)
        return planificar(service(snap), p['career_code'], passed, en_curso=parametros.en_curso,
                          ingles_exonerado=p['english_exempt_level'], exoneracion_posgrado=p['postgrad_exemption'],
                          equivalencias=eq, creditos_max=parametros.creditos_max, cargas=parametros.cargas,
                          fijadas=parametros.fijadas)

    def requiere_plataforma():
        if not funciones.plataforma():
            raise ApiFailure('FEATURE_NOT_READY', 503)

    def fila(r):
        return {'id': str(r['id']), 'nombre': r['name'], 'carrera': r['career_code'],
                'parametros': r['data'].get('parametros', {}), 'notas': r['data'].get('notas', ''),
                'creado': r['created_at'].isoformat(), 'actualizado': r['updated_at'].isoformat()}

    @router.post('/me/plan/projection')
    def proyeccion(body: Parametros, request: Request):
        uid = identity(request, True)
        rate_limit('plan:' + str(uid), 60)
        return proyectar(uid, snapshot(), body)

    @router.get('/me/plans')
    def listar(request: Request):
        uid = identity(request)
        if not funciones.plataforma():
            return {'disponible': False, 'planes': []}
        with engine.connect() as c:
            filas = c.execute(text('SELECT id, name, career_code, data, created_at, updated_at FROM career_plan '
                                   'WHERE user_id=:u ORDER BY updated_at DESC'), {'u': uid}).mappings().all()
        return {'disponible': True, 'planes': [fila(r) for r in filas]}

    def carrera_actual(c, uid):
        carrera = c.execute(text('SELECT career_code FROM user_profile WHERE user_id=:u FOR UPDATE'),
                            {'u': uid}).scalar_one()
        if not carrera:
            raise ApiFailure('NO_CAREER', 409)
        return carrera

    @router.post('/me/plans', status_code=201)
    def crear(body: Plan, request: Request):
        uid = identity(request, True)
        requiere_plataforma()
        proyectar(uid, snapshot(), body.parametros)  # valida materias y cargas con la malla
        datos = json.dumps({'parametros': body.parametros.model_dump(), 'notas': body.notas})
        with engine.begin() as c:
            carrera = carrera_actual(c, uid)
            total = c.execute(text('SELECT count(*) FROM career_plan WHERE user_id=:u'), {'u': uid}).scalar_one()
            if total >= PLANES_MAX:
                raise ApiFailure('PLAN_LIMIT', 409)
            r = c.execute(text('INSERT INTO career_plan(id, user_id, name, career_code, data) '
                               'VALUES (:id, :u, :n, :c, CAST(:d AS jsonb)) '
                               'RETURNING id, name, career_code, data, created_at, updated_at'),
                          {'id': uuid.uuid4(), 'u': uid, 'n': body.nombre.strip(), 'c': carrera,
                           'd': datos}).mappings().one()
        return fila(r)

    @router.put('/me/plans/{plan_id}')
    def actualizar(plan_id: uuid.UUID, body: Plan, request: Request):
        uid = identity(request, True)
        requiere_plataforma()
        proyectar(uid, snapshot(), body.parametros)
        datos = json.dumps({'parametros': body.parametros.model_dump(), 'notas': body.notas})
        with engine.begin() as c:
            carrera = carrera_actual(c, uid)
            r = c.execute(text('UPDATE career_plan SET name=:n, data=CAST(:d AS jsonb), career_code=:c, '
                               'updated_at=now() '
                               'WHERE id=:id AND user_id=:u '
                               'RETURNING id, name, career_code, data, created_at, updated_at'),
                          {'id': plan_id, 'u': uid, 'n': body.nombre.strip(), 'c': carrera,
                           'd': datos}).mappings().first()
        if r is None:
            raise ApiFailure('NOT_FOUND', 404)
        return fila(r)

    @router.delete('/me/plans/{plan_id}', status_code=204)
    def borrar(plan_id: uuid.UUID, request: Request):
        uid = identity(request, True)
        requiere_plataforma()
        with engine.begin() as c:
            hecho = c.execute(text('DELETE FROM career_plan WHERE id=:id AND user_id=:u RETURNING id'),
                              {'id': plan_id, 'u': uid}).scalar_one_or_none()
        if hecho is None:
            raise ApiFailure('NOT_FOUND', 404)
