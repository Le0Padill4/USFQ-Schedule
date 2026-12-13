"""Benchmark de carga y consultas del catálogo académico (bloque 2, mallas multicarrera).

Mide en proceso (sin red ni PostgreSQL), con el código de ``--raiz`` y las mallas de ``--mallas``:

* carga en frío del catálogo (``cargar_json``): tiempo (sin tracemalloc) y memoria (pasada aparte);
* ``carreras()``, ``malla(c)`` (primer uso y en caliente) y ``elegibilidad(c, ...)``: p50/p95;
* construir todas las mallas (equivale a la carga ansiosa anterior) y la memoria resultante.

Para comparar antes/después, ejecuta el mismo script con el código anterior (un ``git worktree``)
y con el actual; los dos usan solo funciones que existen en ambas versiones::

    git worktree add ../antes evolucion/b1-infra-seguridad
    python benchmarks/catalogo_multicarrera.py --raiz ../antes --etiqueta "antes (v1, 2 carreras)"
    python benchmarks/catalogo_multicarrera.py --etiqueta "después (66 carreras)"

Imprime una fila Markdown por medición y, con ``--json``, el detalle.
"""
from __future__ import annotations

import argparse
import gc
import json
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ESL = ["ESL 0001", "ESL 0002", "ESL 0003"]


def percentiles(muestras_ms: list[float]) -> dict:
    orden = sorted(muestras_ms)
    p95 = orden[min(len(orden) - 1, round(0.95 * (len(orden) - 1)))]
    return {"p50_ms": round(statistics.median(orden), 3), "p95_ms": round(p95, 3), "n": len(orden)}


def cronometrar(fn, repeticiones: int) -> dict:
    muestras = []
    for _ in range(repeticiones):
        t = time.perf_counter()
        fn()
        muestras.append((time.perf_counter() - t) * 1000)
    return percentiles(muestras)


def medir(raiz: Path, mallas: Path | None, repeticiones: int, carrera_extra: str | None) -> dict:
    sys.path.insert(0, str(raiz))
    from services import ServicioAcademico
    from services.catalogo import cargar_json

    ruta = mallas or raiz / "public/data/mallas.json"
    oferta = [raiz / "public/data/oferta.json"]
    # Tiempo y memoria en pasadas separadas: tracemalloc multiplica los tiempos.
    cargas = []
    for _ in range(max(5, repeticiones // 10)):
        gc.collect()
        t = time.perf_counter()
        cat = cargar_json(ruta, oferta)
        cargas.append((time.perf_counter() - t) * 1000)
    s = ServicioAcademico(cat)
    carreras = [c["id"] for c in s.carreras()["carreras"]]
    periodo = max(cat.periodos)
    r = {
        "carreras": len(carreras),
        "materias": sum(c["materias"] for c in s.carreras()["carreras"]),
        "carga en frío (oferta + mallas)": percentiles(cargas),
        "carreras()": cronometrar(s.carreras, repeticiones),
    }
    primeros = {}
    for _ in range(5):
        s = ServicioAcademico(cargar_json(ruta, oferta))
        for c in ("1CMP", carrera_extra):
            if c in carreras:
                t = time.perf_counter()
                s.malla(c)
                primeros.setdefault(c, []).append((time.perf_counter() - t) * 1000)
    r["malla(1CMP) primer uso"] = percentiles(primeros["1CMP"])
    r["malla(1CMP) en caliente"] = cronometrar(lambda: s.malla("1CMP"), repeticiones)
    r["elegibilidad(1CMP)"] = cronometrar(lambda: s.elegibilidad("1CMP", ESL, periodo=periodo), repeticiones)
    if carrera_extra in primeros:
        r[f"malla({carrera_extra}) primer uso"] = percentiles(primeros[carrera_extra])
        r[f"elegibilidad({carrera_extra})"] = cronometrar(
            lambda: s.elegibilidad(carrera_extra, [], periodo=periodo), repeticiones)
    todas = []
    for _ in range(5):
        cat = cargar_json(ruta, oferta)
        t = time.perf_counter()
        for malla in cat.mallas.values():  # fuerza todas las mallas (equivale a la carga ansiosa)
            malla.materias  # noqa: B018
        todas.append((time.perf_counter() - t) * 1000)
    r["construir todas las mallas tras la carga"] = percentiles(todas)
    gc.collect()
    tracemalloc.start()
    cat = cargar_json(ruta, oferta)
    pico, tras_carga = tracemalloc.get_traced_memory()[1], tracemalloc.get_traced_memory()[0]
    ServicioAcademico(cat).malla("1CMP")
    con_una = tracemalloc.get_traced_memory()[0]
    for malla in cat.mallas.values():
        malla.materias  # noqa: B018
    con_todas = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    r["memoria (MB, tracemalloc)"] = {"pico_carga": round(pico / 2**20, 2), "tras_carga": round(tras_carga / 2**20, 2),
                                      "con_1CMP": round(con_una / 2**20, 2), "con_todas": round(con_todas / 2**20, 2)}
    return r


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--mallas", type=Path)
    p.add_argument("--repeticiones", type=int, default=200)
    p.add_argument("--carrera-extra", default="1ADM")
    p.add_argument("--etiqueta", default="")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    r = medir(a.raiz.resolve(), a.mallas, a.repeticiones, a.carrera_extra)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    etiqueta = a.etiqueta or str(a.raiz)
    print(f"\n### {etiqueta}: {r['carreras']} carreras, {r['materias']} entradas de malla\n")
    print("| Medición | p50 (ms) | p95 (ms) | Otro |")
    print("|---|---|---|---|")
    for nombre, v in r.items():
        if not isinstance(v, dict):
            continue
        otro = ", ".join(f"{k}={x}" for k, x in v.items() if k not in ("p50_ms", "p95_ms"))
        print(f"| {nombre} | {v.get('p50_ms', '')} | {v.get('p95_ms', '')} | {otro} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
