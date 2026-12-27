"""El perfil doble comparte el contrato de la API real sin tocar la malla principal."""
import unittest

from scripts.dev.servidor_dev import Api
from services import ServicioAcademico
from services.catalogo import Catalogo, construir_malla, construir_periodo
from tests.test_horario_doble_dev import DOBLE, datos
from tests.test_i1_api_contrato import Cliente, codigo

RUTA = "/api/v1/me/second-career"
PERFIL = "/api/v1/me/profile"
BASE = dict(carrera="1CMP", segunda_carrera=None, aprobadas_segunda=[], revision=0)
DOBLE_INICIAL = dict(BASE, **DOBLE)


class PerfilDobleDev(unittest.TestCase):
    def setUp(self):
        m, o = datos("202620")
        carreras = m["careers"]
        carreras["1BIO"] = dict(carreras["1MAT"], title="Biología", career="1BIO")
        carreras["1REM"] = dict(carreras["1MAT"], title="Otra", career="1REM", modality="Virtual")
        mallas = {k: construir_malla(k, v, "synthetic") for k, v in carreras.items()}
        cat = Catalogo(mallas, {}, {"202620": construir_periodo(o)}, {"mallas": "fixture"})
        self.api = Api(ServicioAcademico(cat))
        self.cli = Cliente(self.api)
        self.cli("POST", "/api/v1/auth/register",
                 {"usuario": "dos.perfil", "password": "clave-sintetica-1", "nickname": "Demo"})
        self.cli("PATCH", PERFIL, {"carrera": "1CMP"})

    def test_activar_cambiar_recuperar_y_retirar(self):
        self.assertEqual(self.cli("GET", RUTA)[1], BASE)
        self.assertEqual(self.cli("PUT", RUTA, DOBLE_INICIAL)[1], dict(DOBLE_INICIAL, revision=1))
        self.assertEqual(self.cli("GET", "/api/v1/me/passed-courses")[1]["aprobadas"], [])
        self.assertEqual(self.cli("GET", PERFIL)[1]["carrera"], "1CMP")
        self.assertEqual(codigo(lambda: self.cli("PUT", RUTA, DOBLE_INICIAL)), (409, "SECOND_CAREER_CHANGED"))
        cambio = dict(carrera="1CMP", segunda_carrera="1BIO", revision=1)
        self.assertEqual(self.cli("PUT", RUTA, cambio)[1]["aprobadas_segunda"], [])
        self.assertEqual(self.cli("PUT", RUTA, dict(BASE, revision=2))[1], dict(BASE, revision=3))
        self.assertEqual(self.cli("PUT", RUTA, dict(cambio, segunda_carrera="1MAT", revision=3))[1],
                         dict(DOBLE_INICIAL, revision=4))
        self.cli("PATCH", PERFIL, {"carrera": "1BIO"})
        self.assertEqual(self.cli("GET", RUTA)[1], dict(BASE, carrera="1BIO", revision=5))
        self.cli("PATCH", PERFIL, {"carrera": "1CMP"})
        estado = self.cli("GET", RUTA)[1]
        self.assertIsNone(estado["segunda_carrera"])
        self.assertEqual(self.cli("PUT", RUTA, dict(cambio, segunda_carrera="1MAT",
                                                  revision=estado["revision"]))[1]["aprobadas_segunda"], ["SYN 1100"])
        self.assertIn("perfil_doble", self.cli("GET", "/api/v1/me/export")[1])

    def test_republicacion_no_convierte_exclusivas_en_compartidas_aprobadas(self):
        self.cli("PUT", RUTA, DOBLE_INICIAL)
        anterior = self.api.s
        m, o = datos("202620")
        carreras = m["careers"]
        carreras["1CMP"]["courses"].append(carreras["1MAT"]["courses"][-2])  # SYN 1100
        mallas = {k: construir_malla(k, v, "synthetic-v2") for k, v in carreras.items()}
        cat = Catalogo(mallas, {}, {"202620": construir_periodo(o)}, {"mallas": "fixture"})
        self.api.s = ServicioAcademico(cat)
        self.assertEqual(self.cli("GET", RUTA)[1]["aprobadas_segunda"], [])
        self.assertEqual(self.cli("GET", "/api/v1/me/passed-courses")[1]["aprobadas"], [])
        cambio = dict(DOBLE_INICIAL, revision=1, aprobadas_segunda=["SYN 1101"])
        self.assertEqual(self.cli("PUT", RUTA, cambio)[1]["aprobadas_segunda"], ["SYN 1101"])
        self.api.s = anterior
        self.assertEqual(self.cli("GET", RUTA)[1]["aprobadas_segunda"], ["SYN 1100", "SYN 1101"])

    def test_no_admite_perfiles_ajenos_incompatibles_ni_materias_compartidas(self):
        self.assertEqual(codigo(lambda: Cliente(self.api)("GET", RUTA))[0], 401)
        for invalido in ({"carrera": "1MAT"}, {"segunda_carrera": "1CMP"}, {"segunda_carrera": "1REM"},
                         {"segunda_carrera": "1ZZZ"}, {"aprobadas_segunda": ["SYN 1001"]},
                         {"aprobadas_segunda": ["SYN 1002"]}, {"aprobadas_segunda": ["EXT 0000"]},
                         {"revision": True}, {"aprobadas_segunda": "SYN 1100"}, {"usuario": "otra"},
                         {"aprobadas_segunda": ["SYN 1100"] * 301}, {"segunda_carrera": None}):
            with self.subTest(invalido=invalido):
                error = codigo(lambda mal=invalido: self.cli("PUT", RUTA, dict(DOBLE_INICIAL, **mal)))
                self.assertIsNotNone(error)
                self.assertEqual(self.cli("GET", RUTA)[1], BASE)
