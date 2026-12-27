"""Cruce conservador para una consulta de horarios. No modifica las mallas ni el perfil."""
from __future__ import annotations

import re

from .catalogo import Malla, Materia


def incompatibilidad(origen: Malla, destino: Malla) -> str | None:
    """Mismos límites observables que el simulador de Mi plan (public/js/academico.js)."""
    if origen.carrera == destino.carrera or origen.titulo.strip().casefold() == destino.titulo.strip().casefold():
        return "Elige dos carreras distintas, no dos itinerarios de una misma carrera."
    for m in (origen, destino):
        if re.fullmatch(r"medicina( humana)?|odontolog[ií]a|.*veterinaria", m.titulo.strip(), re.I):
            return "El manual excluye Medicina, Odontología y Veterinaria de la segunda carrera simultánea."
        if not re.search(r"\bpresencial\b", m.modalidad, re.I):
            return "Se requieren dos carreras presenciales. No se pudo comprobar esta condición."
    return None


def _es_final(m: Materia) -> bool:
    return bool(re.search(r"^PAS | \d99[12]E?$", m.codigo)
                or re.search(r"pasem|titulaci[oó]n|integrador|evaluaci[oó]n integral|trabajo final", m.nombre, re.I))


def _conflicto(a: Materia, b: Materia, previa: dict, destino: Malla) -> str | None:
    if a.marcador or b.marcador:
        return "casilla genérica"
    if _es_final(a) or _es_final(b):
        return "práctica o curso final"
    if previa.get("origen") == "equivalencia" or previa["estado"] == "exonerada":
        return "equivalencia o exoneración declarada en la primera carrera"
    if a.creditos != b.creditos or a.creditos_publicados != b.creditos_publicados:
        return "créditos distintos"
    if a.nombre != b.nombre:
        return "nombres distintos"
    if (not a.requisito_conocido or not b.requisito_conocido or previa.get("ajuste_regla")
            or b.codigo in destino.info.get("ajustes_reglas", {})):
        return "regla no verificada"
    if a.grupos != b.grupos:
        return "prerrequisitos distintos"
    if a.notas_minimas != b.notas_minimas:
        return "notas mínimas distintas"
    return None


def coincidencias(origen: Malla, destino: Malla, primera: dict) -> tuple[list[str], dict[str, str]]:
    """Solo aprobaciones directas idénticas sirven como hipótesis en la segunda malla."""
    propios = {m.codigo: m for m in origen.materias}
    estados = {m["codigo"]: m for m in primera["materias"]}
    comunes, conflictos = [], {}
    for m in destino.materias:
        if m.codigo not in propios:
            continue
        previa = estados[m.codigo]
        motivo = _conflicto(propios[m.codigo], m, previa, destino)
        if motivo:
            conflictos[m.codigo] = motivo
        elif previa["estado"] == "aprobada":
            comunes.append(m.codigo)
    return comunes, conflictos


def combinar(primera: dict, segunda: dict, adicionales: list[str], conflictos: dict[str, str]) -> dict:
    """La vista es única por código. La habilitación compartida necesita ambas reglas."""
    p, s = primera["carrera"], segunda["carrera"]
    por_codigo = {m["codigo"]: dict(m, carreras=[p]) for m in primera["materias"]}
    avisos = [*primera["avisos"], *segunda["avisos"]]
    for m in segunda["materias"]:
        codigo = m["codigo"]
        if codigo not in por_codigo:
            por_codigo[codigo] = dict(m, carreras=[s])
            continue
        anterior = por_codigo[codigo]
        anterior["carreras"].append(s)
        if codigo in conflictos:
            motivo = f"Confirma este código con coordinación antes de combinarlo: {conflictos[codigo]}."
            avisos.append({"codigo": codigo, "mensaje": motivo})
            if anterior["estado"] == "habilitada":
                anterior.update(estado="desconocida", motivo=motivo)
        elif anterior["estado"] == "habilitada" and m["estado"] != "habilitada":
            por_codigo[codigo] = dict(m, carreras=[p, s], motivo=f"{s}: {m.get('motivo', m['estado'])}")
    materias = list(por_codigo.values())
    conteo = {estado: sum(m["estado"] == estado for m in materias) for estado in primera["conteo"]}
    total = sum(m["creditos"] for m in materias)
    aprobados = sum(m["creditos"] for m in materias if m["estado"] == "aprobada")
    return dict(primera, segunda_carrera=s, aprobadas_segunda=adicionales, version_segunda=segunda["version"],
                materias=materias, conteo=conteo, avisos=avisos, progreso_segunda=segunda,
                creditos={"total": total, "aprobados": aprobados, "pendientes": total - aprobados},
                reglas_desconocidas=[*primera["reglas_desconocidas"],
                                     "Doble carrera: confirma con coordinación las coincidencias, el nivel, "
                                     "la jornada, los plazos, el rendimiento y las autorizaciones."])


def contexto(estado: dict) -> dict:
    if "segunda_carrera" not in estado:
        return {}
    return {k: estado[k] for k in ("segunda_carrera", "aprobadas_segunda", "version_segunda", "avisos",
                                    "reglas_desconocidas")}
