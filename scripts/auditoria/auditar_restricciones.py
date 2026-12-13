"""Auditoría reproducible de restricciones académicas para 1CMP y 1MAC.

Genera ``docs/auditoria_restricciones.md`` con:
- estructura de requisitos de cada malla (Y/O, condiciones, externos, cadenas);
- secuencia de inglés en varios escenarios;
- invariantes comprobados sobre estudiantes aleatorios (semilla fija):
  ninguna materia bloqueada se ofrece, se genera, se valida ni se agrega a mano.

    python scripts/auditoria/auditar_restricciones.py [--estudiantes 300] [--salida docs/auditoria_restricciones.md]
"""
from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from services import ErrorServicio, ServicioAcademico  # noqa: E402
from services.requisitos import es_condicion, evaluar  # noqa: E402


def profundidad(malla, codigo, memo):
    if codigo in memo:
        return memo[codigo]
    m = malla.materia(codigo)
    memo[codigo] = 0
    if m is None or not m.grupos:
        return 0
    d = 1 + max((profundidad(malla, c, memo) for g in m.grupos for c in g if not es_condicion(c)), default=0)
    memo[codigo] = d
    return d


def estructura(s: ServicioAcademico) -> list[str]:
    filas = ["| Carrera | Materias | Con requisito | Con O | Con Y de varios grupos | Condiciones de inglés/posgrado | "
             "Requisitos externos | Casillas genéricas | 0 créditos | Cadena más larga |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for car, malla in s.catalogo.mallas.items():
        ms = [m for m in malla.materias]
        propios = {m.codigo for m in ms}
        externos = sorted({c for m in ms for g in m.grupos for c in g if c not in propios and not es_condicion(c)})
        conds = sorted({c for m in ms for g in m.grupos for c in g if es_condicion(c)})
        memo: dict = {}
        filas.append(f"| {car} | {len(ms)} | {sum(1 for m in ms if m.grupos)} | "
                     f"{sum(1 for m in ms if any(len(g) > 1 for g in m.grupos))} | "
                     f"{sum(1 for m in ms if len(m.grupos) > 1)} | {', '.join(conds)} | {', '.join(externos)} | "
                     f"{sum(1 for m in ms if m.marcador)} | {sum(1 for m in ms if m.creditos == 0)} | "
                     f"{max(profundidad(malla, m.codigo, memo) for m in ms)} |")
    return filas


def ingles(s: ServicioAcademico) -> list[str]:
    escenarios = [("Sin niveles", [], 0), ("Inglés 1–3 aprobados", ["ESL 0001", "ESL 0002", "ESL 0003"], 0),
                  ("Exonerado hasta nivel 3", [], 3), ("Inglés 1–4 aprobados", [f"ESL 000{i}" for i in range(1, 5)], 0),
                  ("Exonerado hasta nivel 6", [], 6)]
    filas = ["| Escenario (1CMP) | ESL 0001 | ESL 0002 | ESL 0003 | ESL 0004 | ESL 0005 | ESL 0006 |",
             "|---|---|---|---|---|---|---|"]
    for nombre, apr, exo in escenarios:
        e = {m["codigo"]: m["estado"] for m in s.elegibilidad("1CMP", apr, ingles_exonerado=exo)["materias"]}
        filas.append(f"| {nombre} | " + " | ".join(e[f"ESL 000{i}"] for i in range(1, 7)) + " |")
    return filas


def estado_esperado(malla, mat, cumplidos: set[str]) -> str:
    """Estado calculado de forma independiente del servicio (no usa sus reglas de I1)."""
    if mat.codigo in cumplidos:
        return "aprobada"
    if not mat.requisito_conocido:
        return "desconocida"  # regla no interpretable o no consultada: nunca habilitada por omisión
    if mat.codigo in malla.info.get("ajustes_reglas", {}):
        cumple = all(any(c in cumplidos for c in g) for g in mat.grupos)  # regla ajustada (más estricta)
    else:
        cumple = evaluar(mat.arbol, cumplidos)
    return "habilitada" if cumple else "bloqueada"


def carreras_con_oferta(s: ServicioAcademico, periodo: str) -> list[str]:
    """Carreras con al menos una materia de su malla en la oferta cargada del período."""
    ofertadas = {x.codigo for x in s.catalogo.periodos[periodo].secciones}
    return sorted(c for c in s.catalogo.mallas if s.catalogo.mallas[c].materias
                  and any(m.codigo in ofertadas for m in s.catalogo.mallas[c].materias))


def invariantes(s: ServicioAcademico, n: int, semilla: int = 20261201,
                carreras: list[str] | None = None) -> tuple[list[str], dict]:
    rnd = random.Random(semilla)
    periodo = next(iter(s.catalogo.periodos))
    secciones = s.catalogo.periodos[periodo].secciones
    carreras = sorted(carreras) if carreras else carreras_con_oferta(s, periodo)
    cont = {"estudiantes": 0, "materias_revisadas": 0, "bloqueadas_vistas": 0, "generaciones": 0,
            "horarios_generados": 0, "rechazos_generador": 0, "rechazos_validar": 0, "rechazos_componentes": 0,
            "fallos": []}
    for i in range(n):
        car = rnd.choice(carreras)
        malla = s.catalogo.mallas[car]
        codigos = [m.codigo for m in malla.materias if not m.marcador]
        aprobadas = [c for c in codigos if rnd.random() < rnd.choice([0.1, 0.3, 0.6])]
        nivel_ingles = rnd.choice([0, 0, 0, 2, 3, 6])
        e = s.elegibilidad(car, aprobadas, ingles_exonerado=nivel_ingles)
        cumplidos = set(aprobadas) | {f"ESLEXO>={k}" for k in range(1, nivel_ingles + 1)}
        cont["estudiantes"] += 1
        bloqueadas = []
        for m in e["materias"]:
            cont["materias_revisadas"] += 1
            mat = malla.materia(m["codigo"])
            esperado = estado_esperado(malla, mat, cumplidos)
            if m["estado"] == "exonerada" and esperado == "habilitada":
                esperado = "exonerada"  # cubierta por ESLEXO según la propia malla
            if m["estado"] != esperado:
                cont["fallos"].append(f"{car} {m['codigo']}: {m['estado']} ≠ {esperado}")
            if m["estado"] == "bloqueada":
                bloqueadas.append(m["codigo"])
        cont["bloqueadas_vistas"] += len(bloqueadas)
        con_oferta = [c for c in bloqueadas if any(x.codigo == c for x in secciones)]
        if con_oferta:
            c = rnd.choice(con_oferta)
            try:
                s.generar_horarios(periodo, car, aprobadas, requeridas=[c], ingles_exonerado=nivel_ingles)
                cont["fallos"].append(f"generador aceptó la bloqueada {c}")
            except ErrorServicio as exc:
                cont["rechazos_generador"] += exc.codigo == "NOT_ELIGIBLE"
            nrc = next(x.nrc for x in secciones if x.codigo == c)
            v = s.validar_horario(periodo, car, [nrc], aprobadas, nivel_ingles)
            if any(p["tipo"] == "no_habilitada" for p in v["problemas"]):
                cont["rechazos_validar"] += 1
            else:
                cont["fallos"].append(f"validar aceptó la bloqueada {c}")
            try:
                s.componentes(periodo, car, nrc, aprobadas=aprobadas, ingles_exonerado=nivel_ingles)
                cont["fallos"].append(f"componentes aceptó la bloqueada {c}")
            except ErrorServicio:
                cont["rechazos_componentes"] += 1
        if i % 10 == 0:  # generación real con lo que esté habilitado
            try:
                r = s.generar_horarios(periodo, car, aprobadas, ingles_exonerado=nivel_ingles, k=3,
                                       preferencias={"minimize_days": True})
                cont["generaciones"] += 1
                habil = {m["codigo"] for m in e["materias"] if m["estado"] == "habilitada"}
                for h in r["horarios"]:
                    cont["horarios_generados"] += 1
                    for m in h["materias"]:
                        if m["codigo"] not in habil:
                            cont["fallos"].append(f"horario con {m['codigo']} no habilitada")
            except ErrorServicio as exc:
                if exc.codigo not in ("SEARCH_LIMIT", "TOO_MANY_COURSES"):
                    raise
    filas = [f"- Estudiantes aleatorios: {cont['estudiantes']} (semilla {semilla}); materias revisadas: "
             f"{cont['materias_revisadas']}; estados bloqueados vistos: {cont['bloqueadas_vistas']}.",
             "- Estado de cada materia = evaluación independiente de la expresión de la malla: "
             f"{'sin diferencias' if not any('≠' in f for f in cont['fallos']) else 'HAY DIFERENCIAS'}.",
             f"- Intentos de pedir una bloqueada al generador: rechazados {cont['rechazos_generador']}.",
             "- Validación manual de un NRC de una bloqueada: marcada `no_habilitada` "
             f"{cont['rechazos_validar']} veces.",
             f"- Selección de componentes de una bloqueada: rechazada {cont['rechazos_componentes']} veces.",
             f"- Generaciones sugeridas: {cont['generaciones']}, horarios: {cont['horarios_generados']}; "
             "ninguno incluye materias no habilitadas." if not any("horario con" in f for f in cont["fallos"])
             else "- **Hay horarios con materias no habilitadas.**",
             f"- Fallos: {len(cont['fallos'])}" + ("" if not cont["fallos"] else ": " + "; ".join(cont["fallos"][:10]))]
    return filas, cont


def restricciones_catalogo(s: ServicioAcademico) -> list[str]:
    periodo = next(iter(s.catalogo.periodos))
    secs = s.catalogo.periodos[periodo].secciones
    claves: dict[str, int] = {}
    for x in secs:
        for k, _ in x.restricciones:
            claves[k] = claves.get(k, 0) + 1
    filas = ["| Bloque del catálogo | NRC | Cómo se aplica |", "|---|---|---|"]
    como = {"campus_incluidos": "Se muestra; no se conoce el campus del estudiante (sin verificar).",
            "carreras_incluidos": "Se aplica: el NRC no se ofrece a otras carreras.",
            "carreras_excluidos": "Se aplica.",
            "clases_excluidos": "Se aplica si el estudiante declara su nivel; si no, aviso «sin verificar».",
            "clases_incluidos": "Igual que el anterior.",
            "colegios_incluidos": "Se muestra; no se conoce el colegio del estudiante (sin verificar)."}
    for k, n in sorted(claves.items()):
        filas.append(f"| `{k}` | {n} | {como.get(k, 'Se muestra; no se aplica (desconocido).')} |")
    return filas


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--estudiantes", type=int, default=300)
    p.add_argument("--salida", type=Path, default=RAIZ / "docs" / "auditoria_restricciones.md")
    a = p.parse_args(argv)
    s = ServicioAcademico()
    t = time.perf_counter()
    inv, cont = invariantes(s, a.estudiantes)
    dur = time.perf_counter() - t
    periodo = next(iter(s.catalogo.periodos.values()))
    texto = "\n".join([
        "# Auditoría de restricciones académicas (1CMP y 1MAC)", "",
        "Generado por `scripts/auditoria/auditar_restricciones.py` con la malla pública y la oferta "
        f"{periodo.codigo} (consultada {periodo.consultado}). Duración: {dur:.1f} s.", "",
        "## Estructura de requisitos", "", *estructura(s), "",
        "## Secuencia de inglés", "", *ingles(s), "",
        "Inglés 4 requiere `ESL 0003 | ESLEXO>=3`; Inglés 5 requiere `ESL 0004 | ESLEXO>=4`. "
        "Con Inglés 3 aprobado, Inglés 4 queda habilitado e Inglés 5 bloqueado.", "",
        "«Exonerada»: la malla acepta `ESLEXO>=k` en lugar de `ESL 000k`, así que con exoneración hasta k "
        "esos niveles no se ofrecen. Para el nivel 6 la malla no tiene esa equivalencia (`ESLEXO>=6` solo aparece en "
        "CMP 4004E junto a otras alternativas), por eso ESL 0006 sigue habilitado con exoneración 6: "
        "no se infiere lo que la malla no dice.", "",
        "## Invariantes comprobados", "", *inv, "",
        "## Restricciones de registro del catálogo", "", *restricciones_catalogo(s), "",
        "## Reglas que no se verifican (desconocidas)", "",
        "- Correquisitos: la malla pública no los publica.",
        "- Notas mínimas, requisitos de graduación y cupos reservados: no se modelan.",
        "- Equivalencias oficiales: solo las que declara el estudiante.",
        "- Restricciones de campus y colegio: se muestran, no se aplican.",
        "- Semántica oficial de «Agrupado con»: inferida (ver `docs/vinculos_componentes.md`).", ""])
    a.salida.write_text(texto, encoding="utf-8")
    print(texto)
    return 1 if cont["fallos"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
