"""Gastón avanzado: plan de carrera, créditos pendientes, prioridades, comparar horarios, guía de la app
y preguntas compuestas. Sin modelos de lenguaje: patrones sobre texto normalizado y el motor académico.

Todo lo personal sale del contexto de la sesión (carrera, aprobadas, horarios guardados); los NRC, horarios y
docentes vienen del catálogo vigente. Las proyecciones se presentan como orientativas.
"""
from __future__ import annotations

import re

from services.plan_carrera import AVISO as AVISO_PLAN
from services.plan_carrera import planificar

from .diagnostico import diagnostico, progreso

PLAN = {"tipo": "abrir", "ruta": "#/plan", "texto": "Abrir Mi plan de carrera"}
COMPARAR = {"tipo": "abrir", "ruta": "#/horarios", "texto": "Comparar en Mis horarios"}
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

# Se evalúan ANTES que las intenciones existentes y que las FAQ forzadas («¿cuántos créditos me faltan?»
# es personal, no la pregunta general sobre el máximo de créditos).
INTENCIONES_AVANZADAS = [
    ("gpa", r"\bgpa\b|\b(mi promedio|promedio acumulado|promedio semestral)\b"),
    ("historial", r"\b(historial academico|importar (mi )?(historial|notas|materias))\b"),
    ("grafo", r"\b(grafo|mapa de (dependencias|prerrequisitos))\b"),
    ("otra_carrera", r"\b(minors?|subespecializacion|doble (carrera|titulacion)|segunda carrera|"
                      r"cambio de carrera|cambiar(me)? de carrera|me cambio a|cambio de .+ a .+)\b"),
    ("auditoria", r"\b(audit\w*|revisar?|requisitos? de|pendientes? de)\b.*\b(graduacion|graduarme|egreso)\b|"
                  r"\b(me puedo graduar|puedo graduarme|que me falta para graduarme|"
                  r"(?<!actualizo )mi (avance|progreso))\b"),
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


def abrir(seccion, etiqueta):
    return {"tipo": "abrir", "ruta": "#/plan?ver=" + seccion, "texto": etiqueta}


MINORS = {
    "computacion": ("Computación", "La guía publicada pide 18 créditos y excluye los cursos CMP que exige tu "
                    "especialización principal.",
                    "2022-03/malla-subespecializacion-poli-ingenieria-en-ciencias-de-las-computacion.pdf"),
    "emprendimiento": ("Emprendimiento", "La guía de 2026 incluye cinco materias por 15 créditos. En el "
                       "simulador elige si perteneces a CADE para revisar la alternativa de Finanzas.",
                       "2026-04/usfq-subespecializacion-cade-emprendimiento_2026.pdf"),
}


class GastonAvanzado:
    """Mezcla para ``Asistente``: cada método recibe (texto, n, ctx, conv) y devuelve una ``Respuesta``."""

    def _gpa(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta
        return Respuesta("El GPA se simula en tu navegador con las notas que ingreses en «Mi plan». "
                         "No recibo tus calificaciones. Confirma el promedio oficial con Registro.",
                         "motor", "gpa", acciones=[abrir("gpa", "Simular GPA")])

    def _grafo(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta
        return Respuesta("El grafo muestra las materias que dependen de cada curso. Cuando hay alternativas, "
                         "una conexión indica una ruta posible.", "motor", "grafo", self._fuentes(ctx),
                         acciones=[abrir("grafo", "Explorar el grafo")])

    def _historial(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta
        return Respuesta("En «Mi plan» selecciona tu archivo, revisa las coincidencias y corrige las materias "
                         "antes de guardar. No envíes documentos ni claves por el chat.",
                         "motor", "historial", acciones=[abrir("historial", "Revisar historial")])

    def _auditoria(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta, preguntar
        if ctx is None:
            return self._pedir_sesion("auditoria")
        r = diagnostico(self.s, ctx, auditar=True)
        creditos = r["creditos"]
        pendientes = r["pendientes"]
        casillas = [m for m in pendientes if m["marcador"]]
        aviso = (f"En la malla {ctx.carrera} constan {creditos['aprobados']} créditos aprobados y "
                 f"{creditos['pendientes']} pendientes según tu progreso. Faltan {len(pendientes)} entradas, "
                 f"incluidas {len(casillas)} casillas de elección. ")
        if r["por_verificar"]:
            aviso += "Verifica los requisitos de " + ", ".join(r["por_verificar"][:5]) + ". "
        if r["sin_ubicar"]:
            aviso += f"Quedan {len(r['sin_ubicar'])} materias sin ubicar en la proyección. "
        return Respuesta(aviso + r["graduacion"]["nota"], "motor", "auditoria", self._fuentes(ctx),
                         {"creditos": creditos, "certifica_graduacion": False},
                         [abrir("auditoria", "Ver requisitos pendientes"), preguntar("¿Qué materias debo priorizar?")])

    def _otra_carrera(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta, preguntar
        enlace = abrir("carreras", "Simular escenarios")
        if re.search(r"\b(minors?|subespecializacion)\b", n):
            opciones = [k for k in MINORS if re.search(r"\b" + k + r"\b", n)]
            if len(opciones) != 1:
                return Respuesta("Puedo revisar dos guías de minor en el simulador. Para otros programas, "
                                 "confirma los requisitos con tu coordinación.", "motor", "otra_carrera",
                                 acciones=[enlace, preguntar("Minor de Computación"),
                                           preguntar("Minor de Emprendimiento")])
            clave = opciones[0]
            nombre, detalle, pdf = MINORS[clave]
            fuente = {"titulo": "Malla de " + nombre, "tipo": "oficial",
                      "url": "https://www.usfq.edu.ec/sites/default/files/" + pdf}
            return Respuesta(detalle + " Confirma la vigencia para tu año de ingreso.", "motor", "otra_carrera",
                             [fuente], acciones=[abrir("carreras&tipo=" + clave, "Simular " + nombre)])
        if ctx is None:
            return self._pedir_sesion("otra_carrera")
        cambio = re.search(r"\bcambio de (.+?) a (.+)", n)
        if cambio and cambio[1] != "carrera":
            origen = self.guia.resolver(cambio[1])
            if not origen or [c["id"] for c in origen.carreras] != [ctx.carrera]:
                return Respuesta(f"Tu malla activa es {ctx.carrera}. Confirma la carrera de origen para "
                                 "comparar tu avance.", "motor", "otra_carrera", acciones=[enlace])
        mencion = self.guia.resolver(cambio[2] if cambio else n)
        opciones = [c for c in mencion.carreras if c["id"] != ctx.carrera] if mencion else []
        if len(opciones) != 1:
            modo = "Doble carrera con" if "doble" in n or "segunda" in n else "Me cambio a"
            acciones = [preguntar(c["id"], f"{modo} {c['id']}") for c in opciones[:4]]
            aviso = ("Encontré varias mallas posibles." if opciones else
                     "No identifiqué una malla de destino distinta de la tuya entre las publicadas.")
            return Respuesta(aviso + " Dime el código de la carrera que quieres comparar con tu malla.",
                             "motor", "otra_carrera", acciones=[enlace, *acciones])
        destino = opciones[0]["id"]
        tipo = "doble" if "doble" in n or "segunda" in n else "cambio"
        enlace = abrir(f"carreras&tipo={tipo}&destino={destino}", f"Comparar con {destino}")
        conv.ultima_carrera = destino
        propios = {m["codigo"] for m in self.s.malla(ctx.carrera)["materias"] if not m["marcador"]}
        objetivo = {m["codigo"]: m["creditos"] for m in self.s.malla(destino)["materias"] if not m["marcador"]}
        comunes = propios.intersection(objetivo)
        pasadas = sorted(comunes.intersection(ctx.aprobadas))
        creditos = sum(objetivo[c] for c in pasadas)
        mensaje = (f"{ctx.carrera} y {destino} comparten {len(comunes)} códigos concretos. Has marcado "
                   f"{len(pasadas)} como aprobados, que suman {creditos} créditos en la malla de destino. "
                   "Toda equivalencia necesita confirmación oficial. Las casillas genéricas se revisan por separado.")
        return Respuesta(mensaje, "motor", "otra_carrera", self._fuentes(ctx) + self.guia.fuente(destino),
                         {"destino": destino, "coincidencias_aprobadas": pasadas, "creditos_potenciales": creditos},
                         [enlace])

    def _plan(self, ctx):
        return planificar(self.s, ctx.carrera, ctx.aprobadas, ingles_exonerado=ctx.ingles_exonerado,
                          exoneracion_posgrado=ctx.exoneracion_posgrado, equivalencias=ctx.equivalencias)

    def _plan_carrera(self, texto, n, ctx, conv):
        from services.asistente.asistente import Respuesta, preguntar
        if ctx is None:
            return self._pedir_sesion("plan_carrera")
        p = self._plan(ctx)
        if not p["semestres"] and p["sin_ubicar"]:
            return Respuesta("La proyección no pudo ubicar tus materias pendientes. Revisa los requisitos y la carga "
                             "antes de estimar la graduación.", "motor", "plan_carrera", self._fuentes(ctx),
                             acciones=[PLAN])
        if not p["semestres"]:
            return Respuesta("Según tu progreso guardado ya completaste las materias de tu malla. Confirma tus "
                             "requisitos de graduación con tu coordinación.", "motor", "plan_carrera",
                             self._fuentes(ctx), acciones=[PLAN], animo="exito")
        primero = p["semestres"][0]
        lineas = [f"Con unos {p['parametros']['creditos_max']} créditos por semestre, la proyección abarca "
                  f"{p['semestres_restantes']} semestres. Tienes {p['materias']['pendientes']} materias pendientes "
                  f"({p['creditos']['pendientes']} créditos).",
                  f"Para el próximo semestre ({primero['creditos']} créditos) el plan propone:"]
        lineas += [f"• {m['codigo']} {m['nombre']}" + (" — prioridad" if m["critica"] else "")
                   for m in primero["materias"]]
        if p["sin_ubicar"]:
            lineas.append(f"{len(p['sin_ubicar'])} materias no se pudieron ubicar; en «Mi plan» verás el motivo.")
        if p["materias"]["requisito_por_verificar"]:
            lineas.append("Hay requisitos por verificar. No cuentes con esas materias hasta confirmarlos.")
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
            return Respuesta("No encontré cadenas pendientes en la malla. Verifica las restricciones y "
                             "reglas desconocidas con tu coordinación.", "motor", "prioridades", self._fuentes(ctx),
                             acciones=[PLAN])
        lineas = ["Estas materias participan en las cadenas de prerrequisitos más largas. "
                  "El efecto es potencial cuando hay alternativas."]
        lineas += [f"• {m['codigo']} {m['nombre']} · {m['desbloquea']} materias relacionadas"
                   for m in p["criticas"][:6]]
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
        lineas = [f"Comparo tus {len(vigentes)} horarios más recientes de este período."]
        validos = []
        for h in vigentes:
            r = self.s.validar_horario(ctx.periodo, ctx.carrera, h["nrcs"], nivel=ctx.nivel, **progreso(ctx))
            m = r["resumen"]
            if not r["valido"]:
                lineas.append(f"• {h['nombre']} necesita revisión. " + r["problemas"][0]["mensaje"])
                continue
            dias = ", ".join(DIAS[d] for d in m["dias"])
            lineas.append(f"• {h['nombre']} · {r['creditos']} cr. · {len(m['dias'])} días ({dias}), "
                          f"de {m['primera_hora']} a {m['ultima_hora']}, {m['huecos_minutos']} min de huecos.")
            if r["restricciones_sin_verificar"]:
                lineas.append("Confirma las restricciones pendientes con tu coordinación.")
            validos.append((h["nombre"], len(m["dias"]), m["huecos_minutos"]))
        if len(validos) >= 2:
            menos_dias = min(validos, key=lambda f: (f[1], f[2]))
            menos_huecos = min(validos, key=lambda f: (f[2], f[1]))
            if menos_dias[1:] == menos_huecos[1:]:
                nombres = [f"«{v[0]}»" for v in validos if v[1:] == menos_dias[1:]]
                if len(nombres) == 1:
                    lineas.append(nombres[0] + " es el más compacto por días y huecos.")
                else:
                    lineas.append(" y ".join(nombres) + " empatan en el horario más compacto por días y huecos.")
            else:
                lineas.append(f"«{menos_dias[0]}» va menos días. «{menos_huecos[0]}» tiene menos huecos.")
        else:
            lineas.append("Para recomendar una opción necesito dos horarios válidos.")
        lineas.append("En «Mis horarios» puedes verlos lado a lado con sus docentes y las preferencias que cumplen.")
        return Respuesta("\n".join(lineas), "motor", "comparar_horarios", [],
                         {"comparados": [h["nombre"] for h in vigentes], "validos": [v[0] for v in validos]},
                         [COMPARAR, HORARIOS], animo="exito" if len(validos) >= 2 else "neutral")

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
