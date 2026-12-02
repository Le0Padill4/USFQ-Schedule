"""Componentes vinculados (teoría, ejercicios, laboratorio) de una misma materia.

El catálogo publica en cada NRC el texto «Agrupado con | A | | B |» (campo
``liga``). En la oferta 202620 cada sección vinculada trae exactamente dos
códigos y, en las 10 materias con varios componentes, toda sección tiene al
menos una pareja de cada otro componente bajo esta regla:

    dos NRC de componentes distintos van juntos si comparten al menos un código.

Ejemplos reales: MAT 1201 teoría 4348 ``VJ|VK`` solo comparte código con los
ejercicios 4355 ``VJ|VK``; en FIS 2701 la teoría ``PG|PH`` va con cualquier
laboratorio ``PG|PI`` y solo con el ejercicio ``PH|PI``. La regla es una
inferencia a partir de los datos publicados (el catálogo no documenta el
significado de los códigos); ver ``docs/vinculos_componentes.md``.

Si una materia tiene varios componentes y alguno no publica códigos, la
vinculación es **desconocida** y no se combinan automáticamente.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, product

from domain.scheduling import meetings_overlap

from .catalogo import COMPONENTES, Seccion

COMPATIBLE = "compatible"
DESCONOCIDA = "desconocida"


def orden_componente(componente: str) -> int:
    return COMPONENTES.index(componente) if componente in COMPONENTES else 99


def compatibles(a: Seccion, b: Seccion) -> bool:
    """Regla de «Agrupado con» entre dos componentes distintos de la misma materia."""
    if a.codigo != b.codigo or a.componente == b.componente:
        return False
    return bool(set(a.vinculos) & set(b.vinculos))


def estado_vinculacion(secciones: list[Seccion]) -> str:
    """``compatible`` si todos los componentes publican códigos (o hay uno solo); si no, ``desconocida``."""
    componentes = {s.componente for s in secciones}
    if len(componentes) <= 1:
        return COMPATIBLE
    return COMPATIBLE if all(s.vinculos for s in secciones) else DESCONOCIDA


def motivo_incompatible(a: Seccion, b: Seccion) -> str | None:
    """Por qué ``a`` y ``b`` no pueden ir juntas, o ``None`` si pueden."""
    if a.codigo != b.codigo:
        return None
    if a.componente == b.componente:
        return f"dos paralelos de {a.codigo} · {a.componente}"
    if not a.vinculos or not b.vinculos:
        return f"{a.codigo}: el catálogo no publica la vinculación entre {a.nrc} y {b.nrc}"
    if not compatibles(a, b):
        return (f"{a.codigo}: {a.componente} {a.nrc} ({'|'.join(a.vinculos)}) no está agrupada con "
                f"{b.componente} {b.nrc} ({'|'.join(b.vinculos)})")
    if any(meetings_overlap(x, y) for x in a.reuniones for y in b.reuniones):
        return f"{a.codigo}: {a.nrc} y {b.nrc} se cruzan"
    return None


@dataclass(frozen=True)
class Combinacion:
    secciones: tuple[Seccion, ...]  # una por componente, en orden Teoría, Ejercicios, Laboratorio

    @property
    def nrcs(self) -> tuple[str, ...]:
        return tuple(s.nrc for s in self.secciones)


def combinaciones(secciones: list[Seccion]) -> tuple[list[Combinacion], str]:
    """Todas las combinaciones válidas (un NRC por componente, vinculadas y sin cruce interno)."""
    if not secciones:
        return [], COMPATIBLE
    por_comp: dict[str, list[Seccion]] = {}
    for s in secciones:
        por_comp.setdefault(s.componente, []).append(s)
    estado = estado_vinculacion(secciones)
    if estado != COMPATIBLE:
        return [], estado
    grupos = [por_comp[c] for c in sorted(por_comp, key=orden_componente)]
    salida = []
    for combo in product(*grupos):
        if all(compatibles(a, b) for a, b in combinations(combo, 2)):
            reuniones = [m for s in combo for m in s.reuniones]
            if not any(meetings_overlap(x, y) for x, y in combinations(reuniones, 2)):
                salida.append(Combinacion(tuple(combo)))
    return salida, estado
