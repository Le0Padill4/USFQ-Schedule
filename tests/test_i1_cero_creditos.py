"""Materias de 0 créditos en el generador, comparado con una referencia independiente.

La referencia enumera por fuerza bruta todas las combinaciones (sin usar el motor ni
``services``) y puntúa con la fórmula documentada en ``domain/scheduling/scoring.py``.
Datos sintéticos generados con semilla fija.
"""
import random
import unittest
from itertools import combinations, product

from services import ErrorServicio, ServicioAcademico
from services.catalogo import Catalogo, construir_malla, construir_periodo

DIAS = "LMXJV"
W = {"free": 100, "days": 10, "gaps": 1, "pref": 1, "avoid": 1, "prio": 10}  # pesos por defecto del dominio


def _min(h):
    return int(h[:2]) * 60 + int(h[3:])


def instancia(semilla: int):
    """Malla de 4 materias de 3 créditos y 2 de 0 créditos, con teoría/ejercicios vinculados."""
    rnd = random.Random(semilla)
    cursos = [("SYN 1001", 3), ("SYN 1002", 3), ("SYN 1003", 3), ("SYN 1004", 3), ("ZER 0001", 0), ("ZER 0002", 0)]
    malla = {"courses": [{"code": c, "name": c, "credits": cr, "sem": 1, "req": ""} for c, cr in cursos]}
    ofertas, n = [], 100
    for codigo, _ in cursos:
        componentes = ["Teoría"] + (["Ejercicios"] if rnd.random() < 0.5 else [])
        grupos = rnd.randint(1, 2)
        for comp in componentes:
            for _ in range(rnd.randint(2, 4)):
                n += 1
                g = rnd.randrange(grupos)
                dias = rnd.choice(["LX", "MJ", "V", "L", "X", "J", "M"])
                ini = rnd.choice(["07:00", "08:30", "10:00", "11:30", "13:00", "14:30"])
                fin = {"07:00": "08:20", "08:30": "09:50", "10:00": "11:20", "11:30": "12:50", "13:00": "14:20",
                       "14:30": "15:50"}[ini]
                ofertas.append({"nrc": str(n), "codigo": codigo, "nombre": codigo, "tipo": comp, "paralelo": str(n),
                                "creditos": 0, "cupos": 30, "inscritos": rnd.choice([0, 0, 10, 30]),
                                "horarios": [{"dias": dias, "inicio": ini, "fin": fin}],
                                "vinculos": [f"G{codigo[-1]}{g}", f"H{codigo[-1]}{g}"] if len(componentes) > 1 else [],
                                "docentes": [f"Docente sintético {n % 5}"]})
    cat = Catalogo({"1CMP": construir_malla("1CMP", malla, "fuzz")}, {c: c for c, _ in cursos},
                   {"202620": construir_periodo({"periodo": "202620", "ofertas": ofertas})}, {})
    return cat, dict(cursos), ofertas


def referencia(ofertas, creditos, requeridas, opcionales, cmin, cmax, k, free_day=None, minimize_gaps=False,
               bloqueados=()):
    """Fuerza bruta: todas las combinaciones válidas y su puntaje."""
    por_curso = {}
    for o in ofertas:
        if o["inscritos"] >= o["cupos"]:
            continue
        por_curso.setdefault(o["codigo"], []).append(o)

    def opciones(codigo):
        secs = por_curso.get(codigo, [])
        if not secs:
            return []
        # El requisito del componente procede de toda la oferta. Si todos sus NRC están
        # llenos, el producto de opciones es vacío y la teoría no se inscribe sola.
        comps = sorted({s["tipo"] for s in ofertas if s["codigo"] == codigo})
        salida = []
        for combo in product(*[[s for s in secs if s["tipo"] == c] for c in comps]):
            if all(set(a["vinculos"]) & set(b["vinculos"]) for a, b in combinations(combo, 2)):
                salida.append(combo)
        return salida

    def reuniones(combo):
        return [(DIAS.index(d), _min(h["inicio"]), _min(h["fin"]))
                for s in combo for h in s["horarios"] for d in h["dias"]]

    pedidas = [(c, False) for c in requeridas] + [(c, True) for c, _ in opcionales]
    prio = dict(opcionales)
    elecciones = [([None] if opt else []) + opciones(c) for c, opt in pedidas]
    resultados = []
    for eleccion in product(*elecciones):
        usados = [(c, x) for (c, _), x in zip(pedidas, eleccion, strict=True) if x is not None]
        rs = [r for _, x in usados for r in reuniones(x)]
        if any(a[0] == b[0] and a[1] < b[2] and b[1] < a[2] for a, b in combinations(rs, 2)):
            continue
        if any(r[0] in bloqueados for r in rs):
            continue
        cr = sum(creditos[c] for c, _ in usados)
        if not usados or not cmin <= cr <= cmax:
            continue
        por_dia = {}
        for r in rs:
            por_dia.setdefault(r[0], []).append(r)
        gaps = sum(max(0, b[1] - a[2]) for ms in por_dia.values()
                   for a, b in zip(sorted(ms), sorted(ms)[1:], strict=False))
        puntos = (W["free"] * (1 if free_day is not None and free_day not in por_dia else 0)
                  - (W["gaps"] * gaps if minimize_gaps else 0) + W["prio"] * sum(prio.get(c, 0) for c, _ in usados))
        resultados.append((puntos, frozenset(s["nrc"] for _, x in usados for s in x)))
    return sorted(resultados, key=lambda t: -t[0])


class CeroCreditosTest(unittest.TestCase):
    def test_diferencial_contra_fuerza_bruta(self):
        casos = vacios = 0
        for semilla in range(200):
            cat, creditos, ofertas = instancia(semilla)
            s = ServicioAcademico(cat)
            rnd = random.Random(1000 + semilla)
            req = rnd.sample(["SYN 1001", "SYN 1002", "SYN 1003", "SYN 1004"], 3) + ["ZER 0001"]
            opc = [("ZER 0002", 2), ("SYN 1004", 1)] if "SYN 1004" not in req else [("ZER 0002", 2)]
            kw = dict(free_day=rnd.choice([None, 4]), minimize_gaps=rnd.random() < 0.5)
            ref = referencia(ofertas, creditos, req, opc, 12, 16, 5, **kw)
            pref = {k: v for k, v in kw.items() if v not in (None, False)}
            for metodo in ("branch_and_bound", "backtracking"):
                with self.subTest(semilla=semilla, metodo=metodo):
                    r = s.generar_horarios("202620", "1CMP", [], requeridas=req, opcionales=opc, k=5,
                                           preferencias=pref, metodo=metodo)
                    self.assertEqual(r["estado"], "optimo")
                    validos = {nrcs: p for p, nrcs in ref}
                    if not ref:
                        self.assertEqual(r["horarios"], [])
                        vacios += 1
                        continue
                    self.assertEqual(r["horarios"][0]["puntaje"], ref[0][0])  # mismo óptimo
                    for h in r["horarios"]:
                        clave = frozenset(h["nrcs"])
                        self.assertIn(clave, validos)                        # combinación válida
                        self.assertEqual(h["puntaje"], validos[clave])       # mismo puntaje
                        self.assertEqual(h["creditos"], sum(creditos[m["codigo"]] for m in h["materias"]))
                        self.assertIn("ZER 0001", [m["codigo"] for m in h["materias"]])
                    # Los puntajes del Top-K coinciden con la referencia (salvo empates agrupados).
                    distintos = sorted({p for p, _ in ref}, reverse=True)
                    self.assertLessEqual(set(h["puntaje"] for h in r["horarios"]), set(distintos))
                    casos += 1
        self.assertGreater(casos, 40)  # instancias con horarios, además de las vacías
        self.assertGreater(vacios, 0)

    def test_cero_creditos_no_suma_ni_desborda(self):
        cat, creditos, ofertas = instancia(3)
        s = ServicioAcademico(cat)
        # 4 materias de 3 créditos = 12; con dos de 0 créditos siguen siendo 12.
        r = s.generar_horarios("202620", "1CMP", [], requeridas=["SYN 1001", "SYN 1002", "SYN 1003", "SYN 1004",
                                                                 "ZER 0001", "ZER 0002"], k=3)
        for h in r["horarios"]:
            self.assertEqual(h["creditos"], 12)
        # Solo materias de 0 créditos: no alcanzan el mínimo de 12.
        r = s.generar_horarios("202620", "1CMP", [], requeridas=["ZER 0001", "ZER 0002"], k=3)
        self.assertEqual(r["horarios"], [])

    def test_fijar_nrc_de_cero_creditos_y_bloqueados(self):
        cat, creditos, ofertas = instancia(5)
        s = ServicioAcademico(cat)
        nrc = next(o["nrc"] for o in ofertas if o["codigo"] == "ZER 0001" and o["tipo"] == "Teoría"
                   and o["inscritos"] < o["cupos"])
        base = dict(requeridas=["SYN 1001", "SYN 1002", "SYN 1003", "SYN 1004", "ZER 0001"], k=5)
        r = s.generar_horarios("202620", "1CMP", [], fijados=[nrc], **base)
        self.assertTrue(all(nrc in h["nrcs"] for h in r["horarios"]))
        r = s.generar_horarios("202620", "1CMP", [], dias_bloqueados=[4], **base)
        for h in r["horarios"]:
            self.assertFalse(any(x["dia"] == 4 for m in h["materias"]
                                 for sec in m["secciones"] for x in sec["reuniones"]))

    def test_ingles_real_entra_al_generador(self):
        s = ServicioAcademico()
        r = s.generar_horarios("202620", "1CMP", ["ESL 0001", "ESL 0002", "ESL 0003"],
                               requeridas=["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "ESL 0004"], k=3,
                               preferencias={"minimize_days": True})
        self.assertTrue(r["horarios"])
        for h in r["horarios"]:
            self.assertEqual(h["creditos"], 12)  # ESL 0004 no suma créditos
            self.assertIn("ESL 0004", [m["codigo"] for m in h["materias"]])
        with self.assertRaises(ErrorServicio) as e:  # Inglés 5 sigue bloqueado
            s.generar_horarios("202620", "1CMP", ["ESL 0001", "ESL 0002", "ESL 0003"], requeridas=["ESL 0005"])
        self.assertEqual(e.exception.codigo, "NOT_ELIGIBLE")


if __name__ == "__main__":
    unittest.main()
