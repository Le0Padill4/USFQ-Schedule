"""Restricciones de registro que el catálogo publica en cada NRC.

El catálogo muestra bloques «CAMPUS / CARRERAS / CLASES / COLEGIOS INCLUIDOS o
EXCLUIDOS». Aquí se aplican solo los que se pueden comprobar con el perfil:

- **Carreras incluidas/excluidas:** se comparan con el nombre Banner de la carrera
  (``nombre_banner`` del inventario oficial de mallas). Solo se aplican si ese
  nombre está **confirmado**: aparece tal cual en alguna restricción de la oferta
  cargada, o es una de las carreras verificadas en v1.0. Si no, la restricción
  queda **sin verificar** y se avisa: un nombre con otro formato nunca excluye a
  un estudiante por error. ``NOMBRES_BANNER_V1`` solo sirve a catálogos
  publicados antes de que las mallas trajeran ``nombre_banner``.
- **Clases incluidas/excluidas** (nivel del estudiante, p. ej. «Primer Año,
  Semestre 1»): se aplican si el estudiante declara su nivel tal como lo muestra
  Banner. Si no lo declara, la restricción queda **sin verificar** y se avisa.
- **Campus y colegios:** se muestran; la aplicación no conoce el campus ni el
  colegio del estudiante, así que también quedan sin verificar.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .catalogo import Seccion

# Compatibilidad con snapshots anteriores al bloque 2 (sin ``nombre_banner`` en la malla).
NOMBRES_BANNER_V1 = {
    "1CMP": ("COMPUTACIÓN",),
    "1MAC": ("ING MAT APLICADA Y COMPUTACIÓN",),
}
NOMBRES_BANNER = NOMBRES_BANNER_V1  # nombre anterior, conservado para código existente


@dataclass
class Revision:
    permitida: bool = True
    motivos: list[str] = field(default_factory=list)
    sin_verificar: list[str] = field(default_factory=list)


def revisar(seccion: Seccion, carrera: str, nivel: str | None = None,
            nombres: tuple[str, ...] | None = None, confirmados: bool | None = None) -> Revision:
    """``nombres``: nombres Banner de la carrera; ``confirmados``: si su formato está comprobado."""
    r = Revision()
    if nombres is None:
        nombres = NOMBRES_BANNER_V1.get(carrera, ())
        confirmados = bool(nombres) if confirmados is None else confirmados
    elif confirmados is None:
        confirmados = carrera in NOMBRES_BANNER_V1
    propios = set(nombres)
    carreras = seccion.restriccion("carreras_incluidos")
    if carreras and not set(carreras) & propios:
        if confirmados:
            r.permitida = False
            r.motivos.append(f"NRC {seccion.nrc} restringido a: {', '.join(carreras)}")
        else:
            r.sin_verificar.append(f"NRC {seccion.nrc}: restringido a {', '.join(carreras)}; no se pudo "
                                   "confirmar si incluye tu carrera")
    excluidas_carrera = seccion.restriccion("carreras_excluidos")
    if set(excluidas_carrera) & propios:
        r.permitida = False
        r.motivos.append(f"NRC {seccion.nrc} excluye la carrera {carrera}")
    incluidas = seccion.restriccion("clases_incluidos")
    excluidas = seccion.restriccion("clases_excluidos")
    if incluidas or excluidas:
        if nivel is None:
            detalle = (f"solo {', '.join(incluidas)}" if incluidas else f"excluye {', '.join(excluidas)}")
            r.sin_verificar.append(f"NRC {seccion.nrc}: restricción de nivel ({detalle})")
        elif (incluidas and nivel not in incluidas) or nivel in excluidas:
            r.permitida = False
            r.motivos.append(f"NRC {seccion.nrc} no admite el nivel «{nivel}»")
    verificadas = {'carreras_incluidos', 'carreras_excluidos', 'clases_incluidos', 'clases_excluidos'}
    for clave, valores in seccion.restricciones:
        if clave not in verificadas and valores:
            r.sin_verificar.append(f"NRC {seccion.nrc}: restricción {clave} sin verificar")
    return r
