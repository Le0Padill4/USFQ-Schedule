"""Segunda carrera del perfil. El generador sigue aceptando simulaciones independientes.

El historial privado usa {principal: {segunda: [códigos]}}. No se guardan copias de
las aprobadas de la principal. Las compartidas se calculan con la malla vigente.
"""
import json
import re

from services import ErrorServicio
from services.doble_carrera import incompatibilidad

_CARRERA = re.compile(r"[0-9][A-Z0-9]{2,5}")


def vacio():
    return {"segunda_carrera": None, "revision": 0, "historial": {}}


def validar(cuerpo):
    obligatorios = {"carrera", "segunda_carrera", "revision"}
    if (not isinstance(cuerpo, dict) or not obligatorios <= cuerpo.keys()
            or cuerpo.keys() - obligatorios - {"aprobadas_segunda"}):
        raise ErrorServicio("INVALID_INPUT", "Revisa los campos de la segunda carrera.", 422)
    principal, segunda = cuerpo["carrera"], cuerpo["segunda_carrera"]
    aprobadas = cuerpo.get("aprobadas_segunda", [])
    if (not isinstance(principal, str) or not _CARRERA.fullmatch(principal)
            or (segunda is not None and (not isinstance(segunda, str) or not _CARRERA.fullmatch(segunda)))
            or type(cuerpo["revision"]) is not int or not 0 <= cuerpo["revision"] < 2 ** 53
            or not isinstance(aprobadas, list) or len(aprobadas) > 300 or (not segunda and aprobadas)
            or any(not isinstance(c, str) or not 1 <= len(c) <= 40 for c in aprobadas)):
        raise ErrorServicio("INVALID_INPUT", "Revisa la segunda carrera y las aprobadas.", 422)


def _exclusivas(servicio, principal, segunda):
    mallas = servicio.catalogo.mallas
    if principal not in mallas or segunda not in mallas or incompatibilidad(mallas[principal], mallas[segunda]):
        return None
    propias = {m.codigo for m in mallas[principal].materias}
    return {m.codigo for m in mallas[segunda].materias if not m.marcador} - propias


def consultar(principal, estado, servicio=None, *, exportar=False):
    segunda = estado["segunda_carrera"]
    aprobadas = estado["historial"].get(principal, {}).get(segunda, [])
    if segunda and not exportar:
        # Tras una republicación, conservar las antiguas aprobadas en el historial sin mezclarlas.
        exclusivas = _exclusivas(servicio, principal, segunda)
        if exclusivas is None:
            segunda, aprobadas = None, []
        else:
            aprobadas = [c for c in aprobadas if c in exclusivas]
    resultado = dict(carrera=principal, segunda_carrera=segunda, aprobadas_segunda=list(aprobadas),
                     revision=estado["revision"])
    if exportar:
        resultado["historial"] = estado["historial"]
    return resultado


def actualizar(principal, estado, cuerpo, servicio):
    if principal != cuerpo["carrera"] or estado["revision"] != cuerpo["revision"]:
        raise ErrorServicio("SECOND_CAREER_CHANGED", "Tu perfil cambió. Recarga para revisar la última versión.", 409)
    segunda = cuerpo["segunda_carrera"]
    historial = estado["historial"]
    if segunda:
        previas = historial.get(principal, {}).get(segunda, [])
        exclusivas = _exclusivas(servicio, principal, segunda) or set()
        anteriores = set(previas) - exclusivas
        nuevas = cuerpo.get("aprobadas_segunda", sorted(set(previas) & exclusivas))
        # El motor comprueba compatibilidad y pertenencia exclusiva. No se infieren equivalencias.
        servicio.elegibilidad(principal, segunda_carrera=segunda, aprobadas_segunda=nuevas)
        guardadas = sorted(anteriores.union(nuevas))
        historial = {**historial, principal: {**historial.get(principal, {}), segunda: guardadas}}
    return dict(segunda_carrera=segunda, revision=estado["revision"] + 1, historial=historial)


# Las importaciones de FastAPI y SQLAlchemy se difieren para el adaptador en memoria.
def disponible(c):
    from sqlalchemy import text
    return c.scalar(text("SELECT to_regclass('profile_dual') IS NOT NULL"))


def desactivar(c, uid):
    """Llamar con el perfil bloqueado, en la misma transacción que cambia la principal."""
    from sqlalchemy import text
    if disponible(c):
        c.execute(text("UPDATE profile_dual SET second_career=NULL, revision=revision+1 WHERE user_id=:uid"),
                  {"uid": uid})


def leer(c, uid, *, bloqueo=False):
    from sqlalchemy import text
    fila = c.execute(text("""
        SELECT p.career_code, d.second_career, d.revision, d.history
        FROM user_profile p LEFT JOIN profile_dual d ON d.user_id=p.user_id
        WHERE p.user_id=:uid""" + (" FOR UPDATE OF p" if bloqueo else "")), {"uid": uid}).one()
    return fila.career_code, dict(segunda_carrera=fila.second_career, revision=fila.revision or 0,
                                  historial=fila.history or {})


def instalar(router, engine, identity, rate_limit, snapshot, service, fallo):
    from fastapi import Request
    from sqlalchemy import text

    @router.get("/me/second-career")
    def obtener(request: Request):
        uid = identity(request)
        with engine.connect() as c:
            if not disponible(c):
                raise fallo("FEATURE_NOT_READY", 503)
            principal, estado = leer(c, uid)
        servicio = service(snapshot()) if estado["segunda_carrera"] else None
        return consultar(principal, estado, servicio)

    @router.put("/me/second-career")
    def guardar(request: Request, body: dict):
        uid = identity(request, write=True)
        validar(body)
        rate_limit("perfil_doble:" + str(uid), 60)
        # Cargar el catálogo fuera de la transacción para no retener una segunda conexión.
        snap = snapshot() if body["segunda_carrera"] else None
        servicio = service(snap) if snap else None
        with engine.begin() as c:
            if not disponible(c):
                raise fallo("FEATURE_NOT_READY", 503)
            # El mismo bloqueo que PATCH /me/profile, también en la primera escritura.
            principal, estado = leer(c, uid, bloqueo=True)
            if snap and snapshot(connection=c)["id"] != snap["id"]:
                raise fallo("CURRICULUM_MISMATCH", 409)
            nuevo = actualizar(principal, estado, body, servicio)
            guardado = c.scalar(text("""
                INSERT INTO profile_dual(user_id, second_career, revision, history)
                VALUES (:uid, :segunda, :revision, CAST(:historial AS jsonb))
                ON CONFLICT (user_id) DO UPDATE
                SET second_career=excluded.second_career, revision=excluded.revision, history=excluded.history
                WHERE profile_dual.revision=:anterior
                RETURNING revision"""),
                {"uid": uid, "segunda": nuevo["segunda_carrera"], "revision": nuevo["revision"],
                 "anterior": estado["revision"], "historial": json.dumps(nuevo["historial"])})
            if guardado is None:
                raise fallo("SECOND_CAREER_CHANGED", 409)
        return consultar(principal, nuevo, servicio)
