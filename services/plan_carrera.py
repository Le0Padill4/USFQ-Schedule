"""«Mi plan de carrera»: proyección orientativa de los semestres que faltan hasta completar la malla.

Reutiliza el motor existente: las aprobadas se validan con ``ServicioAcademico._aprobadas``, las
exoneraciones con ``_exoneradas`` y, en cada semestre simulado, el **grafo curricular**
(``malla.reglas.report``) decide qué materias quedan habilitadas con lo aprobado, lo que está en curso
y lo planificado en semestres anteriores. No se usa la oferta: el plan no promete NRC, cupos ni fechas.

Prioridad dentro de cada semestre (de mayor a menor):
1. materias que el estudiante fijó en ese semestre;
2. **prerrequisitos críticos**: la cadena más larga de materias que dependen de ella;
3. el semestre que les asigna la malla;
4. cuántas materias desbloquea en total.

Las reglas desconocidas (``no_interpretable``/``no_consultado``) nunca se tratan como «sin requisitos»:
la materia se ubica cuando el grafo la deja disponible y queda marcada «requisito por verificar».
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Literal, NamedTuple

from .academico import ErrorServicio, ServicioAcademico
from .requisitos import es_condicion

CREDITOS_MIN, CREDITOS_MAX = 3, 24
MATERIAS_MAX_POR_SEMESTRE = 8
SEMESTRES_MAX = 16
AVISO = ("Proyección orientativa: no garantiza que las materias se ofrezcan en esos semestres ni una fecha de "
         "graduación. Confirma tu plan con tu coordinación.")


def _validar_carga(valor, nombre: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or not CREDITOS_MIN <= valor <= CREDITOS_MAX:
        raise ErrorServicio("INVALID_PLAN", f"{nombre} debe ser un número de créditos entre {CREDITOS_MIN} y "
                                            f"{CREDITOS_MAX}")
    return valor


def carga_sugerida(malla) -> int:
    """Créditos por semestre de la malla (total / semestres regulares), entre 12 y 21."""
    regulares = {m.semestre for m in malla.materias if m.semestre.isdigit()} or {"1"}
    total = sum(m.creditos for m in malla.materias)
    return max(12, min(21, -(-total // len(regulares))))


class Incidencia(NamedTuple):
    """Hipótesis temporal construida a partir de una proyección de referencia."""
    codigo: str
    numero: int
    evento: Literal["reprobar", "retirar", "posponer"]


def planificar(servicio: ServicioAcademico, carrera: str, aprobadas: Iterable[str] = (), *,
               en_curso: Iterable[str] = (), ingles_exonerado: int = 0, exoneracion_posgrado: bool = False,
               equivalencias: Mapping | None = None, creditos_max: int | None = None,
               cargas: Mapping | None = None, fijadas: Mapping | None = None,
               incidencia: Incidencia | None = None) -> dict:
    """Proyecta los semestres restantes.

    ``cargas``: {número de semestre (1 = el próximo): créditos máximos} para ajustar un semestre concreto.
    ``fijadas``: {código: número de semestre} para ubicar una materia en un semestre del plan.
    """
    malla = servicio._malla(carrera)
    if creditos_max is None:
        creditos_max = carga_sugerida(malla)
    creditos_max = _validar_carga(creditos_max, "creditos_max")
    cargas = {int(k): _validar_carga(v, f"la carga del semestre {k}") for k, v in dict(cargas or {}).items()
              if str(k).isdigit() and 1 <= int(k) <= SEMESTRES_MAX}
    propios = {m.codigo: m for m in malla.materias}
    fijadas = dict(fijadas or {})
    for codigo, sem in fijadas.items():
        if codigo not in propios or isinstance(sem, bool) or not isinstance(sem, int) or not 1 <= sem <= SEMESTRES_MAX:
            raise ErrorServicio("INVALID_PLAN", f"no se puede fijar {codigo!r} en el semestre {sem!r}")
    usadas, ignoradas, cumplidos = servicio._aprobadas(malla, aprobadas, ingles_exonerado, exoneracion_posgrado,
                                                       dict(equivalencias or {}))
    aprobadas_set = set(usadas)
    curso = [c for c in dict.fromkeys(en_curso) if c in propios and c not in aprobadas_set]
    ignoradas += [c for c in en_curso if c not in propios]
    cumplidos = set(cumplidos) | set(curso)
    exoneradas = servicio._exoneradas(malla, cumplidos)
    pendientes = [m for m in malla.materias if m.codigo not in cumplidos and m.codigo not in exoneradas]
    pend_codigos = {m.codigo for m in pendientes}

    # Grafo inverso (quién depende de quién) dentro de lo pendiente.
    dependientes: dict[str, set[str]] = {c: set() for c in pend_codigos}
    for m in pendientes:
        for g in m.grupos:
            for c in g:
                if c in pend_codigos and not es_condicion(c):
                    dependientes[c].add(m.codigo)

    memo: dict[str, int] = {}
    en_proceso: set[str] = set()

    def cadena(c: str) -> int:
        """Longitud de la cadena más larga de materias pendientes que dependen de ``c``."""
        if c in memo:
            return memo[c]
        en_proceso.add(c)
        hijos = [d for d in dependientes[c] if d not in en_proceso]  # la malla ya rompe ciclos; por si acaso
        memo[c] = 0 if not hijos else 1 + max(cadena(d) for d in hijos)
        en_proceso.discard(c)
        return memo[c]

    def descendientes(c: str) -> set[str]:
        vistos, pila = set(), [c]
        while pila:
            for d in dependientes[pila.pop()]:
                if d not in vistos:
                    vistos.add(d)
                    pila.append(d)
        return vistos

    info = {c: {"cadena": cadena(c), "desbloquea": len(descendientes(c))} for c in pend_codigos}
    criticas = sorted((c for c in pend_codigos if info[c]["cadena"] > 0),
                      key=lambda c: (-info[c]["cadena"], -info[c]["desbloquea"], propios[c].orden, c))

    semestres, ubicadas, simulados = [], set(), set(cumplidos)
    avisos: list[str] = []
    for numero in range(1, SEMESTRES_MAX + 1):
        restantes = [m for m in pendientes if m.codigo not in ubicadas]
        if not restantes:
            break
        reporte = {e.code: e for e in malla.reglas.report(carrera, simulados)}
        disponibles = [m for m in restantes if reporte[m.codigo].status in ("ELIGIBLE", "UNKNOWN_RULES",
                                                                             "UNSUPPORTED_COREQUISITE")]
        tope = cargas.get(numero, creditos_max)
        orden = sorted(disponibles, key=lambda m: (fijadas.get(m.codigo) != numero,
                                                   fijadas.get(m.codigo, 0) > numero,
                                                   -info[m.codigo]["cadena"], m.orden,
                                                   -info[m.codigo]["desbloquea"], m.codigo))
        cambio = incidencia if incidencia and incidencia.numero == numero else None
        elegidas, creditos = [], 0
        for m in orden:
            if cambio and cambio.evento == "posponer" and m.codigo == cambio.codigo:
                continue  # aún puede usarse el espacio para otra materia
            fijada_aqui = fijadas.get(m.codigo) == numero
            if fijadas.get(m.codigo, 0) > numero:
                continue  # el estudiante la quiere más adelante
            if len(elegidas) >= MATERIAS_MAX_POR_SEMESTRE:
                break
            if creditos + m.creditos > tope and not (fijada_aqui and creditos + m.creditos <= CREDITOS_MAX):
                continue
            elegidas.append(m)
            creditos += m.creditos
        for codigo, sem in fijadas.items():
            if sem == numero and codigo in pend_codigos and codigo not in {m.codigo for m in elegidas} \
                    and codigo not in ubicadas:
                avisos.append(f"{codigo} no pudo ir en el semestre {numero}: sus prerrequisitos aún no estarán "
                              "aprobados según el plan.")
        if cambio and cambio.evento != "posponer":
            # Un retiro o reprobación no permiten sustituir retroactivamente el curso.
            elegidas = [m for m in elegidas if m.codigo != cambio.codigo]
            if cambio.evento == "retirar":
                creditos = sum(m.creditos for m in elegidas)
        if not elegidas and not cambio:
            break
        semestres.append({
            "numero": numero, "creditos": creditos, "tope": tope,
            **({"sin_aprobar": cambio.codigo} if cambio and cambio.evento == "reprobar" else {}),
            "materias": [{"codigo": m.codigo, "nombre": m.nombre, "creditos": m.creditos, "semestre_malla": m.semestre,
                          "marcador": m.marcador, "fijada": fijadas.get(m.codigo) == numero,
                          "critica": info[m.codigo]["cadena"] > 0, "desbloquea": info[m.codigo]["desbloquea"],
                          **({"requisito_por_verificar": True} if not m.requisito_conocido else {})}
                         for m in elegidas]})
        ubicadas.update(m.codigo for m in elegidas)
        simulados.update(m.codigo for m in elegidas)

    sin_ubicar = []
    if len(ubicadas) < len(pendientes):
        reporte = {e.code: e for e in malla.reglas.report(carrera, simulados)}
        for m in pendientes:
            if m.codigo not in ubicadas:
                faltan = [list(g) for g in reporte[m.codigo].missing_groups]
                externos = sorted({c for g in faltan if not any(x in propios for x in g) for c in g
                                   if not es_condicion(c)})
                if externos:
                    motivo = (f"Requiere {' o '.join(externos)}, que no está en tu malla: confirma con tu "
                              "coordinación cómo cumplirlo")
                elif faltan:
                    motivo = "Sus prerrequisitos no se completan dentro del plan"
                else:
                    motivo = f"No cupo en {SEMESTRES_MAX} semestres con esta carga"
                sin_ubicar.append({"codigo": m.codigo, "nombre": m.nombre, "creditos": m.creditos,
                                   "faltan": faltan, "motivo": motivo})

    total = sum(m.creditos for m in malla.materias)
    aprobados = sum(propios[c].creditos for c in aprobadas_set if c in propios)
    en_curso_cr = sum(propios[c].creditos for c in curso)
    exonerados_cr = sum(propios[c].creditos for c in exoneradas if c in propios)
    publicados = {k: malla.info[k] for k in ("creditos_totales_publicados", "titulos_otorgados", "titulo_publicado")
                  if malla.info.get(k)}
    return {
        "carrera": carrera, "version": malla.reglas.version, "aviso": AVISO,
        "verificacion": malla.info.get("verificacion", "verificada_manualmente"),
        "creditos": {"total_malla": total, "aprobados": aprobados, "en_curso": en_curso_cr,
                     "exonerados": exonerados_cr, "pendientes": sum(m.creditos for m in pendientes),
                     "planificados": sum(m["creditos"] for s in semestres for m in s["materias"])},
        "materias": {"total": len(malla.materias), "aprobadas": len(aprobadas_set & set(propios)),
                     "en_curso": len(curso), "pendientes": len(pendientes),
                     "requisito_por_verificar": sum(1 for m in pendientes if not m.requisito_conocido)},
        "en_curso": [{"codigo": c, "nombre": propios[c].nombre, "creditos": propios[c].creditos} for c in curso],
        "criticas": [{"codigo": c, "nombre": propios[c].nombre, "cadena": info[c]["cadena"],
                      "desbloquea": info[c]["desbloquea"], "semestre_malla": propios[c].semestre}
                     for c in criticas[:10]],
        "semestres": semestres, "sin_ubicar": sin_ubicar, "avisos": avisos, "ignoradas": ignoradas,
        "semestres_restantes": len(semestres),
        "parametros": {"creditos_max": creditos_max, "cargas": {str(k): v for k, v in sorted(cargas.items())},
                       "fijadas": fijadas},
        "graduacion": {
            "publicado": publicados,
            "nota": ("La malla publica sus materias y créditos. Otros requisitos de graduación (por ejemplo, trabajo "
                     "de titulación o requisitos de idioma) dependen de tu carrera y del reglamento vigente: "
                     "confírmalos con tu coordinación."),
        },
    }
