"""Gastón y las 66 carreras: preguntas sobre carreras, colegios y mallas, con procedencia (bloque 4).

Solo usa el catálogo cargado (``ServicioAcademico``): título, modalidad, colegio, materias, créditos,
verificación y fuente de cada malla. No inventa carreras ni cifras: si algo no está publicado lo dice,
y si el nombre de una carrera es ambiguo (p. ej. varias «Arquitectura» con distinta duración) pregunta.

La suma de créditos se calcula de la malla pública y se presenta como tal; el total publicado por la
universidad (``creditos_totales_publicados``) se muestra aparte cuando existe.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

CODIGO_CARRERA = re.compile(r"\b([0-9][a-z][a-z0-9]{1,4})\b")
ORDINALES = {"primer": 1, "primero": 1, "segundo": 2, "tercer": 3, "tercero": 3, "cuarto": 4, "quinto": 5,
             "sexto": 6, "septimo": 7, "octavo": 8, "noveno": 9, "decimo": 10, "undecimo": 11, "duodecimo": 12}
SEMESTRE = re.compile(r"\b(?:(\d{1,2})(?:er|ro|do|to|vo|no|mo)?\s+semestre|semestre\s+(\d{1,2})|"
                      r"(" + "|".join(ORDINALES) + r")\s+semestre)\b")
# Palabras de los títulos que no distinguen una carrera de otra.
VACIAS = {"de", "en", "y", "la", "el", "para", "los", "las", "del", "medios", "for", "ciencias", "colegio"}
VERIFICACION = {"verificada_manualmente": "verificada a mano por el equipo (v1.0)",
                "extraida_automaticamente": "extraída automáticamente de la malla digital"}
MAX_OPCIONES = 6


def _palabras(texto_normalizado: str) -> set[str]:
    return {p for p in texto_normalizado.split() if len(p) >= 3 and p not in VACIAS}


@dataclass
class Resolucion:
    carreras: list[dict]          # candidatas (resúmenes de ServicioAcademico.carreras())
    exacta: bool                  # por código o por nombre sin ambigüedad


class GuiaCarreras:
    def __init__(self, servicio, normalizar):
        self.s = servicio
        self.normalizar = normalizar

    def todas(self) -> list[dict]:
        return self.s.carreras()["carreras"]

    def menciona_carreras(self, n: str) -> bool:
        return bool(re.search(r"\bcarreras?\b|\bcolegios?\b|\bmallas?\b", n)) or bool(self.por_codigo(n))

    def por_codigo(self, n: str) -> list[dict]:
        codigos = {c.upper() for c in CODIGO_CARRERA.findall(n)}
        return [c for c in self.todas() if c["id"] in codigos]

    def resolver(self, n: str) -> Resolucion | None:
        """Carrera por código («1PSC») o por nombre («psicología clínica»). None si no se menciona ninguna."""
        exactas = self.por_codigo(n)
        if exactas:
            return Resolucion(exactas, len(exactas) == 1)
        q = _palabras(n)
        puntajes = []
        for c in self.todas():
            t = _palabras(self.normalizar(c["titulo"]))
            comunes = t & q
            if comunes:
                puntajes.append((len(comunes) / len(t), len(comunes), c))
        if not puntajes:
            return None
        mejor = max((p[0], p[1]) for p in puntajes)
        if mejor[0] < 0.5:
            return None
        candidatas = [c for r, k, c in puntajes if (r, k) == mejor]
        titulos = {self.normalizar(c["titulo"]) for c in candidatas}
        return Resolucion(candidatas, len(candidatas) == 1 or (len(titulos) == 1 and len(candidatas) == 1))

    def colegio(self, n: str) -> list[str]:
        colegios = sorted({c["colegio"] for c in self.todas() if c["colegio"]})
        q = _palabras(n) - {"colegio", "colegios", "carrera", "carreras"}
        salida = []
        for nombre in colegios:
            t = _palabras(self.normalizar(nombre)) - {"colegio", "ciencias"}
            if t and t <= q | {"ciencias"}:
                salida.append(nombre)
        if not salida:  # coincidencia parcial: «colegio de salud»
            salida = [x for x in colegios if (_palabras(self.normalizar(x)) - {"colegio", "ciencias"}) & q]
        return salida

    @staticmethod
    def etiqueta(c: dict) -> str:
        modalidad = c["modalidad"].replace("Modalidad ", "").strip() if c.get("modalidad") else "modalidad no publicada"
        return f"{c['id']} · {c['titulo']} ({modalidad})"

    @staticmethod
    def semestre(n: str) -> int | None:
        m = SEMESTRE.search(n)
        if not m:
            return None
        if m.group(1) or m.group(2):
            return int(m.group(1) or m.group(2))
        return ORDINALES[m.group(3)]

    def fuente(self, carrera: str) -> list[dict]:
        m = self.s.malla(carrera)
        if not m.get("fuente"):
            return []
        return [{"id": f"malla_{carrera}", "titulo": f"Malla curricular {carrera} ({m['titulo']})",
                 "url": m["fuente"], "aplica": f"Carrera {carrera}", "tipo": "oficial",
                 "consultado": (m.get("consultado") or "")[:10]}]

    def procedencia(self, carrera: str) -> str:
        m = self.s.malla(carrera)
        verif = VERIFICACION.get(m.get("verificacion", "verificada_manualmente"), m.get("verificacion", ""))
        fecha = (m.get("consultado") or "")[:10]
        return f"Malla {verif}" + (f", consultada el {fecha}" if fecha else "")

    def resumen(self, c: dict) -> str:
        m = self.s.malla(c["id"])
        suma = sum(x["creditos"] for x in m["materias"])  # las casillas electivas también suman créditos
        publicado = m.get("creditos_totales_publicados")
        creditos = f"{suma} créditos sumando sus materias y casillas"
        if publicado == suma:
            creditos += " (coincide con el total que publica la malla)"
        elif publicado:
            creditos += f"; la malla publica un total de {publicado}, así que conviene confirmarlo con Registro"
        partes = [f"{self.etiqueta(c)}, del {c['colegio'] or 'colegio no publicado'}: {c['materias']} entradas en la "
                  f"malla y {creditos}"]
        if c.get("reglas_desconocidas"):
            partes.append(f"{c['reglas_desconocidas']} requisitos no se pudieron interpretar y se tratan como "
                          "desconocidos (nunca como «sin requisitos»)")
        return "; ".join(partes) + f". {self.procedencia(c['id'])}."

    def materias_del_semestre(self, c: dict, semestre: int) -> str | None:
        m = self.s.malla(c["id"])
        materias = [x for x in m["materias"] if str(x["semestre"]) == str(semestre)]
        if not materias:
            return None
        lineas = [f"{self.etiqueta(c)}, semestre {semestre} ({len(materias)} materias):"]
        for x in materias:
            nombre = f"{x['nombre']} (casilla para elegir)" if x.get("marcador") else x["nombre"]
            lineas.append(f"• {x['codigo']} {nombre} · {x['creditos']} cr.")
        return "\n".join(lineas)

    def listado(self, colegios: list[str] | None = None) -> str:
        todas = self.todas()
        if colegios:
            lineas = []
            for col in colegios:
                propias = [c for c in todas if c["colegio"] == col]
                lineas.append(f"{col} ({len(propias)}): " + "; ".join(self.etiqueta(c) for c in propias) + ".")
            return "\n".join(lineas)
        por_colegio: dict[str, int] = {}
        for c in todas:
            por_colegio[c["colegio"] or "Sin colegio publicado"] = por_colegio.get(c["colegio"], 0) + 1
        verificadas = [c["id"] for c in todas if c["verificacion"] == "verificada_manualmente"]
        cabecera = (f"El catálogo tiene {len(todas)} mallas de grado. {len(verificadas)} están verificadas a mano "
                    f"({', '.join(verificadas)}); el resto se extrajo automáticamente de la malla digital. "
                    "Por colegio:")
        return "\n".join([cabecera] + [f"• {k}: {v}" for k, v in sorted(por_colegio.items(), key=lambda x: -x[1])])
