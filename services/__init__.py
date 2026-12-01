"""Capa de servicios académicos sobre domain/ (casos de uso compartidos por API, MCP y pruebas)."""
from .academico import CREDITOS_MAX, CREDITOS_MIN, ErrorServicio, ServicioAcademico
from .catalogo import Catalogo, cargar_json

__all__ = ["CREDITOS_MAX", "CREDITOS_MIN", "Catalogo", "ErrorServicio", "ServicioAcademico", "cargar_json"]
