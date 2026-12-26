"""Resolver una versión por ingreso sin modificar la malla ni el historial activo."""
import re

from services import ErrorServicio, ServicioAcademico
from services.catalogo import catalogo_de_mallas
from services.cohortes import documentada, sin_correspondencia, version_carrera


def consultar(servicio: ServicioAcademico, carrera: str, year: str, engine=None, snapshot=None) -> dict:
    if not re.fullmatch(r"(?:19|20|21)[0-9]{2}", year):
        raise ErrorServicio("INVALID_YEAR", "Indica un año de ingreso de cuatro cifras.", 422)
    if carrera not in servicio.catalogo.mallas:
        raise ErrorServicio("CAREER_NOT_SUPPORTED", "La carrera no está publicada.", 404)
    ingreso = int(year)
    info = servicio.catalogo.mallas[carrera].info
    enlace = info.get("cohortes", {}).get(year)
    if not enlace:
        return sin_correspondencia(carrera, ingreso)
    if enlace["version"] == "actual":
        return documentada(carrera, ingreso, enlace, info["version_carrera"], servicio.malla(carrera))

    # No aceptar digests del cliente ni acceder a catálogos piloto desde un catálogo autorizado.
    if engine is None or snapshot is None:
        return sin_correspondencia(carrera, ingreso)
    from sqlalchemy import text
    with engine.connect() as c:
        fila = c.execute(text(
            "SELECT cv.raw->'careers'->CAST(:career AS text) AS carrera, cv.raw->>'retrieved' AS fecha, "
            "cv.raw->>'source' AS fuente FROM curriculum_snapshot cv "
            "WHERE cv.digest=:digest AND EXISTS (SELECT 1 FROM catalog_snapshot s "
            "WHERE s.curriculum_id=cv.id AND s.term_id=:term AND s.source=:source "
            "AND s.status IN ('published','retired'))"
        ), {"career": carrera, "term": snapshot["term_id"], "source": snapshot["source"],
            "digest": enlace["version"]}).mappings().first()
    if not fila or not fila["carrera"] or fila["carrera"]["career"] != carrera:
        return sin_correspondencia(carrera, ingreso)
    archivo = {"careers": {carrera: fila["carrera"]}, "retrieved": fila["fecha"], "source": fila["fuente"]}
    malla = ServicioAcademico(catalogo_de_mallas(archivo, {})).malla(carrera)
    return documentada(carrera, ingreso, enlace, version_carrera(fila["carrera"]), malla)
