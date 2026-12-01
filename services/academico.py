"""Casos de uso académicos. API REST, MCP y pruebas entran por aquí.

Cada decisión sale de ``domain/``:
- elegibilidad Y/O: ``CurriculumRules.report`` (I1);
- índices y preparación por período: ``CourseIndex``, ``NRCIndex`` y
  ``prepare_scheduling`` (I2, #26);
- cruces: ``domain.course_index.conflicts`` (I2);
- generación, Top-K con heap y branch and bound: ``domain.scheduling`` (I3).

Esta capa solo traduce formatos, aplica la política de 12 a 16 créditos y arma
los componentes (teoría + ejercicios/laboratorio) de una misma materia. Las
respuestas son diccionarios JSON para que la API y el MCP devuelvan lo mismo.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, product
from typing import Iterable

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
    meetings_overlap,
    score_schedule,
    top_k_heap,
)

from .catalogo import COMPONENTES, DIAS, Catalogo, Malla, Seccion, cargar_json
from .requisitos import condiciones_cumplidas, describir_faltantes, es_condicion

CREDITOS_MIN = 12
CREDITOS_MAX = 16
K_MAX = 50
MAX_SUGERIDAS = 5
MAX_PEDIDAS = 8
# Nodos que puede visitar el branch and bound antes de pedir que se acote la búsqueda.
# En el entorno de desarrollo, 1,5 millones de nodos tomaron ~22 s con la oferta 202620;
# 400 000 mantiene la respuesta en pocos segundos para una función sin servidor.
PRESUPUESTO_NODOS = 400_000
METODOS = ("branch_and_bound", "backtracking")
SEPARADOR = "+"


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
    return {
        "periodo": s.periodo, "nrc": s.nrc, "codigo": s.codigo, "nombre": s.nombre, "tipo": s.tipo,
        "componente": s.componente, "paralelo": s.paralelo, "creditos": s.creditos, "cupos": s.cupos,
        "inscritos": s.inscritos, "disponibles": s.disponibles, "llena": s.llena, "lugar": s.lugar,
        "docente": s.docente,
        "reuniones": [_reunion(m) for m in s.reuniones],
    }


def _intervalos(reuniones: Iterable[Meeting]) -> list[Interval]:
    return [Interval(m.day, m.start_minute, m.end_minute) for m in reuniones]


@dataclass(frozen=True)
class _Opcion:
    """Una combinación de componentes de una materia (p. ej. teoría + ejercicios)."""
    oferta: Offering
    secciones: tuple[Seccion, ...]
    equivalentes: dict[str, tuple[str, ...]]  # nrc elegido -> otros NRC con el mismo horario


class _BusquedaExcedida(Exception):
    pass


class _Presupuesto(Stats):
    """Contadores del motor (``Stats``) que cortan la búsqueda al pasar el límite de nodos."""

    def __init__(self, limite: int):
        object.__setattr__(self, "limite", limite)
        super().__init__()

    def __setattr__(self, nombre, valor):
        if nombre == "nodes" and valor > self.limite:
            raise _BusquedaExcedida()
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
    def _malla(self, carrera: str) -> Malla:
        if not isinstance(carrera, str) or carrera not in self.catalogo.mallas:
            raise ErrorServicio("CAREER_NOT_SUPPORTED", f"carrera no soportada: {carrera!r}", 404)
        return self.catalogo.mallas[carrera]

    def _periodo(self, periodo: str):
        if not isinstance(periodo, str) or periodo not in self.catalogo.periodos:
            raise ErrorServicio("UNKNOWN_TERM", f"período sin oferta cargada: {periodo!r}", 404)
        return self.catalogo.periodos[periodo]

    def carreras(self) -> dict:
        return {"carreras": [
            {"id": m.carrera, "titulo": m.titulo, "modalidad": m.modalidad, "materias": len(m.materias),
             "semestres": len({x.semestre for x in m.materias}), "version": m.reglas.version}
            for m in self.catalogo.mallas.values()
        ], "fuente": self.catalogo.fuentes.get("mallas", ""),
            "periodos": [{"id": p.codigo, "nombre": p.nombre, "consultado": p.consultado, "secciones": len(p.secciones)}
                         for p in self.catalogo.periodos.values()]}

    def malla(self, carrera: str) -> dict:
        malla = self._malla(carrera)
        return {"carrera": malla.carrera, "titulo": malla.titulo, "modalidad": malla.modalidad,
                "version": malla.reglas.version, "fuente": self.catalogo.fuentes.get("mallas", ""),
                "materias": [{"codigo": m.codigo, "nombre": m.nombre, "creditos": m.creditos, "semestre": m.semestre,
                              "requisito": m.requisito, "grupos": [list(g) for g in m.grupos], "marcador": m.marcador}
                             for m in malla.materias]}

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
        dependientes = [m.codigo for m in malla.materias if any(codigo in g for g in m.grupos)]
        return {"carrera": carrera, "codigo": codigo, "nombre": materia.nombre, "requisito": materia.requisito,
                "grupos": [[{"codigo": c, "nombre": nombres.get(c, ""), "condicion": es_condicion(c)} for c in g]
                           for g in materia.grupos],
                # Todas las alternativas alcanzables: no son todas obligatorias.
                "dependencias_posibles": [c for c in malla.reglas.potential_dependencies(codigo) if not es_condicion(c)],
                "habilita": dependientes}

    def oferta(self, periodo: str, codigo: str | None = None, carrera: str | None = None) -> dict:
        p = self._periodo(periodo)
        codigos_malla = {m.codigo for m in self._malla(carrera).materias} if carrera else None
        secciones = [s for s in p.secciones
                     if (codigo is None or s.codigo == codigo) and (codigos_malla is None or s.codigo in codigos_malla)]
        return {"periodo": p.codigo, "nombre": p.nombre, "fuente": p.fuente, "consultado": p.consultado,
                "secciones": [_seccion(s) for s in secciones]}

    # ------------------------------------------------------------------ elegibilidad
    def _aprobadas(self, malla: Malla, aprobadas: Iterable[str], ingles_exonerado: int, exoneracion_posgrado: bool):
        if isinstance(aprobadas, (str, bytes)):
            raise ErrorServicio("INVALID_PASSED", "aprobadas debe ser una lista de códigos")
        if isinstance(ingles_exonerado, bool) or not isinstance(ingles_exonerado, int) or not 0 <= ingles_exonerado <= 7:
            raise ErrorServicio("INVALID_PASSED", "ingles_exonerado debe ser un nivel entre 0 y 7")
        conocidos = {r.code for r in malla.reglas.snapshot()[1]}
        usadas, ignoradas = [], []
        for c in aprobadas:
            if isinstance(c, str) and c in conocidos and not es_condicion(c):
                if c not in usadas:
                    usadas.append(c)
            else:
                ignoradas.append(c)
        cumplidas = condiciones_cumplidas(malla.condiciones, ingles_exonerado, exoneracion_posgrado)
        return usadas, ignoradas, set(usadas) | cumplidas

    def elegibilidad(self, carrera: str, aprobadas: Iterable[str] = (), ingles_exonerado: int = 0,
                     exoneracion_posgrado: bool = False) -> dict:
        malla = self._malla(carrera)
        usadas, ignoradas, cumplidos = self._aprobadas(malla, aprobadas, ingles_exonerado, exoneracion_posgrado)
        try:
            reporte = {e.code: e for e in malla.reglas.report(carrera, cumplidos)}
        except GraphError as exc:
            raise ErrorServicio(exc.code, str(exc)) from exc
        estados = {"PASSED": "aprobada", "ELIGIBLE": "habilitada", "UNSATISFIED_PREREQUISITES": "bloqueada",
                   "UNKNOWN_RULES": "sin_reglas", "UNSUPPORTED_COREQUISITE": "correquisito"}
        materias, avisos = [], []
        for m in malla.materias:
            e = reporte[m.codigo]
            item = {"codigo": m.codigo, "nombre": m.nombre, "creditos": m.creditos, "semestre": m.semestre,
                    "estado": estados[e.status], "marcador": m.marcador}
            if e.status == "UNSATISFIED_PREREQUISITES":
                item["faltan"] = [list(g) for g in e.missing_groups]
                item["descripcion"] = describir_faltantes(e.missing_groups, self.catalogo.nombres)
            if e.status == "PASSED" and m.grupos and not all(any(c in cumplidos for c in g) for g in m.grupos):
                avisos.append({"codigo": m.codigo, "mensaje": "marcada como aprobada sin su prerrequisito"})
            materias.append(item)
        total = sum(m.creditos for m in malla.materias)
        aprobados = sum(m.creditos for m in malla.materias if m.codigo in cumplidos)
        return {"carrera": carrera, "version": malla.reglas.version, "aprobadas": usadas, "ignoradas": ignoradas,
                "creditos": {"aprobados": aprobados, "pendientes": total - aprobados, "total": total},
                "materias": materias, "avisos": avisos}

    # ------------------------------------------------------------------ opciones por materia
    def _opciones(self, periodo: str, codigo: str, incluir_llenas: bool, fijados: set[str],
                  meta: tuple[str, str]) -> tuple[list[_Opcion], dict]:
        p = self._periodo(periodo)
        secciones = [s for s in p.secciones if s.codigo == codigo]
        motivo = {"sin_horario": [s.nrc for s in secciones if not s.reuniones],
                  "llenas": [s.nrc for s in secciones if s.llena and s.reuniones]}
        por_componente: dict[str, list[Seccion]] = {}
        for s in secciones:
            if not s.reuniones or (s.llena and not incluir_llenas and s.nrc not in fijados):
                continue
            por_componente.setdefault(s.componente, []).append(s)
        # Un NRC fijado restringe su componente a ese NRC.
        for comp, lista in por_componente.items():
            elegidos = [s for s in lista if s.nrc in fijados]
            if elegidos:
                por_componente[comp] = elegidos
        # Paralelos con el mismo horario son equivalentes para el motor: se usa el de más cupo.
        grupos_comp = []
        for comp in sorted(por_componente, key=lambda c: COMPONENTES.index(c) if c in COMPONENTES else 99):
            por_horario: dict[tuple[Meeting, ...], list[Seccion]] = {}
            for s in por_componente[comp]:
                por_horario.setdefault(s.reuniones, []).append(s)
            grupos_comp.append([sorted(v, key=lambda s: (-s.disponibles, s.nrc)) for v in por_horario.values()])
        if not grupos_comp:
            return [], motivo
        opciones = []
        for combo in product(*grupos_comp):
            elegidas = tuple(g[0] for g in combo)
            reuniones = tuple(sorted(m for s in elegidas for m in s.reuniones))
            if any(meetings_overlap(a, b) for a, b in combinations(reuniones, 2)):
                continue
            nrc = SEPARADOR.join(s.nrc for s in elegidas)
            oferta = Offering(periodo, nrc, codigo, "/".join(s.paralelo for s in elegidas), "", reuniones, *meta)
            opciones.append(_Opcion(oferta, elegidas, {g[0].nrc: tuple(s.nrc for s in g[1:]) for g in combo}))
        return opciones, motivo

    # ------------------------------------------------------------------ horarios
    def _preferencias(self, datos: dict | None) -> Preferences:
        datos = dict(datos or {})
        rangos = {k: tuple(self._franja(f) for f in datos.pop(k, ())) for k in ("preferred_ranges", "avoided_ranges")}
        permitidos = {"free_day", "minimize_days", "minimize_gaps", "w_free_day", "w_days", "w_gaps",
                      "w_preferred", "w_avoided", "w_priority"}
        extra = set(datos) - permitidos
        if extra:
            raise ErrorServicio("INVALID_PREFERENCES", f"preferencias desconocidas: {sorted(extra)}")
        return Preferences(**datos, **rangos)

    @staticmethod
    def _franja(f) -> Meeting:
        try:
            if isinstance(f, dict):
                ini, fin = f["inicio"], f["fin"]
                a = int(ini[:2]) * 60 + int(ini[-2:])
                b = int(fin[:2]) * 60 + int(fin[-2:])
                return Meeting(int(f["dia"]), a, b)
            return Meeting(*f)
        except (KeyError, TypeError, ValueError, ScheduleError) as exc:
            raise ErrorServicio("INVALID_RANGE", f"franja inválida: {f!r}") from exc

    def generar_horarios(self, periodo: str, carrera: str, aprobadas: Iterable[str] = (), *,
                         requeridas: Iterable[str] = (), opcionales: Iterable[str | tuple[str, int]] = (),
                         fijados: Iterable[str] = (), dias_bloqueados: Iterable[int] = (),
                         franjas_bloqueadas: Iterable = (), preferencias: dict | None = None,
                         creditos_min: int = CREDITOS_MIN, creditos_max: int = CREDITOS_MAX, k: int = 10,
                         metodo: str = "branch_and_bound", incluir_llenas: bool = False,
                         ingles_exonerado: int = 0, exoneracion_posgrado: bool = False,
                         presupuesto_nodos: int = PRESUPUESTO_NODOS) -> dict:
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
        usadas, ignoradas, cumplidos = self._aprobadas(malla, aprobadas, ingles_exonerado, exoneracion_posgrado)
        reporte = malla.reglas.report(carrera, cumplidos)
        habilitadas = [e.code for e in reporte if e.status == "ELIGIBLE"]
        por_codigo = {m.codigo: m for m in malla.materias}
        programables = tuple(c for c in habilitadas
                             if c in por_codigo and not por_codigo[c].marcador and por_codigo[c].creditos >= 1)

        requeridas = list(dict.fromkeys(requeridas))
        opc: list[tuple[str, int]] = []
        for o in opcionales:
            opc.append((o, 1) if isinstance(o, str) else (o[0], int(o[1])))
        sugeridas = False
        if not requeridas and not opc:
            # Sin pedido explícito: todas las programables, con prioridad a los semestres más bajos.
            sugeridas = True
            # Se toman las de los semestres más bajos hasta MAX_SUGERIDAS materias.
            candidatas = sorted(programables, key=lambda c: (por_codigo[c].orden, c))[:MAX_SUGERIDAS]
            numeros = sorted({por_codigo[c].orden for c in candidatas})
            opc = [(c, len(numeros) - numeros.index(por_codigo[c].orden)) for c in candidatas]
        pedidas = requeridas + [c for c, _ in opc]
        if len(pedidas) > MAX_PEDIDAS:
            raise ErrorServicio("TOO_MANY_COURSES", f"pide como máximo {MAX_PEDIDAS} materias por búsqueda")
        for c in pedidas:
            if c not in por_codigo:
                raise ErrorServicio("UNKNOWN_COURSE", f"{c!r} no está en la malla {carrera}", 404)
            if c not in programables:
                materia = por_codigo[c]
                razon = ("es una casilla genérica de la malla, elige la materia concreta" if materia.marcador else
                         "tiene 0 créditos y el motor exige créditos ≥ 1" if materia.creditos < 1 else
                         "no está habilitada con las materias aprobadas")
                raise ErrorServicio("NOT_ELIGIBLE", f"{c} {razon}")

        fijados = {str(n) for n in fijados}
        nrc_validos = {s.nrc: s for s in p.secciones}
        for n in fijados:
            if n not in nrc_validos:
                raise ErrorServicio("UNKNOWN_NRC", f"NRC {n} no existe en {periodo}", 404)
            if nrc_validos[n].codigo not in pedidas:
                raise ErrorServicio("NOT_ELIGIBLE", f"el NRC {n} es de {nrc_validos[n].codigo}, que no está pedida")

        meta = (p.fuente or "catalogo", p.consultado or "sin-fecha")
        opciones: dict[str, _Opcion] = {}
        ofertas: list[Offering] = []
        sin_opciones = {}
        for c in pedidas:
            lista, motivo = self._opciones(periodo, c, incluir_llenas, fijados, meta)
            if not lista:
                sin_opciones[c] = motivo
            for o in lista:
                opciones[o.oferta.nrc] = o
                ofertas.append(o.oferta)

        indice = CourseIndex()
        for c in programables:
            indice.add(c, CourseData(por_codigo[c].creditos, frozenset({carrera})))
        pins = []
        for c in pedidas:
            elegidos = [o.oferta.nrc for o in opciones.values()
                        if o.oferta.course_code == c and any(s.nrc in fijados for s in o.secciones)]
            if len(elegidos) == 1:
                pins.append((c, elegidos[0]))
        try:
            solicitud = ScheduleRequest(
                term=periodo, career_id=carrera, required_courses=tuple(requeridas), optional_courses=tuple(opc),
                pinned=tuple(pins),
                constraints=Constraints(max_credits=creditos_max, min_credits=creditos_min,
                                        blocked_days=frozenset(int(d) for d in dias_bloqueados),
                                        blocked_ranges=tuple(self._franja(f) for f in franjas_bloqueadas)),
                preferences=self._preferencias(preferencias), max_results=k)
            vista = _VistaProgramable(programables)
            elegibles, indice_nrc = prepare_scheduling(vista, indice, usadas, ofertas, solicitud)
            problema = build_problem(solicitud, elegibles)
            estadisticas = _Presupuesto(presupuesto_nodos)
            if metodo == "backtracking":
                # Igual que generate_schedules(generator="backtracking", selector="heap"), con presupuesto.
                combos = generate_backtracking(problema, estadisticas)
                resultados = top_k_heap([score_schedule(c, problema) for c in combos], problema.max_results)
            else:
                resultados = best_schedules_bnb(problema, estadisticas)
        except ErrorServicio:
            raise
        except _BusquedaExcedida:
            raise ErrorServicio(
                "SEARCH_LIMIT",
                "hay demasiadas combinaciones: marca materias como requeridas, fija algún NRC o quita opcionales",
                422) from None
        except ScheduleError as exc:
            raise ErrorServicio(exc.code.value, exc.message) from exc
        except (GraphError, ValueError) as exc:
            raise ErrorServicio(getattr(exc, "code", "INVALID_REQUEST"), str(exc)) from exc

        salida = []
        for pos, r in enumerate(resultados, start=1):
            elegidas = [opciones[n] for n in r.nrcs]
            ofertas_r = [indice_nrc.get(periodo, n) for n in r.nrcs]
            for a, b in combinations(ofertas_r, 2):  # Comprobación independiente con I2.
                if conflicts(_intervalos(a.meetings), _intervalos(b.meetings)):
                    raise RuntimeError("el motor devolvió un horario con cruces")
            creditos = sum(por_codigo[o.oferta.course_code].creditos for o in elegidas)
            if not creditos_min <= creditos <= creditos_max:
                raise RuntimeError("el motor devolvió un horario fuera del rango de créditos")
            salida.append({
                "posicion": pos, "puntaje": r.score, "creditos": creditos,
                "explicacion": [{"termino": t.name, "valor": t.raw_value, "peso": t.weight, "puntos": t.points}
                                for t in r.explanations],
                "materias": [{
                    "codigo": o.oferta.course_code, "nombre": por_codigo[o.oferta.course_code].nombre,
                    "creditos": por_codigo[o.oferta.course_code].creditos,
                    "secciones": [dict(_seccion(s), equivalentes=list(o.equivalentes.get(s.nrc, ())))
                                  for s in o.secciones],
                } for o in sorted(elegidas, key=lambda o: o.oferta.course_code)],
                "nrcs": [s.nrc for o in sorted(elegidas, key=lambda o: o.oferta.course_code) for s in o.secciones],
            })
        return {"periodo": periodo, "carrera": carrera, "metodo": metodo, "k": k,
                "creditos": {"min": creditos_min, "max": creditos_max}, "sugeridas": sugeridas,
                "pedidas": {"requeridas": requeridas, "opcionales": [list(o) for o in opc]},
                "ignoradas": ignoradas, "sin_opciones": sin_opciones, "horarios": salida}

    def mejores_k(self, periodo: str, carrera: str, aprobadas: Iterable[str] = (), **kw) -> dict:
        kw["metodo"] = "branch_and_bound"
        return self.generar_horarios(periodo, carrera, aprobadas, **kw)

    def validar_horario(self, periodo: str, carrera: str, nrcs: Iterable[str], aprobadas: Iterable[str] = (),
                        ingles_exonerado: int = 0, exoneracion_posgrado: bool = False) -> dict:
        malla = self._malla(carrera)
        p = self._periodo(periodo)
        por_nrc = {s.nrc: s for s in p.secciones}
        por_codigo = {m.codigo: m for m in malla.materias}
        nrcs = [str(n) for n in nrcs]
        problemas = []
        desconocidos = [n for n in nrcs if n not in por_nrc]
        for n in desconocidos:
            problemas.append({"tipo": "nrc_desconocido", "nrcs": [n], "mensaje": f"NRC {n} no existe en {periodo}"})
        for n in sorted({n for n in nrcs if nrcs.count(n) > 1}):
            problemas.append({"tipo": "nrc_repetido", "nrcs": [n], "mensaje": f"NRC {n} repetido"})
        secciones = [por_nrc[n] for n in dict.fromkeys(nrcs) if n in por_nrc]
        for a, b in combinations(secciones, 2):
            if conflicts(_intervalos(a.reuniones), _intervalos(b.reuniones)):
                problemas.append({"tipo": "cruce", "nrcs": [a.nrc, b.nrc],
                                  "mensaje": f"{a.codigo} ({a.nrc}) se cruza con {b.codigo} ({b.nrc})"})
            if a.codigo == b.codigo and a.componente == b.componente:
                problemas.append({"tipo": "componente_repetido", "nrcs": [a.nrc, b.nrc],
                                  "mensaje": f"dos paralelos de {a.codigo} · {a.componente}"})
        for s in secciones:
            if s.llena:
                problemas.append({"tipo": "sin_cupo", "nrcs": [s.nrc], "mensaje": f"{s.codigo} ({s.nrc}) sin cupo"})
            if not s.reuniones:
                problemas.append({"tipo": "sin_horario", "nrcs": [s.nrc],
                                  "mensaje": f"{s.codigo} ({s.nrc}) no publica horario"})
        elegibilidad = {m["codigo"]: m for m in self.elegibilidad(carrera, aprobadas, ingles_exonerado,
                                                                  exoneracion_posgrado)["materias"]}
        codigos = list(dict.fromkeys(s.codigo for s in secciones))
        for c in codigos:
            estado = elegibilidad.get(c, {}).get("estado", "fuera_de_malla")
            if estado != "habilitada":
                problemas.append({"tipo": "no_habilitada", "nrcs": [s.nrc for s in secciones if s.codigo == c],
                                  "mensaje": f"{c}: {estado}"})
            ofrecidos = {s.componente for s in p.secciones if s.codigo == c and s.reuniones}
            elegidos = {s.componente for s in secciones if s.codigo == c}
            for falta in sorted(ofrecidos - elegidos):
                problemas.append({"tipo": "falta_componente", "nrcs": [], "mensaje": f"{c}: falta {falta}"})
        creditos = sum(por_codigo[c].creditos if c in por_codigo else 0 for c in codigos)
        if not CREDITOS_MIN <= creditos <= CREDITOS_MAX:
            problemas.append({"tipo": "creditos", "nrcs": [],
                              "mensaje": f"{creditos} créditos; deben ser entre {CREDITOS_MIN} y {CREDITOS_MAX}"})
        return {"periodo": periodo, "carrera": carrera, "valido": not problemas, "creditos": creditos,
                "secciones": [_seccion(s) for s in secciones], "problemas": problemas}
