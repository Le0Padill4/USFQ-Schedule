"""Publicación de las 66 mallas: materias sin secciones en el catálogo cargado y mediciones del catálogo publicado.

Solo biblioteca estándar y el servicio en memoria (sin base de datos ni red): corre en los jobs mínimos de CI.
"""
from __future__ import annotations

import json
import unittest
from functools import lru_cache
from pathlib import Path

from scripts.produccion.catalogo_publico import cobertura_md, huella
from services import ServicioAcademico
from services.asistente.asistente import Asistente, Contexto

ROOT = Path(__file__).resolve().parents[1]
SIN_SECCIONES = "no tiene secciones disponibles en el catálogo académico cargado"


@lru_cache(maxsize=1)
def servicio():
    return ServicioAcademico()


@lru_cache(maxsize=1)
def sin_oferta_1psc() -> str:
    """Una materia real de Psicología, sin requisitos y sin secciones en la oferta del repositorio."""
    mallas = json.loads((ROOT / "public/data/mallas.json").read_text(encoding="utf-8"))
    oferta = json.loads((ROOT / "public/data/oferta.json").read_text(encoding="utf-8"))
    ofertados = {x["codigo"] for x in oferta["ofertas"]}
    return next(c["code"] for c in mallas["careers"]["1PSC"]["courses"]
                if not c.get("placeholder") and c["req"] == "" and c["code"] not in ofertados)


class SinSeccionesTest(unittest.TestCase):
    def test_generador_distingue_materia_sin_secciones_de_secciones_descartadas(self):
        codigo = sin_oferta_1psc()
        r = servicio().generar_horarios("202620", "1PSC", [], requeridas=[codigo])
        self.assertEqual(r["horarios"], [])  # no se fabrican NRC ni se relajan restricciones
        self.assertTrue(r["sin_opciones"][codigo]["sin_secciones"])
        # PAS 4000 tiene NRC, pero ninguno con horario: no es «sin secciones», son secciones descartadas.
        r = servicio().generar_horarios("202620", "1CMP", [], requeridas=["PAS 4000"])
        self.assertTrue(r["sin_opciones"]["PAS 4000"]["sin_horario"])
        self.assertFalse(r["sin_opciones"]["PAS 4000"]["sin_secciones"])

    def test_gaston_no_inventa_docentes_ni_afirma_que_la_universidad_no_la_ofrece(self):
        codigo = sin_oferta_1psc()
        a = Asistente(servicio(), semilla=1)
        ctx = Contexto(carrera="1PSC", periodo="202620", aprobadas=[], nickname="Sintética")
        r = a.responder(f"¿Qué profesores dan {codigo}?", ctx)
        self.assertIn(SIN_SECCIONES, r["texto"])
        self.assertNotIn("Docente", r["texto"])
        r = a.responder("¿Qué materias puedo tomar?", ctx)
        self.assertIn("Sin secciones disponibles en el catálogo académico cargado", r["texto"])
        self.assertIn("no quiere decir que la universidad no las ofrezca", r["texto"])

    def test_gaston_avisa_cuantas_materias_sin_secciones_no_lista(self):
        # Hallado al probar producción con una cuenta sintética: 1PSC con el semestre 1 aprobado tiene
        # 10 materias sin secciones y Gastón listaba 8 sin decir que faltaban.
        s = servicio()
        aprobadas = [c["codigo"] for c in s.malla("1PSC")["materias"] if c.get("semestre") == "1"]
        e = s.elegibilidad("1PSC", aprobadas, periodo="202620")
        sin = [m for m in e["materias"] if m["estado"] == "habilitada" and not m["marcador"]
               and not m.get("secciones_en_periodo")]
        r = Asistente(s, semilla=1).responder("¿Qué materias puedo tomar?", Contexto(
            carrera="1PSC", periodo="202620", aprobadas=aprobadas, nickname="Sintética"))
        linea = next(x for x in r["texto"].splitlines() if x.startswith("Sin secciones"))
        listadas = len(linea.split(":", 1)[1].split(".")[0].split(" y ")[0].split(","))
        self.assertEqual(listadas, min(8, len(sin)))
        self.assertGreater(len(sin), 8)
        self.assertIn(f" y {len(sin) - 8} más.", linea)

    def test_la_interfaz_usa_el_mismo_texto(self):
        js = (ROOT / "public/js/app.js").read_text(encoding="utf-8")
        self.assertIn('"Esta materia no tiene secciones disponibles en el catálogo académico cargado"', js)
        self.assertNotIn("Sin NRC en ${", js)


def oferta_sintetica(orden=1):
    secciones = [
        {"nrc": "1", "codigo": "SYN 1001", "docentes": ["Docente Sintético 001"], "cupos": 30,
         "bloques_publicados": [{"dias": ["L", "W"]}],
         "reuniones": [{"dia": 0, "inicio": "08:30", "fin": "09:50", "campus": "C", "edificio": "E1", "aula": "101"},
                       {"dia": 2, "inicio": "08:30", "fin": "09:50", "campus": "C", "edificio": "E1", "aula": "101"}],
         "vinculos": ["2"], "restricciones": {"campus_incluidos": ["C"]}},
        {"nrc": "2", "codigo": "SYN 1001", "docentes": ["Docente Sintético 002"], "cupos": 20,
         "bloques_publicados": [], "reuniones": [], "vinculos": [], "restricciones": {}},
    ]
    return {"periodo": "SYN-1", "secciones": secciones[::orden]}


class CatalogoPublicoTest(unittest.TestCase):
    def test_huella_cuenta_sin_nombres_y_no_depende_del_orden(self):
        h = huella(oferta_sintetica())
        self.assertEqual((h["nrc"], h["docentes"], h["bloques_publicados"], h["reuniones_por_dia"]), (2, 2, 1, 2))
        self.assertEqual((h["nrc_con_horario_semanal"], h["aulas"], h["vinculos"], h["cupos_totales"]), (1, 1, 1, 50))
        self.assertEqual(h["sha256_secciones"], huella(oferta_sintetica(-1))["sha256_secciones"])
        self.assertNotIn("Sintético", json.dumps(h, ensure_ascii=False))
        cambiada = oferta_sintetica()
        cambiada["secciones"][0]["cupos"] = 31
        self.assertNotEqual(huella(cambiada)["sha256_secciones"], h["sha256_secciones"])

    def test_cobertura_por_carrera(self):
        mallas = {"careers": {"9SYN": {"title": "Sintética", "colegio": "Colegio Sintético",
                                       "verificacion": "extraida_automaticamente", "courses": [
                                           {"code": "SYN 1001"}, {"code": "SYN 2001"},
                                           {"code": "SYN 3001", "estado_requisito": "no_interpretable"},
                                           {"code": "HUM", "placeholder": True}]}}}
        texto = cobertura_md(mallas, oferta_sintetica(), "`archivo`")
        self.assertIn("| 9SYN | Sintética | Colegio Sintético | automática | 3 | 1 | 2 | 2 | 33 % | 1 |", texto)
        self.assertIn("no que la universidad no la ofrezca", texto)


if __name__ == "__main__":
    unittest.main()
