"""Fixtures sinteticos reproducibles (NO son datos reales de la USFQ)."""

from domain.scheduling import SUPPORTED_CAREERS  # compatibilidad: carreras sintéticas 1CMP/1MAC

from .catalog import (
    CourseRec,
    CurriculumEntry,
    PrerequisiteGroup,
    SyntheticCatalog,
    eligible_courses,
)
from .generator import CatalogParams, generate_catalog, tiny_catalog

__all__ = [
    "SUPPORTED_CAREERS",
    "CatalogParams",
    "CourseRec",
    "CurriculumEntry",
    "PrerequisiteGroup",
    "SyntheticCatalog",
    "eligible_courses",
    "generate_catalog",
    "tiny_catalog",
]
