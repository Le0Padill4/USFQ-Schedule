"""Profile eligibility: scan vs counters, measured only on synthetic snapshots."""
import csv
import json
from pathlib import Path
import platform
import random
import statistics
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from domain.curriculum_graph import CourseGraph
from experimentos.i1_habilitadas.candidates import CurriculumSnapshot, ScanningEligibility, CounterEligibility
from experimentos.i1_dependencias import benchmark as drawing

SIZES = (64, 256, 1024, 4096)
SCENARIOS = ("perfil_activo", "perfiles_efimeros")
REPETITIONS = 3
SEED = 20261127


def curriculum(size):
    graph = CourseGraph()
    for index in range(size):
        code = f"SYN-{index:05}"
        graph.add_course(code, prerequisites_known=index % 13 != 0)
        if index >= 4:
            graph.add_prerequisite(f"SYN-{(index - 1) // 2:05}", code)
            graph.add_prerequisite(f"SYN-{index - 4:05}", code)
    return graph


def workload(size, scenario):
    rng = random.Random(SEED + size)
    codes = [f"SYN-{index:05}" for index in range(size)]
    sessions = []
    for _ in range(1 if scenario == "perfil_activo" else 32):
        initial = tuple(sorted(rng.sample(codes, size // 3)))
        passed = set(initial)
        actions = []
        for step in range(400 if scenario == "perfil_activo" else 3):
            query = rng.random() >= 0.20 if scenario == "perfil_activo" else step == 2
            if query:
                actions.append(("query", None))
            else:
                code = rng.choice(codes)
                if code in passed:
                    actions.append(("remove", code))
                    passed.remove(code)
                else:
                    actions.append(("add", code))
                    passed.add(code)
        sessions.append((initial, actions))
    return sessions


def oracle(graph, sessions):
    responses = []
    for initial, actions in sessions:
        passed = set(initial)
        for action, code in actions:
            if action == "query":
                responses.append(graph.eligible_courses(passed))
            elif action == "add":
                passed.add(code)
            else:
                passed.remove(code)
    return responses


def run(candidate, snapshot, sessions):
    responses = []
    initialization = operations = 0
    for initial, actions in sessions:
        start = perf_counter_ns()
        profile = candidate(snapshot, initial)
        ready = perf_counter_ns()
        for action, code in actions:
            if action == "query":
                responses.append(profile.eligible())
            elif action == "add":
                profile.add_passed(code)
            else:
                profile.remove_passed(code)
        end = perf_counter_ns()
        initialization += ready - start
        operations += end - ready
        profile.check_invariants()  # excluded from timing
    return responses, {"initialization_ns": initialization, "operations_ns": operations,
                       "total_ns": initialization + operations}


def main():
    output = Path(__file__).resolve().parent / "resultados"
    output.mkdir(exist_ok=True)
    raw, medians = [], []
    for scenario in SCENARIOS:
        for size in SIZES:
            graph = curriculum(size)
            snapshot = CurriculumSnapshot.from_graph(graph)  # common setup, excluded
            sessions = workload(size, scenario)
            expected = oracle(graph, sessions)  # correctness outside timing
            candidates = [("barrido", ScanningEligibility), ("contadores", CounterEligibility)]
            for _, candidate in candidates:
                warm, _ = run(candidate, snapshot, sessions)
                assert warm == expected
            for repetition in range(REPETITIONS):
                order = candidates if repetition % 2 == 0 else list(reversed(candidates))
                for name, candidate in order:
                    responses, metrics = run(candidate, snapshot, sessions)
                    assert responses == expected, "Candidate disagrees with CourseGraph"
                    raw.append({"scenario": scenario, "size": size, "candidate": name,
                                "repetition": repetition + 1, "profiles": len(sessions),
                                "operations": sum(len(actions) for _, actions in sessions),
                                "queries": len(expected), **metrics})
            for name, _ in candidates:
                samples = [row for row in raw if row["scenario"] == scenario and row["size"] == size and row["candidate"] == name]
                medians.append({"scenario": scenario, "size": size, "candidate": name,
                                **{metric: int(statistics.median(row[metric] for row in samples))
                                   for metric in ("initialization_ns", "operations_ns", "total_ns")}})
    for filename, rows in (("mediciones.csv", raw), ("medianas.csv", medians)):
        with (output / filename).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    metadata = {"python": platform.python_version(), "os": platform.system(), "machine": platform.machine(),
                "seed": SEED, "sizes": SIZES, "repetitions": REPETITIONS,
                "common_curriculum_setup_measured": False, "profile_initialization_measured": True,
                "updates_measured": True, "memory_measured": False, "scope": "I1 snapshot eligibility only"}
    (output / "entorno.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    # Reuse the existing local SVG renderer only; names are adapted for plotting.
    drawing.SIZES = SIZES
    drawing.SCENARIOS = dict.fromkeys(SCENARIOS)
    plot_rows = [{**row, "candidate": "recorrido" if row["candidate"] == "barrido" else "cache"} for row in medians]
    target = output / "habilitadas.svg"
    drawing.plot(plot_rows, target)
    svg = target.read_text(encoding="utf-8")
    svg = svg.replace("Dependencias transitivas", "Materias habilitadas")
    svg = svg.replace("Tiempo total incluye construir el grafo y mantener / invalidar caché.",
                      "Incluye inicialización de perfiles y cambios de aprobadas; malla común excluida.")
    svg = svg.replace("Rojo: recorrido bajo demanda", "Rojo: barrido de prerrequisitos")
    svg = svg.replace("Verde: caché por consulta, invalidación total", "Verde: contadores incrementales por perfil")
    target.write_text(svg, encoding="utf-8")
    print(f"{len(raw)} mediciones, {len(medians)} medianas; respuestas iguales a CourseGraph e invariantes correctos.")
    for scenario in SCENARIOS:
        for size in SIZES:
            rows = [row for row in medians if row["scenario"] == scenario and row["size"] == size]
            print(f'{scenario}, n={size}: menor mediana = {min(rows, key=lambda row: row["total_ns"])["candidate"]}')


if __name__ == "__main__":
    main()
