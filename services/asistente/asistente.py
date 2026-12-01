"""Asistente académico de USFQ Schedule (sin modelo de lenguaje).

Funciona en dos niveles:

1. **Preguntas frecuentes.** Recupera respuestas de una base de conocimiento verificada
   (``conocimiento.json``) con búsqueda léxica BM25 sobre la pregunta, sus variantes y
   términos normalizados: sin tildes, en minúsculas, con stemming ligero y sinónimos.
   Si la mejor coincidencia no supera el umbral, responde que no tiene información
   verificada. No inventa.
2. **Consultas al motor.** Para intenciones dinámicas (materias disponibles, por qué
   está bloqueada una materia, inglés, componentes vinculados, generar un horario…)
   llama a ``ServicioAcademico`` con el contexto del usuario autenticado. Ese contexto
   lo pone la API desde la sesión, nunca desde el mensaje.

No modifica el progreso, las preferencias ni los horarios guardados. Las acciones que
propone son enlaces o botones que el usuario debe pulsar. El texto del usuario y los
datos recuperados se tratan como datos: no hay instrucciones que «obedecer».
Un tercer nivel con modelo de lenguaje queda preparado en ``herramientas.py``.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from services import ErrorServicio, ServicioAcademico

RUTA_CONOCIMIENTO = Path(__file__).with_name("conocimiento.json")
MAX_CARACTERES = 500
UMBRAL = 2.2
DOMINIOS_PERMITIDOS = ("https://www.usfq.edu.ec/", "https://catalogodecursos.usfq.edu.ec/")
STOP = set("""a al algo como con cual cuales cuando de del el en es esta este esto la las lo los me mi mis
para pero por que qué se si sin su sus te tu tus un una uno y o u ya hay ser son puedo puede quiero
tengo tiene hacer hago debo""".split())
SINONIMOS = {"curso": "materia", "cursos": "materia", "asignatura": "materia", "asignaturas": "materia",
             "clase": "materia", "clases": "materia", "ramo": "materia", "inscribir": "registr",
             "inscripcion": "registr", "matricul": "registr", "matricula": "registr", "ingles": "ingles",
             "esl": "ingles", "profe": "profesor", "docente": "profesor", "docentes": "profesor",
             "lab": "laboratori", "labs": "laboratori", "requisito": "prerrequisit", "requisitos": "prerrequisit",
             "choque": "cruce", "chocan": "cruce", "traslape": "cruce", "baja": "retir", "convalid": "homolog",
             "equivalenc": "homolog", "horarios": "horario", "creditaje": "credit"}
DIAS = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5}
DIAS_NOMBRE = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9ñ ]+", " ", t)


def _raiz(palabra: str) -> str:
    for suf in ("aciones", "acion", "amente", "mente", "ciones", "cion", "idades", "idad", "ables", "able",
                "istas", "ista", "ados", "adas", "ado", "ada", "ar", "er", "ir", "es", "s", "o", "a", "e"):
        if len(palabra) > len(suf) + 3 and palabra.endswith(suf):
            return palabra[: -len(suf)]
    return palabra


def terminos(texto: str) -> list[str]:
    salida = []
    for p in normalizar(texto).split():
        if p in STOP or len(p) < 2:
            continue
        p = SINONIMOS.get(p, p)
        r = _raiz(p)
        salida.append(SINONIMOS.get(r, r))
    return salida


@dataclass
class Contexto:
    """Contexto académico del usuario autenticado. Lo construye la API desde la sesión."""
    carrera: str
    periodo: str
    aprobadas: list[str] = field(default_factory=list)
    ingles_exonerado: int = 0
    exoneracion_posgrado: bool = False
    equivalencias: dict = field(default_factory=dict)
    nivel: str | None = None
    preferencias: dict = field(default_factory=dict)
    horarios_guardados: list[dict] = field(default_factory=list)


class BaseConocimiento:
    def __init__(self, ruta: Path = RUTA_CONOCIMIENTO):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        self.fuentes = datos["fuentes"]
        self.entradas = datos["entradas"]
        self.remisiones = datos["remisiones"]
        self.consultado = datos["consultado"]
        for f in self.fuentes.values():  # validación de la propia base: solo dominios oficiales
            if f["url"] is not None and not f["url"].startswith(DOMINIOS_PERMITIDOS):
                raise ValueError(f"fuente fuera de los dominios permitidos: {f['url']}")
        self._docs = []
        for e in self.entradas:
            texto = " ".join([e["pregunta"], *e["variantes"], *e["variantes"]])  # las variantes pesan doble
            self._docs.append(terminos(texto))
        self._n = len(self._docs)
        self._prom = sum(len(d) for d in self._docs) / self._n
        self._df: dict[str, int] = {}
        for d in self._docs:
            for t in set(d):
                self._df[t] = self._df.get(t, 0) + 1

    def buscar(self, consulta: str, k: int = 3) -> list[tuple[float, dict]]:
        """BM25 (k1=1.2, b=0.75) sobre pregunta + variantes."""
        q = terminos(consulta)
        resultados = []
        for doc, entrada in zip(self._docs, self.entradas, strict=True):
            puntaje = 0.0
            for t in set(q):
                f = doc.count(t)
                if not f:
                    continue
                idf = math.log(1 + (self._n - self._df[t] + 0.5) / (self._df[t] + 0.5))
                puntaje += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * len(doc) / self._prom))
            resultados.append((puntaje, entrada))
        resultados.sort(key=lambda x: -x[0])
        return resultados[:k]

    def entrada(self, ident: str) -> dict:
        return next(e for e in self.entradas if e["id"] == ident)

    def fuentes_de(self, entrada: dict) -> list[dict]:
        return [dict(self.fuentes[f], id=f, consultado=self.consultado) for f in entrada.get("fuentes", [])]


# Patrones de intención dinámica (sobre texto normalizado).
INTENCIONES = [
    ("generar", r"\b(genera|generame|hazme|arma|armame|quiero|dame)\b.*\bhorario|\bhorario\b.*\b(sin|libre)\b"),
    ("componentes", r"\b(ejercicio|ejercicios|laboratorio|laboratorios|lab|componentes?)\b.*\b(teoria|nrc|\d{4})\b|"
                    r"\b(teoria|nrc)\b.*\b(ejercicio|laboratorio)"),
    ("por_que_bloqueada", r"\bpor ?que\b.*\b(no puedo|bloquead|no me deja)|\bbloquead"),
    ("ingles", r"\b(que|cual)\b.*\bingles\b|\bingles\b.*\b(puedo|toca|tomar|corresponde|siguiente)\b"),
    ("prerrequisitos", r"\b(prerrequisito|requisito|que me falta|que necesito)"),
    ("materias_disponibles", r"\b(que|cuales)\b.*\bmaterias?\b.*\b(puedo|disponibles?|habilitadas?)\b|"
                             r"\bmaterias? (disponibles|habilitadas)\b"),
    ("horarios_guardados", r"\bmis horarios\b|\bhorarios? guardados?\b"),
    ("profesores", r"\b(quien|quienes|que profesor|profesores?)\b.*\b(da|dan|dicta|dictan|de)\b"),
]


# Preguntas que se parecen léxicamente a otras pero tienen una respuesta distinta.
FAQ_FORZADAS = [("creditos", r"\bcuant[ao]s\b.*\b(materias|creditos)\b|\b(maximo|minimo) de (creditos|materias)\b")]


@dataclass
class Respuesta:
    texto: str
    tipo: str                      # faq | motor | desconocido | error | rechazo
    intencion: str | None = None
    fuentes: list = field(default_factory=list)
    datos: dict | None = None
    acciones: list = field(default_factory=list)
    remitir: str | None = None
    confianza: float = 0.0

    def como_dict(self) -> dict:
        return {"texto": self.texto, "tipo": self.tipo, "intencion": self.intencion, "fuentes": self.fuentes,
                "datos": self.datos, "acciones": self.acciones, "remitir": self.remitir,
                "confianza": round(self.confianza, 2)}


class Asistente:
    def __init__(self, servicio: ServicioAcademico, base: BaseConocimiento | None = None):
        self.s = servicio
        self.base = base or BaseConocimiento()

    # ---------------------------------------------------------------- entrada
    @staticmethod
    def limpiar(mensaje) -> str:
        if not isinstance(mensaje, str):
            raise ErrorServicio("INVALID_MESSAGE", "el mensaje debe ser texto")
        mensaje = "".join(c for c in mensaje if c.isprintable() or c in " \n")
        mensaje = re.sub(r"\s+", " ", mensaje).strip()
        if not mensaje:
            raise ErrorServicio("INVALID_MESSAGE", "escribe una pregunta")
        if len(mensaje) > MAX_CARACTERES:
            raise ErrorServicio("MESSAGE_TOO_LONG", f"la pregunta puede tener hasta {MAX_CARACTERES} caracteres", 413)
        return mensaje

    def responder(self, mensaje, contexto: Contexto | None = None) -> dict:
        texto = self.limpiar(mensaje)
        n = normalizar(texto)
        if re.search(r"\b(contrasena|password|token|clave api|api key|secreto|sql|select \*|drop table|"
                     r"otro usuario|otros usuarios|perfil de)\b", n):
            return Respuesta("No puedo ayudar con eso: no tengo acceso a contraseñas, tokens ni datos de otros "
                             "usuarios, y no ejecuto consultas ni comandos. Puedo responder sobre tu progreso "
                             "académico, la oferta y tus horarios.", "rechazo", "seguridad").como_dict()
        forzada = next((ident for ident, patron in FAQ_FORZADAS if re.search(patron, n)), None)
        if forzada:
            return self._faq_id(forzada).como_dict()
        intencion = next((nombre for nombre, patron in INTENCIONES if re.search(patron, n)), None)
        if intencion:
            if contexto is None:
                faq = self._faq(texto, preferida=intencion)
                if faq:
                    faq.texto += " (Inicia sesión para que use tu progreso académico.)"
                    return faq.como_dict()
            else:
                try:
                    r = getattr(self, "_" + intencion)(texto, n, contexto)
                    if r is not None:
                        return r.como_dict()
                except ErrorServicio as e:
                    return Respuesta(f"No pude completar la consulta: {e.mensaje}.", "error", intencion).como_dict()
        faq = self._faq(texto)
        if faq:
            return faq.como_dict()
        return Respuesta("No tengo información verificada para responder eso. Prueba con una de las preguntas "
                         "frecuentes o consulta a la Oficina de Registro (registro@usfq.edu.ec) o a tu coordinación.",
                         "desconocido", None, self.base.fuentes_de(self.base.entrada("atencion"))).como_dict()

    def _faq_id(self, ident: str) -> Respuesta:
        e = self.base.entrada(ident)
        return self._formatear(e, UMBRAL)

    def _formatear(self, e: dict, puntaje: float) -> Respuesta:
        texto_r = e["respuesta"]
        if e.get("limitaciones"):
            texto_r += f" Limitación: {e['limitaciones']}"
        remitir = e.get("remitir")
        if remitir:
            texto_r += " " + self.base.remisiones[remitir]
        return Respuesta(texto_r, "faq", e["id"], self.base.fuentes_de(e), remitir=remitir, confianza=puntaje)

    def _faq(self, texto: str, preferida: str | None = None) -> Respuesta | None:
        resultados = self.base.buscar(texto)
        puntaje, e = resultados[0]
        if preferida:
            dinamica = next((x for x in self.base.entradas if x.get("dinamica") == preferida), None)
            if dinamica is not None:
                e, puntaje = dinamica, max(puntaje, UMBRAL)
        if puntaje < UMBRAL:
            return None
        return self._formatear(e, puntaje)

    # ---------------------------------------------------------------- entidades
    def _materias(self, texto: str, n: str, ctx: Contexto) -> list[str]:
        malla = self.s.catalogo.mallas[ctx.carrera]
        codigos = {m.codigo for m in malla.materias}
        encontrados = []
        for a, b in re.findall(r"\b([a-z]{2,4})\s?-?\s?(\d{4}[a-z]?)\b", n):
            c = f"{a.upper()} {b.upper()}"
            if c in codigos and c not in encontrados:
                encontrados.append(c)
        for nivel in re.findall(r"\bingles\s*(?:nivel\s*)?(\d)\b", n):
            c = f"ESL 000{nivel}"
            if c in codigos and c not in encontrados:
                encontrados.append(c)
        if not encontrados:  # por nombre: la mayoría de las palabras significativas del nombre en el mensaje
            q = set(terminos(texto))
            mejor = []
            for m in malla.materias:
                t = {x for x in terminos(m.nombre) if len(x) >= 4}
                comunes = t & q
                if t and len(comunes) / len(t) >= 0.6:
                    mejor.append((len(comunes) / len(t), len(comunes), m.codigo))
            encontrados = [c for *_, c in sorted(mejor, reverse=True)[:1]]
        return encontrados

    @staticmethod
    def _nrcs(n: str) -> list[str]:
        return re.findall(r"\b(\d{4})\b", n)

    def _eleg(self, ctx: Contexto) -> dict:
        return self.s.elegibilidad(ctx.carrera, ctx.aprobadas, ctx.ingles_exonerado, ctx.exoneracion_posgrado,
                                   ctx.equivalencias, ctx.periodo)

    def _fuentes_motor(self) -> list[dict]:
        return [dict(self.base.fuentes["malla_1cmp"], id="malla_1cmp", consultado=self.base.consultado),
                dict(self.base.fuentes["app_auditoria"], id="app_auditoria", consultado=self.base.consultado)]

    # ---------------------------------------------------------------- intenciones dinámicas
    def _materias_disponibles(self, texto, n, ctx):
        e = self._eleg(ctx)
        disp = [m for m in e["materias"] if m["estado"] == "habilitada" and not m["marcador"]]
        con_nrc = [m for m in disp if m.get("secciones_en_periodo")]
        sin_nrc = [m for m in disp if not m.get("secciones_en_periodo")]
        partes = [f"Según tu progreso, tienes {len(disp)} materias disponibles; "
                  f"{len(con_nrc)} tienen NRC en este período:"]
        partes += [f"• {m['codigo']} {m['nombre']} ({m['creditos']} cr.)" for m in con_nrc[:12]]
        if len(con_nrc) > 12:
            partes.append(f"… y {len(con_nrc) - 12} más en «Clases y NRC».")
        if sin_nrc:
            partes.append(f"Sin NRC en este período: {', '.join(m['codigo'] for m in sin_nrc[:8])}.")
        return Respuesta("\n".join(partes), "motor", "materias_disponibles", self._fuentes_motor(),
                         {"disponibles": [m["codigo"] for m in disp]},
                         [{"tipo": "abrir", "ruta": "#/clases", "texto": "Ver clases y NRC"}])

    def _por_que_bloqueada(self, texto, n, ctx):
        codigos = self._materias(texto, n, ctx)
        if not codigos:
            return Respuesta("¿De qué materia hablas? Escribe su código (por ejemplo «MAT 1202») o su nombre.",
                             "motor", "por_que_bloqueada")
        e = {m["codigo"]: m for m in self._eleg(ctx)["materias"]}
        lineas = []
        for c in codigos:
            m = e[c]
            if m["estado"] == "bloqueada":
                lineas.append(f"{c} {m['nombre']} está bloqueada. {m['motivo']}.")
            elif m["estado"] == "habilitada":
                lineas.append(f"{c} {m['nombre']} no está bloqueada: cumples su requisito y puedes tomarla"
                              + ("." if m.get("secciones_en_periodo") else ", aunque no tiene NRC en este período."))
            elif m["estado"] == "aprobada":
                lineas.append(f"{c} {m['nombre']} ya consta como aprobada en tu progreso.")
            elif m["estado"] == "exonerada":
                lineas.append(f"{c} {m['nombre']} está cubierta por tu exoneración declarada.")
            else:
                lineas.append(f"No puedo verificar el requisito de {c}.")
        return Respuesta(" ".join(lineas), "motor", "por_que_bloqueada", self._fuentes_motor(),
                         {"materias": [e[c] for c in codigos]},
                         [{"tipo": "abrir", "ruta": "#/malla", "texto": "Ver malla"}])

    def _prerrequisitos(self, texto, n, ctx):
        codigos = self._materias(texto, n, ctx)
        if not codigos:
            return None  # pregunta general: responde la FAQ
        return self._por_que_bloqueada(texto, n, ctx)

    def _ingles(self, texto, n, ctx):
        e = {m["codigo"]: m for m in self._eleg(ctx)["materias"]}
        niveles = [c for c in sorted(e) if c.startswith("ESL ")]
        if not niveles:
            return None
        aprobados = [c for c in niveles if e[c]["estado"] == "aprobada"]
        exonerados = [c for c in niveles if e[c]["estado"] == "exonerada"]
        disponibles = [c for c in niveles if e[c]["estado"] == "habilitada"]
        bloqueados = [c for c in niveles if e[c]["estado"] == "bloqueada"]
        nombre = lambda c: e[c]["nombre"]  # noqa: E731
        partes = []
        if aprobados:
            partes.append(f"Según tu progreso, tienes aprobado: {', '.join(nombre(c) for c in aprobados)}.")
        if exonerados:
            partes.append(f"Exonerado por tu declaración: {', '.join(nombre(c) for c in exonerados)}.")
        if disponibles:
            partes.append(f"Puedes tomar {' o '.join(nombre(c) for c in disponibles)}.")
        if bloqueados:
            sig = bloqueados[0]
            motivo = e[sig]["motivo"]
            partes.append(f"{nombre(sig)} permanece bloqueado: {motivo[0].lower() + motivo[1:]}.")
        if not disponibles and not bloqueados:
            partes.append("Ya completaste la secuencia de inglés de tu malla.")
        fuentes = self.base.fuentes_de(self.base.entrada("ingles_nivel"))
        return Respuesta(" ".join(partes), "motor", "ingles", fuentes,
                         {"aprobados": aprobados, "exonerados": exonerados, "disponibles": disponibles,
                          "bloqueados": bloqueados})

    def _componentes(self, texto, n, ctx):
        nrcs = [x for x in self._nrcs(n) if x in {s.nrc for s in self.s.catalogo.periodos[ctx.periodo].secciones}]
        if not nrcs:
            return Respuesta("Dime el NRC de la teoría (por ejemplo «¿qué ejercicios van con el NRC 4348?») y te "
                             "muestro los componentes compatibles.", "motor", "componentes")
        r = self.s.componentes(ctx.periodo, ctx.carrera, nrcs[0], nivel=ctx.nivel, aprobadas=ctx.aprobadas,
                               ingles_exonerado=ctx.ingles_exonerado, exoneracion_posgrado=ctx.exoneracion_posgrado,
                               equivalencias=ctx.equivalencias)
        opciones = ([r["elegida"]] if r["elegida"] else []) + r["alternativas"]
        if not opciones:
            return Respuesta(f"Para el NRC {nrcs[0]} ({r['codigo']}) no hay componentes compatibles disponibles: "
                             f"{r['motivo']}.", "motor", "componentes",
                             self.base.fuentes_de(self.base.entrada("agrupado_con")),
                             {"componentes": r})
        lineas = [f"Con la teoría {nrcs[0]} de {r['codigo']} puedes tomar:"]
        for o in opciones[:6]:
            for s in o["secciones"][1:]:
                horario = "; ".join(f"{x['dia_letra']} {x['inicio']}–{x['fin']}" for x in s["reuniones"])
                lineas.append(f"• {s['componente']} NRC {s['nrc']}: {horario}, {s['disponibles']} cupos libres.")
        if r["incompatibles"]:
            lineas.append(f"No vinculados con esta teoría: {', '.join(i['nrc'] for i in r['incompatibles'][:8])}.")
        return Respuesta("\n".join(lineas), "motor", "componentes",
                         self.base.fuentes_de(self.base.entrada("agrupado_con")), {"componentes": r},
                         [{"tipo": "abrir", "ruta": "#/clases", "texto": "Elegir en Clases y NRC"}])

    def _generar(self, texto, n, ctx):
        bloqueados = sorted({DIAS[d] for d in re.findall(r"\b(?:sin|no)\b[a-z ]{0,20}?\b(lunes|martes|miercoles|"
                                                        r"jueves|viernes|sabado)\b", n)} |
                            {DIAS[d] for d in re.findall(r"\b(lunes|martes|miercoles|jueves|viernes|sabado)s? "
                                                         r"libres?\b", n)})
        pref = {k: v for k, v in ctx.preferencias.items()
                if k in ("free_day", "minimize_days", "minimize_gaps", "preferred_ranges", "avoided_ranges")
                and v not in (None, [], False)}
        r = self.s.generar_horarios(ctx.periodo, ctx.carrera, ctx.aprobadas, dias_bloqueados=bloqueados,
                                    preferencias=pref or {"minimize_days": True}, k=3,
                                    ingles_exonerado=ctx.ingles_exonerado,
                                    exoneracion_posgrado=ctx.exoneracion_posgrado, equivalencias=ctx.equivalencias,
                                    nivel=ctx.nivel)
        dias_txt = (" sin clases el " + " ni el ".join(DIAS_NOMBRE[d] for d in bloqueados)) if bloqueados else ""
        if not r["horarios"]:
            return Respuesta(f"No encontré horarios{dias_txt} con tus materias disponibles. Prueba en «Generar» "
                             "eligiendo otras materias.", "motor", "generar", [], {"generacion": r},
                             [{"tipo": "abrir", "ruta": "#/generar", "texto": "Abrir el generador"}])
        calidad = "óptimos verificados" if r["estado"] == "optimo" else "parciales"
        lineas = [f"Te propongo {len(r['horarios'])} horarios{dias_txt} ({calidad}"
                  f"{', con materias sugeridas de los semestres más bajos' if r['sugeridas'] else ''}):"]
        for h in r["horarios"]:
            lineas.append(f"#{h['posicion']} · {h['creditos']} créditos · {h['puntaje']} pts: " +
                          ", ".join(f"{m['codigo']} ({'+'.join(s['nrc'] for s in m['secciones'])})"
                                    for m in h["materias"]))
        lineas.append("No guardo nada por mi cuenta: usa «Guardar» si te gusta alguno.")
        return Respuesta("\n".join(lineas), "motor", "generar", [], {"generacion": r},
                         [{"tipo": "guardar_horario", "posicion": h["posicion"], "texto": f"Guardar #{h['posicion']}"}
                          for h in r["horarios"]]
                         + [{"tipo": "abrir", "ruta": "#/generar", "texto": "Ajustar en el generador"}])

    def _horarios_guardados(self, texto, n, ctx):
        if not ctx.horarios_guardados:
            return Respuesta("Todavía no tienes horarios guardados.", "motor", "horarios_guardados", [], None,
                             [{"tipo": "abrir", "ruta": "#/generar", "texto": "Generar uno"}])
        lineas = [f"Tienes {len(ctx.horarios_guardados)} horarios guardados:"]
        lineas += [f"• {h['nombre']} ({h['periodo']}, {len(h['nrcs'])} NRC)" for h in ctx.horarios_guardados[:5]]
        return Respuesta("\n".join(lineas), "motor", "horarios_guardados", [], None,
                         [{"tipo": "abrir", "ruta": "#/horarios", "texto": "Ver mis horarios"}])

    def _profesores(self, texto, n, ctx):
        codigos = self._materias(texto, n, ctx)
        if not codigos:
            return None
        secciones = self.s.oferta(ctx.periodo, codigos[0])["secciones"]
        if not secciones:
            return Respuesta(f"{codigos[0]} no tiene NRC en este período.", "motor", "profesores")
        por = {}
        for s in secciones:
            for d in s["docentes"] or ["Sin docente asignado"]:
                por.setdefault(d, []).append(s["nrc"])
        lineas = [f"Docentes de {codigos[0]} en este período (seudónimos en la demo):"]
        lineas += [f"• {d}: NRC {', '.join(v)}" for d, v in sorted(por.items())]
        return Respuesta("\n".join(lineas), "motor", "profesores", [], {"profesores": por},
                         [{"tipo": "abrir", "ruta": "#/clases", "texto": "Filtrar por profesor"}])


def preguntas_frecuentes(base: BaseConocimiento | None = None) -> list[dict]:
    base = base or BaseConocimiento()
    return [{"id": e["id"], "pregunta": e["pregunta"]} for e in base.entradas]


def contexto_desde_perfil(perfil: dict, aprobadas: Iterable[str], equivalencias: dict, preferencias: dict,
                          horarios: list[dict], periodo: str) -> Contexto:
    return Contexto(carrera=perfil["carrera"], periodo=periodo, aprobadas=list(aprobadas),
                    ingles_exonerado=perfil.get("ingles_exonerado", 0),
                    exoneracion_posgrado=perfil.get("exoneracion_posgrado", False),
                    equivalencias=dict(equivalencias), nivel=perfil.get("nivel"), preferencias=dict(preferencias),
                    horarios_guardados=[{"nombre": h["nombre"], "periodo": h["periodo"], "nrcs": h["nrcs"]}
                                        for h in horarios])
