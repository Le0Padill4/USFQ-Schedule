"""Simulación efímera. Nunca se lee la sesión ni se escriben perfiles."""

from typing import Annotated

from fastapi import Request
from pydantic import Field

from api.academic import DualFields, Generation, Input, Selection
from api.client_ip import client_ip
from api.planes import Parametros
from services.plan_carrera import planificar


class Perfil(Input):
    carrera: str = Field(min_length=1, max_length=10)
    aprobadas: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list, max_length=300)
    ingles_exonerado: int = Field(default=0, ge=0, le=7)
    exoneracion_posgrado: bool = False
    nivel: str | None = Field(default=None, max_length=100)


class Visita(Input):
    perfil: Perfil


class Elegibilidad(Visita, DualFields):
    pass


class Validacion(Visita):
    seleccion: Selection


class Proyeccion(Visita):
    parametros: Parametros = Field(default_factory=Parametros)


class Generacion(Visita):
    solicitud: Generation


def instalar(router, snapshot, service, rate_limit, generar, vercel):
    def limitar(request):
        key = "guest:" + client_ip(request, vercel=vercel)
        rate_limit(key, 60)
        return key

    @router.post("/visitor/eligibility")
    def elegibilidad(body: Elegibilidad, request: Request):
        limitar(request)
        snap = snapshot()
        return service(snap).elegibilidad(
            periodo=snap["term_id"], **body.perfil.model_dump(exclude={"nivel"}), **body.dual()
        )

    @router.post("/visitor/projection")
    def proyectar(body: Proyeccion, request: Request):
        limitar(request)
        return planificar(
            service(snapshot()), **body.perfil.model_dump(exclude={"nivel"}), **body.parametros.model_dump()
        )

    @router.post("/visitor/validate")
    def validar(body: Validacion, request: Request):
        limitar(request)
        return service(snapshot(body.seleccion.periodo)).validar_horario(
            **body.seleccion.model_dump(exclude_unset=True), **body.perfil.model_dump()
        )

    @router.post("/visitor/generate")
    def generar_visita(body: Generacion, request: Request):
        key = limitar(request)
        rate_limit("generate:" + key, 5)
        p = body.perfil
        perfil = dict(
            career_code=p.carrera,
            english_exempt_level=p.ingles_exonerado,
            postgrad_exemption=p.exoneracion_posgrado,
            class_standing=p.nivel,
        )
        return generar(body.solicitud, request, None, snapshot(body.solicitud.periodo), perfil, p.aprobadas, {}, {})
