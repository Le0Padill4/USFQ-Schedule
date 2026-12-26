"""Microbenchmark reproducible. Corre con la misma instalación y sin red en ambas revisiones."""
import statistics
import time

from benchmarks.bench_generation import build_instance
from domain.scheduling import Preferences, Stats, best_schedules_all, best_schedules_bnb


def medir():
    for franjas in (10, 110):
        p = build_instance(5, franjas, 14, Preferences(minimize_days=True, minimize_gaps=True), 5)
        referencia = best_schedules_all(p)
        tiempos = []
        for _ in range(7):
            st = Stats()
            inicio = time.perf_counter()
            horarios = best_schedules_bnb(p, st)
            tiempos.append((time.perf_counter() - inicio) * 1000)
            if horarios != referencia:
                raise AssertionError("Los resultados difieren de la enumeración CSP")
        print(f"franjas={franjas} mediana_ms={statistics.median(tiempos):.3f} "
              f"nodos={st.nodes} comprobaciones={st.conflict_checks} horarios={len(horarios)}")


if __name__ == "__main__":
    medir()
