"""Capa conversacional de Gastón: intenciones sociales, variantes y contexto ligero.

No es un modelo de lenguaje: son reglas sobre el texto normalizado.

- Intenciones **sociales**: saludo, presentación, agradecimiento, despedida y charla breve. Se reconocen con
  tolerancia a mayúsculas, tildes, signos, letras repetidas («holaa») y errores comunes («ola», «grax»).
- **Variantes**: varias respuestas válidas por intención. Se elige con un ``random.Random`` inyectable
  (determinista en pruebas) y se evita repetir la última variante usada para esa intención.
- **Contexto conversacional ligero** (``Conversacion``): última materia, intención, profesor y horario
  generado, y las variantes usadas. Viaja con cada mensaje y se valida en el servidor. Solo sirve como
  *referencia* («¿y qué profesores la dan?»): los datos académicos se vuelven a consultar siempre con el
  contexto verificado de la sesión. No hay memoria permanente ni base de datos nueva.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field

CODIGO = re.compile(r"^[A-Z0-9][A-Z0-9 ]{1,13}$")
CARRERA = re.compile(r"^[0-9][A-Z][A-Z0-9]{1,4}$")
NRC = re.compile(r"^\d{3,6}$")
INTENCIONES_CONOCIDAS = {
    "escenario", "rutas", "desbloqueo", "oferta_secciones", "otra_carrera", "gpa", "auditoria", "historial", "grafo",
    "saludo", "presentacion", "agradecimiento", "despedida", "como_estas", "estas_ahi", "ayuda", "no_entiendo",
    "que_hago", "desconocido", "materias_disponibles", "por_que_bloqueada", "prerrequisitos", "ingles",
    "componentes", "generar", "horarios_guardados", "profesores", "profesor_horarios", "profesor_preferencia",
    "materias_faltantes", "materias_bloqueadas", "tomar_primero", "tengo_cruces", "puedo_tomar", "login",
    "aclaracion", "prefijo_saludo", "prefijo_agradecimiento", "carreras", "info_carrera",
    "plan_carrera", "creditos_pendientes", "prioridades", "comparar_horarios", "guia_app", "compuesta",
}


@dataclass
class Conversacion:
    """Referencias de la conversación en curso. Nunca sustituye al contexto académico verificado."""
    ultima_materia: str | None = None
    ultima_intencion: str | None = None
    ultimo_profesor: str | None = None
    ultimo_horario: list[str] = field(default_factory=list)
    variantes: dict[str, int] = field(default_factory=dict)
    ultima_carrera: str | None = None  # bloque 4: «¿y en segundo semestre?» tras preguntar por una carrera

    @classmethod
    def desde_dict(cls, d) -> Conversacion:
        """Valida campo por campo: lo inválido se descarta (no es un error del usuario)."""
        if not isinstance(d, dict):
            return cls()
        c = cls()
        m = d.get("ultima_materia")
        if isinstance(m, str) and CODIGO.match(m):
            c.ultima_materia = m
        i = d.get("ultima_intencion")
        if isinstance(i, str) and i in INTENCIONES_CONOCIDAS:
            c.ultima_intencion = i
        p = d.get("ultimo_profesor")
        if isinstance(p, str) and 0 < len(p) <= 120 and p.isprintable():
            c.ultimo_profesor = p
        h = d.get("ultimo_horario")
        if isinstance(h, list) and len(h) <= 20 and all(isinstance(x, str) and NRC.match(x) for x in h):
            c.ultimo_horario = list(h)
        car = d.get("ultima_carrera")
        if isinstance(car, str) and CARRERA.match(car):
            c.ultima_carrera = car
        v = d.get("variantes")
        if isinstance(v, dict) and len(v) <= 30:
            c.variantes = {k: x for k, x in v.items() if isinstance(k, str) and k in INTENCIONES_CONOCIDAS
                           and isinstance(x, int) and not isinstance(x, bool) and 0 <= x < 10}
        return c

    def como_dict(self) -> dict:
        return {"ultima_materia": self.ultima_materia, "ultima_intencion": self.ultima_intencion,
                "ultimo_profesor": self.ultimo_profesor, "ultimo_horario": list(self.ultimo_horario),
                "variantes": dict(self.variantes), "ultima_carrera": self.ultima_carrera}


def elegir(clave: str, opciones: list[str], conv: Conversacion, rng: random.Random) -> str:
    """Elige una variante distinta de la última usada para ``clave`` (si hay alternativas)."""
    indices = list(range(len(opciones)))
    anterior = conv.variantes.get(clave)
    if len(indices) > 1 and anterior in indices:
        indices.remove(anterior)
    i = rng.choice(indices)
    conv.variantes[clave] = i
    return opciones[i]


# ---------------------------------------------------------------- reconocimiento social
# Sobre texto normalizado (sin tildes, minúsculas, sin signos). Las letras repetidas se reducen antes.
SOCIALES: list[tuple[str, str]] = [
    ("despedida", r"\b(chao|chau|adios|hasta luego|hasta pronto|hasta manana|nos vemos|bye|eso es todo|"
                  r"eso seria todo|nada mas)\b"),
    ("agradecimiento", r"\b(gracias|grax|grcias|thx|thanks|perfecto|excelente|genial|me sirvio|me ayudo|"
                       r"buenisimo|chevere|bacan|de lujo|super)\b"),
    ("presentacion", r"\b(quien eres|quien sos|como te llamas|que eres|que puedes hacer|para que sirves|"
                     r"que sabes hacer|eres un bot|eres una ia|eres humano|tu nombre|en que me ayudas)\b"),
    ("no_entiendo", r"\b(no entiendo|no entendi|no le entiendo|explicame mejor|explica mejor|no me queda claro|"
                    r"como asi|no se que hacer)\b"),
    ("que_hago", r"\b(que hago ahora|que hago|por donde empiezo|como empiezo|que sigue ahora)\b"),
    ("ayuda", r"\b(me puedes ayudar|puedes ayudarme|me ayudas|ayudame|necesito ayuda|ayuda)\b"),
    ("estas_ahi", r"\b(estas ahi|sigues ahi|hay alguien|me escuchas|me lees)\b"),
    ("como_estas", r"\b(como estas|como vas|como te va|todo bien|que tal estas|como andas)\b"),
    ("saludo", r"\b(hola|holas|holi|holis|ola|buenas|buenos dias|buen dia|buenas tardes|buenas noches|hey|ey|"
               r"que tal|q tal|saludos|hi|hello)\b"),
]
PALABRAS_SOCIALES = re.compile(
    "|".join(p for _, p in SOCIALES) + r"|\bgaston\b|\bmuchas\b|\bmil\b|\bcerdito\b|\bamigo\b|\bpor favor\b")


def reducir_repeticiones(n: str) -> str:
    """«holaaa» → «hola», «graciaaas» → «gracias». Solo reduce tres o más letras iguales (respeta «ll», «rr», «ee»)."""
    n = re.sub(r"\bh+o+l+a+(s?)\b", r"hola\1", n)
    n = re.sub(r"\bo+l+a+\b", "hola", n)  # «ola», «olaa» (pero no «olas»)
    return re.sub(r"([a-z])\1{2,}", r"\1", n)


def sociales(n: str) -> list[str]:
    """Intenciones sociales presentes, en orden de prioridad. También prueba con las vocales dobles reducidas
    («buenaas», «graciias»), solo para esta detección."""
    t = reducir_repeticiones(n)
    t2 = re.sub(r"([aeiou])\1+", r"\1", t)
    return [nombre for nombre, patron in SOCIALES if re.search(patron, t) or re.search(patron, t2)]


def resto_sin_social(n: str) -> str:
    """El mensaje sin las fórmulas sociales ni el nombre de Gastón (para detectar la parte académica)."""
    return re.sub(r"\s+", " ", PALABRAS_SOCIALES.sub(" ", reducir_repeticiones(n))).strip()


# ---------------------------------------------------------------- textos (variantes)
def textos_sociales(nick: str | None, autenticado: bool) -> dict[str, list[str]]:
    hola = f"¡Hola, {nick}!" if nick else "¡Hola!"
    oferta = ("¿Revisamos tus materias o armamos un horario?" if autenticado
              else "Si inicias sesión, puedo revisar tus materias y armar tu horario.")
    return {
        "saludo": [f"{hola} Soy Gastón, tu compañero académico. ¿En qué te ayudo hoy?",
                   f"{'¡Buenas, ' + nick + '!' if nick else '¡Buenas!'} ¿Listo para organizar tu próximo semestre?",
                   f"{hola} {oferta}",
                   f"{hola} Aquí estoy. Pregúntame por materias, requisitos, profesores u horarios."],
        "como_estas": ["¡Muy bien, gracias! Con ganas de ayudarte a ordenar el semestre. ¿Qué revisamos?",
                       "Todo en orden por aquí. ¿Te ayudo con tus materias o con un horario?",
                       "¡Bien! Listo para revisar requisitos, profesores u horarios contigo."],
        "presentacion": [
            "Soy Gastón, tu compañero académico en USFQ Schedule. Puedo ayudarte a entender tus prerrequisitos, "
            "encontrar materias, consultar profesores y organizar tu horario.",
            "Me llamo Gastón. Te acompaño en USFQ Schedule: reviso requisitos, te digo qué materias tienen NRC, "
            "quién las dicta y te propongo horarios. Las reglas oficiales las confirma Registro.",
            "Soy Gastón, un asistente con reglas y datos de USFQ Schedule (no un modelo de lenguaje). Te ayudo con "
            "materias, requisitos, profesores, componentes ligados y horarios."],
        "agradecimiento": ["¡De nada! Para eso estoy aquí.", "¡Qué bueno que te sirvió!",
                           "Cuando necesites otra cosa, aquí estaré.", "¡Con gusto! Suerte con tu semestre."],
        "despedida": ["¡Nos vemos! Mucha suerte con tu próximo semestre.",
                      "¡Hasta luego! Si vuelves a necesitar algo, aquí estaré.",
                      "¡Chao! Que te vaya muy bien con tus materias."],
        "estas_ahi": ["¡Aquí estoy! ¿Qué necesitas?", "Sí, sigo por aquí. Cuéntame.",
                      "Presente. ¿Revisamos algo de tu semestre?"],
        "ayuda": ["¡Claro! Puedo revisar qué materias puedes tomar, explicar por qué una está bloqueada, mostrar "
                  "profesores y componentes ligados, o proponerte horarios. ¿Por dónde empezamos?",
                  "Sí, con gusto. Pregúntame, por ejemplo, «¿qué inglés me toca?» o «hazme un horario sin viernes».",
                  "Para eso estoy. Cuéntame qué necesitas: materias, requisitos, profesores u horarios."],
        "no_entiendo": ["Perdona, lo explico de otra forma: dime qué quieres lograr (por ejemplo, saber qué "
                        "materias puedes tomar o armar un horario) y voy paso a paso.",
                        "Vamos más despacio. ¿Es sobre una materia, un requisito, un profesor o tu horario?",
                        "Sin problema, lo vemos juntos. Escríbeme el código de la materia o lo que quieres hacer y "
                        "empiezo por ahí."],
        "que_hago": [("Un buen orden: 1) revisa tu malla y marca lo aprobado, 2) mira qué materias tienen NRC, "
                      "3) genera un horario y guárdalo si te gusta.") if autenticado else
                     "Para empezar, inicia sesión o crea tu cuenta; luego marcas tus materias aprobadas y armamos "
                     "tu horario.",
                     "Te sugiero empezar por la malla para ver lo habilitado y después pasar al generador.",
                     "Si no sabes por dónde ir, pregúntame «¿qué materias puedo tomar?» y seguimos desde ahí."],
        "desconocido": ["Mmm, no tengo información suficiente para responder eso. ¿Me cuentas un poco más?",
                        "No quiero darte información incorrecta. Puedo ayudarte con materias, profesores, "
                        "horarios y requisitos.",
                        "Esa consulta parece necesitar confirmación de Registro. Puedo orientarte sobre lo que sí "
                        "conocemos: tu malla, la oferta de NRC y tus horarios."],
    }


PREFIJOS = {"saludo": ["¡Hola! ", "¡Buenas! "], "agradecimiento": ["¡Con gusto! ", "¡Claro! "]}
