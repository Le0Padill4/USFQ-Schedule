"""Benchmark del generador antes/después del bloque 3, con la oferta 202620 y la malla 1CMP.

Ejecuta los mismos escenarios con el código de ``--raiz``. Los escenarios «comunes» solo usan
parámetros que existen en ambas versiones; los «b3» usan los nuevos y se omiten (con aviso) si
la versión no los acepta. No imprime nombres de docentes: el preferido se elige por posición.

    git worktree add ../antes-b3 evolucion/b2-mallas-multicarrera
    python benchmarks/generador_b3.py --raiz ../antes-b3 --etiqueta antes
    python benchmarks/generador_b3.py --etiqueta después

Imprime filas Markdown: escenario, estado, horarios, mejor puntaje, nodos, sugerencias y p50/p95 en ms.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

ESL = ["ESL 0001", "ESL 0002", "ESL 0003"]
PRIMER = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"]
SEIS_OPC = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401", "CMP 1101"]


def escenarios(docente: str) -> list[tuple[str, str, dict]]:
    huecos = {"minimize_gaps": True}
    return [
        ("comun", "5 obligatorias · sin preferencias", {"requeridas": PRIMER, "k": 5}),
        ("comun", "5 obligatorias · menos huecos", {"requeridas": PRIMER, "k": 5, "preferencias": huecos}),
        ("comun", "5 obligatorias · viernes bloqueado", {"requeridas": PRIMER, "k": 5, "dias_bloqueados": [4]}),
        ("comun", "6 opcionales · menos huecos · K=10",
         {"opcionales": SEIS_OPC, "k": 10, "preferencias": huecos}),
        ("comun", "5 obligatorias · docente preferido (obligatorio)",
         {"requeridas": PRIMER, "k": 5, "profesores_preferidos": [docente]}),
        ("comun", "5 obligatorias · K=50", {"requeridas": PRIMER, "k": 50}),
        ("b3", "5 obligatorias · docente preferido (preferencia)",
         {"requeridas": PRIMER, "k": 5, "profesores_preferidos": [docente],
          "modo_profesores": {"preferidos": "preferencia"}}),
        ("b3", "5 obligatorias · salida 17:30 (obligatoria)", {"requeridas": PRIMER, "k": 5, "hora_salida": "17:30"}),
        ("b3", "5 obligatorias · salida 12:00 → infactible + sugerencias",
         {"requeridas": PRIMER, "k": 5, "hora_salida": "12:00"}),
        ("b3", "5 obligatorias · entrada 09:00 (preferencia)",
         {"requeridas": PRIMER, "k": 5, "hora_entrada": "09:00", "modo_horario": "preferencia"}),
        ("b3", "5 obligatorias · diversidad K=5", {"requeridas": PRIMER, "k": 5, "diversidad": True}),
        ("b3", "6 opcionales · sin preferencias · tiempo máximo 500 ms",
         {"opcionales": SEIS_OPC, "k": 10, "tiempo_maximo_ms": 500}),
    ]


def medir(raiz: Path, repeticiones: int, etiqueta: str) -> list[str]:
    sys.path.insert(0, str(raiz))
    from services import ErrorServicio, ServicioAcademico

    s = ServicioAcademico()
    # Docente de la primera sección con docente de MAT 1201 (no se imprime su nombre).
    docente = next(x.docentes[0] for x in s._periodo("202620").secciones if x.codigo == "MAT 1201" and x.docentes)
    filas = []
    for _tipo, nombre, kw in escenarios(docente):
        try:
            s.generar_horarios("202620", "1CMP", ESL, **kw)  # calentamiento
        except TypeError:
            filas.append(f"| {etiqueta} | {nombre} | no disponible en esta versión | | | | | |")
            continue
        except ErrorServicio as e:
            filas.append(f"| {etiqueta} | {nombre} | error {e.codigo} | | | | | |")
            continue
        muestras, r = [], None
        for _ in range(repeticiones):
            t = time.perf_counter()
            r = s.generar_horarios("202620", "1CMP", ESL, **kw)
            muestras.append((time.perf_counter() - t) * 1000)
        orden = sorted(muestras)
        p95 = orden[min(len(orden) - 1, round(0.95 * (len(orden) - 1)))]
        mejor = r["horarios"][0]["puntaje"] if r["horarios"] else "—"
        sug = len(r.get("sugerencias", [])) if "sugerencias" in r else "n/a"
        estado = r["estado"] + (f" ({r['motivo_parcial']})" if r.get("motivo_parcial") else "")
        filas.append(f"| {etiqueta} | {nombre} | {estado} | {len(r['horarios'])} | {mejor} | "
                     f"{r['estadisticas']['nodos']} | {sug} | {statistics.median(muestras):.1f} / {p95:.1f} |")
    return filas


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--etiqueta", default="actual")
    ap.add_argument("--repeticiones", type=int, default=7)
    a = ap.parse_args()
    print("| Versión | Escenario | Estado | Horarios | Mejor puntaje | Nodos | Sugerencias | ms p50 / p95 |")
    print("|---|---|---|---|---|---|---|---|")
    for fila in medir(a.raiz.resolve(), a.repeticiones, a.etiqueta):
        print(fila)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
