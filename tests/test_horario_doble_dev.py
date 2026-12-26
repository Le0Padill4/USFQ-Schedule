"""Contrato del adaptador de desarrollo con dos mallas y una oferta inventadas."""

import unittest
from unittest.mock import patch

from scripts.dev.servidor_dev import Api
from services import ServicioAcademico
from services.catalogo import Catalogo, construir_malla, construir_periodo
from tests.test_i1_api_contrato import Cliente, codigo

DOBLE = {"segunda_carrera": "1MAT", "aprobadas_segunda": ["SYN 1100"]}
CURSOS = ["SYN 1001", "SYN 1002", "SYN 1003", "SYN 1004"]


def datos(periodo):
    fecha = "2026-01-01T00:00:00Z"
    materias = [
        {"code": c, "name": f"Materia sintética {i}", "credits": 3, "sem": 2,
         "req": "SYN 1100" if i == 4 else ""}
        for i, c in enumerate([*CURSOS, "SYN 1100", "SYN 1101"], 1)
    ]
    carreras = {
        c: {"career": c, "title": "Carrera de prueba " + c, "modality": "Presencial", "courses": cursos}
        for c, cursos in (("1CMP", materias[:2]), ("1MAT", materias[1:]))
    }
    filas = [
        {"codigo": m["code"], "nombre": m["name"], "creditos": 3, "cupos": 20, "inscritos": 0,
         "horarios": [{"dias": "LMXJ"[i], "inicio": "08:00", "fin": "09:00"}],
         "docente": "", "docentes": [], "liga": "", "vinculos": [], "restricciones": {},
         "tipo": "Teoría", "nrc": f"{i+1:03d}"} for i, m in enumerate(materias[:4])
    ]
    return (
        {"source": "synthetic", "retrieved": fecha, "note": "synthetic", "names": {}, "careers": carreras},
        {"periodo": periodo, "periodo_nombre": "Sintético", "fuente": "synthetic", "consultado": fecha,
         "metodo": "synthetic", "campos": "synthetic", "docentes": "sinteticos", "ofertas": filas},
    )


class DobleDevTest(unittest.TestCase):
    def setUp(self):
        m, o = datos("202620")
        mallas = {k: construir_malla(k, v, "sintetica@1") for k, v in m["careers"].items()}
        cat = Catalogo(mallas, {}, {"202620": construir_periodo(o)}, {"mallas": "fixture"})
        self.api = Api(ServicioAcademico(cat))
        self.cliente = Cliente(self.api)
        self.cliente("POST", "/api/v1/auth/register",
                     {"usuario": "dos.carreras", "password": "clave-sintetica-1", "nickname": "Demo"})
        self.cliente("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})
        self.body = dict(DOBLE, periodo="202620")

    def test_contexto_privado_cambio_reversible_y_comprobante(self):
        cli = self.cliente
        eleg = cli("POST", "/api/v1/schedules/eligibility", self.body)[1]
        self.assertEqual(len(eleg["materias"]), 6)
        req = dict(self.body, requeridas=CURSOS)
        opcion = cli("POST", "/api/v1/schedules/generate", req)[1]["horarios"][0]
        sel = dict(self.body, nrcs=opcion["nrcs"])
        self.assertTrue(cli("POST", "/api/v1/schedules/validate", sel)[1]["valido"])
        ruta = "/api/v1/me/schedules"
        guardar = dict(sel, nombre="Doble", origen="generado", puntaje=opcion["puntaje"],
                       comprobante_puntaje=opcion["comprobante_puntaje"])
        alterado = dict(guardar, aprobadas_segunda=["SYN 1100", "SYN 1101"])
        self.assertEqual(codigo(lambda: cli("POST", ruta, alterado))[0], 422)
        estado, guardado = cli("POST", ruta, guardar)
        self.assertEqual(estado, 201)
        self.assertEqual(guardado["carrera"], "1CMP")
        self.assertEqual(cli("GET", ruta)[1][0]["segunda_carrera"], "1MAT")
        self.assertEqual(cli("GET", "/api/v1/me/export")[1]["horarios"][0]["aprobadas_segunda"], ["SYN 1100"])
        self.assertEqual(cli("GET", "/api/v1/me/passed-courses")[1]["aprobadas"], [])
        self.assertEqual(len(cli("GET", "/api/v1/me/eligibility")[1]["materias"]), 2)
        with patch("scripts.dev.servidor_dev.contexto_desde_perfil", return_value=None) as contexto:
            cli("POST", "/api/v1/assistant/messages", {"mensaje": "hola"})
            self.assertEqual(contexto.call_args.args[4], [])
        detalle = ruta + "/" + guardado["id"]
        self.assertTrue(cli("GET", detalle)[1]["detalle"]["valido"])
        cli("PATCH", "/api/v1/me/profile", {"carrera": "1MAT"})
        self.assertTrue(cli("GET", ruta)[1][0]["historico"])
        self.assertIsNone(cli("GET", detalle)[1]["detalle"])
        cli("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})
        self.assertTrue(cli("GET", detalle)[1]["detalle"]["valido"])

    def test_visitante_y_campos_invalidos(self):
        cli = Cliente(self.api)
        perfil = {"carrera": "1CMP"}
        base = "/api/v1/visitor/"
        eleg = cli("POST", base+"eligibility", dict(DOBLE, perfil=perfil))[1]
        self.assertEqual(len(eleg["materias"]), 6)
        generacion = cli("POST", base+"generate", {"perfil": perfil, "solicitud": dict(self.body, requeridas=CURSOS)})
        opcion = generacion[1]["horarios"][0]
        self.assertNotIn("comprobante_puntaje", opcion)
        sel = dict(self.body, nrcs=opcion["nrcs"])
        self.assertTrue(cli("POST", base+"validate", {"perfil": perfil, "seleccion": sel})[1]["valido"])
        for mal in ({"aprobadas_segunda": ["SYN 1100"]}, dict(DOBLE, aprobadas_segunda="SYN 1100"),
                    dict(DOBLE, aprobadas_segunda=["SYN 1100"] * 301)):
            self.assertEqual(codigo(lambda mal=mal: cli("POST", base+"eligibility", dict(mal, perfil=perfil)))[0], 422)
