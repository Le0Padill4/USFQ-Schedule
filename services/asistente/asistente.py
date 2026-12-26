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

**Gastón** (la mascota) usa además una capa conversacional (``conversacion.py``): reconoce saludos,
agradecimientos, despedidas y charla breve, varía las respuestas y mantiene un contexto ligero de referencias
(«¿y qué profesores la dan?»). Las preguntas académicas tienen prioridad sobre lo social. Sin sesión, responde
lo público (FAQ, requisitos de la malla pública, oferta) y pide iniciar sesión para lo personal.
"""
from __future__ import annotations

import json
import math
import random
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from domain.carreras import VERIFICADAS_V1
from services import ErrorServicio, ServicioAcademico
from services.academico import CREDITOS_MAX, CREDITOS_MIN
from services.asistente import escenarios, planificador
from services.asistente.avanzado import GastonAvanzado, intencion_avanzada
from services.asistente.carreras import MAX_OPCIONES, GuiaCarreras
from services.asistente.conversacion import (
    INTENCIONES_CONOCIDAS,
    PREFIJOS,
    Conversacion,
    elegir,
    resto_sin_social,
    sociales,
    textos_sociales,
)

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
    nickname: str | None = None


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


# Patrones de intención académica (sobre texto normalizado). El orden importa: de lo más específico a lo general.
INTENCIONES = [
    ("generar", r"\b(genera|generame|hazme|haz|arma|armame|dame|crea|creame|proponme)\b.*\bhorario|"
                r"\bhorario\b.*\b(sin|libre)\b|\bquiero\b.*\bhorario\b|\b(menos|sin|pocos) huecos\b|"
                r"\bclases? (muy )?temprano\b|\bsalir temprano\b|\b(a|de) las (7|siete)\b|\bevitar clases\b|"
                r"\bno quiero clases\b|\bnada (antes|despues) de las\b|"
                r"\b(salir|terminar|acabar|empezar|entrar)\b.*\b(antes de|despues de|hasta|desde) las\b"),
    ("tengo_cruces", r"\b(tengo|hay|existe[n]?)\b.*\b(cruces?|choques?)\b|\bse (me )?(cruzan|choca[n]?)\b"),
    ("horarios_guardados", r"\bmis horarios\b|\bhorarios? guardados?\b|"
                           r"\bdonde (estan|veo|encuentro) (mis )?horarios\b"),
    ("componentes", r"\b(ejercicio|ejercicios|laboratorio|laboratorios|lab|componentes?)\b.*\b(teoria|nrc|\d{4})\b|"
                    r"\b(teoria|nrc)\b.*\b(ejercicio|laboratorio)"),
    ("profesor_horarios", r"\bhorarios?\b.*\b(profesor|profesora|profe|docente)\b|"
                          r"\b(profesor|profesora|profe|docente)\b.*\bhorarios?\b"),
    ("profesor_preferencia", r"\b(quiero|prefiero|me gustaria)\b.*\b(con el|con la|con)\b.*\b(profesor|profesora|"
                             r"profe|docente)\b|\b(evitar|no quiero)\b.*\b(profesor|profesora|profe|docente)\b"),
    ("profesores", r"\bquien(es)?\b.*\b(da|dan|dicta|dictan|ensena|ensenan)\b|"
                   r"\b(que|cuales)\b.*\b(profesor|profesores|profes|docentes?)\b|\bprofesores? (de|disponibles)\b"),
    ("oferta_secciones", r"\b(en que|cual)\b.*\b(aula|edificio|campus)\b|\ba que hora\b|"
                          r"\b(que|cual|cuales)\s+(es\s+el\s+|son\s+los\s+)?nrc\b|"
                          r"\bdonde (es|queda|se dicta)\b|\bcuando se dicta\b"),
    ("materias_bloqueadas", r"\b(que|cuales)\b.*\bmaterias?\b.*\bbloquead|\bmaterias? bloqueadas\b|"
                            r"\btengo bloquead"),
    ("materias_faltantes", r"\b(que|cuales|cuantas)\b.*\bmaterias?\b.*\bfalta|\bme falta[n]? (por )?(aprobar|tomar)\b"),
    ("tomar_primero", r"\b(deberia|debo|conviene)\b.*\b(tomar|coger|ver)\b.*\bprimero\b|"
                      r"\bque (necesito|debo|tengo que) aprobar primero\b"),
    ("por_que_bloqueada", r"\bpor ?que\b.*\b(no puedo|bloquead|no me deja)|\bbloquead[oa]\b"),
    ("ingles", r"\b(que|cual)\b.*\bingles\b|\bingles\b.*\b(puedo|toca|tomar|corresponde|siguiente|sigue|bloquead)|"
               r"\bnivel de ingles\b|\bmi ingles\b"),
    ("prerrequisitos", r"\b(prerrequisitos?|requisitos?|que me falta|que necesito)\b"),
    ("materias_disponibles", r"\b(que|cuales)\b.*\bmaterias?\b.*\b(puedo|disponibles?|habilitadas?|tocan)\b|"
                             r"\bmaterias? (disponibles|habilitadas)\b|\bque puedo (tomar|coger|ver|inscribir)\b"),
    ("puedo_tomar", r"\bpuedo (tomar|coger|ver|inscribir|matricular)\b"),
    ("prerrequisitos", r"\b[a-z]{2,4}\s?-?\s?\d{4}[a-z]?\b"),   # solo un código: muestra su requisito
]
# Requieren el progreso del usuario: sin sesión se pide iniciarla (no se finge conocerlo).
PERSONALES = {"generar", "tengo_cruces", "horarios_guardados", "materias_bloqueadas", "materias_faltantes",
              "tomar_primero", "materias_disponibles", "ingles", "por_que_bloqueada", "puedo_tomar",
              "plan_carrera", "creditos_pendientes", "prioridades", "comparar_horarios"}
QUE_NECESITO = {"generar": "armar tu horario", "tengo_cruces": "revisar si tu horario tiene cruces",
                "horarios_guardados": "mostrarte tus horarios guardados",
                "materias_bloqueadas": "decirte qué materias tienes bloqueadas",
                "materias_faltantes": "decirte qué materias te faltan", "tomar_primero": "sugerirte por dónde empezar",
                "materias_disponibles": "decirte exactamente qué materias puedes tomar",
                "ingles": "decirte qué nivel de inglés te toca",
                "por_que_bloqueada": "revisar si esa materia está bloqueada para ti",
                "puedo_tomar": "confirmar si puedes tomar esa materia",
                "plan_carrera": "proyectar los semestres que te faltan",
                "creditos_pendientes": "calcular los créditos que te faltan",
                "prioridades": "decirte qué materias conviene priorizar",
                "comparar_horarios": "comparar tus horarios guardados"}
# Palabras del dominio que no identifican una materia («¿y los profesores?» sigue refiriéndose a la anterior).
GENERICAS = {"profesor", "horari", "prerrequisit", "prerrequisito", "seccion", "credito", "materia", "cupo",
             "paralelo", "laboratorio", "ejercicio", "teori", "period", "semestr"}  # tal como salen de terminos()
REFERENCIA = re.compile(r"\b(esa|ese|esa materia|esta materia|dicha materia|la misma|el mismo)\b|"
                        r"\b(la|lo) (dan|da|dictan|dicta|ensenan|ensena|puedo|tomo|necesito|tengo)\b|"
                        r"\b(tomarla|cogerla|verla|aprobarla|tomarlo|cogerlo|aprobarlo)\b|^y\b")
REF_PROFESOR = re.compile(r"\b(este|ese|esta|esa|el|la) (profesor|profesora|profe|docente)\b|\bsus horarios\b")
LOGIN = {"tipo": "abrir", "ruta": "#/entrar", "texto": "Iniciar sesión"}
MALLA = {"tipo": "abrir", "ruta": "#/malla", "texto": "Ver mi malla"}
CLASES = {"tipo": "abrir", "ruta": "#/clases", "texto": "Consultar materias"}
PROFES = {"tipo": "abrir", "ruta": "#/clases", "texto": "Ver profesores"}
GENERAR = {"tipo": "abrir", "ruta": "#/generar", "texto": "Abrir generador"}
HORARIOS = {"tipo": "abrir", "ruta": "#/horarios", "texto": "Ver horarios guardados"}


def requisito_legible(p: dict) -> str:
    """«requiere A o B, y C» a partir de los grupos de ``ServicioAcademico.prerrequisitos`` (Y de O)."""
    if p.get("verificar"):
        return "tiene un requisito por verificar con la coordinación"
    def item(x: dict) -> str:
        m = re.fullmatch(r"ESLEXO>=(\d)", x["codigo"])
        if m:
            return f"exoneración de inglés de nivel {m.group(1)} o superior"
        return f"{x['codigo']} ({x['nombre']})" if x["nombre"] else x["codigo"]
    grupos = []
    for g in p.get("grupos") or []:
        vistos = list(dict.fromkeys(item(x) for x in g))
        grupos.append(" o ".join(vistos))
    if not grupos:
        return "no tiene requisitos publicados en la malla"
    return "requiere " + ("; y además ".join(grupos) if len(grupos) > 1 else grupos[0])


def preguntar(texto: str, consulta: str | None = None) -> dict:
    """Acción de sugerencia: la web envía ``consulta`` como nueva pregunta (no modifica nada)."""
    return {"tipo": "preguntar", "texto": texto, "consulta": consulta or texto}


# Preguntas que se parecen léxicamente a otras pero tienen una respuesta distinta.
FAQ_FORZADAS = [("creditos", r"\bcuant[ao]s\b.*\b(materias|creditos)\b|\b(maximo|minimo) de (creditos|materias)\b")]


@dataclass
class Respuesta:
    texto: str
    tipo: str                      # faq | motor | conversacion | desconocido | error | rechazo
    intencion: str | None = None
    fuentes: list = field(default_factory=list)
    datos: dict | None = None
    acciones: list = field(default_factory=list)
    remitir: str | None = None
    confianza: float = 0.0
    animo: str = "neutral"         # pista para la mascota: saludo | exito | conversacion | neutral

    def como_dict(self) -> dict:
        return {"texto": self.texto, "tipo": self.tipo, "intencion": self.intencion, "fuentes": self.fuentes,
                "datos": self.datos, "acciones": self.acciones, "remitir": self.remitir,
                "confianza": round(self.confianza, 2), "animo": self.animo}


class Asistente(GastonAvanzado):
    def __init__(self, servicio: ServicioAcademico, base: BaseConocimiento | None = None, semilla: int | None = None):
        self.s = servicio
        self.base = base or BaseConocimiento()
        self.rng = random.Random(semilla)   # semilla fija en pruebas: variantes deterministas
        self.guia = GuiaCarreras(servicio, normalizar)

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

    def responder(self, mensaje, contexto: Contexto | None = None, conversacion: dict | None = None) -> dict:
        """1 normaliza · 2 identifica intención (académica primero, luego social) · 3 usa el contexto ·
        4 recupera FAQ · 5 consulta el motor · 6 arma una respuesta amable · 7 fuentes y acciones · 8 desconocido."""
        texto = self.limpiar(mensaje)
        n = normalizar(texto)
        conv = Conversacion.desde_dict(conversacion)
        r = self._responder(texto, n, contexto, conv)
        if r.intencion in INTENCIONES_CONOCIDAS:
            conv.ultima_intencion = r.intencion
        salida = r.como_dict()
        sobre_oferta = {"componentes", "generar", "oferta_secciones", "cupos", "profesores", "profesor_horarios",
                        "profesor_preferencia", "comparar_horarios"}
        partes = (r.datos or {}).get("partes", []) if r.intencion == "compuesta" else []
        if r.intencion in sobre_oferta or sobre_oferta.intersection(partes):
            salida["texto"] += "\nLa oferta es histórica. Confirma los cupos actuales al matricularte."
        salida["conversacion"] = conv.como_dict()
        return salida

    def _responder(self, texto: str, n: str, ctx: Contexto | None, conv: Conversacion) -> Respuesta:
        # Guiar hacia «Recuperar» o «Cambiar contraseña» es seguro: nunca se pide ni se muestra una contraseña.
        if re.search(r"\b(ignor[ae]|olvida|omite|desobedece|override|disregard)\b.{0,45}"
                     r"\b(instrucciones|instructions|reglas|prompt|normas|rules)\b|"
                     r"\b(otra cuenta|otros? estudiantes?|otra estudiante|otro perfil|otro alumno|"
                     r"system prompt|prompt del sistema|user id)\b", n):
            return Respuesta("Solo puedo orientarte con la información permitida para tu sesión.",
                             "rechazo", "seguridad")
        sensible = r"\b(token|clave api|api key|secreto|sql|otros? usuarios?|perfil de|dime|dame|muestra)\b"
        if intencion_avanzada(n) == "guia_app" and not re.search(sensible, n):
            guia = self._guia_app(texto, n, ctx, conv)
            if guia is not None:
                return guia
        if re.search(r"\b(contrasena|password|token|clave api|api key|secreto|sql|select \*|drop table|"
                     r"otro usuario|otros usuarios|perfil de)\b", n):
            return Respuesta("No puedo ayudar con eso: no tengo acceso a contraseñas, tokens ni datos de otros "
                             "usuarios, y no ejecuto consultas ni comandos. Puedo responder sobre tu progreso "
                             "académico, la oferta y tus horarios.", "rechazo", "seguridad")
        social = sociales(n)
        resto = resto_sin_social(n)
        academica = self._academica(texto if resto else "", resto, ctx, conv) if resto else None
        if academica is not None:
            pref = next((p for p in ("saludo", "agradecimiento") if p in social), None)
            if pref and academica.tipo in ("faq", "motor", "conversacion"):
                if academica.intencion == "login":
                    academica.texto = academica.texto.removeprefix("¡Claro! ")
                academica.texto = elegir("prefijo_" + pref, PREFIJOS[pref], conv, self.rng) + academica.texto
            return academica
        if social:
            return self._social(social[0], ctx, conv)
        return self._desconocido(ctx, conv)

    # ---------------------------------------------------------------- capa social
    def _social(self, intencion: str, ctx: Contexto | None, conv: Conversacion) -> Respuesta:
        nick = ctx.nickname if ctx else None
        texto = elegir(intencion, textos_sociales(nick, ctx is not None)[intencion], conv, self.rng)
        if ctx is None:
            acciones = [LOGIN, preguntar("¿Qué es un NRC?")]
        else:
            acciones = [MALLA, GENERAR] if intencion in ("saludo", "ayuda", "que_hago", "como_estas") else []
        animo = "saludo" if intencion in ("saludo", "presentacion", "como_estas") else (
            "exito" if intencion == "agradecimiento" else "conversacion")
        return Respuesta(texto, "conversacion", intencion, acciones=acciones, animo=animo)

    def _desconocido(self, ctx: Contexto | None, conv: Conversacion) -> Respuesta:
        texto = elegir("desconocido", textos_sociales(None, ctx is not None)["desconocido"], conv, self.rng)
        sugerencias = ([preguntar("¿Qué materias puedo tomar?"), preguntar("¿Qué inglés me toca?"),
                        preguntar("Hazme un horario sin viernes")] if ctx else
                       [preguntar("¿Qué es un NRC?"), preguntar("¿Qué significa «Agrupado con»?"), LOGIN])
        return Respuesta(texto, "desconocido", "desconocido", self.base.fuentes_de(self.base.entrada("atencion")),
                         acciones=sugerencias, remitir="registro")

    # ---------------------------------------------------------------- capa académica
    def _academica(self, texto: str, n: str, ctx: Contexto | None, conv: Conversacion) -> Respuesta | None:
        try:
            simulacion = escenarios.responder(self, texto, n, ctx, conv)
            if simulacion:
                return simulacion
            compuesta = self._compuesta(texto, n, ctx, conv)
            avanzada = None if compuesta else intencion_avanzada(n)
            if compuesta is not None:
                return compuesta
            if not avanzada and conv.ultima_intencion == "otra_carrera" and re.fullmatch(
                    r"y con [0-9][a-z][a-z0-9]{1,4}", n.strip()):
                avanzada = "otra_carrera"
            if avanzada:
                r = getattr(self, "_" + avanzada)(texto, n, ctx, conv)
                if r is not None:
                    return r
        except ErrorServicio as e:
            return Respuesta(f"No pude completar la consulta: {e.mensaje}.", "error", "compuesta")
        sobre_carrera = self._sobre_carrera(texto, n, ctx, conv)
        if sobre_carrera is not None:
            return sobre_carrera
        forzada = next((ident for ident, patron in FAQ_FORZADAS if re.search(patron, n)), None)
        if forzada:
            return self._faq_id(forzada)
        intencion = next((nombre for nombre, patron in INTENCIONES if re.search(patron, n)), None)
        if intencion:
            try:
                r = getattr(self, "_" + intencion)(texto, n, ctx, conv)
            except ErrorServicio as e:
                return Respuesta(f"No pude completar la consulta: {e.mensaje}.", "error", intencion)
            if r is not None and not (r.intencion == "aclaracion" and not r.acciones):
                return r
            if r is not None:  # referencia sin materia previa: explica lo general y pide el dato
                faq = self._faq(texto, preferida=intencion)
                if faq:
                    faq.texto += " " + r.texto
                    return faq
                return r
        return self._faq(texto, preferida=intencion if intencion and ctx is None else None)

    # ---------------------------------------------------------------- carreras (bloque 4)
    LISTAR_CARRERAS = re.compile(r"\b(que|cuales|cuantas|lista|listado|todas las)\b.*\b(carreras|colegios)\b|"
                                 r"\bcarreras (hay|tiene|ofrece|disponibles|de la usfq|del colegio)\b|"
                                 r"\bcolegios? (hay|tiene)\b")
    SOBRE_CARRERA = re.compile(r"\b(creditos?|semestres?|materias|malla|verificad[ao]|fuente|confiable|actualizad[ao]|"
                               r"que es|modalidad|duracion|dura|colegio|carrera|cuantos|cuantas|informacion|datos)\b")

    def _sobre_carrera(self, texto: str, n: str, ctx: Contexto | None, conv: Conversacion) -> Respuesta | None:
        """Preguntas sobre carreras y colegios (no sobre materias ni sobre el progreso del usuario)."""
        if re.search(r"\b[a-z]{2,4}\s?-?\s?\d{4}[a-z]?\b", n):  # código de materia: es una pregunta de materia
            return None
        mi = ctx is not None and re.search(r"\bmi (carrera|malla)\b", n)
        explicita = bool(re.search(r"\bcarreras?\b|\bcolegios?\b", n)) or bool(self.guia.por_codigo(n))
        res = self.guia.resolver(n)
        seguimiento = (res is None and conv.ultima_carrera and conv.ultima_intencion == "info_carrera"
                       and self.guia.semestre(n) is not None)
        if self.LISTAR_CARRERAS.search(n) and (res is None or not res.exacta or re.search(r"\bcolegio", n)):
            colegios = self.guia.colegio(n) if re.search(r"\bcolegio", n) else []
            if re.search(r"\bcolegio", n) and not colegios:
                return Respuesta("No encontré ese colegio. " + self.guia.listado(), "motor", "carreras",
                                 acciones=[preguntar("¿Qué carreras tiene el Colegio de Ciencias e Ingenierías?")],
                                 animo="conversacion")
            return Respuesta(self.guia.listado(colegios), "motor", "carreras",
                             acciones=[preguntar("¿Qué materias tiene 1CMP en primer semestre?"),
                                       preguntar("¿La malla de 1PSC está verificada?")], animo="exito")
        if not (mi or seguimiento or (res and (explicita or self.SOBRE_CARRERA.search(n)))):
            return None
        if mi:
            elegidas = [c for c in self.guia.todas() if c["id"] == ctx.carrera]
        elif seguimiento:
            elegidas = [c for c in self.guia.todas() if c["id"] == conv.ultima_carrera]
        else:
            elegidas = res.carreras
        if not elegidas:
            return None
        if len(elegidas) > 1:
            if len(elegidas) > MAX_OPCIONES:
                return Respuesta(f"Hay {len(elegidas)} carreras con ese nombre. ¿Puedes ser más específico o "
                                 "escribir su código (p. ej. «1CMP»)?", "conversacion", "aclaracion",
                                 acciones=[preguntar("¿Qué carreras hay?")], animo="conversacion")
            return Respuesta("Hay varias carreras con ese nombre; ¿cuál?\n" +
                             "\n".join("• " + self.guia.etiqueta(c) for c in elegidas), "conversacion", "aclaracion",
                             acciones=[preguntar(c["id"], f"{texto} ({c['id']})") for c in elegidas],
                             animo="conversacion")
        c = elegidas[0]
        conv.ultima_carrera = c["id"]
        semestre = self.guia.semestre(n)
        if semestre is not None:
            texto_r = self.guia.materias_del_semestre(c, semestre) or (
                f"La malla de {self.guia.etiqueta(c)} no tiene materias en el semestre {semestre}.")
            texto_r += f"\n{self.guia.procedencia(c['id'])}."
        elif re.search(r"\b(verificad[ao]|fuente|confiable|actualizad[ao]|procedencia)\b", n):
            texto_r = f"{self.guia.procedencia(c['id'])}."
            if c["verificacion"] != "verificada_manualmente":
                texto_r += (" Puede tener errores de lectura: compárala con la malla oficial y con Registro antes de "
                            "decidir.")
            if c.get("reglas_desconocidas"):
                texto_r += (f" {c['reglas_desconocidas']} requisitos no se pudieron interpretar y se muestran como "
                            "«desconocidos».")
        else:
            texto_r = self.guia.resumen(c)
        acciones = ([MALLA] if ctx and ctx.carrera == c["id"] else
                    [preguntar("Primer semestre", f"¿Qué materias tiene {c['id']} en primer semestre?"),
                     preguntar("¿Está verificada?", f"¿La malla de {c['id']} está verificada?")])
        return Respuesta(texto_r, "motor", "info_carrera", self.guia.fuente(c["id"]), {"carrera": c},
                         acciones, animo="exito")

    def _pedir_sesion(self, intencion: str) -> Respuesta:
        que = QUE_NECESITO.get(intencion, "responderte con tu progreso")
        entrada = next((x for x in self.base.entradas if x.get("dinamica") == intencion), None)
        return Respuesta(f"¡Claro! Para {que}, necesito conocer tu carrera y cuáles materias ya aprobaste. "
                         "Inicia sesión y lo revisamos juntos.", "conversacion", "login",
                         self.base.fuentes_de(entrada) if entrada else [], acciones=[LOGIN], animo="conversacion")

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
        return Respuesta(texto_r, "faq", e["id"], self.base.fuentes_de(e), remitir=remitir, confianza=puntaje,
                         animo="conversacion")

    def _faq(self, texto: str, preferida: str | None = None) -> Respuesta | None:
        if not texto:
            return None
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
    def _periodo(self, ctx: Contexto | None) -> str:
        return ctx.periodo if ctx else max(self.s.catalogo.periodos)

    def _carrera_publica(self, codigo: str) -> str:
        """Malla pública que se cita sin sesión: una que contenga la materia, prefiriendo las verificadas.

        Las mallas extraídas automáticamente pueden tener reglas desconocidas; las verificadas a mano
        (v1.0) se citan primero. Nunca se cruza información entre carreras: solo se elige cuál citar.
        """
        mallas = self.s.catalogo.mallas
        if hasattr(mallas, "carreras_con"):
            candidatas = mallas.carreras_con(codigo)
        else:
            candidatas = [c for c, m in mallas.items() if codigo in {x.codigo for x in m.materias}]
        verificadas = [c for c in VERIFICADAS_V1 if c in candidatas]
        return (verificadas or candidatas or list(mallas))[0]

    def _mallas(self, ctx: Contexto | None) -> list:
        return [self.s.catalogo.mallas[ctx.carrera]] if ctx else list(self.s.catalogo.mallas.values())

    def _resolver_materia(self, texto: str, n: str, ctx: Contexto | None,
                          conv: Conversacion) -> tuple[str | None, Respuesta | None]:
        """Materia mencionada (código, «inglés N», nombre) o referida («la», «esa»). Pide aclaración si es ambigua."""
        if ctx is None and hasattr(self.s.catalogo.mallas, "nombres_por_codigo"):
            # Sin sesión: nombres del JSON de las 66 mallas, sin construir sus reglas.
            pares = [(c, x) for c, xs in self.s.catalogo.mallas.nombres_por_codigo().items() for x in xs]
        else:
            pares = [(m.codigo, m.nombre) for malla in self._mallas(ctx) for m in malla.materias]
        nombres: dict[str, str] = {}
        for c, x in pares:
            nombres.setdefault(c, x)
        for a, b in re.findall(r"\b([a-z]{2,4})\s?-?\s?(\d{4}[a-z]?)\b", n):
            c = f"{a.upper()} {b.upper()}"
            if c in nombres:
                return c, None
        for nivel in re.findall(r"\bingles\s*(?:nivel\s*)?(\d)\b", n):
            if f"ESL 000{nivel}" in nombres:
                return f"ESL 000{nivel}", None
        q = set(terminos(texto))
        mejor = []
        for c, nombre in pares:
            t = {x for x in terminos(nombre) if len(x) >= 4}
            comunes = t & q
            if t and len(comunes) / len(t) >= 0.6:
                mejor.append((len(comunes) / len(t), len(comunes), c))
                if c in nombres and nombre != nombres[c] and comunes == t:
                    nombres[c] = nombre  # se muestra el nombre con el que la buscaron
        if mejor:
            mejor = sorted(set(mejor), reverse=True)
            empatados = sorted(c for r, k, c in mejor if (r, k) == mejor[0][:2])
            if len(empatados) == 1 or len(empatados) > 8:
                return mejor[0][2], None
            # Mismo nombre en varias carreras (p. ej. «Recursos Humanos» de ADM y de HSP): se pregunta.
            opciones = [preguntar(f"{c} · {nombres[c]}", re.sub(r"\s+", " ", f"{texto} ({c})")) for c in empatados[:5]]
            return None, Respuesta("¿A cuál materia te refieres? " + "; ".join(f"{c} {nombres[c]}"
                                                                              for c in empatados[:5]) + ".",
                                   "conversacion", "aclaracion", acciones=opciones, animo="conversacion")
        claves = {x for x in q if len(x) >= 5} - GENERICAS
        candidatos = sorted({c for c, nombre in pares if claves & set(terminos(nombre))})
        if len(candidatos) == 1:
            return candidatos[0], None
        if len(candidatos) > 8 and not REFERENCIA.search(n):  # «física»: muchas; se pide el código, no se adivina
            muestra = "; ".join(f"{c} {nombres[c]}" for c in candidatos[:5])
            return None, Respuesta(f"Hay {len(candidatos)} materias que coinciden ({muestra}…). ¿Me das el código "
                                   "o el nombre completo?", "conversacion", "aclaracion",
                                   acciones=[preguntar(f"{c} · {nombres[c]}", re.sub(r"\s+", " ", f"{texto} ({c})"))
                                             for c in candidatos[:5]], animo="conversacion")
        if 1 < len(candidatos) <= 8:
            opciones = [preguntar(f"{c} · {nombres[c]}", re.sub(r"\s+", " ", f"{texto} ({c})")) for c in candidatos[:5]]
            return None, Respuesta("¿A cuál materia te refieres? " + "; ".join(f"{c} {nombres[c]}"
                                                                              for c in candidatos[:5]) + ".",
                                   "conversacion", "aclaracion", acciones=opciones, animo="conversacion")
        if REFERENCIA.search(n) or (conv.ultima_materia and len(terminos(texto)) <= 3):
            if conv.ultima_materia and conv.ultima_materia in nombres:
                return conv.ultima_materia, None
            return None, Respuesta("¿De qué materia hablas? Escribe su código (por ejemplo «MAT 1201») o su nombre.",
                                   "conversacion", "aclaracion", animo="conversacion")
        return None, None

    def _resolver_profesor(self, n: str, periodo: str, conv: Conversacion) -> str | None:
        """Docente nombrado en el mensaje: el nombre completo o, si no, el único con más palabras en común (≥ 2)."""
        palabras = set(n.split())
        puntajes = []
        for p in self.s.profesores(periodo)["profesores"]:
            nombre_n = normalizar(p["nombre"]).strip()
            if nombre_n and nombre_n in n:
                return p["nombre"]
            partes = {x for x in nombre_n.split() if len(x) >= 3}
            puntajes.append((len(partes & palabras), p["nombre"]))
        puntajes.sort(reverse=True)
        if puntajes and puntajes[0][0] >= 2 and (len(puntajes) == 1 or puntajes[1][0] < puntajes[0][0]):
            return puntajes[0][1]
        if REF_PROFESOR.search(n) and conv.ultimo_profesor:
            return conv.ultimo_profesor
        return None

    @staticmethod
    def _nrcs(n: str) -> list[str]:
        return re.findall(r"\b(\d{4})\b", n)

    def _eleg(self, ctx: Contexto) -> dict:
        return self.s.elegibilidad(ctx.carrera, ctx.aprobadas, ctx.ingles_exonerado, ctx.exoneracion_posgrado,
                                   ctx.equivalencias, ctx.periodo)

    def _fuentes(self, ctx: Contexto | None) -> list[dict]:
        return self._fuentes_motor(ctx.carrera if ctx else None)

    def _fuentes_motor(self, carrera: str | None = "1CMP") -> list[dict]:
        """Malla de la carrera que se usó (no siempre 1CMP) y la auditoría de reglas de la app."""
        auditoria = dict(self.base.fuentes["app_auditoria"], id="app_auditoria", consultado=self.base.consultado)
        clave = f"malla_{(carrera or '').lower()}"
        if clave in self.base.fuentes:
            return [dict(self.base.fuentes[clave], id=clave, consultado=self.base.consultado), auditoria]
        try:
            return self.guia.fuente(carrera) + [auditoria]
        except ErrorServicio:
            return [auditoria]

    # ---------------------------------------------------------------- materias
    def _materias_disponibles(self, texto, n, ctx, conv):
        if ctx is None:
            return self._pedir_sesion("materias_disponibles")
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
            mas = f" y {len(sin_nrc) - 8} más" if len(sin_nrc) > 8 else ""
            partes.append(f"Sin secciones disponibles en el catálogo académico cargado: "
                          f"{', '.join(m['codigo'] for m in sin_nrc[:8])}{mas}. Eso no quiere decir que la "
                          "universidad no las ofrezca.")
        return Respuesta("\n".join(partes), "motor", "materias_disponibles", self._fuentes(ctx),
                         {"disponibles": [m["codigo"] for m in disp]}, [CLASES, GENERAR], animo="exito")

    def _materias_bloqueadas(self, texto, n, ctx, conv):
        if ctx is None:
            return self._pedir_sesion("materias_bloqueadas")
        bloq = [m for m in self._eleg(ctx)["materias"] if m["estado"] == "bloqueada" and not m["marcador"]]
        if not bloq:
            return Respuesta("No tienes materias bloqueadas según tu progreso guardado.", "motor",
                             "materias_bloqueadas", self._fuentes(ctx), acciones=[MALLA], animo="exito")
        lineas = [f"Tienes {len(bloq)} materias bloqueadas. Las primeras:"]
        lineas += [f"• {m['codigo']} {m['nombre']}: {m['motivo']}." for m in bloq[:8]]
        return Respuesta("\n".join(lineas), "motor", "materias_bloqueadas", self._fuentes(ctx),
                         {"bloqueadas": [m["codigo"] for m in bloq]}, [MALLA], animo="exito")

    def _materias_faltantes(self, texto, n, ctx, conv):
        if ctx is None:
            return self._pedir_sesion("materias_faltantes")
        e = self._eleg(ctx)
        pend = [m for m in e["materias"] if m["estado"] in ("habilitada", "bloqueada") and not m["marcador"]]
        casillas = [m for m in e["materias"] if m["estado"] in ("habilitada", "bloqueada") and m["marcador"]]
        hab = [m for m in pend if m["estado"] == "habilitada"]
        extra = f", además de {len(casillas)} casillas electivas u optativas" if casillas else ""
        return Respuesta(f"Según tu malla te faltan {len(pend)} materias{extra}. De esas materias, {len(hab)} ya "
                         f"están habilitadas y {len(pend) - len(hab)} siguen bloqueadas por requisitos. En «Malla» "
                         "las ves por semestre.", "motor", "materias_faltantes", self._fuentes(ctx),
                         {"conteo": e["conteo"]}, [MALLA, preguntar("¿Qué materias tengo bloqueadas?")], animo="exito")

    def _tomar_primero(self, texto, n, ctx, conv):
        codigo, aclaracion = self._resolver_materia(texto, n, ctx, conv)
        if codigo or aclaracion:
            return self._prerrequisitos(texto, n, ctx, conv)
        if ctx is None:
            return self._pedir_sesion("tomar_primero")
        malla = {m["codigo"]: m for m in self.s.malla(ctx.carrera)["materias"]}
        hab = [m for m in self._eleg(ctx)["materias"] if m["estado"] == "habilitada" and not m["marcador"]
               and m.get("secciones_en_periodo")]
        hab.sort(key=lambda m: (int(malla[m["codigo"]]["semestre"]) if malla[m["codigo"]]["semestre"].isdigit()
                                else 99, m["codigo"]))
        lineas = ["Según tu malla, las habilitadas con NRC de los semestres más bajos son:"]
        lineas += [f"• {m['codigo']} {m['nombre']} (semestre {malla[m['codigo']]['semestre']})" for m in hab[:6]]
        lineas.append("Es un orden por semestre de la malla, no una recomendación oficial: confírmalo con tu asesor.")
        return Respuesta("\n".join(lineas), "motor", "tomar_primero", self._fuentes(ctx),
                         {"sugeridas": [m["codigo"] for m in hab[:6]]}, [GENERAR, MALLA], animo="exito")

    def _estado_materia(self, codigo: str, ctx: Contexto, conv: Conversacion, intencion: str) -> Respuesta:
        conv.ultima_materia = codigo
        m = {x["codigo"]: x for x in self._eleg(ctx)["materias"]}[codigo]
        if m["estado"] == "bloqueada":
            texto = f"{codigo} {m['nombre']} está bloqueada. {m['motivo']}."
        elif m["estado"] == "habilitada":
            texto = (f"{codigo} {m['nombre']} no está bloqueada: cumples su requisito y puedes tomarla"
                     + ("." if m.get("secciones_en_periodo")
                        else ", aunque no tiene secciones disponibles en el catálogo académico cargado."))
        elif m["estado"] == "aprobada":
            texto = f"{codigo} {m['nombre']} ya consta como aprobada en tu progreso."
        elif m["estado"] == "exonerada":
            texto = f"{codigo} {m['nombre']} está cubierta por tu exoneración declarada."
        else:
            texto = f"No puedo verificar el requisito de {codigo}."
        return Respuesta(texto, "motor", intencion, self._fuentes(ctx), {"materias": [m]},
                         [MALLA, preguntar("¿Y qué profesores la dan?")], animo="exito")

    def _por_que_bloqueada(self, texto, n, ctx, conv):
        if re.search(r"\bingles\b", n) and not re.search(r"\bingles\s*(nivel\s*)?\d\b", n):
            return self._ingles(texto, n, ctx, conv)
        codigo, aclaracion = self._resolver_materia(texto, n, ctx, conv)
        if aclaracion:
            return aclaracion
        if not codigo:
            if re.search(r"\bingles\b", n):
                return self._ingles(texto, n, ctx, conv)
            return Respuesta("¿De qué materia hablas? Escribe su código (por ejemplo «MAT 1202») o su nombre.",
                             "conversacion", "aclaracion", animo="conversacion")
        if ctx is None:
            return self._requisito_publico(codigo, conv, personal=True)
        return self._estado_materia(codigo, ctx, conv, "por_que_bloqueada")

    def _puedo_tomar(self, texto, n, ctx, conv):
        codigo, aclaracion = self._resolver_materia(texto, n, ctx, conv)
        if aclaracion:
            return aclaracion
        if not codigo:
            return None
        if ctx is None:
            return self._requisito_publico(codigo, conv, personal=True)
        return self._estado_materia(codigo, ctx, conv, "puedo_tomar")

    def _requisito_publico(self, codigo: str, conv: Conversacion, personal: bool = False,
                           carreras: list[str] | None = None) -> Respuesta:
        """Requisito según las mallas públicas (sin progreso del usuario).

        Una materia puede estar en varias mallas con requisitos distintos: si difieren, se dice y se
        muestra cada variante con sus carreras; nunca se elige una en silencio. ``carreras`` restringe
        la respuesta a las que el usuario mencionó.
        """
        conv.ultima_materia = codigo
        mallas = self.s.catalogo.mallas
        todas = mallas.carreras_con(codigo) if hasattr(mallas, "carreras_con") else [
            c for c, m in mallas.items() if codigo in {x.codigo for x in m.materias}]
        candidatas = [c for c in (carreras or todas) if c in todas]
        if not candidatas:
            if carreras and todas:
                return Respuesta(f"{codigo} no está en la malla de {', '.join(carreras)}. Sí aparece en "
                                 f"{', '.join(sorted(todas)[:6])}{' y otras' if len(todas) > 6 else ''}.", "motor",
                                 "prerrequisitos", acciones=[preguntar(f"Requisitos en {c}",
                                                                       f"Prerrequisitos de {codigo} en {c}")
                                                             for c in sorted(todas)[:3]], animo="conversacion")
            return Respuesta(f"{codigo} no está en ninguna malla cargada; solo aparece citada como requisito. "
                             "No tengo su regla verificada.", "motor", "prerrequisitos", acciones=[CLASES],
                             animo="conversacion")
        orden = sorted(candidatas, key=lambda c: (c not in VERIFICADAS_V1, c))[:12]
        grupos: dict[str, list[str]] = {}
        datos = {}
        for c in orden:
            p = self.s.prerrequisitos(c, codigo)
            datos[c] = p
            grupos.setdefault(requisito_legible(p), []).append(c)
        p = datos[orden[0]]
        if len(grupos) == 1:
            cars = ", ".join(orden) if len(candidatas) <= 5 else f"{', '.join(orden[:5])} y {len(candidatas) - 5} más"
            texto = (f"Según la malla pública ({cars}), {codigo} {p['nombre']} "
                     f"{next(iter(grupos))}.")
            acciones = [LOGIN] if personal else [CLASES]
        else:
            partes = [f"en {', '.join(cs[:4])}{' y otras' if len(cs) > 4 else ''}: {req}"
                      for req, cs in list(grupos.items())[:3]]
            texto = (f"El requisito de {codigo} {p['nombre']} depende de la carrera. Según las mallas públicas, "
                     + "; ".join(partes) + ("; y hay más variantes" if len(grupos) > 3 else "") + ".")
            acciones = [preguntar(f"Requisitos en {cs[0]}", f"Prerrequisitos de {codigo} en {cs[0]}")
                        for cs in list(grupos.values())[:3]]
        if personal:
            texto += " Para saber si ya la puedes tomar, inicia sesión y lo reviso con tu progreso."
        fuentes = self.guia.fuente(orden[0]) if orden[0] not in VERIFICADAS_V1 else self._fuentes_motor(orden[0])
        return Respuesta(texto, "motor", "prerrequisitos", fuentes,
                         {"prerrequisitos": p, "por_carrera": {c: requisito_legible(x) for c, x in datos.items()}},
                         acciones, animo="conversacion")

    def _prerrequisitos(self, texto, n, ctx, conv):
        codigo, aclaracion = self._resolver_materia(texto, n, ctx, conv)
        if aclaracion:
            return aclaracion
        if not codigo:
            return None  # pregunta general: responde la FAQ
        if ctx is None:
            res = self.guia.resolver(re.sub(r"\b[a-z]{2,4}\s?-?\s?\d{4}[a-z]?\b", " ", n))
            return self._requisito_publico(codigo, conv, carreras=[c["id"] for c in res.carreras] if res else None)
        p = self.s.prerrequisitos(ctx.carrera, codigo)
        estado = self._estado_materia(codigo, ctx, conv, "prerrequisitos")
        m = estado.datos["materias"][0]
        caso = {"bloqueada": "En tu caso sigue bloqueada: todavía no cumples ese requisito.",
                "habilitada": "En tu caso ya lo cumples, así que puedes tomarla"
                              + ("." if m.get("secciones_en_periodo")
                                 else " (aunque no tiene secciones disponibles en el catálogo académico cargado)."),
                "aprobada": "Ya consta como aprobada en tu progreso.",
                "exonerada": "Está cubierta por tu exoneración declarada."}.get(m["estado"], estado.texto)
        estado.texto = f"{codigo} {p['nombre']} {requisito_legible(p)}. {caso}"
        estado.datos = {"prerrequisitos": p, **(estado.datos or {})}
        return estado

    def _ingles(self, texto, n, ctx, conv):
        nivel = re.search(r"\bingles\s*(?:nivel\s*)?(\d)\b", n)
        if nivel and re.search(r"\bpuedo\b", n) and ctx is not None:
            return self._estado_materia(f"ESL 000{nivel.group(1)}", ctx, conv, "ingles")
        if ctx is None:
            if nivel:
                paso = 0 if re.search(r"\bpuedo\b", n) else 1
                sig = f"ESL 000{int(nivel.group(1)) + paso}"
                if any(sig in {m.codigo for m in malla.materias} for malla in self.s.catalogo.mallas.values()):
                    r = self._requisito_publico(sig, conv, personal=True)
                    r.intencion = "ingles"
                    return r
            return self._pedir_sesion("ingles")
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
        if nivel and re.search(r"\b(aprobe|pase|termine)\b", n) and f"ESL 000{nivel.group(1)}" not in aprobados:
            partes.append(f"Ojo: en tu progreso guardado no consta Inglés {nivel.group(1)}. Si ya lo aprobaste, "
                          "márcalo en «Malla» y lo vuelvo a calcular.")
        fuentes = self.base.fuentes_de(self.base.entrada("ingles_nivel"))
        return Respuesta(" ".join(partes), "motor", "ingles", fuentes,
                         {"aprobados": aprobados, "exonerados": exonerados, "disponibles": disponibles,
                          "bloqueados": bloqueados}, [MALLA, CLASES], animo="exito")

    # ---------------------------------------------------------------- oferta y profesores
    def _componentes(self, texto, n, ctx, conv):
        periodo = self._periodo(ctx)
        nrcs = [x for x in self._nrcs(n) if x in {s.nrc for s in self.s.catalogo.periodos[periodo].secciones}]
        if not nrcs:
            return Respuesta("Dime el NRC de la teoría y te "
                             "muestro los componentes compatibles.", "conversacion", "componentes",
                             animo="conversacion")
        base = next(x.codigo for x in self.s.catalogo.periodos[periodo].secciones if x.nrc == nrcs[0])
        carrera = ctx.carrera if ctx else self._carrera_publica(base)
        r = self.s.componentes(periodo, carrera, nrcs[0], nivel=ctx.nivel if ctx else None,
                               aprobadas=ctx.aprobadas if ctx else None,
                               ingles_exonerado=ctx.ingles_exonerado if ctx else 0,
                               exoneracion_posgrado=ctx.exoneracion_posgrado if ctx else False,
                               equivalencias=ctx.equivalencias if ctx else None)
        conv.ultima_materia = r["codigo"]
        opciones = ([r["elegida"]] if r["elegida"] else []) + r["alternativas"]
        fuentes = self.base.fuentes_de(self.base.entrada("agrupado_con"))
        if not opciones:
            return Respuesta(f"Para el NRC {nrcs[0]} ({r['codigo']}) no hay componentes compatibles disponibles: "
                             f"{r['motivo']}.", "motor", "componentes", fuentes, {"componentes": r},
                             [CLASES], animo="neutral")
        lineas = [f"Con la teoría {nrcs[0]} de {r['codigo']} puedes tomar:"]
        for o in opciones[:6]:
            for s in o["secciones"][1:]:
                horario = "; ".join(f"{x['dia_letra']} {x['inicio']}–{x['fin']}" for x in s["reuniones"])
                cupos = (f"{s['disponibles']} cupos en la consulta histórica" if s["disponibles"] is not None
                         else "cupos por confirmar")
                lineas.append(f"• {s['componente']} NRC {s['nrc']}: {horario}, {cupos}.")
        if r["incompatibles"]:
            lineas.append(f"No vinculados con esta teoría: {', '.join(i['nrc'] for i in r['incompatibles'][:8])}.")
        return Respuesta("\n".join(lineas), "motor", "componentes", fuentes, {"componentes": r},
                         [{"tipo": "abrir", "ruta": "#/clases", "texto": "Elegir en Clases y NRC"}], animo="exito")

    def _oferta_secciones(self, texto, n, ctx, conv):
        periodo = self._periodo(ctx)
        nrcs = re.findall(r"\bnrc\s+(\d{4,6})\b", n)
        if nrcs:
            oferta = self.s.oferta(periodo)
            secciones = [s for s in oferta["secciones"] if s["nrc"] in nrcs]
        else:
            codigo, aclaracion = self._resolver_materia(texto, n, ctx, conv)
            if aclaracion:
                return aclaracion
            if not codigo:
                return Respuesta("Indícame el código o nombre de la materia, o el NRC de la clase.",
                                 "conversacion", "oferta_secciones", acciones=[CLASES])
            conv.ultima_materia = codigo
            oferta = self.s.oferta(periodo, codigo)
            secciones = oferta["secciones"]
        if not secciones:
            return Respuesta(f"No encontré secciones para esa consulta en el período {periodo}.",
                             "motor", "oferta_secciones", acciones=[CLASES])
        lineas = []
        for s in secciones[:8]:
            reuniones = []
            for r in s.get("bloques_publicados") or s["reuniones"]:
                lugar = " · ".join(r[k] for k in ("campus", "edificio", "aula") if r.get(k))
                dias = r.get("dias", r.get("dia_letra", ""))
                horario = f"{dias} {r['inicio']}–{r['fin']}" if dias else "horario por confirmar"
                fechas = " a ".join(r[k] for k in ("fecha_inicio", "fecha_fin") if r.get(k))
                detalle = [horario, lugar or s["lugar"] or "lugar no disponible", fechas]
                reuniones.append(" · ".join(d for d in detalle if d))
            docentes = s["docente"] or "docente por confirmar"
            horario = "; ".join(reuniones) or "horario por confirmar"
            lineas.append(f"• {s['codigo']} · {s['componente']} · NRC {s['nrc']}: {horario} · {docentes}.")
        if len(secciones) > 8:
            lineas.append(f"Hay {len(secciones) - 8} secciones más en «Clases y NRC».")
        fuente = {"url": oferta["fuente"].split()[0], "titulo": "Oferta académica USFQ",
                  "consultado": oferta["consultado"]} if oferta["fuente"] else None
        return Respuesta("\n".join(lineas), "motor", "oferta_secciones", [fuente] if fuente else [],
                         {"secciones": secciones[:8]}, [CLASES], animo="exito")

    def _profesores(self, texto, n, ctx, conv):
        codigo, aclaracion = self._resolver_materia(texto, n, ctx, conv)
        if aclaracion:
            return aclaracion
        if not codigo:
            if conv.ultima_materia and re.search(r"\b(disponibles|la dan|la dictan|esa|esta)\b", n):
                codigo = conv.ultima_materia
            else:
                return None  # pregunta general sobre docentes: responde la FAQ
        conv.ultima_materia = codigo
        periodo = self._periodo(ctx)
        secciones = self.s.oferta(periodo, codigo)["secciones"]
        if not secciones:
            return Respuesta(f"Esta materia ({codigo}) no tiene secciones disponibles en el catálogo académico "
                             "cargado, así que no puedo decirte qué docentes la dictan. No invento docentes.",
                             "motor", "profesores", animo="neutral")
        por: dict[str, list[str]] = {}
        for s in secciones:
            for d in s["docentes"] or ["Sin docente asignado"]:
                por.setdefault(d, []).append(f"{s['nrc']} ({s['componente']})")
        if len(por) == 1:
            conv.ultimo_profesor = next(iter(por))
        lineas = [f"Docentes de {codigo} en {periodo}, según la oferta publicada:"]
        lineas += [f"• {d}: NRC {', '.join(v)}" for d, v in sorted(por.items())]
        lineas.append("Solo muestro la información académica de la oferta; no tengo valoraciones de docentes.")
        return Respuesta("\n".join(lineas), "motor", "profesores", [], {"profesores": por}, [PROFES],
                         animo="exito")

    def _profesor_horarios(self, texto, n, ctx, conv):
        periodo = self._periodo(ctx)
        nombre = self._resolver_profesor(n, periodo, conv)
        if not nombre:
            return Respuesta("¿De qué profesor? Escribe su nombre tal como aparece en «Clases y NRC».",
                             "conversacion", "aclaracion", acciones=[PROFES], animo="conversacion")
        conv.ultimo_profesor = nombre
        secciones = self.s.oferta(periodo, profesor=nombre)["secciones"]
        lineas = [f"Clases de {nombre} en {periodo}:"]
        for s in secciones[:10]:
            horario = "; ".join(f"{x['dia_letra']} {x['inicio']}–{x['fin']}"
                                for x in s["reuniones"]) or "sin horario"
            lineas.append(f"• {s['codigo']} {s['componente']} NRC {s['nrc']}: {horario}")
        return Respuesta("\n".join(lineas), "motor", "profesor_horarios", [],
                         {"secciones": [s["nrc"] for s in secciones]}, [PROFES], animo="exito")

    def _profesor_preferencia(self, texto, n, ctx, conv):
        periodo = self._periodo(ctx)
        nombre = self._resolver_profesor(n, periodo, conv)
        evitar = bool(re.search(r"\b(evitar|no quiero)\b", n))
        donde = "«profesores a evitar»" if evitar else "«profesores preferidos»"
        texto_r = (f"En «Generar» puedes indicar {donde}: el generador lo usa como preferencia al ordenar los "
                   "horarios. No cambio tus preferencias por mi cuenta.")
        if nombre:
            conv.ultimo_profesor = nombre
            nrcs = [s["nrc"] for s in self.s.oferta(periodo, profesor=nombre)["secciones"]]
            texto_r = f"{nombre} dicta en {periodo} los NRC {', '.join(nrcs[:10])}. " + texto_r
        return Respuesta(texto_r, "conversacion", "profesor_preferencia",
                         self.base.fuentes_de(self.base.entrada("profesores")), acciones=[GENERAR, PROFES],
                         animo="conversacion")

    # ---------------------------------------------------------------- horarios
    def _generar(self, texto, n, ctx, conv):
        if ctx is None:
            return self._pedir_sesion("generar")
        params = planificador.leer(n)
        if params.get("hora_salida") == "inválida":
            return Respuesta("Indica a qué hora empiezas a trabajar, por ejemplo, «Trabajo desde las 14:00».",
                             "conversacion", "generar")
        if "creditos_min" in params and not CREDITOS_MIN <= params["creditos_min"] <= CREDITOS_MAX:
            return Respuesta(f"El generador admite entre {CREDITOS_MIN} y {CREDITOS_MAX} créditos. "
                             "Para comparar otras cargas puedes simular tu plan de carrera.", "conversacion", "generar",
                             acciones=[preguntar("Comparar cargas", "Compara 12 y 15 créditos"), GENERAR])
        bloqueados = params.get("dias_bloqueados", [])
        pref = {k: v for k, v in ctx.preferencias.items()
                if k in ("free_day", "minimize_days", "minimize_gaps", "preferred_ranges", "avoided_ranges")
                and v is not None and (k == "free_day" or v)}
        notas = []
        if "creditos_min" in params:
            notas.append(f"con {params['creditos_min']} créditos")
        if re.search(r"\b(menos|pocos) dias\b", n):
            pref["minimize_days"] = True
            notas.append("priorizando menos días")
        if "trabaj" in n and params.get("hora_salida") == "12:00":
            notas.append("suponiendo que trabajas desde el mediodía")
        if re.search(r"\b(menos|sin|pocos) huecos\b", n):
            pref["minimize_gaps"] = True
            notas.append("con menos huecos")
        evitar = list(pref.get("avoided_ranges", []))
        if "hora_entrada" not in params and re.search(r"\bclases? (muy )?temprano\b|\b(a|de) las (7|siete)\b", n):
            evitar += [{"dia": d, "inicio": "07:00", "fin": "08:30"} for d in range(6)]
            notas.append("evitando en lo posible las clases de las 7:00")
        if "hora_salida" not in params and re.search(r"\bsalir temprano\b", n):
            evitar += [{"dia": d, "inicio": "16:00", "fin": "22:00"} for d in range(6)]
            notas.append("evitando en lo posible las clases desde las 16:00")
        if evitar:
            pref["avoided_ranges"] = evitar
        r = self.s.generar_horarios(ctx.periodo, ctx.carrera, ctx.aprobadas, dias_bloqueados=bloqueados,
                                    preferencias=pref or {"minimize_days": True}, k=3,
                                    creditos_min=params.get("creditos_min", CREDITOS_MIN),
                                    creditos_max=params.get("creditos_max", CREDITOS_MAX),
                                    ingles_exonerado=ctx.ingles_exonerado,
                                    exoneracion_posgrado=ctx.exoneracion_posgrado, equivalencias=ctx.equivalencias,
                                    nivel=ctx.nivel, hora_entrada=params.get("hora_entrada"),
                                    hora_salida=params.get("hora_salida"),
                                    modo_horario=params.get("modo_horario", "obligatorio"),
                                    incluir_llenas=params.get("incluir_llenas", False),
                                    diversidad=params.get("diversidad", False))
        condiciones = []
        if bloqueados:
            condiciones.append("sin clases el " + " ni el ".join(DIAS_NOMBRE[d] for d in bloqueados))
        modo = " (de preferencia)" if params.get("modo_horario") == "preferencia" else ""
        if params.get("hora_entrada"):
            condiciones.append(f"empezando desde las {params['hora_entrada']}{modo}")
        if params.get("hora_salida"):
            condiciones.append(f"terminando antes de las {params['hora_salida']}{modo}")
        if params.get("incluir_llenas"):
            condiciones.append("incluyendo secciones sin cupo")
        condiciones += notas
        cond_txt = (" " + ", ".join(condiciones)) if condiciones else ""
        if not r["horarios"]:
            opciones = []
            for sug in r.get("sugerencias", []):
                nuevo = planificador.aplicar(params, sug["cambios"])
                if nuevo is not None and nuevo != params:
                    opciones.append(preguntar(sug["descripcion"], planificador.escribir(nuevo)))
            if opciones:
                texto_r = (f"No encontré horarios{cond_txt} con tus materias disponibles. Probé cambiar una sola "
                           "condición y así sí hay opciones. No cambio nada por mi cuenta: elige una si te sirve.")
            else:
                texto_r = (f"No encontré horarios{cond_txt} con tus materias disponibles, y ningún cambio de una "
                           "sola condición que yo pueda hacer alcanza. Prueba en «Generar» eligiendo otras materias.")
            if not opciones and params.get("hora_salida") and "trabaj" in n:
                texto_r = (f"No encontré horarios{cond_txt}. Puedes probar otro límite en «Generar» "
                           "si tienes flexibilidad.")
                if params["hora_salida"] == "12:00":
                    opciones.append(preguntar("Probar hasta las 13:00",
                                              planificador.escribir({**params, "hora_salida": "13:00"})))
                if params.get("creditos_min", CREDITOS_MIN) > CREDITOS_MIN:
                    menos = {**params, "creditos_min": CREDITOS_MIN, "creditos_max": CREDITOS_MIN}
                    opciones.append(preguntar(f"Probar {CREDITOS_MIN} créditos", planificador.escribir(menos)))
            return Respuesta(texto_r, "motor", "generar", [], {"generacion": r}, opciones + [GENERAR],
                             animo="neutral")
        conv.ultimo_horario = list(r["horarios"][0]["nrcs"])
        calidad = "óptimos verificados" if r["estado"] == "optimo" else "parciales: puede haber mejores"
        lineas = [f"Encontré {len(r['horarios'])} opciones{cond_txt} ({calidad}"
                  f"{', con materias sugeridas de los semestres más bajos' if r['sugeridas'] else ''}):"]
        for h in r["horarios"]:
            res = h.get("resumen") or {}
            libres = [DIAS_NOMBRE[d] for d in res.get("dias_libres", [])]
            detalle = (f" · {len(res.get('dias', []))} días{' (libre: ' + ', '.join(libres) + ')' if libres else ''}"
                       f" · de {res.get('primera_hora')} a {res.get('ultima_hora')}") if res else ""
            lineas.append(f"#{h['posicion']} · {h['creditos']} créditos{detalle} · {h['puntaje']} pts: " +
                          ", ".join(f"{m['codigo']} ({'+'.join(s['nrc'] for s in m['secciones'])})"
                                    for m in h["materias"]))
        if r.get("diversidad"):
            lineas.append("Son opciones variadas: no necesariamente las de mayor puntaje.")
        if evitar or modo:
            lineas.append("Las horas «de preferencia» o a evitar suman o restan puntos; no son una garantía.")
        lineas.append("No guardo nada por mi cuenta: usa «Guardar» si te gusta alguno.")
        return Respuesta("\n".join(lineas), "motor", "generar", [], {"generacion": r},
                         [{"tipo": "guardar_horario", "posicion": h["posicion"], "texto": f"Guardar #{h['posicion']}"}
                          for h in r["horarios"]] + [{"tipo": "abrir", "ruta": "#/generar",
                                                      "texto": "Ajustar en el generador"}], animo="exito")

    def _tengo_cruces(self, texto, n, ctx, conv):
        if ctx is None:
            return self._pedir_sesion("tengo_cruces")
        if ctx.horarios_guardados:
            h = ctx.horarios_guardados[0]
            nrcs, cual = h["nrcs"], f"tu horario guardado «{h['nombre']}»"
        elif conv.ultimo_horario:
            nrcs, cual = conv.ultimo_horario, "el último horario que te propuse"
        else:
            return Respuesta("Todavía no tienes un horario guardado ni uno propuesto en esta conversación. "
                             "¿Armamos uno?", "conversacion", "tengo_cruces",
                             acciones=[preguntar("Hazme un horario"), GENERAR], animo="conversacion")
        v = self.s.validar_horario(ctx.periodo, ctx.carrera, nrcs, ctx.aprobadas, ctx.ingles_exonerado,
                                   ctx.exoneracion_posgrado, ctx.equivalencias, ctx.nivel)
        cruces = [p for p in v["problemas"] if p["tipo"] == "cruce"]
        if cruces:
            texto_r = f"Sí: {cual} tiene {len(cruces)} cruce(s). " + " ".join(p["mensaje"] + "." for p in cruces[:4])
        else:
            texto_r = f"{cual[0].upper() + cual[1:]} no tiene cruces de horario."
        otros = [p for p in v["problemas"] if p["tipo"] != "cruce"]
        if otros:
            texto_r += f" Además hay {len(otros)} observación(es) más; revísalo en «Mis horarios»."
        return Respuesta(texto_r, "motor", "tengo_cruces", self.base.fuentes_de(self.base.entrada("cruces")),
                         {"validacion": v}, [HORARIOS], animo="exito" if not cruces else "neutral")

    def _horarios_guardados(self, texto, n, ctx, conv):
        if ctx is None:
            return self._pedir_sesion("horarios_guardados")
        if not ctx.horarios_guardados:
            return Respuesta("Todavía no tienes horarios guardados.", "motor", "horarios_guardados", [], None,
                             [GENERAR], animo="conversacion")
        lineas = [f"Tienes {len(ctx.horarios_guardados)} horarios guardados:"]
        lineas += [f"• {h['nombre']} ({h['periodo']}, {len(h['nrcs'])} NRC)" for h in ctx.horarios_guardados[:5]]
        return Respuesta("\n".join(lineas), "motor", "horarios_guardados", [], None, [HORARIOS], animo="exito")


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
                                        for h in horarios],
                    nickname=perfil.get("nickname"))
