"""Casos de uso académicos. API REST, MCP, web y pruebas entran por aquí.

Cada decisión sale de ``domain/``:
- elegibilidad Y/O: ``CurriculumRules.report`` sobre ``CurriculumGraph``;
- índices y preparación por período: ``CourseIndex`` (AVL), ``NRCIndex`` y
  ``prepare_scheduling``;
- cruces: ``domain.course_index.conflicts``;
- generación (backtracking/CSP), branch and bound y Top-K con heap:
  ``domain.scheduling``.

Esta capa traduce formatos y aplica la política del producto: 12 a 16 créditos,
componentes vinculados («Agrupado con»), cupos, restricciones de registro del
catálogo, profesores preferidos o evitados y límites de búsqueda. Las respuestas
son diccionarios JSON para que la API, el MCP y la web devuelvan lo mismo.
"""
from __future__ import annotations

import re
import time
from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import combinations

from domain.course_index.conflicts import Interval, conflicts
from domain.course_index.course_index import CourseIndex
from domain.curriculum_graph.graph import GraphError
from domain.integration.scheduling import CourseData, prepare_scheduling
from domain.scheduling import (
    Constraints,
    Meeting,
    Offering,
    Preferences,
    ScheduleError,
    ScheduleRequest,
    Stats,
    best_schedules_bnb,
    build_problem,
    generate_backtracking,
    score_schedule,
    top_k_heap,
)

from . import doble_carrera
from .catalogo import DIAS, Catalogo, Malla, Seccion, cargar_json
from .requisitos import condiciones_cumplidas, describir_faltantes, es_condicion
from .restricciones_seccion import NOMBRES_BANNER_V1, revisar
from .vinculos import Combinacion, combinaciones, motivo_incompatible

CREDITOS_MIN = 12
CREDITOS_MAX = 16
K_MAX = 50
MAX_SUGERIDAS = 5
MAX_PEDIDAS = 8
# Nodos que puede visitar la búsqueda antes de cortar. En el entorno de desarrollo,
# 1,5 millones de nodos tomaron ~22 s con la oferta 202620.
PRESUPUESTO_NODOS = 400_000
# Si la búsqueda exacta se corta, se repite con a lo sumo estas opciones por materia
# y el resultado se marca como parcial (válido, pero sin garantía de ser el mejor).
OPCIONES_REDUCIDAS = 3
METODOS = ("branch_and_bound", "backtracking")
# Bloque 3: límite de tiempo de la búsqueda (además del de nodos). Se reparte 70 % para la
# búsqueda exacta y el resto para la reducida; vencido, el resultado se marca parcial.
TIEMPO_MAXIMO_MS = 8000
TIEMPO_LIMITES_MS = (500, 20000)
MODOS_PROFESORES = ("obligatorio", "preferencia")
# Sugerencias de infactibilidad: cuántas relajaciones se prueban y con qué presupuesto cada una.
MAX_RELAJACIONES = 12
PRESUPUESTO_SUGERENCIA = 60_000
TIEMPO_SUGERENCIA_MS = 1200
# Créditos escalados para el motor: una materia de c créditos entra con c·ESCALA y una de 0
# créditos (p. ej. inglés ESL) con 1. Con a lo sumo MAX_PEDIDAS < ESCALA materias de 0
# créditos, «12 ≤ créditos reales ≤ 16» equivale exactamente a
# «12·ESCALA ≤ créditos escalados ≤ 16·ESCALA + n_cero», así que el motor (que exige
# créditos ≥ 1) recibe un problema equivalente y sus cotas siguen siendo válidas.
ESCALA = 100
SEPARADOR = "+"
REGLAS_DESCONOCIDAS = (
    "Correquisitos: la malla pública no los publica; no se verifican.",
    "Notas mínimas: se muestran cuando la malla las publica, pero no se verifican (la app no conoce tus notas).",
    "Graduación: la proyección de la malla requiere confirmación oficial.",
    "Equivalencias: solo las que declara el estudiante; no hay tabla oficial cargada.",
)


AVISO_OFERTA = "Oferta histórica. Los cupos registrados no indican disponibilidad actual."


class ErrorServicio(ValueError):
    """Error con código estable; la API lo traduce a HTTP."""

    def __init__(self, codigo: str, mensaje: str, estado_http: int = 400):
        super().__init__(f"{codigo}: {mensaje}")
        self.codigo = codigo
        self.mensaje = mensaje
        self.estado_http = estado_http

    def como_dict(self) -> dict:
        return {"codigo": self.codigo, "mensaje": self.mensaje}


def _hhmm(minuto: int) -> str:
    return f"{minuto // 60:02d}:{minuto % 60:02d}"


def _reunion(m: Meeting) -> dict:
    return {"dia": m.day, "dia_letra": DIAS[m.day], "inicio": _hhmm(m.start_minute), "fin": _hhmm(m.end_minute)}


def _seccion(s: Seccion) -> dict:
    locations = dict(s.ubicaciones)
    return {
        "periodo": s.periodo, "nrc": s.nrc, "codigo": s.codigo, "nombre": s.nombre, "tipo": s.tipo,
        "componente": s.componente, "paralelo": s.paralelo, "creditos": s.creditos, "cupos": s.cupos,
        "inscritos": s.inscritos, "disponibles": s.disponibles, "llena": s.llena, "lugar": s.lugar,
        "docentes": list(s.docentes), "docente": s.docente, "docente_asignado": bool(s.docentes),
        "vinculos": list(s.vinculos), "liga": s.liga,
        "restricciones": {k: list(v) for k, v in s.restricciones},
        "reuniones": [{**_reunion(m), **({"campus": s.campus} if s.campus else {}), **locations.get(m, {})}
                      for m in s.reuniones],
        **({"modalidad": s.modalidad} if s.modalidad else {}),
        **({"codigo_catalogo": s.codigo_catalogo} if s.codigo_catalogo else {}),
        **({"campus": s.campus} if s.campus else {}),
        **({"sesion": s.sesion} if s.sesion else {}),
        **({"bloques_publicados": list(s.bloques_publicados)} if s.bloques_publicados else {}),
        **({"cupos_desglose": s.cupos_desglose} if s.cupos_desglose else {}),
    }


def _intervalos(reuniones: Iterable[Meeting]) -> list[Interval]:
    return [Interval(m.day, m.start_minute, m.end_minute) for m in reuniones]


def _se_cruzan(a: Iterable[Meeting], b: Iterable[Meeting]) -> bool:
    return conflicts(_intervalos(a), _intervalos(b))


NOMBRES_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def _hhmm(minutos: int) -> str:
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _resumen(secciones: list[Seccion]) -> dict:
    """Datos para explicar un horario: días, días libres (L–V), primera y última hora y huecos."""
    por_dia: dict[int, list] = {}
    for s in secciones:
        for m in s.reuniones:
            por_dia.setdefault(m.day, []).append(m)
    huecos = 0
    for ms in por_dia.values():
        ms = sorted(ms)
        huecos += sum(max(0, b.start_minute - a.end_minute) for a, b in zip(ms, ms[1:], strict=False))
    todas = [m for ms in por_dia.values() for m in ms]
    return {"dias": sorted(por_dia), "dias_libres": [d for d in range(5) if d not in por_dia],
            "primera_hora": _hhmm(min(m.start_minute for m in todas)) if todas else None,
            "ultima_hora": _hhmm(max(m.end_minute for m in todas)) if todas else None,
            "huecos_minutos": huecos, "minutos_de_clase": sum(m.end_minute - m.start_minute for m in todas)}


def _distancia(a: list[str], b: list[str]) -> float:
    """Distancia de Jaccard entre los NRC de dos horarios (0 = iguales, 1 = sin NRC en común)."""
    x, y = set(a), set(b)
    return 1 - len(x & y) / len(x | y) if x | y else 0.0


def _nombres(lista: Iterable[str] | None) -> set[str]:
    if lista is None:
        return set()
    if isinstance(lista, (str, bytes)):
        raise ErrorServicio("INVALID_TEACHERS", "los profesores van en una lista de nombres")
    return {str(n).strip().casefold() for n in lista if str(n).strip()}


@dataclass(frozen=True)
class _Opcion:
    """Una combinación vinculada de componentes de una materia, tal como la ve el motor."""
    oferta: Offering
    combinacion: Combinacion
    equivalentes: tuple[tuple[str, ...], ...]  # otras combinaciones con el mismo horario
    preferida: bool = False  # alguna sección la dicta un profesor preferido
    evitada: bool = False  # alguna sección la dictan solo profesores evitados


class _BusquedaExcedida(Exception):
    def __init__(self, motivo: str = "nodos"):
        super().__init__(motivo)
        self.motivo = motivo


class _Presupuesto(Stats):
    """Contadores del motor (``Stats``) que cortan la búsqueda al pasar el límite de nodos."""

    def __init__(self, limite: int, vence: float | None = None):
        object.__setattr__(self, "limite", limite)
        object.__setattr__(self, "vence", vence)  # time.monotonic() límite, o None
        super().__init__()

    def __setattr__(self, nombre, valor):
        if nombre == "nodes":
            if valor > self.limite:
                raise _BusquedaExcedida("nodos")
            if self.vence is not None and valor and valor % 512 == 0 and time.monotonic() > self.vence:
                raise _BusquedaExcedida("tiempo")
        object.__setattr__(self, nombre, valor)


class _VistaProgramable:
    """Vista de elegibilidad para ``prepare_scheduling``: solo materias con NRC propio y créditos."""

    def __init__(self, elegibles: tuple[str, ...]):
        self._elegibles = elegibles

    def eligible_courses(self, passed_codes):
        return self._elegibles


class ServicioAcademico:
    def __init__(self, catalogo: Catalogo | None = None):
        self.catalogo = catalogo or cargar_json()

    # ------------------------------------------------------------------ consultas
    def _nombres_banner(self, carrera: str, periodo: str) -> tuple[tuple[str, ...], bool]:
        """Nombres Banner de la carrera y si su formato está confirmado en la oferta del período."""
        malla = self.catalogo.mallas[carrera]
        nombre = malla.info.get("nombre_banner")
        if not nombre:
            return NOMBRES_BANNER_V1.get(carrera, ()), carrera in NOMBRES_BANNER_V1
        clave = ("banner", periodo)
        observados = self.catalogo.derivados.get(clave)
        if observados is None:
            observados = frozenset(v for s in self._periodo(periodo).secciones for k, vs in s.restricciones
                                   if k in ("carreras_incluidos", "carreras_excluidos") for v in vs)
            self.catalogo.derivados[clave] = observados
        return (nombre,), nombre in observados or carrera in NOMBRES_BANNER_V1

    def _revisar(self, seccion, carrera: str | list[str], nivel: str | None):
        # Una sección compartida debe respetar las restricciones de ambas carreras.
        carreras = [carrera] if isinstance(carrera, str) else carrera
        revisiones = [revisar(seccion, c, nivel, *self._nombres_banner(c, seccion.periodo)) for c in carreras]
        resultado = revisiones[0]
        for r in revisiones[1:]:
            resultado.permitida &= r.permitida
            resultado.motivos.extend(m for m in r.motivos if m not in resultado.motivos)
            resultado.sin_verificar.extend(m for m in r.sin_verificar if m not in resultado.sin_verificar)
        return resultado

    def _malla(self, carrera: str) -> Malla:
        if not isinstance(carrera, str) or carrera not in self.catalogo.mallas:
            raise ErrorServicio("CAREER_NOT_SUPPORTED", f"carrera no soportada: {carrera!r}", 404)
        return self.catalogo.mallas[carrera]

    def _periodo(self, periodo: str):
        if not isinstance(periodo, str) or periodo not in self.catalogo.periodos:
            raise ErrorServicio("UNKNOWN_TERM", f"período sin oferta cargada: {periodo!r}", 404)
        return self.catalogo.periodos[periodo]

    def carreras(self) -> dict:
        # El listado depende solo del catálogo (nada personal): se calcula una vez por catálogo
        # y se devuelven copias para que nadie altere el compartido.
        lista = self.catalogo.derivados.get("carreras")
        if lista is None:
            lista = self.catalogo.derivados["carreras"] = tuple(self._listar_carreras())
        return {"carreras": [dict(c) for c in lista], "fuente": self.catalogo.fuentes.get("mallas", ""),
                "periodos": [{"id": p.codigo, "nombre": p.nombre, "consultado": p.consultado,
                              "secciones": len(p.secciones)} for p in self.catalogo.periodos.values()]}

    def _listar_carreras(self) -> list[dict]:
        mallas = self.catalogo.mallas
        if hasattr(mallas, "resumen"):  # sin construir las reglas de cada carrera
            lista = [mallas.resumen(c) for c in mallas]
        else:
            lista = [{"id": m.carrera, "titulo": m.titulo, "modalidad": m.modalidad, "colegio": m.colegio,
                      "materias": len(m.materias), "semestres": len({x.semestre for x in m.materias}),
                      "version": m.reglas.version,
                      "verificacion": m.info.get("verificacion", "verificada_manualmente"),
                      "reglas_desconocidas": sum(1 for x in m.materias if not x.requisito_conocido)}
                     for m in mallas.values()]
        lista.sort(key=lambda c: (c["colegio"], c["titulo"], c["id"]))
        return lista

    def malla(self, carrera: str) -> dict:
        malla = self._malla(carrera)
        info = dict(malla.info)
        return {"carrera": malla.carrera, "titulo": malla.titulo, "modalidad": malla.modalidad,
                "colegio": malla.colegio, "version": malla.reglas.version,
                "fuente": info.get("fuente") or self.catalogo.fuentes.get("mallas", ""),
                "consultado": info.get("consultado") or self.catalogo.fuentes.get("mallas_consultadas", ""),
                "verificacion": info.get("verificacion", "verificada_manualmente"),
                "creditos_totales_publicados": info.get("creditos_totales_publicados"),
                "guia_especializacion": list(info.get("guia_especializacion", ())),
                "avisos": list(info.get("avisos", ())),
                "materias": [self._materia_malla(m, info.get("ajustes_reglas", {})) for m in malla.materias]}

    @staticmethod
    def _materia_malla(m, ajustes: dict) -> dict:
        item = {"codigo": m.codigo, "nombre": m.nombre, "creditos": m.creditos, "semestre": m.semestre,
                "requisito": m.requisito, "grupos": [list(g) for g in m.grupos], "marcador": m.marcador,
                "estado_requisito": m.estado_requisito}
        if m.codigo in ajustes:
            item["ajuste_regla"] = ajustes[m.codigo]
        if m.notas_minimas:
            item["notas_minimas"] = dict(m.notas_minimas)
        if m.creditos_publicados:
            item["creditos_publicados"] = m.creditos_publicados
        return item

    def buscar_materias(self, texto: str, carrera: str | None = None, limite: int = 20) -> dict:
        if not isinstance(texto, str) or not texto.strip():
            raise ErrorServicio("INVALID_QUERY", "escribe parte del código o del nombre")
        if not isinstance(limite, int) or isinstance(limite, bool) or not 1 <= limite <= 100:
            raise ErrorServicio("INVALID_QUERY", "limite debe estar entre 1 y 100")
        q = texto.strip().casefold()
        mallas = [self._malla(carrera)] if carrera else list(self.catalogo.mallas.values())
        vistos: dict[str, dict] = {}
        for malla in mallas:
            for m in malla.materias:
                if q in m.codigo.casefold() or q in m.nombre.casefold():
                    item = vistos.setdefault(m.codigo, {"codigo": m.codigo, "nombre": m.nombre,
                                                        "creditos": m.creditos, "carreras": []})
                    item["carreras"].append({"carrera": malla.carrera, "semestre": m.semestre})
        resultados = sorted(vistos.values(), key=lambda x: x["codigo"])
        return {"resultados": resultados[:limite], "total": len(resultados)}

    def prerrequisitos(self, carrera: str, codigo: str) -> dict:
        malla = self._malla(carrera)
        materia = malla.materia(codigo)
        if materia is None:
            raise ErrorServicio("UNKNOWN_COURSE", f"{codigo!r} no está en la malla {carrera}", 404)
        nombres = self.catalogo.nombres
        propios = {m.codigo for m in malla.materias}
        dependientes = [m.codigo for m in malla.materias if any(codigo in g for g in m.grupos)]
        return {"carrera": carrera, "codigo": codigo, "nombre": materia.nombre, "requisito": materia.requisito,
                "estado_requisito": materia.estado_requisito, "verificar": not materia.requisito_conocido,
                "grupos": [[{"codigo": c, "nombre": nombres.get(c, ""), "condicion": es_condicion(c),
                             "externo": not es_condicion(c) and c not in propios} for c in g]
                           for g in materia.grupos],
                # Todas las alternativas alcanzables: no son todas obligatorias.
                "dependencias_posibles": [c for c in malla.reglas.potential_dependencies(codigo)
                                          if not es_condicion(c)],
                "habilita": dependientes}

    def oferta(self, periodo: str, codigo: str | None = None, carrera: str | None = None,
               profesor: str | None = None) -> dict:
        p = self._periodo(periodo)
        codigos_malla = {m.codigo for m in self._malla(carrera).materias} if carrera else None
        q = profesor.strip().casefold() if isinstance(profesor, str) and profesor.strip() else None
        secciones = [s for s in p.secciones
                     if (codigo is None or s.codigo == codigo) and (codigos_malla is None or s.codigo in codigos_malla)
                     and (q is None or any(q in d.casefold() for d in s.docentes))]
        return {"periodo": p.codigo, "nombre": p.nombre, "fuente": p.fuente, "consultado": p.consultado,
                "aviso_oferta": AVISO_OFERTA, "secciones": [_seccion(s) for s in secciones]}

    def profesores(self, periodo: str, texto: str | None = None, codigo: str | None = None) -> dict:
        """Docentes publicados en el período, con sus materias y NRC (para buscar y filtrar)."""
        p = self._periodo(periodo)
        q = texto.strip().casefold() if isinstance(texto, str) and texto.strip() else None
        indice: dict[str, dict] = {}
        sin_asignar = 0
        for s in p.secciones:
            if codigo is not None and s.codigo != codigo:
                continue
            if not s.docentes:
                sin_asignar += 1
            for d in s.docentes:
                if q and q not in d.casefold():
                    continue
                item = indice.setdefault(d, {"nombre": d, "materias": set(), "nrcs": []})
                item["materias"].add(s.codigo)
                item["nrcs"].append(s.nrc)
        lista = [dict(v, materias=sorted(v["materias"])) for _, v in sorted(indice.items())]
        return {"periodo": periodo, "profesores": lista, "nrcs_sin_docente": sin_asignar}

    # ------------------------------------------------------------------ elegibilidad
    @staticmethod
    def _exoneradas(malla: Malla, cumplidos: set[str]) -> set[str]:
        """Materias que una condición cumplida reemplaza según la propia malla.

        La malla escribe, p. ej., ``ESL 0004`` ← ``ESL 0003 | ESLEXO>=3``: la exoneración hasta el
        nivel 3 cuenta en lugar de ``ESL 0003``. Si ``ESLEXO>=3`` se cumple, ``ESL 0003`` queda
        «exonerada»: no se ofrece ni se sugiere, pero tampoco se marca como aprobada.
        """
        salida = set()
        for m in malla.materias:
            for g in m.grupos:
                conds = [c for c in g if es_condicion(c) and c in cumplidos]
                if conds:
                    salida.update(c for c in g if not es_condicion(c) and c not in cumplidos and len(g) == 2)
        return salida

    def _aprobadas(self, malla: Malla, aprobadas: Iterable[str], ingles_exonerado: int, exoneracion_posgrado: bool,
                   equivalencias: dict | None = None):
        if isinstance(aprobadas, (str, bytes)):
            raise ErrorServicio("INVALID_PASSED", "aprobadas debe ser una lista de códigos")
        if (isinstance(ingles_exonerado, bool) or not isinstance(ingles_exonerado, int)
                or not 0 <= ingles_exonerado <= 7):
            raise ErrorServicio("INVALID_PASSED", "ingles_exonerado debe ser un nivel entre 0 y 7")
        equivalencias = dict(equivalencias or {})
        conocidos = {r.code for r in malla.reglas.snapshot()[1]}
        usadas, ignoradas = [], []
        for c in list(aprobadas) + list(equivalencias):
            if isinstance(c, str) and c in conocidos and not es_condicion(c):
                if c not in usadas:
                    usadas.append(c)
            elif c not in ignoradas:
                ignoradas.append(c)
        cumplidas = condiciones_cumplidas(malla.condiciones, ingles_exonerado, exoneracion_posgrado)
        return usadas, ignoradas, set(usadas) | cumplidas

    def elegibilidad(self, carrera: str, aprobadas: Iterable[str] = (), ingles_exonerado: int = 0,
                     exoneracion_posgrado: bool = False, equivalencias: dict | None = None,
                     periodo: str | None = None, *, segunda_carrera: str | None = None,
                     aprobadas_segunda: Iterable[str] = ()) -> dict:
        """Estados: ``aprobada``, ``habilitada`` o ``bloqueada`` (con el requisito que falta).

        ``equivalencias`` = {código de la malla: texto de la equivalencia declarada}.
        Con ``periodo`` se indica además si la materia tiene NRC en ese período.
        """
        malla = self._malla(carrera)
        if not isinstance(aprobadas_segunda, (list, tuple, set, frozenset)):
            raise ErrorServicio("INVALID_PASSED", "aprobadas_segunda debe ser una lista de códigos")
        if segunda_carrera is not None:
            segunda = self._malla(segunda_carrera)
            motivo = doble_carrera.incompatibilidad(malla, segunda)
            if motivo:
                raise ErrorServicio("INCOMPATIBLE_CAREERS", motivo)
            propias = {m.codigo for m in malla.materias}
            exclusivas = {m.codigo for m in segunda.materias if not m.marcador} - propias
            if any(not isinstance(c, str) or c not in exclusivas for c in aprobadas_segunda):
                raise ErrorServicio("INVALID_PASSED",
                                    "Solo se admiten materias concretas exclusivas de la segunda carrera")
            adicionales = sorted(set(aprobadas_segunda))
            principal = self.elegibilidad(carrera, aprobadas, ingles_exonerado, exoneracion_posgrado,
                                          equivalencias, periodo)
            comunes, conflictos = doble_carrera.coincidencias(malla, segunda, principal)
            # No pasar las aprobadas externas ni las exoneraciones de la otra malla.
            otra = self.elegibilidad(segunda_carrera, comunes + adicionales, periodo=periodo)
            return doble_carrera.combinar(principal, otra, adicionales, conflictos)
        if aprobadas_segunda:
            raise ErrorServicio("INVALID_PASSED", "Selecciona una segunda carrera para declarar sus aprobadas")
        equivalencias = dict(equivalencias or {})
        usadas, ignoradas, cumplidos = self._aprobadas(malla, aprobadas, ingles_exonerado, exoneracion_posgrado,
                                                       equivalencias)
        try:
            reporte = {e.code: e for e in malla.reglas.report(carrera, cumplidos)}
        except GraphError as exc:
            raise ErrorServicio(exc.code, str(exc)) from exc
        estados = {"PASSED": "aprobada", "ELIGIBLE": "habilitada", "UNSATISFIED_PREREQUISITES": "bloqueada",
                   "UNKNOWN_RULES": "desconocida", "UNSUPPORTED_COREQUISITE": "desconocida"}
        oferta = None
        if periodo is not None:
            oferta = {}
            for s in self._periodo(periodo).secciones:
                oferta[s.codigo] = oferta.get(s.codigo, 0) + 1
        propios = {m.codigo for m in malla.materias}
        exoneradas = self._exoneradas(malla, cumplidos)
        ajustes_reglas = malla.info.get("ajustes_reglas", {})
        materias, avisos = [], []
        for m in malla.materias:
            e = reporte[m.codigo]
            item = {"codigo": m.codigo, "nombre": m.nombre, "creditos": m.creditos, "semestre": m.semestre,
                    "estado": estados[e.status], "marcador": m.marcador, "requisito": m.requisito}
            if m.estado_requisito != "verificado":
                item["estado_requisito"] = m.estado_requisito
            if e.status == "UNKNOWN_RULES" and not m.requisito_conocido:
                item["motivo"] = ("La malla publica un requisito que no se pudo interpretar; confírmalo con tu "
                                  "coordinación antes de inscribirte" if m.estado_requisito == "no_interpretable"
                                  else "No se pudo consultar el requisito publicado; confírmalo con tu coordinación")
            if m.notas_minimas:
                item["notas_minimas"] = dict(m.notas_minimas)
            if m.codigo in ajustes_reglas:
                item["ajuste_regla"] = ajustes_reglas[m.codigo]
            if m.codigo in exoneradas and e.status != "PASSED":
                item["estado"] = "exonerada"
                item["motivo"] = "Cubierta por tu exoneración declarada (según la malla); no necesitas tomarla"
            if e.status == "PASSED":
                item["origen"] = "equivalencia" if m.codigo in equivalencias else "aprobada"
                if m.codigo in equivalencias:
                    item["equivalencia"] = str(equivalencias[m.codigo])
            if e.status == "UNSATISFIED_PREREQUISITES" and item["estado"] == "bloqueada":
                item["faltan"] = [list(g) for g in e.missing_groups]
                item["motivo"] = "Debe aprobar " + describir_faltantes(e.missing_groups, self.catalogo.nombres)
            externos = sorted({c for g in m.grupos for c in g if c not in propios and not es_condicion(c)})
            if externos:
                item["requisitos_externos"] = externos
            if oferta is not None:
                item["secciones_en_periodo"] = oferta.get(m.codigo, 0)
            if e.status == "PASSED" and m.grupos and not all(any(c in cumplidos for c in g) for g in m.grupos):
                avisos.append({"codigo": m.codigo, "mensaje": "marcada como aprobada sin su prerrequisito"})
            materias.append(item)
        total = sum(m.creditos for m in malla.materias)
        aprobados = sum(m.creditos for m in malla.materias if m.codigo in cumplidos)
        conteo = {k: sum(1 for x in materias if x["estado"] == k)
                  for k in ("aprobada", "habilitada", "bloqueada", "exonerada", "desconocida")}
        return {"carrera": carrera, "version": malla.reglas.version, "aprobadas": usadas, "ignoradas": ignoradas,
                "ingles_exonerado": ingles_exonerado, "exoneracion_posgrado": exoneracion_posgrado,
                "creditos": {"aprobados": aprobados, "pendientes": total - aprobados, "total": total},
                "conteo": conteo, "materias": materias, "avisos": avisos,
                "reglas_desconocidas": list(REGLAS_DESCONOCIDAS)}

    # ------------------------------------------------------------------ componentes vinculados
    def _secciones_utiles(self, periodo: str, codigo: str, carrera: str | list[str], *, incluir_llenas: bool,
                          fijados: set[str], nivel: str | None, evitar: set[str],
                          excluidos: set[str] | frozenset[str] = frozenset()) -> tuple[list[Seccion], dict, list]:
        """Secciones de ``codigo`` que el estudiante puede tomar, y por qué se descartaron las demás."""
        p = self._periodo(periodo)
        todas = [s for s in p.secciones if s.codigo == codigo]
        descartes = {"sin_horario": [], "llenas": [], "restringidas": [], "profesor_evitado": []}
        sin_verificar: list[str] = []
        utiles = []
        for s in todas:
            if s.nrc in excluidos:
                descartes.setdefault("excluidos", []).append(s.nrc)
                continue
            if not s.reuniones:
                descartes["sin_horario"].append(s.nrc)
                continue
            if s.llena and not incluir_llenas and s.nrc not in fijados:
                descartes["llenas"].append(s.nrc)
                continue
            rev = self._revisar(s, carrera, nivel)
            if not rev.permitida:
                descartes["restringidas"].append({"nrc": s.nrc, "motivos": rev.motivos})
                continue
            if evitar and s.nrc not in fijados and s.docentes and all(d.casefold() in evitar for d in s.docentes):
                descartes["profesor_evitado"].append(s.nrc)
                continue
            sin_verificar.extend(rev.sin_verificar)
            utiles.append(s)
        # Filtering every lab cannot make a theory-only schedule valid.
        faltan = {s.componente for s in todas} - {s.componente for s in utiles}
        if faltan:
            descartes["faltan_componentes"] = sorted(faltan)
            utiles = []
        return utiles, descartes, sin_verificar

    def _combinaciones(self, secciones: list[Seccion], fijados: set[str], preferidos: set[str]):
        combos, estado = combinaciones(secciones)
        if fijados:
            combos = [c for c in combos if fijados.issubset(c.nrcs)]
        if preferidos:
            con_pref = [c for c in combos if any(d.casefold() in preferidos for s in c.secciones for d in s.docentes)]
            if con_pref:  # si ningún paralelo tiene al profesor preferido, se usan todos
                combos = con_pref
        return combos, estado

    def componentes(self, periodo: str, carrera: str, nrc: str, seleccion: Iterable[str] = (), *,
                    nivel: str | None = None, incluir_llenas: bool = False,
                    aprobadas: Iterable[str] | None = None, ingles_exonerado: int = 0,
                    exoneracion_posgrado: bool = False, equivalencias: dict | None = None) -> dict:
        """Elige los ejercicios/laboratorios vinculados a ``nrc`` que mejor encajan con ``seleccion``.

        Devuelve la combinación elegida (o ``None`` con el motivo), las alternativas
        válidas y los NRC del mismo curso que no se pueden usar con su motivo.
        """
        p = self._periodo(periodo)
        por_nrc = {s.nrc: s for s in p.secciones}
        if nrc not in por_nrc:
            raise ErrorServicio("UNKNOWN_NRC", f"NRC {nrc} no existe en {periodo}", 404)
        base = por_nrc[nrc]
        if aprobadas is not None:
            # Con el progreso del estudiante: una materia no habilitada no se puede agregar.
            info = next((m for m in self.elegibilidad(carrera, aprobadas, ingles_exonerado, exoneracion_posgrado,
                                                      equivalencias)["materias"] if m["codigo"] == base.codigo), None)
            if info is None or info["estado"] != "habilitada":
                motivo = (info or {}).get("motivo") or ("ya está aprobada" if info and info["estado"] == "aprobada"
                                                         else f"no está en la malla {carrera}")
                raise ErrorServicio("NOT_ELIGIBLE", f"{base.codigo}: {motivo}")
        otras = [por_nrc[n] for n in dict.fromkeys(str(x) for x in seleccion) if n in por_nrc and
                 por_nrc[n].codigo != base.codigo]
        mismas = [s for s in p.secciones if s.codigo == base.codigo]
        con_horario = [s for s in mismas if s.reuniones]
        completas = {s.componente for s in con_horario} == {s.componente for s in mismas}
        combos, estado = combinaciones(con_horario if completas else [])
        combos = [c for c in combos if nrc in c.nrcs]
        validas, rechazadas = [], []
        for c in combos:
            motivos = []
            for s in c.secciones:
                if s.llena and not incluir_llenas and s.nrc != nrc:
                    motivos.append(f"{s.componente} {s.nrc} sin cupo")
                rev = self._revisar(s, carrera, nivel)
                motivos.extend(rev.motivos)
                for o in otras:
                    if _se_cruzan(s.reuniones, o.reuniones):
                        motivos.append(f"{s.nrc} se cruza con {o.codigo} ({o.nrc})")
            (rechazadas if motivos else validas).append((c, motivos))
        incompatibles = []
        for s in mismas:
            if s.componente == base.componente or any(s.nrc in c.nrcs for c in combos):
                continue
            incompatibles.append({"nrc": s.nrc, "componente": s.componente,
                                  "motivo": motivo_incompatible(base, s) or "sin combinación válida"})

        def clave(par):
            c, _ = par
            dias_nuevos = len({m.day for s in c.secciones for m in s.reuniones} -
                              {m.day for o in otras for m in o.reuniones})
            return (-min(s.disponibles if s.disponibles is not None else -1 for s in c.secciones), dias_nuevos, c.nrcs)

        validas.sort(key=clave)
        def fmt(c, motivos=()):
            return {"nrcs": list(c.nrcs), "secciones": [_seccion(s) for s in c.secciones], "motivos": list(motivos)}
        elegida = fmt(validas[0][0]) if validas else None
        motivo = None
        if not validas:
            if estado != "compatible":
                motivo = "el catálogo no publica cómo se vinculan los componentes de esta materia"
            elif not combos:
                motivo = "no hay componentes vinculados a este NRC sin cruce entre ellos"
            else:
                motivo = "todas las combinaciones vinculadas tienen cruce, falta de cupo o restricción"
        return {"periodo": periodo, "codigo": base.codigo, "nrc": nrc, "vinculacion": estado,
                "aviso_oferta": AVISO_OFERTA, "elegida": elegida, "motivo": motivo,
                "alternativas": [fmt(c) for c, _ in validas[1:]],
                "rechazadas": [fmt(c, m) for c, m in rechazadas], "incompatibles": incompatibles}

    # ------------------------------------------------------------------ horarios
    def _preferencias(self, datos: dict | None) -> Preferences:
        datos = dict(datos or {})
        rangos = {k: tuple(self._franja(f) for f in datos.pop(k, ())) for k in ("preferred_ranges", "avoided_ranges")}
        permitidos = {"free_day", "minimize_days", "minimize_gaps", "w_free_day", "w_days", "w_gaps",
                      "w_preferred", "w_avoided", "w_priority"}
        extra = set(datos) - permitidos
        if extra:
            raise ErrorServicio("INVALID_PREFERENCES", f"preferencias desconocidas: {sorted(extra)}")
        try:
            return Preferences(**datos, **rangos)
        except (TypeError, ScheduleError) as exc:
            raise ErrorServicio("INVALID_PREFERENCES", str(exc)) from exc

    @staticmethod
    def _ventana(entrada: str | None, salida: str | None) -> tuple[Meeting, ...]:
        """Hora de entrada/salida como franjas de todos los días: antes de la entrada y después de la salida."""
        def minutos(valor, nombre):
            if valor is None or valor == "":
                return None
            try:
                hh, mm = str(valor).split(":")
                total = int(hh) * 60 + int(mm)
            except ValueError:
                raise ErrorServicio("INVALID_RANGE", f"{nombre} debe tener formato HH:MM") from None
            if not 0 <= total <= 1440 or not 0 <= int(mm) < 60:
                raise ErrorServicio("INVALID_RANGE", f"{nombre} fuera de rango")
            return total
        a, b = minutos(entrada, "hora_entrada"), minutos(salida, "hora_salida")
        if a is not None and b is not None and a >= b:
            raise ErrorServicio("INVALID_RANGE", "la hora de entrada debe ser anterior a la de salida")
        franjas = []
        for dia in range(7):
            if a:
                franjas.append(Meeting(dia, 0, a))
            if b is not None and b < 1440:
                franjas.append(Meeting(dia, b, 1440))
        return tuple(franjas)

    def generar_horarios(self, periodo: str, carrera: str, aprobadas: Iterable[str] = (), *,
                         diversidad: bool = False, sugerir: bool = True, **kw) -> dict:
        """Mejores horarios (``_generar``) con dos extras opcionales.

        * ``diversidad``: se buscan hasta 4·k horarios y, en orden de puntaje, se eligen los que
          difieren de los ya elegidos en al menos un tercio de sus NRC. El resultado lo dice: ya no
          son «los k mejores» por puntaje.
        * ``sugerir``: si no hay ningún horario, se prueban relajaciones de una restricción a la vez
          y se devuelven las que sí producen horarios. **Nunca se aplican solas**: el cliente debe
          volver a pedir con los ``cambios`` que el usuario acepte.
        """
        k = kw.get("k", 10)
        if diversidad and isinstance(k, int) and not isinstance(k, bool) and 1 <= k <= K_MAX:
            r = self._generar(periodo, carrera, aprobadas, **dict(kw, k=min(K_MAX, 4 * k)))
            r = self._diversificar(r, k)
        else:
            r = self._generar(periodo, carrera, aprobadas, **kw)
            r["diversidad"] = None
        r["sugerencias"], r["sugerencias_completas"] = [], True
        if sugerir and not r["horarios"]:
            r["sugerencias"], r["sugerencias_completas"] = self._sugerencias(periodo, carrera, aprobadas, kw, r)
        return r

    @staticmethod
    def _diversificar(r: dict, k: int, umbral: float = 1 / 3) -> dict:
        candidatos = r["horarios"]
        elegidos = []
        for h in candidatos:
            if len(elegidos) == k:
                break
            if all(_distancia(h["nrcs"], e["nrcs"]) >= umbral for e in elegidos):
                elegidos.append(h)
        for h in candidatos:  # si no alcanza, se completan con los mejores restantes
            if len(elegidos) == k:
                break
            if h not in elegidos:
                elegidos.append(h)
        elegidos.sort(key=lambda h: h["posicion"])
        for pos, h in enumerate(elegidos, start=1):
            h["posicion_por_puntaje"], h["posicion"] = h["posicion"], pos
        r.update(horarios=elegidos, k=k, diversidad={
            "candidatos": len(candidatos), "umbral": round(umbral, 3),
            "descripcion": f"Entre los {len(candidatos)} mejores por puntaje se eligieron horarios que difieren en al "
                           "menos un tercio de sus NRC; el orden sigue el puntaje. No son necesariamente los "
                           f"{k} de mayor puntaje."})
        return r

    def _sugerencias(self, periodo: str, carrera: str, aprobadas, kw: dict, base: dict) -> tuple[list[dict], bool]:
        """Relajaciones de UNA restricción que vuelven factible la búsqueda (cada una se verifica)."""
        dias = list(kw.get("dias_bloqueados") or [])
        requeridas = list(dict.fromkeys(kw.get("requeridas") or []))
        opcionales = [list(o) if not isinstance(o, str) else [o, 1] for o in kw.get("opcionales") or []]
        modos = {"preferidos": "obligatorio", "evitar": "obligatorio", **dict(kw.get("modo_profesores") or {})}
        candidatas: list[tuple[str, dict]] = []
        for d in dias:
            candidatas.append((f"Permitir clases el {NOMBRES_DIAS[int(d)]}",
                               {"dias_bloqueados": [x for x in dias if x != d]}))
        if kw.get("hora_entrada") or kw.get("hora_salida"):
            if kw.get("modo_horario", "obligatorio") == "obligatorio":
                candidatas.append(("Tratar la hora de entrada/salida como preferencia",
                                   {"modo_horario": "preferencia"}))
            if kw.get("hora_entrada"):
                candidatas.append(("Quitar la hora de entrada", {"hora_entrada": None}))
            if kw.get("hora_salida"):
                candidatas.append(("Quitar la hora de salida", {"hora_salida": None}))
        if kw.get("creditos_min", CREDITOS_MIN) > CREDITOS_MIN:
            candidatas.append((f"Bajar el mínimo a {CREDITOS_MIN} créditos", {"creditos_min": CREDITOS_MIN}))
        if kw.get("creditos_max", CREDITOS_MAX) < CREDITOS_MAX:
            candidatas.append((f"Subir el máximo a {CREDITOS_MAX} créditos", {"creditos_max": CREDITOS_MAX}))
        if kw.get("profesores_evitar") and modos["evitar"] == "obligatorio":
            candidatas.append(("Tratar los profesores a evitar como preferencia",
                               {"modo_profesores": dict(modos, evitar="preferencia")}))
        if kw.get("profesores_preferidos") and modos["preferidos"] == "obligatorio":
            candidatas.append(("Tratar los profesores preferidos como preferencia",
                               {"modo_profesores": dict(modos, preferidos="preferencia")}))
        for n in kw.get("fijados") or []:
            candidatas.append((f"No fijar el NRC {n}", {"fijados": [x for x in kw["fijados"] if x != n]}))
        for c in requeridas:
            candidatas.append((f"Hacer opcional {c}", {"requeridas": [x for x in requeridas if x != c],
                                                       "opcionales": opcionales + [[c, 3]]}))
        llenas = any((m or {}).get("llenas") for m in base.get("sin_opciones", {}).values())
        if llenas and not kw.get("incluir_llenas"):
            candidatas.append(("Incluir secciones sin cupo (tendrías que pedir sobrecupo)", {"incluir_llenas": True}))
        sugerencias, completas, fin = [], True, time.monotonic() + 4  # tope total
        for i, (descripcion, cambios) in enumerate(candidatas):
            if i >= MAX_RELAJACIONES or time.monotonic() > fin:
                completas = False
                break
            try:
                r = self._generar(periodo, carrera, aprobadas, **dict(
                    kw, **cambios, k=1, presupuesto_nodos=PRESUPUESTO_SUGERENCIA,
                    tiempo_maximo_ms=TIEMPO_SUGERENCIA_MS))
            except ErrorServicio:
                continue
            if r["horarios"]:
                h = r["horarios"][0]
                sugerencias.append({"id": f"s{len(sugerencias) + 1}", "descripcion": descripcion, "cambios": cambios,
                                    "vista_previa": {"puntaje": h["puntaje"], "creditos": h["creditos"],
                                                     "materias": [m["codigo"] for m in h["materias"]],
                                                     "verificada": r["estado"] == "optimo"}})
        return sugerencias, completas

    @staticmethod
    def _franja(f) -> Meeting:
        try:
            if isinstance(f, dict):
                ini, fin = f["inicio"], f["fin"]
                if not all(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]|24:00", t) for t in (ini, fin)):
                    raise ValueError
                a = int(ini[:2]) * 60 + int(ini[-2:])
                b = int(fin[:2]) * 60 + int(fin[-2:])
                return Meeting(int(f["dia"]), a, b)
            return Meeting(*f)
        except (KeyError, TypeError, ValueError, ScheduleError) as exc:
            raise ErrorServicio("INVALID_RANGE", f"franja inválida: {f!r}") from exc

    @staticmethod
    def _agrupar(combos: list[Combinacion], periodo: str, codigo: str, meta,
                 preferidos: set[str] = frozenset(), evitar: set[str] = frozenset()) -> list[_Opcion]:
        """Combinaciones con el mismo horario son equivalentes para el motor.

        Representa al grupo la que no tiene profesores evitados, luego la de un profesor preferido
        y luego la de más cupo; las demás quedan como equivalentes.
        """
        def preferida(c):
            return any(d.casefold() in preferidos for s in c.secciones for d in s.docentes)

        def evitada(c):
            return any(s.docentes and all(d.casefold() in evitar for d in s.docentes) for s in c.secciones)

        grupos: dict[tuple, list[Combinacion]] = {}
        for c in combos:
            grupos.setdefault(tuple(s.reuniones for s in c.secciones), []).append(c)
        opciones = []
        for lista in grupos.values():
            lista.sort(key=lambda c: (
                evitada(c), not preferida(c),
                -min(s.disponibles if s.disponibles is not None else -1 for s in c.secciones), c.nrcs
            ))
            c = lista[0]
            reuniones = tuple(sorted(m for s in c.secciones for m in s.reuniones))
            oferta = Offering(periodo, SEPARADOR.join(c.nrcs), codigo, "/".join(s.paralelo for s in c.secciones),
                              " / ".join(sorted({d for s in c.secciones for d in s.docentes})), reuniones, *meta)
            opciones.append(_Opcion(oferta, c, tuple(x.nrcs for x in lista[1:]), preferida(c), evitada(c)))
        return opciones

    def _generar(self, periodo: str, carrera: str, aprobadas: Iterable[str] = (), *,
                         segunda_carrera: str | None = None, aprobadas_segunda: Iterable[str] = (),
                         requeridas: Iterable[str] = (), opcionales: Iterable[str | tuple[str, int]] = (),
                         fijados: Iterable[str] = (), dias_bloqueados: Iterable[int] = (),
                         franjas_bloqueadas: Iterable = (), preferencias: dict | None = None,
                         excluidos: Iterable[str] = (),
                         profesores_preferidos: Iterable[str] | None = None,
                         profesores_evitar: Iterable[str] | None = None,
                         creditos_min: int = CREDITOS_MIN, creditos_max: int = CREDITOS_MAX, k: int = 10,
                         metodo: str = "branch_and_bound", incluir_llenas: bool = False,
                         ingles_exonerado: int = 0, exoneracion_posgrado: bool = False,
                         equivalencias: dict | None = None, nivel: str | None = None,
                         presupuesto_nodos: int = PRESUPUESTO_NODOS, hora_entrada: str | None = None,
                         hora_salida: str | None = None, modo_horario: str = "obligatorio",
                         modo_profesores: dict | None = None, tiempo_maximo_ms: int = TIEMPO_MAXIMO_MS) -> dict:
        inicio = time.monotonic()
        malla = self._malla(carrera)
        p = self._periodo(periodo)
        if metodo not in METODOS:
            raise ErrorServicio("INVALID_METHOD", f"metodo debe ser uno de {METODOS}")
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= K_MAX:
            raise ErrorServicio("INVALID_RANGE", f"k debe estar entre 1 y {K_MAX}")
        for v in (creditos_min, creditos_max):
            if isinstance(v, bool) or not isinstance(v, int):
                raise ErrorServicio("INVALID_RANGE", "los créditos deben ser enteros")
        if not CREDITOS_MIN <= creditos_min <= creditos_max <= CREDITOS_MAX:
            raise ErrorServicio("INVALID_RANGE",
                                f"el horario debe tener entre {CREDITOS_MIN} y {CREDITOS_MAX} créditos")
        preferidos, evitar = _nombres(profesores_preferidos), _nombres(profesores_evitar)
        if preferidos & evitar:
            raise ErrorServicio("INVALID_TEACHERS", "un profesor no puede estar a la vez en preferidos y evitar")
        modos = {"preferidos": "obligatorio", "evitar": "obligatorio", **dict(modo_profesores or {})}
        if set(modos) != {"preferidos", "evitar"} or not set(modos.values()) <= set(MODOS_PROFESORES):
            raise ErrorServicio("INVALID_TEACHERS", f"modo_profesores: preferidos/evitar en {MODOS_PROFESORES}")
        if modo_horario not in MODOS_PROFESORES:
            raise ErrorServicio("INVALID_RANGE", f"modo_horario debe ser uno de {MODOS_PROFESORES}")
        if isinstance(tiempo_maximo_ms, bool) or not isinstance(tiempo_maximo_ms, int):
            raise ErrorServicio("INVALID_RANGE", "tiempo_maximo_ms debe ser entero")
        tiempo = min(max(tiempo_maximo_ms, TIEMPO_LIMITES_MS[0]), TIEMPO_LIMITES_MS[1])
        ventana = self._ventana(hora_entrada, hora_salida)
        reporte = self.elegibilidad(carrera, aprobadas, ingles_exonerado, exoneracion_posgrado, equivalencias,
                                    segunda_carrera=segunda_carrera, aprobadas_segunda=aprobadas_segunda)
        usadas, ignoradas = reporte["aprobadas"], reporte["ignoradas"]
        materias = {m["codigo"]: m for m in reporte["materias"]}
        por_codigo = {m.codigo: m for m in malla.materias}
        if segunda_carrera is not None:
            for m in self._malla(segunda_carrera).materias:
                por_codigo.setdefault(m.codigo, m)
        programables = tuple(sorted(c for c, m in materias.items()
                                    if m["estado"] == "habilitada" and not m["marcador"]))

        requeridas = list(dict.fromkeys(requeridas))
        opc: list[tuple[str, int]] = []
        for o in opcionales:
            opc.append((o, 1) if isinstance(o, str) else (o[0], int(o[1])))
        sugeridas = False
        if not requeridas and not opc:
            # Sin pedido explícito: las de los semestres más bajos, hasta MAX_SUGERIDAS materias.
            sugeridas = True
            con_oferta = {s.codigo for s in p.secciones}
            candidatas = [c for c in sorted(programables, key=lambda c: (por_codigo[c].orden, c))
                          if c in con_oferta]
            if segunda_carrera is not None:
                # Reservar un lugar para la primera exclusiva de cada malla si hay oferta.
                iniciales = [next((c for c in candidatas if materias[c]["carreras"] == [origen]), None)
                             for origen in (carrera, segunda_carrera)]
                candidatas.sort(key=lambda c: c not in iniciales)
            candidatas = candidatas[:MAX_SUGERIDAS]
            numeros = sorted({por_codigo[c].orden for c in candidatas})
            opc = [(c, len(numeros) - numeros.index(por_codigo[c].orden)) for c in candidatas]
        pedidas = requeridas + [c for c, _ in opc]
        if len(pedidas) > MAX_PEDIDAS:
            raise ErrorServicio("TOO_MANY_COURSES", f"pide como máximo {MAX_PEDIDAS} materias por búsqueda")
        for c in pedidas:
            if c not in por_codigo:
                raise ErrorServicio("UNKNOWN_COURSE", f"{c!r} no está en la malla {carrera}", 404)
            if c not in programables:
                materia = materias[c]
                razon = ("es una casilla genérica de la malla, elige la materia concreta" if materia["marcador"] else
                         "ya está aprobada" if materia["estado"] == "aprobada" else
                         "está cubierta por tu exoneración" if materia["estado"] == "exonerada" else
                         "no está habilitada: " + materia.get("motivo", "requisito sin verificar"))
                raise ErrorServicio("NOT_ELIGIBLE", f"{c} {razon}")

        fijados = {str(n) for n in fijados}
        nrc_validos = {s.nrc: s for s in p.secciones}
        excluidos = set(excluidos)
        if len(excluidos) > 30 or fijados & excluidos:
            raise ErrorServicio("INVALID_REQUEST", "máximo 30 NRC excluidos y ninguno puede estar fijado")
        if excluidos - nrc_validos.keys():
            raise ErrorServicio("UNKNOWN_NRC", "algún NRC excluido no existe en este período", 404)
        for n in fijados:
            if n not in nrc_validos:
                raise ErrorServicio("UNKNOWN_NRC", f"NRC {n} no existe en {periodo}", 404)
            if nrc_validos[n].codigo not in pedidas:
                raise ErrorServicio("NOT_ELIGIBLE", f"el NRC {n} es de {nrc_validos[n].codigo}, que no está pedida")

        meta = (p.fuente or "catalogo", p.consultado or "sin-fecha")
        opciones: dict[str, _Opcion] = {}
        ofertas: list[Offering] = []
        sin_opciones, sin_verificar = {}, []
        for c in pedidas:
            utiles, descartes, avisos = self._secciones_utiles(
                periodo, c, materias[c].get("carreras", carrera), incluir_llenas=incluir_llenas,
                fijados=fijados, nivel=nivel,
                evitar=evitar if modos["evitar"] == "obligatorio" else set(), excluidos=excluidos)
            fijados_materia = {n for n in fijados if nrc_validos[n].codigo == c}
            combos, estado = self._combinaciones(utiles, fijados_materia,
                                                 preferidos if modos["preferidos"] == "obligatorio" else set())
            for n in fijados:
                if nrc_validos[n].codigo == c and not any(n in x.nrcs for x in combos):
                    raise ErrorServicio("NO_LINKED_COMPONENTS",
                                        f"el NRC fijado {n} no tiene componentes vinculados disponibles")
            lista = self._agrupar(combos, periodo, c, meta, preferidos, evitar)
            if not lista:
                # Sin ninguna sección en el catálogo cargado: no es lo mismo que «secciones descartadas».
                sin_opciones[c] = dict(descartes, vinculacion=estado,
                                       sin_secciones=not utiles and not any(descartes.values()))
            sin_verificar.extend(a for a in avisos if a not in sin_verificar)
            for o in lista:
                opciones[o.oferta.nrc] = o
                ofertas.append(o.oferta)

        indice = CourseIndex()
        for c in programables:
            carreras = frozenset(materias[c].get("carreras", [carrera]))
            indice.add(c, CourseData(self._escalar(por_codigo[c].creditos), carreras))
        n_cero = sum(1 for c in pedidas if por_codigo[c].creditos == 0)
        pins = []
        for c in pedidas:
            elegidos = [o.oferta.nrc for o in opciones.values()
                        if o.oferta.course_code == c and any(n in fijados for n in o.combinacion.nrcs)]
            if len(elegidos) == 1:
                pins.append((c, elegidos[0]))
        prefs = self._preferencias(preferencias)
        if ventana and modo_horario == "preferencia":
            prefs = replace(prefs, avoided_ranges=prefs.avoided_ranges + ventana)
        if preferidos and modos["preferidos"] == "preferencia":
            prefs = replace(prefs, preferred_nrcs=frozenset(n for n, o in opciones.items() if o.preferida))
        if evitar and modos["evitar"] == "preferencia":
            prefs = replace(prefs, avoided_nrcs=frozenset(n for n, o in opciones.items() if o.evitada))
        bloqueadas = tuple(self._franja(f) for f in franjas_bloqueadas)
        if len(bloqueadas) > 28:
            raise ErrorServicio("INVALID_RANGE", "máximo 28 franjas personales")
        if ventana and modo_horario == "obligatorio":
            bloqueadas += ventana
        try:
            solicitud = ScheduleRequest(
                term=periodo, career_id=carrera, required_courses=tuple(requeridas), optional_courses=tuple(opc),
                pinned=tuple(pins),
                constraints=Constraints(max_credits=creditos_max * ESCALA + n_cero, min_credits=creditos_min * ESCALA,
                                        blocked_days=frozenset(int(d) for d in dias_bloqueados),
                                        blocked_ranges=bloqueadas),
                preferences=prefs, max_results=k)
            elegibles, indice_nrc = prepare_scheduling(_VistaProgramable(programables), indice, usadas, ofertas,
                                                       solicitud)
            if segunda_carrera is not None:
                # El primer índice ya contiene todos los NRC. El adaptador filtra por carrera,
                # así que se añaden solo las exclusivas antes de la única búsqueda conjunta.
                propias = tuple(c for c in programables if materias[c]["carreras"] == [segunda_carrera])
                adicionales, _ = prepare_scheduling(
                    _VistaProgramable(propias), indice, reporte["aprobadas_segunda"],
                    (o for o in ofertas if o.course_code in propias), replace(solicitud, career_id=segunda_carrera))
                elegibles.extend(adicionales)
            estado_busqueda, motivo_parcial = "optimo", None
            try:
                resultados, estadisticas = self._buscar(solicitud, elegibles, metodo, presupuesto_nodos,
                                                        inicio + 0.7 * tiempo / 1000)
            except _BusquedaExcedida as corte:
                # Repetir con menos opciones por materia: resultados válidos, sin garantía de ser los mejores.
                estado_busqueda, motivo_parcial = "parcial", corte.motivo
                reducidas = [type(e)(e.course_code, e.credits, self._reducir(e.offerings, fijados))
                             for e in elegibles]
                try:
                    resultados, estadisticas = self._buscar(solicitud, reducidas, metodo, presupuesto_nodos,
                                                            inicio + tiempo / 1000)
                except _BusquedaExcedida:
                    raise ErrorServicio(
                        "SEARCH_LIMIT",
                        "hay demasiadas combinaciones: marca materias como requeridas, "
                        "fija algún NRC o quita opcionales",
                        422) from None
        except ErrorServicio:
            raise
        except ScheduleError as exc:
            raise ErrorServicio(exc.code.value, exc.message) from exc
        except (GraphError, ValueError) as exc:
            raise ErrorServicio(getattr(exc, "code", "INVALID_REQUEST"), str(exc)) from exc

        salida = []
        for pos, r in enumerate(resultados, start=1):
            elegidas = sorted((opciones[n] for n in r.nrcs), key=lambda o: o.oferta.course_code)
            ofertas_r = [indice_nrc.get(periodo, n) for n in r.nrcs]
            for a, b in combinations(ofertas_r, 2):  # comprobación independiente de cruces
                if _se_cruzan(a.meetings, b.meetings):
                    raise RuntimeError("el motor devolvió un horario con cruces")
            creditos = sum(por_codigo[o.oferta.course_code].creditos for o in elegidas)
            if not creditos_min <= creditos <= creditos_max:
                raise RuntimeError("el motor devolvió un horario fuera del rango de créditos")
            salida.append({
                "posicion": pos, "puntaje": r.score, "creditos": creditos,
                "resumen": _resumen([s for o in elegidas for s in o.combinacion.secciones]),
                "profesores_evitados": sorted({d for o in elegidas if o.evitada for s in o.combinacion.secciones
                                               for d in s.docentes if d.casefold() in evitar}),
                "explicacion": [{"termino": t.name, "valor": t.raw_value, "peso": t.weight, "puntos": t.points}
                                for t in r.explanations],
                "profesores_preferidos": sorted({d for o in elegidas for s in o.combinacion.secciones
                                                 for d in s.docentes if d.casefold() in preferidos}),
                "materias": [{
                    "codigo": o.oferta.course_code, "nombre": por_codigo[o.oferta.course_code].nombre,
                    "creditos": por_codigo[o.oferta.course_code].creditos,
                    **({"carreras": materias[o.oferta.course_code]["carreras"]} if segunda_carrera else {}),
                    "secciones": [_seccion(s) for s in o.combinacion.secciones],
                    "equivalentes": [list(e) for e in o.equivalentes],
                } for o in elegidas],
                "nrcs": [n for o in elegidas for n in o.combinacion.nrcs],
            })
        return {"periodo": periodo, "carrera": carrera, "metodo": metodo, "k": k, "estado": estado_busqueda,
                "estadisticas": estadisticas, "excluidos": sorted(excluidos), "aviso_oferta": AVISO_OFERTA,
                "consultado": p.consultado,
                "estado_descripcion": ("Óptimos verificados: la búsqueda exploró todas las combinaciones."
                                       if estado_busqueda == "optimo" else
                                       "Parciales: la búsqueda completa superó "
                                       + (f"{presupuesto_nodos} nodos" if motivo_parcial == "nodos" else
                                          f"el tiempo máximo ({tiempo} ms)")
                                       + f"; se repitió con {OPCIONES_REDUCIDAS} opciones por materia. Son horarios "
                                       "válidos, pero puede haber mejores."),
                "motivo_parcial": motivo_parcial, "duracion_ms": round((time.monotonic() - inicio) * 1000),
                "modos": {"profesores_preferidos": modos["preferidos"], "profesores_evitar": modos["evitar"],
                          "horario": modo_horario},
                "ventana": {"hora_entrada": hora_entrada, "hora_salida": hora_salida} if ventana else None,
                "creditos": {"min": creditos_min, "max": creditos_max}, "sugeridas": sugeridas,
                "pedidas": {"requeridas": requeridas, "opcionales": [list(o) for o in opc]},
                "ignoradas": ignoradas, "sin_opciones": sin_opciones, "restricciones_sin_verificar": sin_verificar,
                "horarios": salida, **doble_carrera.contexto(reporte)}

    @staticmethod
    def _escalar(creditos: int) -> int:
        return creditos * ESCALA if creditos > 0 else 1

    @staticmethod
    def _buscar(solicitud, elegibles, metodo: str, presupuesto: int, vence: float | None = None):
        problema = build_problem(solicitud, elegibles)
        estadisticas = _Presupuesto(presupuesto, vence)
        if metodo == "backtracking":
            # Igual que generate_schedules(generator="backtracking", selector="heap"), con presupuesto.
            combos = generate_backtracking(problema, estadisticas)
            resultados = top_k_heap([score_schedule(c, problema) for c in combos], problema.max_results, estadisticas)
        else:
            resultados = best_schedules_bnb(problema, estadisticas)
        return resultados, {
            "nodos": estadisticas.nodes, "cotas": estadisticas.bounds, "podas": estadisticas.pruned,
            "chequeos_de_cruce": estadisticas.conflict_checks, "comparaciones_heap": estadisticas.comparisons,
            "opciones_por_materia": [len(sl.options) for sl in problema.slots]}

    @staticmethod
    def _reducir(ofertas, fijados: set[str]):
        """Hasta OPCIONES_REDUCIDAS opciones: las fijadas primero y luego horarios en días distintos."""
        if len(ofertas) <= OPCIONES_REDUCIDAS:
            return ofertas
        fijas = [o for o in ofertas if fijados & set(o.nrc.split(SEPARADOR))]
        resto = [o for o in ofertas if o not in fijas]
        elegidas, dias_vistos = list(fijas), set()
        for o in sorted(resto, key=lambda o: o.nrc):
            dias = frozenset(m.day for m in o.meetings)
            if len(elegidas) < OPCIONES_REDUCIDAS and dias not in dias_vistos:
                elegidas.append(o)
                dias_vistos.add(dias)
        for o in resto:
            if len(elegidas) >= OPCIONES_REDUCIDAS:
                break
            if o not in elegidas:
                elegidas.append(o)
        return tuple(elegidas)

    def mejores_k(self, periodo: str, carrera: str, aprobadas: Iterable[str] = (), **kw) -> dict:
        kw["metodo"] = "branch_and_bound"
        return self.generar_horarios(periodo, carrera, aprobadas, **kw)

    def validar_horario(self, periodo: str, carrera: str, nrcs: Iterable[str], aprobadas: Iterable[str] = (),
                        ingles_exonerado: int = 0, exoneracion_posgrado: bool = False,
                        equivalencias: dict | None = None, nivel: str | None = None, *,
                        segunda_carrera: str | None = None, aprobadas_segunda: Iterable[str] = ()) -> dict:
        reporte = self.elegibilidad(carrera, aprobadas, ingles_exonerado, exoneracion_posgrado, equivalencias,
                                    segunda_carrera=segunda_carrera, aprobadas_segunda=aprobadas_segunda)
        elegibilidad = {m["codigo"]: m for m in reporte["materias"]}
        p = self._periodo(periodo)
        por_nrc = {s.nrc: s for s in p.secciones}
        nrcs = [str(n) for n in nrcs]
        problemas, avisos = [], []
        for n in [n for n in nrcs if n not in por_nrc]:
            problemas.append({"tipo": "nrc_desconocido", "nrcs": [n], "mensaje": f"NRC {n} no existe en {periodo}"})
        for n in sorted({n for n in nrcs if nrcs.count(n) > 1}):
            problemas.append({"tipo": "nrc_repetido", "nrcs": [n], "mensaje": f"NRC {n} repetido"})
        secciones = [por_nrc[n] for n in dict.fromkeys(nrcs) if n in por_nrc]
        for a, b in combinations(secciones, 2):
            if _se_cruzan(a.reuniones, b.reuniones):
                problemas.append({"tipo": "cruce", "nrcs": [a.nrc, b.nrc],
                                  "mensaje": f"{a.codigo} ({a.nrc}) se cruza con {b.codigo} ({b.nrc})"})
            if a.codigo == b.codigo:
                motivo = motivo_incompatible(a, b)
                if motivo and "se cruzan" not in motivo:
                    tipo = "componente_repetido" if a.componente == b.componente else "no_vinculados"
                    problemas.append({"tipo": tipo, "nrcs": [a.nrc, b.nrc], "mensaje": motivo})
        for s in secciones:
            if s.llena:
                problemas.append({"tipo": "sin_cupo", "nrcs": [s.nrc], "mensaje": f"{s.codigo} ({s.nrc}) sin cupo"})
            if not s.reuniones:
                problemas.append({"tipo": "sin_horario", "nrcs": [s.nrc],
                                  "mensaje": f"{s.codigo} ({s.nrc}) no publica horario"})
            rev = self._revisar(s, elegibilidad.get(s.codigo, {}).get("carreras", carrera), nivel)
            for m in rev.motivos:
                problemas.append({"tipo": "restriccion", "nrcs": [s.nrc], "mensaje": m})
            avisos.extend(rev.sin_verificar)
        codigos = list(dict.fromkeys(s.codigo for s in secciones))
        for c in codigos:
            info = elegibilidad.get(c, {})
            estado = info.get("estado", "fuera_de_malla")
            if estado != "habilitada" or info.get("marcador"):
                problemas.append({"tipo": "no_habilitada", "nrcs": [s.nrc for s in secciones if s.codigo == c],
                                  "mensaje": f"{c}: {estado}" + (f" — {info['motivo']}" if info.get("motivo") else "")})
            ofrecidos = {s.componente for s in p.secciones if s.codigo == c}
            elegidos = {s.componente for s in secciones if s.codigo == c}
            for falta in sorted(ofrecidos - elegidos):
                problemas.append({"tipo": "falta_componente", "nrcs": [], "mensaje": f"{c}: falta {falta}"})
        creditos = sum(elegibilidad[c]["creditos"] for c in codigos if c in elegibilidad)
        if not CREDITOS_MIN <= creditos <= CREDITOS_MAX:
            problemas.append({"tipo": "creditos", "nrcs": [],
                              "mensaje": f"{creditos} créditos; deben ser entre {CREDITOS_MIN} y {CREDITOS_MAX}"})
        detalle = [_seccion(s) for s in secciones]
        if segunda_carrera:
            for sec in detalle:
                sec["carreras"] = elegibilidad.get(sec["codigo"], {}).get("carreras", [])
        return {"periodo": periodo, "carrera": carrera, "valido": not problemas, "creditos": creditos,
                "aviso_oferta": AVISO_OFERTA, **doble_carrera.contexto(reporte),
                "secciones": detalle, "problemas": problemas,
                "restricciones_sin_verificar": avisos, "resumen": _resumen(secciones),
                "alternativas": self._alternativas(periodo, carrera, secciones, problemas, nivel, elegibilidad)}

    def _alternativas(self, periodo: str, carrera: str, secciones: list[Seccion], problemas: list[dict],
                      nivel: str | None, elegibilidad: dict) -> dict[str, list[dict]]:
        """Para cada materia con cruce, sin cupo, restricción o sin horario: combinaciones de la misma
        materia (con cupo, sin restricción, vinculadas) que no se cruzan con el resto de la selección.

        Solo se proponen; el constructor las aplica cuando el usuario elige una.
        """
        tipos = {"cruce", "sin_cupo", "restriccion", "sin_horario", "no_vinculados", "componente_repetido"}
        por_nrc = {s.nrc: s for s in secciones}
        afectadas = list(dict.fromkeys(por_nrc[n].codigo for pr in problemas if pr["tipo"] in tipos
                                       for n in pr["nrcs"] if n in por_nrc))
        salida = {}
        for codigo in afectadas[:MAX_PEDIDAS]:
            resto = [m for x in secciones if x.codigo != codigo for m in x.reuniones]
            info = elegibilidad.get(codigo, {})
            if info.get("estado") != "habilitada" or info.get("marcador"):
                salida[codigo] = []
                continue
            utiles, _, _ = self._secciones_utiles(periodo, codigo, info.get("carreras", carrera),
                                                  incluir_llenas=False, fijados=set(), nivel=nivel, evitar=set())
            combos, _ = self._combinaciones(utiles, set(), set())
            actuales = {x.nrc for x in secciones if x.codigo == codigo}
            libres = [c for c in combos if set(c.nrcs) != actuales
                      and not _se_cruzan([m for x in c.secciones for m in x.reuniones], resto)]
            libres.sort(key=lambda c: (-min(x.disponibles if x.disponibles is not None else -1 for x in c.secciones),
                                       c.nrcs))
            salida[codigo] = [{"nrcs": list(c.nrcs), "secciones": [_seccion(x) for x in c.secciones]}
                              for c in libres[:3]]
        return salida
