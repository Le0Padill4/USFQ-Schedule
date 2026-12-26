"""Catálogo académico en memoria: mallas, oferta por período y fuentes.

Hoy se carga de los JSON publicados en ``public/data`` (malla pública y oferta
202620 sin datos de docentes). La etapa U2 lo cargará desde Postgres con el
mismo contrato. Aquí solo se traducen formatos; las reglas viven en ``domain/``.
"""
from __future__ import annotations

import json
import os
import re
import threading
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

from domain.curriculum_graph.rules import CourseRule, CurriculumRules
from domain.scheduling import Meeting

from .requisitos import Nodo, a_grupos, analizar, codigos, es_condicion

RAIZ = Path(__file__).resolve().parent.parent
DIAS = "LMXJVSD"  # 0 = lunes, como Meeting.day
# Orden de presentación de los componentes. Cada tipo del catálogo es un componente: en 202620 las
# materias con varios tipos combinan Teoría, Ejercicios y Laboratorio, o Servicios y Práctica (GST 2001).
COMPONENTES = ("Teoría", "Ejercicios", "Laboratorio", "Servicios", "Práctica")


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
    # Estado del requisito según la fuente: "verificado" (v1.0, revisado a mano), "publicado"
    # (leído de la malla digital), "sin_requisitos", "casilla", "no_interpretable" o "no_consultado".
    # Los dos últimos son reglas DESCONOCIDAS, no ausentes.
    estado_requisito: str = "verificado"
    notas_minimas: tuple[tuple[str, str], ...] = ()  # (código o prueba, nota mínima publicada)
    creditos_publicados: str = ""  # texto original cuando no es un entero (p. ej. "1,5")

    @property
    def requisito_conocido(self) -> bool:
        return self.estado_requisito not in ESTADOS_DESCONOCIDOS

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
    colegio: str = ""
    # Procedencia y verificación (fuente, consultado, verificacion, nombre_banner, ...).
    info: Mapping = field(default_factory=dict, compare=False, hash=False, repr=False)

    def materia(self, codigo: str) -> Materia | None:
        return next((m for m in self.materias if m.codigo == codigo), None)


ESTADOS_DESCONOCIDOS = frozenset({"no_interpretable", "no_consultado"})
INFO_CARRERA = ("nombre_banner", "titulos_otorgados", "titulo_publicado", "creditos_totales_publicados",
                "guia_especializacion", "fuente", "consultado", "verificacion", "avisos")


def resumen_carrera(carrera: str, datos: dict, version: str) -> dict:
    """Datos de la carrera calculables sin construir sus reglas (listados, búsqueda por colegio)."""
    cursos = datos.get("courses", [])
    return {"id": carrera, "titulo": datos.get("title", carrera), "modalidad": datos.get("modality", ""),
            "colegio": datos.get("colegio", ""), "materias": len(cursos),
            "semestres": len({str(c.get("sem")) for c in cursos}), "version": version,
            "verificacion": datos.get("verificacion", "verificada_manualmente"),
            "reglas_desconocidas": sum(1 for c in cursos if c.get("estado_requisito") in ESTADOS_DESCONOCIDOS)}


class MallasPerezosas(Mapping):
    """Mallas por carrera construidas al primer uso.

    Con ~70 carreras, construir todas las reglas en cada arranque en frío no es
    necesario: la mayoría de solicitudes usa una sola carrera. Es seguro entre
    hilos y conserva la interfaz de ``dict`` (``in``, ``[]``, ``values``).
    """

    def __init__(self, datos: dict[str, dict], version: str):
        self._datos = dict(datos)
        self._version = version
        self._hechas: dict[str, Malla] = {}
        self._lock = threading.Lock()

    def __getitem__(self, carrera: str) -> Malla:
        hecha = self._hechas.get(carrera)
        if hecha is not None:
            return hecha
        datos = self._datos[carrera]
        with self._lock:
            if carrera not in self._hechas:
                self._hechas[carrera] = construir_malla(carrera, datos, self._version)
            return self._hechas[carrera]

    def __contains__(self, carrera: object) -> bool:
        return carrera in self._datos

    def __iter__(self) -> Iterator[str]:
        return iter(self._datos)

    def __len__(self) -> int:
        return len(self._datos)

    @property
    def construidas(self) -> int:
        return len(self._hechas)

    def resumen(self, carrera: str) -> dict:
        return resumen_carrera(carrera, self._datos[carrera], self._version)

    def codigos_reales(self, carrera: str) -> set[str]:
        return {m["code"] for m in self._datos[carrera]["courses"] if not m.get("placeholder")}

    def nombres_por_codigo(self) -> dict[str, tuple[str, ...]]:
        """Todos los nombres con que las mallas publican cada código (sin construir reglas).

        Una misma materia puede llamarse distinto según la carrera (p. ej. ADM 3001); para buscar por
        nombre hay que conocerlos todos, no solo el primero.
        """
        if not hasattr(self, "_nombres"):
            vistos: dict[str, dict[str, None]] = {}
            for d in self._datos.values():
                for c in d.get("courses", ()):
                    if c.get("name"):
                        vistos.setdefault(c["code"], {})[c["name"]] = None
            self._nombres = {k: tuple(v) for k, v in vistos.items()}
        return self._nombres

    def carreras_con(self, codigo: str) -> list[str]:
        """Carreras cuya malla incluye ``codigo``, sin construir reglas."""
        return [car for car, d in self._datos.items() if any(c.get("code") == codigo for c in d.get("courses", ()))]


@dataclass(frozen=True)
class Seccion:
    periodo: str
    nrc: str
    codigo: str
    nombre: str
    tipo: str
    paralelo: str
    creditos: int
    cupos: int | None
    inscritos: int | None
    lugar: str
    reuniones: tuple[Meeting, ...]
    # Nombres publicados por el catálogo (excepción de AGENTS.md); nunca correo ni ID. Vacío = sin asignar.
    docentes: tuple[str, ...] = ()
    # Códigos de «Agrupado con» (campo `liga` del catálogo), en el orden publicado, y el texto original.
    vinculos: tuple[str, ...] = ()
    liga: str = ""
    # Bloques «X INCLUIDOS/EXCLUIDOS» del catálogo, valores originales.
    restricciones: tuple[tuple[str, tuple[str, ...]], ...] = ()

    modalidad: str = ""
    campus: str = ""
    codigo_catalogo: str = ""
    ubicaciones: tuple[tuple[Meeting, dict], ...] = ()
    sesion: str = ""
    bloques_publicados: tuple[dict, ...] = ()
    cupos_desglose: dict = field(default_factory=dict)

    @property
    def docente(self) -> str:
        return " / ".join(self.docentes)

    def restriccion(self, clave: str) -> tuple[str, ...]:
        return next((v for k, v in self.restricciones if k == clave), ())

    @property
    def componente(self) -> str:
        """El tipo publicado (Teoría, Ejercicios, Laboratorio, Práctica…); vacío se trata como Teoría."""
        return self.tipo or "Teoría"

    @property
    def disponibles(self) -> int | None:
        if self.cupos_desglose:
            return max(0, self.cupos_desglose["abiertos"] - self.cupos_desglose["abiertos_usados"])
        if self.cupos is None or self.inscritos is None:
            return None
        return max(0, self.cupos - self.inscritos)

    @property
    def llena(self) -> bool:
        return self.disponibles == 0


@dataclass(frozen=True)
class Periodo:
    codigo: str
    nombre: str
    fuente: str
    consultado: str
    secciones: tuple[Seccion, ...]


@dataclass
class Catalogo:
    mallas: Mapping[str, Malla]
    nombres: dict[str, str]
    periodos: dict[str, Periodo]
    fuentes: dict[str, str] = field(default_factory=dict)
    # Datos derivados e inmutables del catálogo (p. ej. nombres de carrera vistos en restricciones).
    # El catálogo se cachea por snapshot, así que se calculan una vez por instancia del servidor.
    derivados: dict = field(default_factory=dict, compare=False, repr=False)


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


def _ciclo(aristas: dict[str, set[str]]) -> list[str] | None:
    """Un ciclo dirigido (lista de nodos, el primero repetido al final) o ``None``."""
    color: dict[str, int] = {}
    for inicio in sorted(aristas):
        if color.get(inicio):
            continue
        pila = [(inicio, iter(sorted(aristas.get(inicio, ()))))]
        camino = [inicio]
        color[inicio] = 1
        while pila:
            nodo, hijos = pila[-1]
            siguiente = next(hijos, None)
            if siguiente is None:
                color[nodo] = 2
                pila.pop()
                camino.pop()
            elif color.get(siguiente) == 1:
                return camino[camino.index(siguiente):] + [siguiente]
            elif not color.get(siguiente):
                color[siguiente] = 1
                camino.append(siguiente)
                pila.append((siguiente, iter(sorted(aristas.get(siguiente, ())))))
    return None


def romper_ciclos(grupos: dict[str, tuple[tuple[str, ...], ...]],
                  semestre: dict[str, str]) -> tuple[dict[str, tuple[tuple[str, ...], ...]], dict[str, str]]:
    """Quita alternativas que cierran un ciclo de requisitos, solo si su grupo conserva otra.

    Ej. real (2026-12): ADM 2003 acepta MAK 3002 como una de siete alternativas y
    MAK 3002 exige ADM 2003. Las reglas de I1 rechazan cualquier ciclo en la unión de
    alternativas. Quitar una alternativa de un O hace la regla MÁS estricta, nunca
    más permisiva; cada ajuste se informa. Se prefiere la alternativa que está en un
    semestre igual o posterior al de la materia que la exige. Si un ciclo no se puede
    romper así, se devuelve con esas materias marcadas para tratarse como desconocidas.
    """
    grupos = {c: tuple(tuple(g) for g in gs) for c, gs in grupos.items()}
    ajustes: dict[str, str] = {}

    def orden(codigo: str) -> int:
        s = semestre.get(codigo, "")
        return int(s) if s.isdigit() else 99

    for _ in range(sum(len(g) for gs in grupos.values() for g in gs) + 1):
        aristas: dict[str, set[str]] = {}
        for curso, gs in grupos.items():
            for g in gs:
                for alt in g:
                    aristas.setdefault(alt, set()).add(curso)
        ciclo = _ciclo(aristas)
        if ciclo is None:
            return grupos, ajustes
        candidatas = []
        for alt, curso in zip(ciclo, ciclo[1:], strict=False):
            for i, g in enumerate(grupos.get(curso, ())):
                if alt in g and len(g) > 1:
                    candidatas.append((orden(alt) < orden(curso), -orden(alt), curso, alt, i))
        if not candidatas:
            for curso in ciclo:
                if curso in grupos:
                    ajustes[curso] = "requisitos circulares en la fuente: regla desconocida"
                    grupos[curso] = ()
            continue
        _, _, curso, alt, i = min(candidatas)
        g = grupos[curso][i]
        grupos[curso] = grupos[curso][:i] + (tuple(x for x in g if x != alt),) + grupos[curso][i + 1:]
        previo = ajustes.get(curso, "")
        texto = (f"no se considera {alt} como alternativa porque {alt} depende, directa o indirectamente, "
                 f"de {curso} (ciclo en la malla publicada); la regla queda más estricta")
        ajustes[curso] = f"{previo}; {texto}" if previo else texto
    raise ValueError("no se pudieron resolver los ciclos de requisitos")


def construir_malla(carrera: str, datos: dict, version: str) -> Malla:
    materias = []
    for c in datos["courses"]:
        arbol = analizar(c.get("req", ""))
        notas = tuple((str(k), str(v)) for k, v in sorted((c.get("notas_minimas") or {}).items()))
        materias.append(Materia(c["code"], c["name"], int(c["credits"]), str(c["sem"]),
                                c.get("req", ""), arbol, a_grupos(arbol), bool(c.get("placeholder")),
                                c.get("estado_requisito", "verificado"), notas,
                                str(c.get("creditos_publicados", ""))))
    propios = {m.codigo for m in materias}
    externos: dict[str, None] = {}
    for m in materias:
        for codigo in codigos(m.arbol):
            if codigo not in propios:
                externos.setdefault(codigo)
    carreras = frozenset({carrera})
    grupos, ajustes = romper_ciclos({m.codigo: m.grupos for m in materias}, {m.codigo: m.semestre for m in materias})
    if ajustes:
        materias = [replace(m, grupos=grupos[m.codigo],
                            estado_requisito="no_interpretable" if not grupos[m.codigo] and m.grupos
                            else m.estado_requisito)
                    if m.codigo in ajustes else m for m in materias]
    # Un requisito no interpretable o no consultado es DESCONOCIDO: la materia queda
    # "desconocida", nunca habilitada por omisión.
    registros = [CourseRule(m.codigo, carreras, m.grupos, known=m.requisito_conocido) for m in materias]
    # Alternativas fuera de la malla (p. ej. MAT 1301) y condiciones (ESLEXO>=n):
    # se registran para que el grafo valide los códigos, sin inventar sus reglas.
    for codigo in externos:
        registros.append(CourseRule(codigo, carreras, (), known=es_condicion(codigo)))
    reglas = CurriculumRules(version, registros)
    info = {k: datos[k] for k in INFO_CARRERA if k in datos}
    if datos.get("cohortes"):
        from .cohortes import version_carrera
        info["cohortes"] = datos["cohortes"]
        info["version_carrera"] = version_carrera(datos)
    if ajustes:
        info["ajustes_reglas"] = dict(sorted(ajustes.items()))
    return Malla(carrera, datos.get("title", carrera), datos.get("modality", ""), tuple(materias), reglas,
                 frozenset(c for c in externos if es_condicion(c)), datos.get("colegio", ""), info)


def catalogo_de_mallas(mallas_json: dict, periodos: dict[str, Periodo]) -> Catalogo:
    """Catálogo con mallas perezosas; los nombres salen del JSON sin construir reglas."""
    version = f"malla-publica@{mallas_json.get('retrieved', 'sin-fecha')}"
    nombres = dict(mallas_json.get("names", {}))
    for datos in mallas_json["careers"].values():
        for c in datos.get("courses", ()):
            nombres.setdefault(c["code"], c["name"])
    fuentes = {"mallas": mallas_json.get("source", ""), "mallas_consultadas": mallas_json.get("retrieved", "")}
    return Catalogo(MallasPerezosas(mallas_json["careers"], version), nombres, periodos, fuentes)


def _docentes(o: dict) -> tuple[str, ...]:
    if isinstance(o.get("docentes"), list):
        return tuple(str(d).strip() for d in o["docentes"] if str(d).strip())
    texto = str(o.get("docente", "") or "")
    return tuple(d.strip() for d in texto.split(" / ") if d.strip())


def construir_periodo(datos: dict) -> Periodo:
    codigo = str(datos["periodo"])
    secciones = []
    for o in datos["ofertas"]:
        restr = o.get("restricciones") or {}
        ubicaciones = tuple(
            (meeting, ubicacion)
            for bloque, ubicacion in zip(o.get("horarios", []), o.get("ubicaciones", []), strict=False)
            for meeting in reuniones_de([bloque])
        )
        secciones.append(Seccion(codigo, str(o["nrc"]), o["codigo"], o["nombre"], o.get("tipo", ""),
                                 str(o.get("paralelo", "")), int(o.get("creditos", 0)), o.get("cupos"),
                                 o.get("inscritos"), o.get("lugar", ""), reuniones_de(o.get("horarios", [])),
                                 _docentes(o), tuple(o.get("vinculos") or ()), str(o.get("liga", "") or ""),
                                 tuple((k, tuple(v)) for k, v in sorted(restr.items())),
                                 o.get("modalidad", ""), o.get("campus", ""), o.get("codigo_catalogo", ""),
                                 ubicaciones, o.get("sesion", ""), tuple(o.get("bloques_publicados", ())),
                                 o.get("cupos_desglose", {})))
    return Periodo(codigo, datos.get("periodo_nombre", codigo), datos.get("fuente", ""),
                   datos.get("consultado", ""), tuple(secciones))


def cargar_json(ruta_mallas: Path | str | None = None, rutas_oferta: list[Path | str] | None = None) -> Catalogo:
    ruta_mallas = Path(ruta_mallas or RAIZ / "public/data/mallas.json")
    # Por defecto, la oferta del repositorio (docentes sintéticos). USFQ_OFERTA apunta a una
    # importación privada (p. ej. data/privado/oferta_202620.json, ignorada por git).
    privada = os.environ.get("USFQ_OFERTA")
    rutas_oferta = rutas_oferta or ([Path(x) for x in privada.split(os.pathsep) if x] if privada
                                    else [RAIZ / "public/data/oferta.json"])
    mallas_json = json.loads(Path(ruta_mallas).read_text(encoding="utf-8"))
    periodos = {}
    for ruta in rutas_oferta:
        p = construir_periodo(json.loads(Path(ruta).read_text(encoding="utf-8")))
        periodos[p.codigo] = p
    return catalogo_de_mallas(mallas_json, periodos)
