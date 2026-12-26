"""Graficos reproducibles (resvg-py, solo dependencia de desarrollo): uno por operacion.

Cada figura: columnas = escenarios, filas = metricas (tiempo y pasos; memoria en Top-K).
Ejes logaritmicos; linea = mediana de las repeticiones, banda = minimo a maximo.
Color y marcador fijos por candidato (azul/naranja/violeta, validados para daltonismo; el
marcador distinto evita depender solo del color).
"""

from __future__ import annotations

from pathlib import Path

from .common import read_csv

STYLE = {
    "todos_topk": ("#257de0", "o"),
    "branch_and_bound": ("#f47230", "^"),
    "exhaustiva": ("#6a4ce2", "s"),
    "backtracking": ("#257de0", "o"),
    "csp": ("#f47230", "^"),
    "heap": ("#257de0", "o"),
    "ordenamiento": ("#f47230", "^"),
}
METRICS = {
    "mejores_k": [
        ("time_ms_median", "Tiempo (ms)", True),
        ("nodes", "Nodos visitados", False),
        ("conflict_checks", "Comparaciones de cruce", False),
    ],
    "generacion": [
        ("time_ms_median", "Tiempo (ms)", True),
        ("nodes", "Nodos visitados", False),
        ("conflict_checks", "Comparaciones de cruce", False),
    ],
    "topk": [
        ("time_ms_median", "Tiempo (ms)", True),
        ("comparisons", "Comparaciones", False),
        ("peak_kib", "Pico de memoria extra (KiB)", False),
    ],
}
TITLES = {
    "mejores_k": "Mejores K horarios: tiempo y pasos",
    "generacion": "Generación de horarios: tiempo y pasos",
    "topk": "Top-K: tiempo, comparaciones y memoria",
}
XLABEL = {"generacion": "Tamaño (combinaciones del espacio de búsqueda)",
          "mejores_k": "Tamaño (combinaciones del espacio de búsqueda)",
          "topk": "Tamaño (N resultados)"}


def plot_operation(operation: str, results_dir: Path) -> Path:
    from html import escape
    from math import log10

    from resvg_py import svg_to_bytes

    rows = read_csv(results_dir / f"{operation}_summary.csv")
    scenarios = list(dict.fromkeys(r["scenario"] for r in rows))
    candidates = list(dict.fromkeys(r["candidate"] for r in rows))
    width = max(950, 390 * len(scenarios))
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="980" font-family="sans-serif">',
             '<rect width="100%" height="100%" fill="white"/>']

    def label(x, y, value, size=12, anchor='start'):
        parts.append(f'<text x="{x}" y="{y}" fill="#192434" font-size="{size}" text-anchor="{anchor}">'
                     f'{escape(str(value))}</text>')

    def marker(x, y, candidate):
        color, shape = STYLE[candidate]
        if shape == "o":
            elem = '<circle r="4"/>'
        elif shape == "^":
            elem = '<path d="M0 -5 L5 4 H-5Z"/>'
        else:
            elem = '<rect x="-4" y="-4" width="8" height="8"/>'
        parts.append(f'<g transform="translate({x} {y})" fill="{color}">{elem}</g>')

    label(25, 30, TITLES[operation], 20)
    for i, candidate in enumerate(candidates):
        marker(30 + 180*i, 55, candidate)
        label(43 + 180*i, 60, candidate, 14)
    for col, scenario in enumerate(scenarios):
        left = 70 + col * width / len(scenarios)
        span = width / len(scenarios) - 110
        label(left, 91, scenario.replace("_", " "), 16)
        series = [r for r in rows if r["scenario"] == scenario]
        sizes = sorted({int(row["size"]) for row in series})
        for row, (metric, title, band) in enumerate(METRICS[operation]):
            top = 138 + row * 274
            label(left, top-14, title, 14)
            keys = [metric, 'time_ms_min', 'time_ms_max'] if band else [metric]
            values = [max(.001, float(r[key])) for key in keys for r in series]
            y0, y1 = log10(min(values))-.05, log10(max(values))+.05
            x0, x1 = log10(sizes[0]), log10(sizes[-1])
            def x(value):
                return left + span * (log10(int(value))-x0) / (x1-x0 or 1)
            def y(value):
                return top + 198 * (y1-log10(max(.001, float(value)))) / (y1-y0)
            for i in range(5):
                value = 10 ** (y0+(y1-y0)*i/4)
                parts.append(f'<path d="M{left} {y(value)} h{span}" stroke="#d4dae1"/>')
                label(left-6, y(value)+4, f'{value:.2g}', 11, 'end')
            last_x = left-60
            for n in sizes:
                if x(n)-last_x >= 46:
                    label(x(n), top+218, f'{n:.2g}', 11, 'middle')
                    last_x = x(n)
            for cand in candidates:
                pts = sorted((r for r in series if r["candidate"] == cand), key=lambda r: int(r['size']))
                if not pts:
                    continue
                color = STYLE[cand][0]
                def points(seq, key):
                    return ' '.join(f'{x(r["size"])},{y(r[key])}' for r in seq)
                if band:
                    area = points(pts, 'time_ms_min')+' '+points(reversed(pts), 'time_ms_max')
                    parts.append(f'<polygon points="{area}" fill="{color}" opacity=".15"/>')
                parts.append(f'<polyline points="{points(pts,metric)}" stroke="{color}" fill="none" stroke-width="2"/>')
                for p in pts:
                    marker(x(p['size']), y(p[metric]), cand)
    label(width/2, 955, XLABEL[operation]+' · escalas logarítmicas', 14, 'middle')
    out = results_dir / f"{operation}.png"
    out.write_bytes(svg_to_bytes(svg_string=''.join(parts)+'</svg>'))
    return out
