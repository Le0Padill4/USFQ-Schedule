"""Gastón avanzado: plan de carrera, créditos pendientes, prioridades, comparar horarios, guía de la app
y preguntas compuestas. Sin modelos de lenguaje: patrones sobre texto normalizado y el motor académico.

Todo lo personal sale del contexto de la sesión (carrera, aprobadas, horarios guardados); los NRC, horarios y
docentes vienen del catálogo vigente. Las proyecciones se presentan como orientativas.
"""
from __future__ import annotations

import re

from services.plan_carrera import AVISO as AVISO_PLAN
from services.plan_carrera import planificar

PLAN = {"tipo": "abrir", "ruta": "#/plan", "texto": "Abrir Mi plan de carrera"}
COMPARAR = {"tipo": "abrir", "ruta": "#/horarios", "texto": "Comparar en Mis horarios"}
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

# Se evalúan ANTES que las intenciones existentes y que las FAQ forzadas («¿cuántos créditos me faltan?»
# es personal, no la pregunta general sobre el máximo de créditos).
INTENCIONES_AVANZADAS = [
    ("guia_app", r"\bcomo\b.*\b(comparo|duplico|exporto|descargo mis datos|elimino mi cuenta|borro mi cuenta|"
                 r"cierro (las )?sesion|guardo un escenario|veo mi plan|edito un horario|reporto)\b|"
                 r"\b(donde|como)\b.*\b(recupero|cambio|olvide)\b.*\b(contrasena|clave)\b"),
    ("comparar_horarios", r"\bcompar\w*\b.*\bhorarios?\b|\bhorarios?\b.*\bcompar\w*\b|"
                          r"\b(cual|que) horario\b.*\b(mejor|conviene|elijo)\b|\bdiferencias? entre\b.*\bhorarios\b"),
    ("creditos_pendientes", r"\bcuant[oa]s? creditos\b.*\b(me )?(faltan?|llevo|tengo|aprobe|pendientes?|quedan?)\b|"
                            r"\bcreditos (pendientes|aprobados|que me faltan)\b|"
                            r"\bcuanto me falta para (graduarme|terminar)\b"),
    ("prioridades", r"\b(que|cuales)\b.*\bmaterias?\b.*\b(priorizar|prioridad|criticas?|no (debo|puedo) retrasar)\b|"
                    r"\bpriorizar\b|\bmaterias? criticas?\b|\bcuellos? de botella\b"),
    ("plan_carrera", r"\bcuant[oa]s semestres\b.*\b(faltan?|quedan?)\b|\bcuando (me )?(graduo|gradue|termino)\b|"
                     r"\bruta\b.*\b(graduacion|graduarme|titulo)\b|\bplan de carrera\b|"
                     r"\b(planifica\w*|proyecta\w*|organiza\w*)\b.*\bsemestres?\b|"
                     r"\b(que|cuales)\b.*\b(tomo|tomar|llevar)\b.*\b(proximo|siguiente) semestre\b"),
]
AVANZADAS = {nombre for nombre, _ in INTENCIONES_AVANZADAS}

GUIAS = [
    (r"compar", "En «Mis horarios» marca 2 o 3 horarios guardados y pulsa «Comparar»: verás créditos, días, huecos, "
                "horas de entrada y salida, docentes y qué preferencias cumple cada uno.", COMPARAR),
    (r"duplic|edito", "Abre el horario en «Mis horarios» y usa «Duplicar» o «Editar en el constructor». Editar no "
                      "cambia el guardado: carga sus NRC para que guardes una versión nueva.",
     {"tipo": "abrir", "ruta": "#/horarios", "texto": "Ir a Mis horarios"}),
    (r"export|descargo mis datos", "En «Perfil» → «Tus datos» puedes descargar todo lo tuyo en un archivo JSON.",
     {"tipo": "abrir", "ruta": "#/perfil", "texto": "Ir a mi perfil"}),
    (r"elimino mi cuenta|borro mi cuenta", "En «Perfil» → «Eliminar cuenta». Te pediremos tu contraseña y que "
                                           "escribas tu usuario; no se puede deshacer.",
     {"tipo": "abrir", "ruta": "#/perfil", "texto": "Ir a mi perfil"}),
    (r"sesion", "En «Perfil» → «Sesiones abiertas» ves dónde entraste y puedes cerrar las demás.",
     {"tipo": "abrir", "ruta": "#/perfil", "texto": "Ir a mi perfil"}),
    (r"escenario|plan", "En «Mi plan» ajusta la carga, marca lo que cursas, fija materias y guarda escenarios.", PLAN),
    (r"recupero|olvide", "Si activaste tus códigos de recuperación, entra a «¿Olvidaste tu contraseña?» en la pantalla "
                         "de inicio y usa uno. Nunca te pediré tu contraseña.",
     {"tipo": "abrir", "ruta": "#/recuperar", "texto": "Recuperar contraseña"}),
    (r"cambio", "En «Perfil» → «Cambiar contraseña». Nunca te pediré tu contraseña.",
     {"tipo": "abrir", "ruta": "#/perfil", "texto": "Ir a mi perfil"}),
    (r"reporto", "Usa «Reportar un problema» en el pie de la página para avisar de una materia, requisito u horario "
                 "que no coincide.", None),
]

SEPARADOR = re.compile(r"\s*[?;]\s*|\s+(?:y|ademas|tambien|y tambien)\s+"
                       r"(?=(?:que|cual|cuales|cuantos|cuantas|como|cuando|donde|por que|puedo|dame|muestrame|"
                       r"compara|hazme|genera)\b)")


def intencion_avanzada(n: str) -> str | None:
    return next((nombre for nombre, patron in INTENCIONES_AVANZADAS if re.search(patron, n)), None)


def segmentos(n: str) -> list[str]:
    return [s.strip() for s in SEPARADOR.split(n) if s and len(s.strip()) > 3]


def _min(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[-2:])


def metricas_secciones(secciones) -> dict:
    """Mismas métricas que el comparador de la web, para responder en el chat."""
    por_dia: dict[int, list[tuple[int, int]]] = {}
    for s in secciones:
        for m in s.reuniones:
            por_dia.setdefault(m.day, []).append((m.start_minute, m.end_minute))
    huecos, entrada, salida = 0, None, None
    for franjas in por_dia.values():
        franjas.sort()
        fin = None
        for a, b in franjas:
            if fin is not None and a > fin:
                huecos += a - fin
            fin = b if fin is None else max(fin, b)
        entrada = franjas[0][0] if entrada is None else min(entrada, franjas[0][0])
        salida = fin if salida is None else max(salida, fin)
    vistos, creditos = set(), 0
    for s in secciones:
        if s.codigo not in vistos:
            vistos.add(s.codigo)
            creditos += s.creditos or 0
    return {"dias": sorted(por_dia), "huecos": huecos, "entrada": entrada, "salida": salida, "creditos": creditos,
            "docentes": sorted({d for s in secciones for d in s.docentes})}


def _hhmm(m: int | None) -> str:
    return "—" if m is None else f"{m // 60:02d}:{m % 60:02d}"


class GastonAvanzado:
    """Mezcla para ``Asistente``: cada método recibe (texto, n, ctx, conv) y devuelve una ``Respuesta``."""

    def _plan(self, ctx):
        return planificar(self.s, ctx.carrera, ctx.aprobadas, ingles_exonerado=ctx.ingles_exonerado,
                          exoneracion_posgrado=ctx.exoneracion_posgrado, equivalencias=ctx.equivalencias)

    def _plan_carrera(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta, preguntar
        if ctx is None:
            return self._pedir_sesion("plan_carrera")
        p = self._plan(ctx)
        if not p["semestres"]:
            return Respuesta("Según tu progreso guardado ya completaste las materias de tu malla. Confirma tus "
                             "requisitos de graduación con tu coordinación.", "motor", "plan_carrera",
                             self._fuentes(ctx), acciones=[PLAN], animo="exito")
        primero = p["semestres"][0]
        lineas = [f"Con unos {p['parametros']['creditos_max']} créditos por semestre te quedarían "
                  f"{p['semestres_restantes']} semestres para las {p['materias']['pendientes']} materias pendientes "
                  f"({p['creditos']['pendientes']} créditos).",
                  f"Para el próximo semestre ({primero['creditos']} créditos) el plan propone:"]
        lineas += [f"• {m['codigo']} {m['nombre']}" + (" — prioridad" if m["critica"] else "")
                   for m in primero["materias"]]
        if p["sin_ubicar"]:
            lineas.append(f"{len(p['sin_ubicar'])} materias no se pudieron ubicar; en «Mi plan» verás el motivo.")
        lineas.append(AVISO_PLAN)
        return Respuesta("\n".join(lineas), "motor", "plan_carrera", self._fuentes(ctx),
                         {"semestres_restantes": p["semestres_restantes"],
                          "proximo": [m["codigo"] for m in primero["materias"]]},
                         [PLAN, preguntar("¿Qué materias debo priorizar?")], animo="exito")

    def _creditos_pendientes(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta, preguntar
        if ctx is None:
            return self._pedir_sesion("creditos_pendientes")
        p = self._plan(ctx)
        c = p["creditos"]
        pub = p["graduacion"]["publicado"].get("creditos_totales_publicados")
        texto_r = (f"Llevas {c['aprobados']} créditos aprobados de {c['total_malla']} de tu malla; te faltan "
                   f"{c['pendientes']} créditos en {p['materias']['pendientes']} materias.")
        if c["exonerados"]:
            texto_r += f" Tu exoneración cubre {c['exonerados']} créditos adicionales."
        if pub and pub != c["total_malla"]:
            texto_r += f" La malla publica {pub} créditos totales; la diferencia puede deberse a casillas sin crédito."
        texto_r += " " + p["graduacion"]["nota"]
        return Respuesta(texto_r, "motor", "creditos_pendientes", self._fuentes(ctx),
                         {"creditos": c}, [PLAN, preguntar("¿Cuántos semestres me faltan?")], animo="exito")

    def _prioridades(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta, preguntar
        if ctx is None:
            return self._pedir_sesion("prioridades")
        p = self._plan(ctx)
        if not p["criticas"]:
            return Respuesta("Ninguna de tus materias pendientes abre una cadena de prerrequisitos: puedes ordenarlas "
                             "con libertad.", "motor", "prioridades", self._fuentes(ctx), acciones=[PLAN])
        lineas = ["Estas materias abren las cadenas de prerrequisitos más largas; si se retrasan, se retrasa lo que "
                  "depende de ellas:"]
        lineas += [f"• {m['codigo']} {m['nombre']}: desbloquea {m['desbloquea']} materias" for m in p["criticas"][:6]]
        lineas.append("Es un cálculo con tu malla, no una recomendación oficial: confírmalo con tu asesor.")
        return Respuesta("\n".join(lineas), "motor", "prioridades", self._fuentes(ctx),
                         {"criticas": [m["codigo"] for m in p["criticas"][:6]]},
                         [PLAN, preguntar("Hazme un horario")], animo="exito")

    def _comparar_horarios(self, texto, n, ctx, conv):
        from services.asistente.asistente import HORARIOS, Respuesta
        if ctx is None:
            return self._pedir_sesion("comparar_horarios")
        vigentes = [h for h in ctx.horarios_guardados if h["periodo"] == ctx.periodo][:3]
        if len(vigentes) < 2:
            return Respuesta("Para comparar necesito al menos dos horarios guardados de este período. Genera varios y "
                             "guarda los que te gusten.", "motor", "comparar_horarios", [], None,
                             [{"tipo": "abrir", "ruta": "#/generar", "texto": "Abrir generador"}],
                             animo="conversacion")
        por_nrc = {s.nrc: s for s in self.s._periodo(ctx.periodo).secciones}
        filas = []
        for h in vigentes:
            secs = [por_nrc[x] for x in h["nrcs"] if x in por_nrc]
            filas.append((h["nombre"], metricas_secciones(secs), len(secs) < len(h["nrcs"])))
        lineas = [f"Comparo tus {len(filas)} horarios más recientes de este período:"]
        for nombre, m, faltan in filas:
            lineas.append(f"• {nombre}: {m['creditos']} cr., {len(m['dias'])} días "
                          f"({', '.join(DIAS[d] for d in m['dias'])}), de {_hhmm(m['entrada'])} a "
                          f"{_hhmm(m['salida'])}, {m['huecos']} min de huecos por semana"
                          + (" — algún NRC ya no está en la oferta" if faltan else ""))
        menos_dias = min(filas, key=lambda f: (len(f[1]["dias"]), f[1]["huecos"]))
        menos_huecos = min(filas, key=lambda f: (f[1]["huecos"], len(f[1]["dias"])))
        if menos_dias[0] == menos_huecos[0]:
            lineas.append(f"«{menos_dias[0]}» es el más compacto: menos días y menos huecos.")
        else:
            lineas.append(f"«{menos_dias[0]}» va menos días; «{menos_huecos[0]}» tiene menos huecos.")
        lineas.append("En «Mis horarios» puedes verlos lado a lado con sus docentes y las preferencias que cumplen.")
        return Respuesta("\n".join(lineas), "motor", "comparar_horarios", [],
                         {"comparados": [f[0] for f in filas]}, [COMPARAR, HORARIOS], animo="exito")

    def _guia_app(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta
        for patron, explicacion, accion in GUIAS:
            if re.search(patron, n):
                return Respuesta(explicacion, "conversacion", "guia_app", acciones=[accion] if accion else [],
                                 confianza=0.9, animo="conversacion")
        return None

    def _compuesta(self, texto, n, ctx, conv):
        """«¿Cuántos créditos me faltan y qué materias debo priorizar?» → responde cada parte."""
        from services.asistente.asistente import INTENCIONES, Respuesta, normalizar
        # Los signos «?» y «;» se pierden al normalizar: se corta el texto original y se normaliza cada parte.
        partes = [normalizar(x) for x in re.split(r"[?¿;]", texto or "") if normalizar(x)]
        partes = [y for x in partes for y in segmentos(x)]
        if len(partes) < 2:
            return None
        elegidas = []
        for parte in partes:
            nombre = intencion_avanzada(parte) or next((x for x, pat in INTENCIONES if re.search(pat, parte)), None)
            if nombre and nombre not in [e[0] for e in elegidas] and nombre != "prerrequisitos":
                elegidas.append((nombre, parte))
        if len(elegidas) < 2:
            return None
        respuestas = [getattr(self, "_" + nombre)(parte, parte, ctx, conv) for nombre, parte in elegidas[:3]]
        respuestas = [r for r in respuestas if r is not None]
        if len(respuestas) < 2:
            return None
        acciones, fuentes = [], []
        for r in respuestas:
            acciones += [a for a in r.acciones if a not in acciones]
            fuentes += [f for f in r.fuentes if f not in fuentes]
        return Respuesta("\n\n".join(r.texto for r in respuestas), "motor", "compuesta", fuentes,
                         {"partes": [r.intencion for r in respuestas]}, acciones[:4], animo="exito")
