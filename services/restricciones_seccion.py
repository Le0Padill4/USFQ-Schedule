"""Restricciones de registro que el catálogo publica en cada NRC.

El catálogo muestra bloques «CAMPUS / CARRERAS / CLASES / COLEGIOS INCLUIDOS o
EXCLUIDOS». Aquí se aplican solo los que se pueden comprobar con el perfil:

- **Carreras incluidas:** si el NRC lista carreras y la del estudiante no está, el
  NRC no se le ofrece. El nombre que usa Banner para cada carrera se tomó de las
  restricciones observadas en 202620 (`NOMBRES_BANNER`); es una correspondencia
  por nombre, no un dato oficial de la malla.
- **Clases incluidas/excluidas** (nivel del estudiante, p. ej. «Primer Año,
  Semestre 1»): se aplican si el estudiante declara su nivel tal como lo muestra
  Banner. Si no lo declara, la restricción queda **sin verificar** y se avisa.
- **Campus y colegios:** se muestran; la aplicación no conoce el campus ni el
  colegio del estudiante, así que también quedan sin verificar.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .catalogo import Seccion

NOMBRES_BANNER = {
    "1CMP": ("COMPUTACIÓN",),
    "1MAC": ("ING MAT APLICADA Y COMPUTACIÓN",),
}


@dataclass
class Revision:
    permitida: bool = True
    motivos: list[str] = field(default_factory=list)
    sin_verificar: list[str] = field(default_factory=list)


def revisar(seccion: Seccion, carrera: str, nivel: str | None = None) -> Revision:
    r = Revision()
    carreras = seccion.restriccion("carreras_incluidos")
    if carreras:
        propios = NOMBRES_BANNER.get(carrera, ())
        if not set(carreras) & set(propios):
            r.permitida = False
            r.motivos.append(f"NRC {seccion.nrc} restringido a: {', '.join(carreras)}")
    excluidas_carrera = seccion.restriccion("carreras_excluidos")
    if set(excluidas_carrera) & set(NOMBRES_BANNER.get(carrera, ())):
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
