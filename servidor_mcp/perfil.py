"""Perfil académico sintético o resumen autorizado en un proceso stdio dedicado (R25).

El MCP no consulta tablas de perfiles. Sin resumen local, las consultas personalizadas reciben un perfil
sintético en la llamada. Con resumen local, ninguna herramienta acepta reemplazar el perfil. El
servidor lo valida contra el catálogo publicado antes de construir el ``Contexto``. No existen ``user_id`` ni
``usuario``: un dato que dé el agente no prueba identidad.
"""
from __future__ import annotations

import json
import os
import stat

from services import ErrorServicio, ServicioAcademico
from services.asistente.asistente import Contexto

CODIGO_MALLA = r"^[A-Z0-9][A-Z0-9 ]{1,13}$"  # incluye casillas genéricas de la malla (HUM, OPT 1, ELECTIVA 2…)

ESQUEMA_PERFIL = {
    "type": "object",
    "description": ("Perfil académico SINTÉTICO de prueba. El servidor no lee perfiles guardados ni acepta "
                    "identificadores de usuario."),
    "properties": {
        "sintetico": {"const": True, "description": "Debe ser true: declara que el perfil es inventado."},
        "carrera": {"type": "string", "pattern": r"^[0-9A-Z]{2,8}$"},
        "aprobadas": {"type": "array", "maxItems": 120, "uniqueItems": True,
                      "items": {"type": "string", "pattern": CODIGO_MALLA, "maxLength": 14}},
        "equivalencias": {"type": "object", "maxProperties": 40, "propertyNames": {"pattern": CODIGO_MALLA},
                          "additionalProperties": {"type": "string", "minLength": 1, "maxLength": 120}},
        "ingles_exonerado": {"type": "integer", "minimum": 0, "maximum": 7},
        "exoneracion_posgrado": {"type": "boolean"},
        "nivel": {"type": "string", "minLength": 1, "maxLength": 60},
    },
    "required": ["sintetico", "carrera"],
    "additionalProperties": False,
}


def leer_progreso(ruta) -> dict:
    """Solo al iniciar stdio. Una herramienta nunca recibe una ruta del sistema."""
    import jsonschema

    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "getuid"):
        raise ValueError("No se pueden verificar permisos locales")
    fd = os.open(ruta, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("El archivo debe ser regular, privado y del usuario local")
        contenido = os.read(fd, 16385)
    finally:
        os.close(fd)
    if len(contenido) > 16384:
        raise ValueError("Resumen demasiado grande")
    datos = json.loads(contenido)
    permitidos = ("carrera", "aprobadas", "ingles_exonerado", "exoneracion_posgrado")
    propiedades = {k: ESQUEMA_PERFIL["properties"][k] for k in permitidos}
    propiedades["autorizar_mcp"] = {"const": True}
    propiedades["version"] = {"type": "string", "minLength": 1, "maxLength": 200}
    esquema = {"type": "object", "properties": propiedades, "additionalProperties": False,
               "required": ["autorizar_mcp", "version", "carrera", "aprobadas"]}
    if not jsonschema.Draft202012Validator(esquema).is_valid(datos):
        raise ValueError("No es un resumen local autorizado")
    return datos


def contexto_sintetico(servicio: ServicioAcademico, perfil: dict | None, periodo: str) -> Contexto:
    if perfil is not None and perfil.get("sintetico") is not True:
        raise ErrorServicio("INVALID_PROFILE", "Se requiere un perfil sintético")
    return _contexto(servicio, perfil, periodo)


def contexto_local(servicio: ServicioAcademico, perfil: dict, periodo: str) -> Contexto:
    if perfil["version"] != servicio.malla(perfil["carrera"])["version"]:
        raise ErrorServicio("CURRICULUM_MISMATCH", "El resumen corresponde a otra versión de malla")
    return _contexto(servicio, perfil, periodo)


def _contexto(servicio: ServicioAcademico, perfil: dict | None, periodo: str) -> Contexto:
    """Valida el perfil contra el catálogo publicado y construye el contexto. Sin perfil: solo catálogo."""
    if perfil is None:
        return Contexto(carrera=None, periodo=periodo)
    carreras = {c["id"] for c in servicio.carreras()["carreras"]}
    if perfil["carrera"] not in carreras:
        raise ErrorServicio("INVALID_PROFILE", "carrera no publicada")
    codigos = {m["codigo"] for m in servicio.malla(perfil["carrera"])["materias"]}
    ajenos = sorted((set(perfil.get("aprobadas", [])) | set(perfil.get("equivalencias", {}))) - codigos)
    if ajenos:
        raise ErrorServicio("INVALID_PROFILE", "El perfil incluye códigos ajenos a la malla")
    return Contexto(carrera=perfil["carrera"], periodo=periodo, aprobadas=list(perfil.get("aprobadas", [])),
                    ingles_exonerado=perfil.get("ingles_exonerado", 0),
                    exoneracion_posgrado=perfil.get("exoneracion_posgrado", False),
                    equivalencias=dict(perfil.get("equivalencias", {})), nivel=perfil.get("nivel"))
