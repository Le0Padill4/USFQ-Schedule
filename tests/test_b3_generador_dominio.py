"""Bloque 3: preferencias de docentes en el puntaje, contra fuerza bruta en casos pequeños.

La referencia (``reference_schedules``) enumera todo de forma independiente; branch and bound y
«todos + Top-K» deben devolver exactamente los mismos horarios, puntajes y explicaciones.
"""
import random
import unittest
from dataclasses import replace

from domain.scheduling import best_schedules_all, best_schedules_bnb, build_problem
from domain.scheduling.optimize import _build_bound
from domain.scheduling.reference import reference_generate, reference_schedules
from synthetic import CatalogParams, generate_catalog
from synthetic.requests import random_request


def con_docentes(rng, request, eligible):
    nrcs = sorted({o.nrc for ec in eligible for o in ec.offerings if o.term == request.term})
    preferidos = frozenset(x for x in nrcs if rng.random() < 0.3)
    evitados = frozenset(x for x in nrcs if rng.random() < 0.3)
    prefs = replace(request.preferences, preferred_nrcs=preferidos, avoided_nrcs=evitados,
                    w_teacher=rng.choice([1, 50, 200]), w_avoided_teacher=rng.choice([1, 50, 200]))
    return replace(request, preferences=prefs)


class DocentesFuerzaBrutaTest(unittest.TestCase):
    def test_bnb_y_todos_igual_a_la_referencia(self):
        con_resultados = 0
        for seed in range(3):
            cat = generate_catalog(CatalogParams(seed=seed, sections=(1, 3)))
            for i in range(80):
                rng = random.Random(f"b3-{seed}-{i}")
                request, eligible = random_request(rng, cat)
                request = con_docentes(rng, request, eligible)
                with self.subTest(seed=seed, i=i):
                    esperado = reference_schedules(request, eligible)
                    problema = build_problem(request, eligible)
                    self.assertEqual(best_schedules_bnb(problema), esperado)
                    self.assertEqual(best_schedules_all(problema), esperado)
                    con_resultados += bool(esperado)
        self.assertGreater(con_resultados, 50)

    def test_cota_admisible_en_todos_los_nodos(self):
        # Ningún horario completo puede superar la cota calculada para el problema entero.
        for i in range(60):
            rng = random.Random(f"cota-{i}")
            cat = generate_catalog(CatalogParams(seed=i % 3, sections=(1, 3)))
            request, eligible = random_request(rng, cat)
            request = con_docentes(rng, request, eligible)
            problema = build_problem(request, eligible)
            cota = _build_bound(problema)[0](frozenset(), 0, 0, 0, 0)
            for r in reference_schedules(replace(request, max_results=1000), eligible):
                self.assertLessEqual(r.score, cota)

    def test_terminos_solo_si_se_usan(self):
        cat = generate_catalog(CatalogParams(seed=1, sections=(1, 3)))
        request, eligible = random_request(random.Random("terminos"), cat)
        sin = reference_schedules(request, eligible)
        problema = build_problem(request, eligible)
        self.assertEqual(best_schedules_bnb(problema), sin)
        for r in sin:
            self.assertNotIn("preferred_teacher", [t.name for t in r.explanations])
        horarios = reference_generate(request, eligible)
        if horarios:
            elegido = horarios[0][0]
            prefs = replace(request.preferences, preferred_nrcs=frozenset({elegido}))
            r = build_problem(replace(request, preferences=prefs), eligible)
            mejor = best_schedules_bnb(r)[0]
            self.assertEqual(mejor.explanations[-1].name, "preferred_teacher")


if __name__ == "__main__":
    unittest.main()
