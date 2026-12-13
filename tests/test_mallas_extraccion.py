"""Parser de la malla digital (scripts/mallas/parsear.py) con HTML sintético mínimo, sin red.

Los fragmentos imitan la estructura de las páginas públicas (tablas por semestre, botón de
prerrequisitos y tabla Banner de 7 columnas); los códigos SYN son ficticios.
"""
import unittest

from scripts.mallas.parsear import (
    creditos_enteros,
    mezcla_sin_parentesis,
    parsear_malla,
    parsear_prerrequisitos,
)


def tabla_requisitos(*filas):
    cuerpo = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in f) + "</tr>" for f in filas)
    cabecera = "".join(f"<th>{x}</th>" for x in ("(", "Y/O", "Área", "Curso", "Desc", "Nota", ")"))
    return f"<table><tr>{cabecera}</tr>{cuerpo}</table>"


def fila(abre, conector, area, curso, nota="", cierra="", descripcion="Materia Sintética"):
    return (abre, conector, area, curso, descripcion, nota, cierra)


class PrerrequisitosTest(unittest.TestCase):
    def test_sin_filas_es_sin_requisitos(self):
        r = parsear_prerrequisitos("<table></table>")
        self.assertEqual((r.estado, r.expresion), ("sin_requisitos", ""))

    def test_o_con_parentesis_y_nota_minima(self):
        html = tabla_requisitos(fila("(", "", "SYN", "1001", "C"), fila("", "OR", "SYN", "1002", "", ")"),
                                fila("", "AND", "SYN", "2001"))
        r = parsear_prerrequisitos(html)
        self.assertEqual(r.estado, "publicado")
        self.assertEqual(r.expresion, "(SYN 1001 | SYN 1002) & SYN 2001")
        self.assertEqual(r.notas_minimas, {"SYN 1001": "C"})
        self.assertEqual(r.nombres["SYN 2001"], "Materia Sintética")

    def test_parentesis_en_filas_propias(self):
        # Banner a veces publica «(» y «)» en filas sin materia (p. ej. BTC 5001, MAT 3402).
        html = tabla_requisitos(fila("(", "", "", ""), fila("", "", "SYN", "1001"),
                                fila("", "OR", "SYN", "1002"), fila("", "", "", "", "", ")"),
                                fila("", "AND", "SYN", "3001"))
        r = parsear_prerrequisitos(html)
        self.assertEqual((r.estado, r.expresion), ("publicado", "(SYN 1001 | SYN 1002) & SYN 3001"))

    def test_y_o_mezclados_sin_parentesis_quedan_desconocidos(self):
        html = tabla_requisitos(fila("", "", "SYN", "1001"), fila("", "AND", "SYN", "1002"),
                                fila("", "OR", "SYN", "1003"))
        r = parsear_prerrequisitos(html)
        self.assertEqual(r.estado, "no_interpretable")
        self.assertEqual(r.expresion, "")  # nunca se adivina la precedencia
        self.assertIn("sin paréntesis", r.motivo)

    def test_prueba_banner_con_puntaje(self):
        html = tabla_requisitos(fila("", "", "ESLEXO", "", "6", descripcion="Examen de inglés"),
                                fila("", "OR", "SYN", "0003"))
        self.assertEqual(parsear_prerrequisitos(html).expresion, "ESLEXO>=6 | SYN 0003")

    def test_casos_no_interpretables(self):
        casos = {
            "conector desconocido": tabla_requisitos(fila("", "", "SYN", "1001"), fila("", "XOR", "SYN", "1002")),
            "código no reconocido": tabla_requisitos(fila("", "", "SYN", "10")),
            "paréntesis desbalanceados": tabla_requisitos(fila("(", "", "SYN", "1001")),
            "prueba sin puntaje entero": tabla_requisitos(fila("", "", "ESLEXO", "", "B")),
            "conector sin operando previo": tabla_requisitos(fila("", "AND", "SYN", "1001")),
        }
        for motivo, html in casos.items():
            r = parsear_prerrequisitos(html)
            self.assertEqual(r.estado, "no_interpretable", motivo)
            self.assertIn(motivo, r.motivo)

    def test_mezcla_por_nivel(self):
        self.assertFalse(mezcla_sin_parentesis(["A", "&", "(", "B", "|", "C", ")"]))
        self.assertTrue(mezcla_sin_parentesis(["A", "&", "B", "|", "C"]))


def pagina_malla(filas_semestre):
    filas = "".join(
        f"<tr><td>{c}</td><td>{n}<br/>{n} EN</td><td>{cr}</td>"
        f"<td><button onclick=\"openModalPreRequisitos('9SYN','{c.split()[0]}','{c.split()[-1]}','x')\">P</button>"
        "</td></tr>" for c, n, cr in filas_semestre)
    return ("<html><body><div>UNIVERSIDAD SAN FRANCISCO DE QUITO - USFQ<br/>Colegio Sintético<br/>"
            "Carrera Sintética<br/>MODALIDAD PRESENCIAL<br/>9SYN<br/></div>"
            "<h3>PRIMER AÑO / FIRST YEAR</h3><table><tr><th>Código</th><th>PRIMER SEMESTRE / FIRST</th></tr>"
            f"{filas}<tr><td>TOTAL</td><td></td><td>6</td></tr></table>"
            "<h3>SEGUNDO AÑO / SECOND YEAR</h3><table><tr><th>Código</th><th>PRIMER SEMESTRE / FIRST</th></tr>"
            "<tr><td>SYN 3001</td><td>Avanzada<br/>Advanced</td><td>3,00</td>"
            "<td><button onclick=\"openModalPreRequisitos('9SYN','SYN','3001','x')\">P</button></td></tr></table>"
            "<p>TOTAL DE CRÉDITOS: 9</p></body></html>")


class MallaTest(unittest.TestCase):
    def test_encabezado_semestres_absolutos_y_total(self):
        m = parsear_malla(pagina_malla([("SYN 1001", "Intro", "3"), ("SYN 1002", "Base", "3")]))
        self.assertEqual((m.codigo, m.colegio, m.titulo), ("9SYN", "Colegio Sintético", "Carrera Sintética"))
        self.assertEqual([(x.codigo, x.semestre) for x in m.materias],
                         [("SYN 1001", "1"), ("SYN 1002", "1"), ("SYN 3001", "3")])
        self.assertEqual(m.materias[0].nombre_en, "Intro EN")
        self.assertEqual(m.total_publicado, "9")

    def test_pagina_sin_materias_falla(self):
        with self.assertRaises(ValueError):
            parsear_malla("<html><body>Error</body></html>")

    def test_creditos(self):
        self.assertEqual(creditos_enteros("3,00"), 3)
        self.assertIsNone(creditos_enteros("1,5"))
        self.assertIsNone(creditos_enteros(""))


class NombresNoPublicadosTest(unittest.TestCase):
    def test_casilla_sin_nombre_se_rotula_sin_inventar(self):
        from scripts.mallas.construir_catalogo import SIN_NOMBRE, _con_nombres
        datos = {"career": "9SYN", "courses": [{"code": "SYN 1", "name": ""}, {"code": "SYN 2", "name": "Sintética"}]}
        r = _con_nombres(datos)
        self.assertEqual([c["name"] for c in r["courses"]], [SIN_NOMBRE, "Sintética"])
        self.assertEqual(r["avisos"], ["SYN 1: la malla no publica su nombre"])
        self.assertEqual(datos["courses"][0]["name"], "")  # no modifica la entrada
        self.assertIs(_con_nombres(r), r)  # ya rotulada: no duplica avisos


if __name__ == "__main__":
    unittest.main()
