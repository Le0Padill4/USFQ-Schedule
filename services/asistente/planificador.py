"""Gastón planifica con el generador (bloque 4): del mensaje a parámetros y de parámetros a mensaje.

``leer(n)`` extrae de un mensaje normalizado las condiciones que Gastón entiende: días sin clases,
hora de entrada y de salida, si son obligatorias o «de preferencia», horarios variados y secciones sin
cupo. ``escribir(params)`` hace lo inverso: arma la pregunta que Gastón entendería con esos parámetros.

Así una sugerencia del generador («Quitar la hora de salida») se ofrece como un botón cuya pregunta,
al pulsarla, pide exactamente ese cambio. Nada se aplica sin el clic del usuario. La prueba de ida y
vuelta (``leer(normalizar(escribir(p))) == p``) garantiza que el botón pide lo que dice.
"""
from __future__ import annotations

import re

DIAS = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5}
NOMBRES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado"]
# Campos que Gastón sabe pedir; las sugerencias que tocan otros se resuelven en «Generar».
CAMPOS = ("dias_bloqueados", "hora_entrada", "hora_salida", "modo_horario", "incluir_llenas", "diversidad")

_HORA = r"(\d{1,2})(?:[: ](\d{2}))?\s*(am|pm|h)?"
SALIDA = re.compile(r"\b(?:antes de|hasta) las " + _HORA + r"\b")
ENTRADA = re.compile(r"\b(?:despues de|desde|a partir de|no antes de) las " + _HORA + r"\b")
VERBO_SALIDA = re.compile(r"\b(termin\w*|sal\w*|acab\w*|hasta)\b")
VERBO_ENTRADA = re.compile(r"\b(entr\w*|empie\w*|empez\w*|comien\w*|comenz\w*|inici\w*|desde|no antes)\b")
# «no quiero clases antes de las 9» = hora de entrada; «nada después de las 5» = hora de salida.
ENTRADA_NEG = re.compile(r"\b(?:no|nada)\b[a-z ]{0,25}?\bantes de las " + _HORA + r"\b")
SALIDA_NEG = re.compile(r"\b(?:no|nada|ni)\b[a-z ]{0,25}?\bdespues de las " + _HORA + r"\b")
PREFERENCIA = re.compile(r"\b(de preferencia|si se puede|si es posible|idealmente|preferiblemente|ojala)\b")


def _hora(h: str, m: str | None, sufijo: str | None) -> str | None:
    hora, minutos = int(h), int(m or 0)
    if sufijo == "pm" and hora < 12:
        hora += 12
    elif sufijo is None and 1 <= hora < 7:  # «antes de las 3»: en horario académico es por la tarde
        hora += 12
    if not (0 <= hora <= 23 and 0 <= minutos < 60):
        return None
    return f"{hora:02d}:{minutos:02d}"


def leer(n: str) -> dict:
    """Parámetros del generador presentes en el mensaje normalizado (solo los que aparecen)."""
    p: dict = {}
    dias = {DIAS[d] for d in re.findall(r"\b(?:sin|no|ni)\b[a-z ]{0,20}?\b(lunes|martes|miercoles|jueves|viernes|"
                                        r"sabado)\b", n)}
    dias |= {DIAS[d] for d in re.findall(r"\b(lunes|martes|miercoles|jueves|viernes|sabado)s? libres?\b", n)}
    if dias:
        p["dias_bloqueados"] = sorted(dias)
    trabajo = re.search(r"\b(?:trabajo|trabajar|trabajando)(?: (?:en|por|durante|todas) las tardes)?"
                        r" (?:desde|a partir de) (?:las? )?" + _HORA + r"\b", n)
    # «Trabajo desde las 14» es una salida máxima, no una entrada mínima.
    clases = n if not trabajo else n[:trabajo.start()] + " " + n[trabajo.end():]
    sin_llenas = re.sub(r"\bsin cupos?\b", " ", clases)  # «sin cupo» no es un día bloqueado ni una hora
    salida_neg = SALIDA_NEG.search(sin_llenas)  # antes que ENTRADA: «después de las» también es una entrada
    texto = SALIDA_NEG.sub(" ", sin_llenas)
    m = ENTRADA_NEG.search(texto) or (ENTRADA.search(texto) if VERBO_ENTRADA.search(texto) else None)
    if m and _hora(*m.groups()):
        p["hora_entrada"] = _hora(*m.groups())
    resto = ENTRADA.sub(" ", ENTRADA_NEG.sub(" ", texto))
    m = salida_neg or (SALIDA.search(resto) if VERBO_SALIDA.search(resto) else None)
    if m and _hora(*m.groups()):
        p["hora_salida"] = _hora(*m.groups())
    if ("hora_entrada" in p or "hora_salida" in p) and PREFERENCIA.search(n):
        p["modo_horario"] = "preferencia"
    if re.search(r"\b(variad[oa]s?|distint[oa]s|diferentes)\b", n):
        p["diversidad"] = True
    if re.search(r"\b(inclu\w*)\b.*\bsin cupos?\b|\bsecciones llenas\b", n):
        p["incluir_llenas"] = True
    carga = re.search(r"\b(\d+) (?:creditos?|cr)\b", n)
    if carga:
        p["creditos_min"] = p["creditos_max"] = int(carga[1])
    if trabajo:
        p["hora_salida"] = _hora(*trabajo.groups()) or "inválida"
    elif re.search(r"\b(?:trabajo|trabajar|trabajando) (?:en|por|durante|todas) las tardes\b", n):
        p.setdefault("hora_salida", "12:00")
    return p


def escribir(p: dict) -> str:
    """Pregunta que, leída por ``leer``, produce exactamente ``p``."""
    partes = ["Hazme un horario"]
    if "creditos_min" in p:
        partes.append(f"con {p['creditos_min']} créditos")
    dias = p.get("dias_bloqueados") or []
    if dias:
        partes.append(" y ".join(f"sin {NOMBRES[d]}" for d in dias))
    if p.get("hora_entrada"):
        partes.append(f"que empiece desde las {p['hora_entrada']}")
    if p.get("hora_salida"):
        partes.append(f"que termine antes de las {p['hora_salida']}")
    if p.get("modo_horario") == "preferencia" and (p.get("hora_entrada") or p.get("hora_salida")):
        partes.append("de preferencia")
    if p.get("diversidad"):
        partes.append("con opciones variadas")
    if p.get("incluir_llenas"):
        partes.append("incluyendo secciones sin cupo")
    return ", ".join(partes)


def aplicar(p: dict, cambios: dict) -> dict | None:
    """Parámetros con los ``cambios`` de una sugerencia, o None si la sugerencia toca algo que Gastón no pide."""
    if not set(cambios) <= set(CAMPOS):
        return None
    nuevo = dict(p)
    for k, v in cambios.items():
        if v in (None, [], False, "obligatorio"):
            nuevo.pop(k, None)
        else:
            nuevo[k] = v
    if "hora_entrada" not in nuevo and "hora_salida" not in nuevo:
        nuevo.pop("modo_horario", None)
    return nuevo
