"""Perfil académico sintético explícito para el MCP (R25).

El MCP **no** lee perfiles persistentes, porque aún no hay un mecanismo de autorización acordado con I2. Las
consultas personalizadas reciben el perfil en la llamada (``perfil``), con ``sintetico: true`` declarado. El
servidor lo valida contra el catálogo publicado antes de construir el ``Contexto``. No existen ``user_id`` ni
``usuario``: un dato que dé el agente no prueba identidad.
"""
from __future__ import annotations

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


def contexto_sintetico(servicio: ServicioAcademico, perfil: dict | None, periodo: str) -> Contexto:
    """Valida el perfil contra el catálogo publicado y construye el contexto. Sin perfil: solo catálogo."""
    if perfil is None:
        return Contexto(carrera=None, periodo=periodo)
    carreras = {c["id"] for c in servicio.carreras()["carreras"]}
    if perfil["carrera"] not in carreras:
        raise ErrorServicio("INVALID_PROFILE", f"carrera no publicada: {perfil['carrera']!r}")
    codigos = {m["codigo"] for m in servicio.malla(perfil["carrera"])["materias"]}
    ajenos = sorted((set(perfil.get("aprobadas", [])) | set(perfil.get("equivalencias", {}))) - codigos)
    if ajenos:
        raise ErrorServicio("INVALID_PROFILE", f"códigos que no están en la malla de {perfil['carrera']}: {ajenos[:5]}")
    return Contexto(carrera=perfil["carrera"], periodo=periodo, aprobadas=list(perfil.get("aprobadas", [])),
                    ingles_exonerado=perfil.get("ingles_exonerado", 0),
                    exoneracion_posgrado=perfil.get("exoneracion_posgrado", False),
                    equivalencias=dict(perfil.get("equivalencias", {})), nivel=perfil.get("nivel"))
