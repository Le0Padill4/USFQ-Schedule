"""Benchmark reproducible del generador con la oferta 202620 (sin modificar el motor).

Mide, para branch and bound (B&B) y la referencia CSP + heap Top-K del dominio:
nodos, cotas, podas, horarios completos evaluados, chequeos de cruce, tiempo y memoria pico,
variando K, preferencias, número de opcionales y el orden de las materias.
Comprueba que B&B y la referencia devuelven los mismos puntajes.

    python benchmarks/generador_bnb.py [--salida docs/benchmarks_generador.md] [--repeticiones 3]
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import domain.scheduling.optimize as optimize  # noqa: E402
from services import ErrorServicio, ServicioAcademico  # noqa: E402

PRIMER = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"]
OPC = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401", "CMP 1101", "ARL 1001", "ARL 1002"]


class Contador:
    """Cuenta horarios completos puntuados envolviendo score_schedule (no cambia el resultado)."""

    def __init__(self):
        self.n = 0
        self.original = optimize.score_schedule

    def __enter__(self):
        def envuelto(nrcs, problema):
            self.n += 1
            return self.original(nrcs, problema)
        optimize.score_schedule = envuelto
        import services.academico as academico
        self._acad = academico.score_schedule
        academico.score_schedule = envuelto
        return self

    def __exit__(self, *a):
        optimize.score_schedule = self.original
        import services.academico as academico
        academico.score_schedule = self._acad


def medir(s, repeticiones, **kw):
    tiempos, r, picos, evaluados = [], None, [], 0
    for _ in range(repeticiones):
        tracemalloc.start()
        t = time.perf_counter()
        with Contador() as c:
            try:
                r = s.generar_horarios("202620", "1CMP", [], **kw)
            except ErrorServicio as e:
                tracemalloc.stop()
                return {"error": e.codigo}
        tiempos.append(time.perf_counter() - t)
        picos.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
        evaluados = c.n
    e = r["estadisticas"]
    return {"estado": r["estado"], "nodos": e["nodos"], "podas": e["podas"], "cotas": e["cotas"],
            "evaluados": evaluados, "cruces": e["chequeos_de_cruce"], "ms": statistics.median(tiempos) * 1000,
            "mib": max(picos) / 2 ** 20, "puntajes": [h["puntaje"] for h in r["horarios"]],
            "opciones": e["opciones_por_materia"]}


def fila(nombre, m):
    if "error" in m:
        return f"| {nombre} | {m['error']} | | | | | | | |"
    return (f"| {nombre} | {m['estado']} | {m['nodos']} | {m['podas']} | {m['evaluados']} | {m['cruces']} | "
            f"{m['ms']:.0f} | {m['mib']:.1f} | {m['puntajes'][:3]} |")


CAB = ["| Caso | Estado | Nodos | Podas | Horarios evaluados | Chequeos de cruce | ms (mediana) | MiB pico "
       "| Mejores puntajes |",
       "|---|---|---|---|---|---|---|---|---|"]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--salida", type=Path, default=RAIZ / "docs" / "benchmarks_generador.md")
    p.add_argument("--repeticiones", type=int, default=3)
    a = p.parse_args(argv)
    s = ServicioAcademico()
    rep = a.repeticiones
    sec = []

    # 1. B&B frente a la referencia (CSP + heap) con 5 obligatorias.
    filas, coinciden = list(CAB), True
    for pref_nombre, pref in [("sin preferencias", {}), ("menos días", {"minimize_days": True}),
                              ("menos huecos", {"minimize_gaps": True}), ("viernes libre", {"free_day": 4})]:
        b = medir(s, rep, requeridas=PRIMER, k=5, preferencias=pref, metodo="branch_and_bound")
        c = medir(s, rep, requeridas=PRIMER, k=5, preferencias=pref, metodo="backtracking")
        coinciden &= b.get("puntajes") == c.get("puntajes")
        filas += [fila(f"B&B · 5 obligatorias · {pref_nombre}", b),
                  fila(f"CSP+heap · 5 obligatorias · {pref_nombre}", c)]
    sec += ["## B&B frente a la referencia CSP + heap Top-K", "", *filas, "",
            f"Puntajes de B&B y de la referencia: {'iguales en todos los casos' if coinciden else 'DIFERENTES'}.", ""]

    # 2. Influencia de K.
    filas = list(CAB)
    for k in (1, 5, 10, 20, 50):
        m = medir(s, rep, requeridas=PRIMER, k=k, preferencias={"minimize_gaps": True})
        filas.append(fila(f"K={k} · menos huecos", m))
    sec += ["## Influencia de K (5 obligatorias, menos huecos)", "", *filas, ""]

    # 3. Influencia de las opcionales.
    filas = list(CAB)
    for n in (4, 5, 6, 7, 8):
        for pref_nombre, pref in [("sin preferencias", {}), ("menos días", {"minimize_days": True})]:
            m = medir(s, 1, opcionales=OPC[:n], k=10, preferencias=pref)
            filas.append(fila(f"{n} opcionales · {pref_nombre}", m))
    sec += ["## Influencia del número de opcionales (K=10)", "", *filas, ""]

    # 4. Orden de las materias (experimento: el motor respeta el orden pedido).
    filas = list(CAB)
    base = medir(s, rep, requeridas=PRIMER, k=5, preferencias={"minimize_gaps": True})
    orden = [c for _, c in sorted(zip(base["opciones"], PRIMER, strict=True))]
    inverso = list(reversed(orden))
    ordenes = [("orden pedido", PRIMER), ("menos opciones primero", orden), ("más opciones primero", inverso)]
    for nombre, lista in ordenes:
        m = medir(s, rep, requeridas=lista, k=5, preferencias={"minimize_gaps": True})
        filas.append(fila(f"{nombre} {lista}", m))
    sec += ["## Orden de las materias (5 obligatorias, menos huecos, K=5)", "", *filas, ""]

    texto = "\n".join(["# Benchmarks del generador", "",
                       f"Generado por `benchmarks/generador_bnb.py` con la oferta 202620 "
                       f"({rep} repeticiones, mediana).",
                       f"Python {sys.version.split()[0]}. Tiempos del entorno de desarrollo; "
                       "sirven para comparar casos "
                       "entre sí, no como cifra absoluta.", "", *sec])
    a.salida.write_text(texto.rstrip("\n") + "\n", encoding="utf-8")
    print(texto)
    return 0 if coinciden else 1


if __name__ == "__main__":
    raise SystemExit(main())
