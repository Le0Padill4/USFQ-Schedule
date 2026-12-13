"""Identidad de carreras: formato de código, sin lista fija.

Hasta v1.0 el dominio aceptaba solo ``1CMP`` y ``1MAC``. Desde el bloque 2 las
carreras salen del catálogo publicado (mallas oficiales importadas). El dominio
solo valida que el identificador tenga forma de código de carrera Banner
(``1CMP``, ``1MED``, ``2MAK``...); la pertenencia la decide quien conoce el
catálogo: ``CurriculumRules`` con sus registros, el servicio con sus mallas.
"""
from __future__ import annotations

import re

CODIGO_CARRERA = re.compile(r"^[0-9][A-Z0-9]{2,5}$")

# Carreras con mallas verificadas manualmente en v1.0 (docs/fuentes_academicas.md).
# Solo es metadato de verificación: no restringe qué carreras existen.
VERIFICADAS_V1 = ("1CMP", "1MAC")


def es_codigo_carrera(valor: object) -> bool:
    return isinstance(valor, str) and bool(CODIGO_CARRERA.match(valor))
