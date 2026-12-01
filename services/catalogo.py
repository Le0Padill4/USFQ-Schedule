"""Catálogo académico en memoria: mallas, oferta por período y fuentes.

Hoy se carga de los JSON publicados en ``public/data`` (malla pública y oferta
202620 sin datos de docentes). La etapa U2 lo cargará desde Postgres con el
mismo contrato. Aquí solo se traducen formatos; las reglas viven en ``domain/``.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from domain.curriculum_graph.rules import CourseRule, CurriculumRules
from domain.scheduling import Meeting

from .requisitos import Nodo, a_grupos, analizar, codigos, es_condicion

RAIZ = Path(__file__).resolve().parent.parent
DIAS = "LMXJVSD"  # 0 = lunes, como Meeting.day
COMPONENTES = ("Teoría", "Ejercicios", "Laboratorio")


@dataclass(frozen=True)
class Materia:
    codigo: str
    nombre: str
    creditos: int
    semestre: str  # "1".."9" o "V" (verano), tal como la malla pública
    requisito: str
    arbol: Nodo | None
    grupos: tuple[tuple[str, ...], ...]
    marcador: bool = False  # casilla genérica de la malla (p. ej. "HUM"), sin NRC propio

    @property
    def orden(self) -> int:
        """Número de semestre para ordenar; verano va al final."""
        return int(self.semestre) if self.semestre.isdigit() else 99


@dataclass(frozen=True)
class Malla:
    carrera: str
    titulo: str
    modalidad: str
    materias: tuple[Materia, ...]
    reglas: CurriculumRules
    condiciones: frozenset[str]

    def materia(self, codigo: str) -> Materia | None:
        return next((m for m in self.materias if m.codigo == codigo), None)


@dataclass(frozen=True)
class Seccion:
    periodo: str
    nrc: str
    codigo: str
    nombre: str
    tipo: str
    paralelo: str
    creditos: int
    cupos: int
    inscritos: int
    lugar: str
    reuniones: tuple[Meeting, ...]
    docente: str = ""  # nombre publicado por el catálogo (excepción de AGENTS.md); nunca correo ni ID

    @property
    def componente(self) -> str:
        """Teoría, Ejercicios o Laboratorio; los demás tipos son de la materia completa."""
        return self.tipo if self.tipo in COMPONENTES else "Teoría"

    @property
    def disponibles(self) -> int:
        return max(0, self.cupos - self.inscritos)

    @property
    def llena(self) -> bool:
        return self.inscritos >= self.cupos


@dataclass(frozen=True)
class Periodo:
    codigo: str
    nombre: str
    fuente: str
    consultado: str
    secciones: tuple[Seccion, ...]


@dataclass
class Catalogo:
    mallas: dict[str, Malla]
    nombres: dict[str, str]
    periodos: dict[str, Periodo]
    fuentes: dict[str, str] = field(default_factory=dict)


def _hora(texto: str) -> int:
    m = re.fullmatch(r"(\d{1,2}):?(\d{2})", texto.strip())
    if not m:
        raise ValueError(f"hora inválida: {texto!r}")
    return int(m.group(1)) * 60 + int(m.group(2))


def reuniones_de(horarios: list[dict]) -> tuple[Meeting, ...]:
    salida = []
    for h in horarios:
        inicio, fin = _hora(h["inicio"]), _hora(h["fin"])
        for letra in h["dias"]:
            if letra not in DIAS:
                raise ValueError(f"día desconocido: {letra!r}")
            salida.append(Meeting(DIAS.index(letra), inicio, fin))
    return tuple(sorted(salida))


def construir_malla(carrera: str, datos: dict, version: str) -> Malla:
    materias = []
    for c in datos["courses"]:
        arbol = analizar(c.get("req", ""))
        materias.append(Materia(c["code"], c["name"], int(c["credits"]), str(c["sem"]),
                                c.get("req", ""), arbol, a_grupos(arbol), bool(c.get("placeholder"))))
    propios = {m.codigo for m in materias}
    externos: dict[str, None] = {}
    for m in materias:
        for codigo in codigos(m.arbol):
            if codigo not in propios:
                externos.setdefault(codigo)
    carreras = frozenset({carrera})
    registros = [CourseRule(m.codigo, carreras, m.grupos, known=True) for m in materias]
    # Alternativas fuera de la malla (p. ej. MAT 1301) y condiciones (ESLEXO>=n):
    # se registran para que el grafo valide los códigos, sin inventar sus reglas.
    for codigo in externos:
        registros.append(CourseRule(codigo, carreras, (), known=es_condicion(codigo)))
    reglas = CurriculumRules(version, registros)
    return Malla(carrera, datos.get("title", carrera), datos.get("modality", ""), tuple(materias), reglas,
                 frozenset(c for c in externos if es_condicion(c)))


def construir_periodo(datos: dict) -> Periodo:
    codigo = str(datos["periodo"])
    secciones = []
    for o in datos["ofertas"]:
        secciones.append(Seccion(codigo, str(o["nrc"]), o["codigo"], o["nombre"], o.get("tipo", ""),
                                 str(o.get("paralelo", "")), int(o.get("creditos", 0)), int(o.get("cupos", 0)),
                                 int(o.get("inscritos", 0)), o.get("lugar", ""), reuniones_de(o.get("horarios", [])),
                                 str(o.get("docente", "") or "")))
    return Periodo(codigo, datos.get("periodo_nombre", codigo), datos.get("fuente", ""),
                   datos.get("consultado", ""), tuple(secciones))


def cargar_json(ruta_mallas: Path | str | None = None, rutas_oferta: list[Path | str] | None = None) -> Catalogo:
    ruta_mallas = Path(ruta_mallas or RAIZ / "public/data/mallas.json")
    rutas_oferta = rutas_oferta or [RAIZ / "public/data/oferta.json"]
    mallas_json = json.loads(Path(ruta_mallas).read_text(encoding="utf-8"))
    version = f"malla-publica@{mallas_json.get('retrieved', 'sin-fecha')}"
    mallas = {car: construir_malla(car, d, version) for car, d in mallas_json["careers"].items()}
    nombres = dict(mallas_json.get("names", {}))
    for malla in mallas.values():
        for m in malla.materias:
            nombres.setdefault(m.codigo, m.nombre)
    periodos = {}
    for ruta in rutas_oferta:
        p = construir_periodo(json.loads(Path(ruta).read_text(encoding="utf-8")))
        periodos[p.codigo] = p
    fuentes = {"mallas": mallas_json.get("source", ""), "mallas_consultadas": mallas_json.get("retrieved", "")}
    return Catalogo(mallas, nombres, periodos, fuentes)
