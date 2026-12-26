"""Consultas hipotéticas sobre el plan. Solo se proyecta la malla de la sesión."""
from __future__ import annotations

import re

from services.plan_carrera import AVISO, CREDITOS_MAX, CREDITOS_MIN, SEMESTRES_MAX, Incidencia, planificar

from .avanzado import abrir
from .diagnostico import plan, progreso

_NUMEROS = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis".split()
_VERBOS = {
    "reprobar": r"repruebo|reprobar|reprobe|reprobara|perdiera|pierdo|no apruebo",
    "posponer": r"pospongo|posponer|pospusiera|aplazo|aplazar|postergo|postergar",
    "retirar": r"retiro|retirar|retire|retirara|me retiro de",
}
_TITULOS = {"reprobar": "Reprobación", "retirar": "Retiro", "posponer": "Aplazamiento"}
_EFECTOS = {
    "reprobar": "La materia consume carga y queda pendiente.",
    "retirar": "Descuento sus créditos sin sustituirla a mitad de semestre.",
    "posponer": "Dejo espacio para otra materia disponible.",
}


def _ruta(p, titulo, n=SEMESTRES_MAX):
    tramo = p["semestres"][:n]
    pico = max(tramo, key=lambda s: (s["creditos"], len(s["materias"])), default=None)
    return {
        "titulo": titulo,
        "pico": ({"numero": pico["numero"], "creditos": pico["creditos"],
                  "materias": len(pico["materias"]) + int("sin_aprobar" in pico)} if pico else None),
        "carga": p["parametros"]["creditos_max"],
        "duracion": None if p["sin_ubicar"] else p["semestres_restantes"],
        "sin_ubicar": [m["codigo"] for m in p["sin_ubicar"]],
        "por_verificar": p["materias"]["requisito_por_verificar"],
        "semestres": [{
            "numero": s["numero"], "creditos": s["creditos"],
            "codigos": [m["codigo"] for m in s["materias"]],
            "verificar": [m["codigo"] for m in s["materias"] if m.get("requisito_por_verificar")],
            "sin_aprobar": s.get("sin_aprobar"),
        } for s in tramo],
    }


def _resumen(r):
    duracion = r["duracion"]
    estado = f"{duracion} semestre{'s' if duracion != 1 else ''}" if duracion is not None else (
        f"sin ubicar {', '.join(r['sin_ubicar'][:3])} ({len(r['sin_ubicar'])} en total)")
    return f"{r['titulo']} · {estado}"


def _desplazadas(rutas):
    antes, despues = [{c: s["numero"] for s in r["semestres"] for c in s["codigos"]} for r in rutas]
    return {c: {"antes": i, "despues": despues[c]} for c, i in antes.items()
            if c in despues and despues[c] > i}


def _comparar(g, ctx, rutas, acciones, *, incidencia=None, dificultad=False):
    from .asistente import Respuesta

    datos = {"rutas": rutas}
    lineas = []
    if incidencia:
        evento, codigo = incidencia.evento, incidencia.codigo
        datos.update(materia=codigo, evento=evento)
        lineas.append(f"{codigo} · semestre {incidencia.numero}. {_EFECTOS[evento]}")
        desplazadas = _desplazadas(rutas)
        datos["desplazadas"] = desplazadas
        if codigo in desplazadas:
            lineas.append(f"Podrías retomarla en el semestre {desplazadas[codigo]['despues']}.")
            otras = [c for c in desplazadas if c != codigo]
            if otras:
                lineas.append("También se desplazarían " + ", ".join(otras[:3]) + ("…" if len(otras) > 3 else "."))
    lineas.extend(_resumen(r) for r in rutas)
    if dificultad:
        lineas.append("La carga se estima por créditos y número de materias. La dificultad personal puede variar.")
        for r in rutas:
            pico = r["pico"]
            if pico:
                lineas.append(f"Mayor carga del tramo en el semestre {pico['numero']} · "
                              f"{pico['creditos']} créditos en {pico['materias']} materias.")
    if len(rutas) == 2:
        a, b = rutas
        delta = None
        if a["duracion"] is not None and b["duracion"] is not None:
            delta = b["duracion"] - a["duracion"]
            unidad = "semestre" if abs(delta) == 1 else "semestres"
            lineas.append(f"La segunda ruta tomaría {abs(delta)} {unidad} {'más' if delta > 0 else 'menos'}."
                          if delta else "Ambas rutas tienen la misma duración estimada.")
        else:
            lineas.append("Con materias sin ubicar no puedo calcular el cambio en la duración.")
        datos["diferencia"] = delta
    if rutas[0]["por_verificar"]:
        lineas.append(f"Requisitos por verificar en {rutas[0]['por_verificar']} materias.")
    lineas.append(AVISO)
    return Respuesta("\n".join(lineas), "motor", "escenario" if incidencia else "rutas",
                     g._fuentes(ctx), datos, acciones)


def _materias(g, ctx, n, conv):
    from .asistente import normalizar

    propias = {m["codigo"]: m["nombre"] for m in g.s.malla(ctx.carrera)["materias"] if not m["marcador"]}
    codigos = [f"{sigla} {num}".upper() for sigla, num in re.findall(r"\b([a-z]{2,5})\s*(\d{4}[a-z]?)\b", n)]
    if codigos:
        return {c: propias[c] for c in codigos if c in propias} if all(c in propias for c in codigos) else {}
    if re.fullmatch(r"(?:y )?(?:si )?(?:la|esa) (?:retiro|pospongo|aplazo|repruebo)", n):
        c = conv.ultima_materia
        return {c: propias[c]} if c in propias else {}
    # Un ordinal informal (p. ej. Cálculo II) no demuestra equivalencia con un curso.
    nombres = {c: " ".join(normalizar(v.split("+")[0]).split()) for c, v in propias.items()}
    exactas = {c: propias[c] for c, nombre in nombres.items() if nombre and f" {nombre} " in f" {n} "}
    if exactas:
        return exactas
    if re.search(r"\bcalculo\b", n):
        return {c: propias[c] for c, nombre in nombres.items() if "calculo" in nombre.split()}
    return {}


def _simular(g, ctx, n, conv, evento):
    from .asistente import Respuesta, preguntar

    opciones = _materias(g, ctx, n, conv)
    if len(opciones) != 1:
        conv.ultima_materia = None
        lineas = ["¿Qué materia de tu malla quieres simular? Indica un solo código."]
        lineas.extend(f"{c} · {v}" for c, v in list(opciones.items())[:5])
        return Respuesta("\n".join(lineas), "conversacion", "aclaracion", g._fuentes(ctx),
                         acciones=[preguntar(c, f"Simula {evento} {c}") for c in list(opciones)[:5]])
    codigo = next(iter(opciones))
    base = plan(g.s, ctx)
    numero = next((s["numero"] for s in base["semestres"] if any(
        m["codigo"] == codigo for m in s["materias"])), None)
    if not numero:
        return Respuesta(f"{codigo} no aparece en los semestres pendientes del plan. Revisa tus aprobadas, "
                         "exoneraciones y materias sin ubicar antes de estimar el impacto.", "motor", "escenario",
                         g._fuentes(ctx), acciones=[abrir("auditoria", "Revisar avance")])
    cambio = Incidencia(codigo, numero, evento)
    alternativa = planificar(g.s, ctx.carrera, **progreso(ctx), incidencia=cambio)
    conv.ultima_materia = codigo
    acciones = [preguntar(t, f"Simula {v} {codigo}") for v, t in _TITULOS.items() if v != evento]
    acciones.append(preguntar("Ver requisitos", f"Prerrequisitos de {codigo}"))
    return _comparar(g, ctx, [_ruta(base, "Plan inicial"), _ruta(alternativa, _TITULOS[evento])],
                     acciones, incidencia=cambio)


def _desbloquear(g, ctx):
    from .asistente import Respuesta, preguntar

    def disponibles(aprobadas):
        p = {**progreso(ctx), "aprobadas": aprobadas}
        return {m["codigo"] for m in g.s.elegibilidad(ctx.carrera, **p)["materias"]
                if m["estado"] == "habilitada"}

    actuales = disponibles(ctx.aprobadas)
    concretas = {m["codigo"] for m in g.s.malla(ctx.carrera)["materias"] if not m["marcador"]}
    prioridades = []
    for c in actuales & concretas:
        nuevas = disponibles([*ctx.aprobadas, c]) - actuales
        if nuevas:
            prioridades.append({"codigo": c, "abre": sorted(nuevas)})
    prioridades.sort(key=lambda p: (-len(p["abre"]), p["codigo"]))
    mejores = prioridades[:5]
    lineas = ["Al aprobar solo esa materia se habilitarían de inmediato estas asignaturas:" if mejores else
              "Ninguna materia concreta habilitada abre por sí sola otra asignatura de tu malla."]
    for p in mejores:
        lineas.append(f"{p['codigo']} → {len(p['abre'])} · {', '.join(p['abre'])}")
    lineas.append("Comparé los prerrequisitos con tus aprobadas. La oferta y los cupos pueden variar.")
    acciones = [preguntar(f"Posponer {p['codigo']}", f"Simula posponer {p['codigo']}") for p in mejores[:2]]
    return Respuesta("\n".join(lineas), "motor", "desbloqueo", g._fuentes(ctx),
                     {"prioridades": mejores}, [*acciones, abrir("grafo", "Ver dependencias")])


def responder(g, texto, n, ctx, conv):
    from .asistente import Respuesta, preguntar

    n = " ".join(n.split())
    if re.search(r"\b(?:trabajar|trabajo|trabajando)\b.*\b(?:tardes|desde las|a partir de las)\b", n):
        return g._generar(texto, n, ctx, conv)
    if "desbloque" in n and re.search(r"priori|mas (?:asignaturas|materias)", n):
        return _desbloquear(g, ctx) if ctx else g._pedir_sesion("prioridades")
    for evento, verbos in _VERBOS.items():
        if re.search(rf"\b(?:{verbos})\b", n) and re.search(
                r"\b(?:si|simula\w*|impacto|retras\w*|graduacion|aplazo|pospongo)\b", n):
            return _simular(g, ctx, n, conv, evento) if ctx else g._pedir_sesion("plan_carrera")

    periodo = re.search(r"\b(?:proximos|siguientes) (\w+) semestres?\b", n)
    comparar = re.search(r"\b(\d+) (?:creditos )?(?:y|vs|o|con|frente a) (\d+) creditos\b", n)
    dificultad = bool(re.search(r"\b(?:dificil\w*|dificultad|carga academica)\b", n))
    pide_rutas = re.search(r"\bcompar\w* (?:dos |mis )?(?:rutas|cargas)\b|\b\d+ creditos por semestre\b", n)
    if not (periodo or comparar or pide_rutas or (dificultad and "semestre" in n)):
        return None
    if not ctx:
        return g._pedir_sesion("plan_carrera")
    horizonte = SEMESTRES_MAX
    if periodo:
        valor = periodo[1]
        horizonte = _NUMEROS.index(valor) if valor in _NUMEROS else int(valor) if valor.isdigit() else 0
        if not 1 <= horizonte <= SEMESTRES_MAX:
            return Respuesta(f"Elige entre 1 y {SEMESTRES_MAX} semestres para proyectar tu malla.",
                             "conversacion", "rutas")
    carga = re.search(r"\b(\d+) creditos\b", n)
    if comparar:
        cargas = [int(v) for v in comparar.groups()]
    elif carga:
        cargas = [int(carga[1])]
    else:
        cargas = [None] if periodo or dificultad else [12, 15]
    if any(c is not None and not CREDITOS_MIN <= c <= CREDITOS_MAX for c in cargas):
        return Respuesta(f"Puedo simular topes entre {CREDITOS_MIN} y {CREDITOS_MAX} créditos por semestre.",
                         "conversacion", "rutas")
    rutas = []
    for c in cargas:
        p = plan(g.s, ctx, c)
        rutas.append(_ruta(p, f"Hasta {p['parametros']['creditos_max']} créditos", horizonte))
    accion = (preguntar("Comparar cargas", "Compara 12 y 15 créditos") if len(rutas) == 1 else
              preguntar("Próximos cinco semestres", "Organízame los próximos cinco semestres"))
    return _comparar(g, ctx, rutas, [accion, preguntar("Prioridades", "¿Qué priorizo para desbloquear más materias?"),
                                    abrir("auditoria", "Revisar avance")], dificultad=dificultad)
