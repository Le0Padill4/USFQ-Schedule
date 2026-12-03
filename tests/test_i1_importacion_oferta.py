"""Normalizador de la exportación del catálogo (datos sintéticos)."""
import json
import unittest
from pathlib import Path

from scripts.oferta.normalizar_oferta import (
    _dentro_del_repo,
    codigo_malla,
    codigos_liga,
    horarios,
    normalizar,
    restricciones,
)

MALLAS = {"careers": {"1CMP": {"courses": [
    {"code": "SYN 1001", "name": "Sintética", "credits": 3, "sem": 1, "req": ""},
    {"code": "SYN 2001", "name": "Sintética dos", "credits": 3, "sem": 2, "req": ""},
]}}}


def _rec(nrc, code, tipo, liga="|  | ", profesores=(), periodo="202620", dias=("lunes", "miercoles")):
    reunion = {d: "x" for d in dias}
    reunion.update({"hora_inicio": "0700", "hora_fin": "0820", "edificio": "Edificio S", "aula": "101"})
    return {"periodo": periodo, "nrc": nrc, "code_numb": code, "nombre_curso": "Sintética", "tipo": tipo,
            "seq_num": "1", "creditos": 3, "maximo_registrados": 30, "numero_registrados": 12, "liga": liga,
            "profesores": list(profesores), "reuniones": [reunion]}


class NormalizarTest(unittest.TestCase):
    def test_codigos_de_liga_conservan_el_orden(self):
        self.assertEqual(codigos_liga("| VJ | | VK | "), ["VJ", "VK"])
        self.assertEqual(codigos_liga("| PV | | P2 | "), ["PV", "P2"])
        self.assertEqual(codigos_liga("|  | "), [])
        self.assertEqual(codigos_liga(None), [])

    def test_horarios_y_reuniones_sin_dias(self):
        self.assertEqual(horarios([{"lunes": "M", "miercoles": "W", "hora_inicio": "1430", "hora_fin": "1550",
                                    "edificio": "HA", "aula": "106"}]),
                         [{"dias": "LX", "inicio": "14:30", "fin": "15:50", "lugar": "HA 106"}])
        self.assertEqual(horarios([{"hora_inicio": "0000", "hora_fin": "0001"}]), [])

    def test_version_en_ingles_cuenta_como_la_materia_de_la_malla(self):
        malla = {"SYN 1001", "CMP 4004E"}
        self.assertEqual(codigo_malla("SYN 1001E", malla), "SYN 1001")
        self.assertEqual(codigo_malla("CMP 4004E", malla), "CMP 4004E")
        self.assertEqual(codigo_malla("XYZ 1000E", malla), "XYZ 1000E")

    def test_normaliza_docentes_vinculos_y_filtra(self):
        exp = {"periodo": "202620", "fin": "2026-01-01T00:00:00Z", "areas": ["SYN:3"], "registros": {
            "1": _rec("1", "SYN-1001", "Teoría", "| AA | | AB | ", ["Docente Uno, Ana", "Docente Dos, Beto"]),
            "2": _rec("2", "SYN-1001", "Ejercicios", "| AA | | AB | "),
            "3": _rec("3", "OTR-9999", "Teoría"),
            "4": _rec("4", "SYN-2001E", "Teoría", periodo="202710"),
        }}
        datos = normalizar(exp, MALLAS, "reales")
        por_nrc = {o["nrc"]: o for o in datos["ofertas"]}
        self.assertEqual(sorted(por_nrc), ["1", "2"])  # fuera de malla y otro período descartados
        self.assertEqual(por_nrc["1"]["docentes"], ["Docente Uno, Ana", "Docente Dos, Beto"])
        self.assertEqual(por_nrc["1"]["docente"], "Docente Uno, Ana / Docente Dos, Beto")
        self.assertEqual(por_nrc["2"]["docentes"], [])  # sin docente asignado
        self.assertEqual(por_nrc["1"]["vinculos"], ["AA", "AB"])
        self.assertEqual(por_nrc["1"]["liga"], "| AA | | AB | ")
        self.assertEqual(por_nrc["1"]["horarios"], [{"dias": "LX", "inicio": "07:00", "fin": "08:20"}])
        self.assertEqual(por_nrc["1"]["lugar"], "Edificio S 101")

    def test_conserva_semanas_y_lugares_sin_duplicar_intervalos(self):
        rec = _rec("1", "SYN-1001", "Teoría")
        primera = dict(rec["reuniones"][0], fecha_inicio="04/01/2027", fecha_fin="08/01/2027")
        segunda = dict(primera, fecha_inicio="11/01/2027", fecha_fin="15/01/2027", aula="202")
        rec.update(reuniones=[primera, segunda], campus="Campus de prueba",
                   cupos_reservados="10", cupos_reservados_usados="5",
                   cupos_abiertos="20", cupos_abiertos_usados="7")
        salida = normalizar({"periodo": "202620", "registros": {"1": rec}}, MALLAS)["ofertas"][0]
        self.assertEqual(salida["horarios"], [{"dias": "LX", "inicio": "07:00", "fin": "08:20"}])
        self.assertEqual([b["aula"] for b in salida["bloques_publicados"]], ["101", "202"])
        self.assertEqual([b["fecha_inicio"] for b in salida["bloques_publicados"]], ["2027-01-04", "2027-01-11"])
        self.assertEqual(salida["cupos_desglose"], {
            "abiertos": 20, "abiertos_usados": 7, "reservados": 10, "reservados_usados": 5,
        })

    def test_restricciones_del_catalogo(self):
        html = (" <strong>CAMPUS INCLUIDOS:</strong> <br>Cumbayá<br><strong>CARRERAS INCLUIDOS:</strong> <br>"
                "CARRERA SINTÉTICA<br>OTRA CARRERA<br><strong>CLASES EXCLUIDOS:</strong> <br>"
                "Primer Año, Semestre 1<br>")
        self.assertEqual(restricciones(html), {"campus_incluidos": ["Cumbayá"],
                                               "carreras_incluidos": ["CARRERA SINTÉTICA", "OTRA CARRERA"],
                                               "clases_excluidos": ["Primer Año, Semestre 1"]})
        self.assertEqual(restricciones("CAMPUS INCLUIDOS: ; Cumbayá;"), {"campus_incluidos": ["Cumbayá"]})
        self.assertEqual(restricciones(""), {})

    def test_seudonimos_conservan_la_estructura(self):
        exp = {"periodo": "202620", "registros": {
            "1": _rec("1", "SYN-1001", "Teoría", profesores=["Persona Uno, A", "Persona Dos, B"]),
            "2": _rec("2", "SYN-1001", "Teoría", profesores=["Persona Uno, A"]),
            "3": _rec("3", "SYN-2001", "Teoría")}}
        datos = normalizar(exp, MALLAS)  # por defecto: sintéticos
        por = {o["nrc"]: o["docentes"] for o in datos["ofertas"]}
        self.assertEqual(len(por["1"]), 2)
        self.assertEqual(por["3"], [])
        self.assertIn(por["2"][0], por["1"])  # el mismo docente recibe el mismo seudónimo
        self.assertTrue(all(d.startswith("Docente Sintético ") for ds in por.values() for d in ds))
        self.assertNotIn("Persona", json.dumps(datos, ensure_ascii=False))

    def test_nombres_reales_solo_fuera_del_repo(self):
        raiz = Path(__file__).resolve().parents[1]
        self.assertTrue(_dentro_del_repo(raiz / "public" / "data" / "oferta.json"))
        self.assertFalse(_dentro_del_repo(raiz / "data" / "privado" / "oferta.json"))
        self.assertFalse(_dentro_del_repo(Path("/tmp/oferta.json")))

    def test_oferta_del_repositorio_es_sintetica(self):
        raiz = Path(__file__).resolve().parents[1]
        datos = json.loads((raiz / "public" / "data" / "oferta.json").read_text(encoding="utf-8"))
        self.assertTrue(datos["docentes"].startswith("sinteticos"))
        for o in datos["ofertas"]:
            for d in o["docentes"]:
                self.assertRegex(d, r"^Docente Sintético \d{3}$", o["nrc"])

    def test_rechaza_correos(self):
        exp = {"periodo": "202620", "registros": {"1": _rec("1", "SYN-1001", "Teoría", profesores=["a@b.c"])}}
        with self.assertRaises(ValueError):
            normalizar(exp, MALLAS)


if __name__ == "__main__":
    unittest.main()
