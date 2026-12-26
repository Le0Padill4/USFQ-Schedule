"""Interpretación de las páginas públicas de la malla digital de la USFQ (sin red).

Dos tipos de documento:

* ``DetalleMalla?codigoCarrera=XXXX``: encabezado (colegio, título, modalidad, código),
  tablas por semestre (código, nombre en español e inglés, créditos), total publicado y
  las notas de Colegio General y de la guía de especialización.
* ``PreRequisitos?...``: tabla Banner con columnas «(», conector (AND/OR), área o prueba,
  número de curso, descripción, nota mínima y «)».

Las funciones son puras y solo usan la biblioteca estándar, así que se prueban con
fragmentos sintéticos. Lo que no se puede interpretar se marca, nunca se completa.
"""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

from services.requisitos import mezcla_sin_parentesis as mezcla_sin_parentesis

# Ordinales que usa la malla digital en los encabezados de semestre (español e inglés).
ORDINALES = {
    "PRIMER": 1, "PRIMERO": 1, "SEGUNDO": 2, "TERCER": 3, "TERCERO": 3, "CUARTO": 4, "QUINTO": 5,
    "SEXTO": 6, "SÉPTIMO": 7, "SEPTIMO": 7, "OCTAVO": 8, "NOVENO": 9, "DÉCIMO": 10, "DECIMO": 10,
    "UNDÉCIMO": 11, "UNDECIMO": 11, "DÉCIMO PRIMER": 11, "DECIMO PRIMER": 11, "DUODÉCIMO": 12,
    "DUODECIMO": 12, "DÉCIMO SEGUNDO": 12, "DECIMO SEGUNDO": 12,
}
CODIGO_MATERIA = re.compile(r"^[A-Z]{2,5} \d{4}[A-Z]?$")
CONDICION = re.compile(r"^[A-Z]+>=\d+$")
NOTAS_APROBACION = {"A", "B", "C", "D", "P"}


def texto_plano(fragmento: str) -> str:
    """Quita etiquetas y entidades; colapsa espacios."""
    sin = re.sub(r"<[^>]+>", " ", fragmento)
    return re.sub(r"\s+", " ", html.unescape(sin)).strip()


def huella(documento: str) -> str:
    """SHA-256 del HTML sin las partes que cambian en cada consulta (fecha del pie, imágenes)."""
    estable = re.sub(r"data:image/[^\"']+", "", documento)
    estable = re.sub(r"(?is)<footer.*?</footer>", "", estable)
    return hashlib.sha256(estable.encode("utf-8")).hexdigest()


class _Tablas(HTMLParser):
    """Filas de todas las tablas con el texto de cada celda y los atributos onclick."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.filas: list[dict] = []
        self._fila: dict | None = None
        self._celda: list[str] | None = None
        self._titulo: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag in ("h3", "h4"):
            self._titulo = []
        if tag == "tr":
            self._fila = {"celdas": [], "onclick": [], "th": []}
        elif tag in ("td", "th") and self._fila is not None:
            self._celda = []
            self._es_th = tag == "th"
        elif tag == "br" and self._celda is not None:
            self._celda.append("\n")
        if self._fila is not None:
            for k, v in attrs:
                if k == "onclick" and v:
                    self._fila["onclick"].append(v)

    def handle_endtag(self, tag):
        if tag in ("h3", "h4") and self._titulo is not None:
            self.filas.append({"titulo": "".join(self._titulo), "celdas": [], "onclick": [], "th": []})
            self._titulo = None
            return
        if tag in ("td", "th") and self._fila is not None and self._celda is not None:
            valor = "".join(self._celda)
            (self._fila["th"] if self._es_th else self._fila["celdas"]).append(valor)
            self._celda = None
        elif tag == "tr" and self._fila is not None:
            self.filas.append(self._fila)
            self._fila = None

    def handle_data(self, data):
        if self._titulo is not None:
            self._titulo.append(data)
        if self._celda is not None:
            self._celda.append(data)


def _limpio(valor: str) -> str:
    return re.sub(r"[ \t\r\f\v]+", " ", valor.replace("\xa0", " ")).strip()


def _anio(titulo: str) -> int | None:
    """'SEGUNDO AÑO / SECOND YEAR' -> 2."""
    texto = _limpio(titulo).upper().split("/")[0]
    if "AÑO" not in texto and "ANO" not in texto:
        return None
    palabra = texto.replace("AÑO", "").replace("ANO", "").strip()
    if palabra in ORDINALES:
        return ORDINALES[palabra]
    m = re.search(r"\b(\d{1,2})\b", palabra)
    return int(m.group(1)) if m else None


def _semestre(encabezado: str, anio: int | None = None) -> tuple[str, str] | None:
    """Semestre absoluto: 'PRIMER SEMESTRE' del 'SEGUNDO AÑO' es el 3; verano es 'V'.

    Si la página numera los semestres de forma absoluta (TERCER, CUARTO...), se respeta.
    """
    texto = _limpio(encabezado).upper()
    if "VERANO" in texto or "SUMMER" in texto:
        return "V", texto
    if "SEMESTRE" not in texto:
        return None
    espanol = texto.split("/")[0].replace("SEMESTRE", "").strip()
    numero = ORDINALES.get(espanol)
    if numero is None:
        m = re.search(r"\b(\d{1,2})\b", espanol)
        numero = int(m.group(1)) if m else None
    if numero is None:
        return "?", texto
    if anio and numero <= 2:
        numero = (anio - 1) * 2 + numero
    return str(numero), texto


@dataclass
class Materia:
    codigo: str
    nombre: str
    nombre_en: str
    creditos_texto: str
    semestre: str
    encabezado: str
    area: str
    curso: str
    marcador: bool
    anio: int | None = None


@dataclass
class Malla:
    codigo: str
    colegio: str
    titulo: str
    modalidad: str
    materias: list[Materia] = field(default_factory=list)
    total_publicado: str = ""
    secciones: list[dict] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


_ONCLICK_PRE = re.compile(r"openModalPreRequisitos\('(.*?)',\s*'(.*?)',\s*'(.*?)',\s*'(.*?)'\)")


def parsear_malla(documento: str) -> Malla:
    """Interpreta ``DetalleMalla``. Lanza ``ValueError`` si la página no tiene malla."""
    cuerpo = documento[documento.find("<body"):] if "<body" in documento else documento
    cuerpo = re.sub(r"(?s)<!--.*?-->", "", cuerpo)  # la página repite íconos en comentarios
    cuerpo = re.sub(r"data:image/[^\"']+", "", cuerpo)
    encabezado = re.search(r"(?is)UNIVERSIDAD SAN FRANCISCO DE QUITO\s*-\s*USFQ(.*?)(PRIMER A|FIRST YEAR|<table)",
                           cuerpo)
    lineas = []
    if encabezado:
        partes = re.split(r"(?i)<br\s*/?>|</h\d>|</p>|</div>", encabezado.group(1))
        lineas = [x for x in (texto_plano(p) for p in partes) if x]
    colegio = next((x for x in lineas if x.lower().startswith("colegio")), "")
    modalidad = next((x for x in lineas if x.upper().startswith("MODALIDAD")), "")
    codigo = next((x for x in lineas if re.fullmatch(r"\d[A-Z]{3}", x)), "")
    titulo = next((x for x in lineas if x not in (colegio, modalidad, codigo)), "")
    malla = Malla(codigo, colegio, titulo, modalidad)

    tablas = _Tablas()
    tablas.feed(cuerpo)
    actual: tuple[str, str] | None = None
    anio: int | None = None
    for fila in tablas.filas:
        if fila.get("titulo") is not None:
            anio = _anio(fila["titulo"]) or anio
            continue
        if fila["th"] and len(fila["th"]) >= 2:
            actual = _semestre(fila["th"][1], anio)
            continue
        celdas = [_limpio(c) for c in fila["celdas"]]
        if not celdas or actual is None:
            continue
        if celdas[0].upper() == "TOTAL":
            continue
        if len(celdas) < 3 or not celdas[0]:
            continue
        nombres = [x.strip() for x in fila["celdas"][1].replace("\xa0", " ").split("\n") if x.strip()]
        creditos = re.search(r"\d+(?:[.,]\d+)?", celdas[2])
        area, curso, enlazada = "", "", False
        for oc in fila["onclick"]:
            m = _ONCLICK_PRE.search(html.unescape(oc))
            if m:
                area, curso, enlazada = m.group(2), m.group(3), True
                break
        if not enlazada:  # solo las filas de materias tienen el control de prerrequisitos
            continue
        codigo_materia = re.sub(r"\s+", " ", celdas[0])
        malla.materias.append(Materia(
            codigo=codigo_materia,
            nombre=nombres[0] if nombres else "",
            nombre_en=nombres[1] if len(nombres) > 1 else "",
            creditos_texto=creditos.group(0) if creditos else "",
            semestre=actual[0], encabezado=actual[1], area=area, curso=curso, anio=anio,
            marcador=not area or not CODIGO_MATERIA.fullmatch(codigo_materia),
        ))
    total = re.search(r"(?is)TOTAL DE CR[ÉE]DITOS:?\s*(?:<[^>]+>\s*)*([\d.,]+)", cuerpo)
    malla.total_publicado = total.group(1) if total else ""
    malla.secciones = _secciones_texto(cuerpo)
    if not malla.materias:
        raise ValueError("la página no publica materias")
    return malla


def _secciones_texto(cuerpo: str) -> list[dict]:
    """Viñetas de la «Guía para materias de especialización» (reglas de optativas y notas)."""
    sin = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", cuerpo)
    partes = re.split(r"(?i)<br\s*/?>|</h\d>|</p>|</div>|</li>|</td>|</tr>", sin)
    lineas = [x for x in (texto_plano(p) for p in partes) if x]
    salida, titulo = [], None
    for linea in lineas:
        if re.fullmatch(r"GU[ÍI]A PARA MATERIAS DE ESPECIALIZACI[ÓO]N", linea.upper()):
            titulo = "guia_especializacion"
            salida.append({"seccion": titulo, "texto": []})
            continue
        if linea.startswith(("Descargar", "©")):
            titulo = None
        if titulo and linea.startswith("*"):
            salida[-1]["texto"].append(linea.lstrip("* ").strip())
    return salida


# ---------------------------------------------------------------------------- prerrequisitos
@dataclass
class Requisito:
    expresion: str  # formato del repositorio: '&' = Y, '|' = O, paréntesis
    filas: list[dict]
    notas_minimas: dict[str, str]
    estado: str  # 'publicado', 'sin_requisitos' o 'no_interpretable'
    nombres: dict[str, str]
    motivo: str = ""


def parsear_prerrequisitos(documento: str) -> Requisito:
    tablas = _Tablas()
    tablas.feed(documento)
    filas = []
    if not re.search(r"(?i)<table\b[^>]*>.*?</table>", documento, re.S):
        if "NO EXISTEN PRERREQUISITOS PARA ESTE CURSO" in texto_plano(documento).upper():
            return Requisito("", [], {}, "sin_requisitos", {})
        return Requisito("", [], {}, "no_interpretable", {}, "respuesta sin tabla ni aviso de la universidad")
    for fila in tablas.filas:
        celdas = [_limpio(c) for c in fila["celdas"]]
        if not celdas and fila["th"]:
            continue
        if not celdas and "titulo" in fila:
            continue
        if len(celdas) != 7:
            return Requisito("", filas, {}, "no_interpretable", {}, "estructura de tabla desconocida")
        abre, conector, materia, curso, descripcion, nota, cierra = celdas
        filas.append({"abre": abre, "conector": conector.upper(), "materia": materia, "curso": curso,
                      "descripcion": descripcion, "nota": nota, "cierra": cierra})
    if not filas:
        return Requisito("", [], {}, "sin_requisitos", {})
    partes, notas, nombres = [], {}, {}
    espera_conector = False  # True tras un operando o un ")": lo siguiente debe ir unido por AND/OR
    for i, f in enumerate(filas):
        operando = bool(f["materia"])
        if not operando and (f["curso"] or f["nota"]):
            return Requisito("", filas, {}, "no_interpretable", {}, f"fila {i + 1} sin materia")
        abre = [x for x in f["abre"] if x == "("]
        if espera_conector and (operando or abre):
            if f["conector"] == "AND":
                partes.append("&")
            elif f["conector"] == "OR":
                partes.append("|")
            else:
                return Requisito("", filas, {}, "no_interpretable", {}, f"conector desconocido en la fila {i + 1}")
        elif f["conector"] and (operando or abre):
            return Requisito("", filas, {}, "no_interpretable", {}, f"conector sin operando previo en la fila {i + 1}")
        partes.extend(abre)
        if operando:
            if f["curso"]:
                token = f"{f['materia']} {f['curso']}"
                if not CODIGO_MATERIA.fullmatch(token):
                    return Requisito("", filas, {}, "no_interpretable", {}, f"código no reconocido: {token}")
                if f["nota"]:
                    notas[token] = f["nota"]
                nombres.setdefault(token, f["descripcion"])
            else:
                # Prueba o condición Banner (p. ej. ESLEXO con puntaje 6): solo si el puntaje es entero.
                if not re.fullmatch(r"[A-Z]{2,10}", f["materia"]) or not re.fullmatch(r"\d{1,3}", f["nota"]):
                    return Requisito("", filas, {}, "no_interpretable", {},
                                     f"prueba sin puntaje entero: {f['materia']} {f['nota']}".strip())
                token = f"{f['materia']}>={int(f['nota'])}"
                nombres.setdefault(f["materia"], f["descripcion"])
            partes.append(token)
            espera_conector = True
        cierra = [x for x in f["cierra"] if x == ")"]
        if cierra and not espera_conector:
            return Requisito("", filas, {}, "no_interpretable", {}, f"paréntesis vacío en la fila {i + 1}")
        partes.extend(cierra)
    if not partes:
        return Requisito("", filas, {}, "no_interpretable", {}, "tabla sin operandos")
    expresion = " ".join(partes).replace("( ", "(").replace(" )", ")")
    if expresion.count("(") != expresion.count(")"):
        return Requisito("", filas, {}, "no_interpretable", {}, "paréntesis desbalanceados")
    if mezcla_sin_parentesis(partes):
        # "A AND B OR C" sin paréntesis: la precedencia que aplica Banner no es verificable
        # desde la página pública, así que la regla queda desconocida en lugar de adivinarla.
        return Requisito("", filas, notas, "no_interpretable", nombres, "Y/O mezclados sin paréntesis")
    return Requisito(expresion, filas, notas, "publicado", nombres)


def creditos_enteros(texto: str) -> int | None:
    """'3,00' -> 3; None si no es un entero exacto (no se redondea)."""
    if not texto:
        return None
    valor = texto.replace(",", ".")
    try:
        numero = float(valor)
    except ValueError:
        return None
    return int(numero) if numero.is_integer() and numero >= 0 else None
