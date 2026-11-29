"""Reproducible I1 experiment: on-demand traversal vs invalidated query cache.

Run from repo root: python experimentos/i1_dependencias/benchmark.py
Only stdlib. All data are synthetic. This is ONE operation, not the full rubric.
"""
import csv
import json
from pathlib import Path
import platform
import random
import statistics
import sys
from time import perf_counter_ns
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from domain.curriculum_graph import CourseGraph  # noqa: E402

SIZES = (32, 64, 128, 256)
REPETITIONS = 3
OPERATIONS = 1500
SEED = 20261125
SCENARIOS = {"consultas_repetidas": 0.02, "cambios_frecuentes": 0.70}


def synthetic_graph(size):
    graph = CourseGraph()
    for index in range(size):
        graph.add_course(f"SYN-{index:04}", prerequisites_known=True)
        if index:
            graph.add_prerequisite(f"SYN-{index-1:04}", f"SYN-{index:04}")
    return graph


def trace_for(size, scenario):
    rng = random.Random(SEED + size)
    trace = []
    for _ in range(OPERATIONS):
        if rng.random() < SCENARIOS[scenario]:
            index = rng.randrange(size - 1)
            trace.append(("toggle", f"SYN-{index:04}", f"SYN-{index+1:04}"))
        else:
            index = rng.randrange(max(0, size - 4), size) if scenario == "consultas_repetidas" else rng.randrange(size)
            trace.append(("query", f"SYN-{index:04}", None))
    return trace


def run_candidate(size, trace, cached):
    start = perf_counter_ns()
    graph = synthetic_graph(size)
    built = perf_counter_ns()
    cache = {}
    active_edges = set(graph.edges)
    output = []
    hits = 0
    for action, first, second in trace:
        if action == "toggle":
            edge = (first, second)
            if edge in active_edges:
                graph.remove_prerequisite(first, second)
                active_edges.remove(edge)
            else:
                graph.add_prerequisite(first, second)
                active_edges.add(edge)
            if cached:
                cache.clear()  # included in measured maintenance cost
        else:
            if cached and first in cache:
                result = cache[first]
                hits += 1
            else:
                result = graph.dependencies(first)
                if cached:
                    cache[first] = result
            output.append(result)
    finished = perf_counter_ns()
    graph.check_invariants()  # validation outside measured interval
    return output, {"construction_ns": built - start, "operations_ns": finished - built,
                    "total_ns": finished - start, "cache_hits": hits}


def plot(rows, target):
    width, height = 920, 440
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<style>text{font:13px sans-serif;fill:#25334b}.title{font-size:18px;font-weight:bold}</style>',
           '<text x="30" y="30" class="title">Dependencias transitivas · mediana de 3 repeticiones</text>',
           '<text x="30" y="52">Tiempo total incluye construir el grafo y mantener / invalidar caché.</text>']
    for panel, scenario in enumerate(SCENARIOS):
        left, top, chart_w, chart_h = 65 + panel * 450, 100, 340, 240
        values = [row for row in rows if row["scenario"] == scenario]
        maximum = max(row["total_ns"] / 1e6 for row in values) * 1.15
        svg.append(f'<text x="{left}" y="{top-20}">{escape(scenario.replace("_", " "))}</text>')
        for tick in range(5):
            y = top + chart_h - tick / 4 * chart_h
            svg.extend([f'<line x1="{left}" y1="{y}" x2="{left+chart_w}" y2="{y}" stroke="#e0e5eb"/>',
                        f'<text x="{left-8}" y="{y+4}" text-anchor="end">{maximum*tick/4:.1f}</text>'])
        for index, size in enumerate(SIZES):
            x = left + index / (len(SIZES) - 1) * chart_w
            svg.append(f'<text x="{x}" y="{top+chart_h+22}" text-anchor="middle">{size}</text>')
        for candidate, color in (("recorrido", "#ad1738"), ("cache", "#286d65")):
            points = []
            for index, size in enumerate(SIZES):
                row = next(row for row in values if row["candidate"] == candidate and row["size"] == size)
                x = left + index / (len(SIZES) - 1) * chart_w
                y = top + chart_h * (1 - row["total_ns"] / 1e6 / maximum)
                points.append(f"{x},{y}")
                svg.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>')
            svg.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>')
        svg.append(f'<text x="{left}" y="{top+chart_h+45}">Vértices (espaciado por duplicación) · eje Y: ms</text>')
    svg.extend(['<text x="65" y="425" fill="#ad1738">Rojo: recorrido bajo demanda</text>',
                '<text x="380" y="425" fill="#286d65">Verde: caché por consulta, invalidación total</text>', '</svg>'])
    target.write_text("\n".join(svg), encoding="utf-8")


def main():
    destination = Path(__file__).resolve().parent / "resultados"
    destination.mkdir(exist_ok=True)
    raw, summary = [], []
    for scenario in SCENARIOS:
        for size in SIZES:
            trace = trace_for(size, scenario)
            expected, _ = run_candidate(size, trace, False)  # untimed warm-up/correctness baseline
            for repetition in range(REPETITIONS):
                # Alternate ordering to reduce systematic warm-up/order effects.
                for cached in ([False, True] if repetition % 2 == 0 else [True, False]):
                    output, metrics = run_candidate(size, trace, cached)
                    assert output == expected, "Candidates returned different dependencies"
                    raw.append({"scenario": scenario, "size": size, "candidate": "cache" if cached else "recorrido",
                                "repetition": repetition + 1, "operations": len(trace),
                                "queries": sum(action == "query" for action, _, _ in trace), **metrics})
            for candidate in ("recorrido", "cache"):
                samples = [row for row in raw if row["scenario"] == scenario and row["size"] == size and row["candidate"] == candidate]
                summary.append({"scenario": scenario, "size": size, "candidate": candidate,
                                **{key: int(statistics.median(row[key] for row in samples)) for key in ("construction_ns", "operations_ns", "total_ns", "cache_hits")}})
    for name, rows in (("mediciones.csv", raw), ("medianas.csv", summary)):
        with (destination / name).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    metadata = {"python": platform.python_version(), "os": platform.system(), "os_release": platform.release(),
                "machine": platform.machine(), "seed": SEED, "repetitions": REPETITIONS,
                "sizes": SIZES, "operations_per_trace": OPERATIONS,
                "scenarios_mutation_probability": SCENARIOS,
                "scope": "I1 graph only, one operation; not full-engine benchmark", "memory_measured": False}
    (destination / "entorno.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    plot(summary, destination / "dependencias.svg")
    print(f"{len(raw)} mediciones, {len(summary)} medianas. Respuestas equivalentes e invariantes comprobados.")
    for scenario in SCENARIOS:
        for size in SIZES:
            rows = [row for row in summary if row["scenario"] == scenario and row["size"] == size]
            best = min(rows, key=lambda row: row["total_ns"])
            print(f'{scenario}, n={size}: menor mediana total = {best["candidate"]}')


if __name__ == "__main__":
    main()
