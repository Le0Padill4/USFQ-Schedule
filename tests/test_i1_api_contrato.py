"""Contrato de docs/contratos_paa.md comprobado contra el adaptador de prueba.

Cuentas sintéticas, en proceso (sin HTTP). Las mismas comprobaciones, por HTTP y contra la API real de I2,
están en tests/aceptacion/test_api_http.py (USFQ_API_URL); ver docs/aceptacion_backend_real.md.
"""
import unittest

from scripts.dev.servidor_dev import Api, ErrorApi
from services import ServicioAcademico
from tests.test_i1_reglas_y_vinculos import catalogo


class Cliente:
    def __init__(self, api: Api, ip="10.0.0.1"):
        self.api, self.token, self.csrf, self.ip = api, None, None, ip

    def __call__(self, metodo, ruta, cuerpo=None, **query):
        estado, datos, cookie = self.api.manejar(metodo, ruta, {k: [v] for k, v in query.items()}, cuerpo,
                                                 self.token, self.csrf, self.ip)
        if cookie:
            self.token = cookie
            self.csrf = self.api.manejar("GET", "/api/v1/auth/session", {}, None, self.token, None, self.ip)[1]["csrf"]
        elif cookie == "":
            self.token = self.csrf = None
        return estado, datos


def codigo(fn):
    try:
        fn()
    except ErrorApi as e:
        return e.estado, e.codigo
    return None


class ContratoTest(unittest.TestCase):
    def setUp(self):
        self.api = Api(ServicioAcademico(catalogo()))
        self.a, self.b = Cliente(self.api), Cliente(self.api, "10.0.0.2")
        self.a("POST", "/api/v1/auth/register",
               {"usuario": "demo.ana", "password": "clave-sintetica-1", "nickname": "Ana"})
        self.b("POST", "/api/v1/auth/register",
               {"usuario": "demo.beto", "password": "clave-sintetica-2", "nickname": "Beto"})

    def onboarding(self, c, aprobadas=("SYN 0001", "SYN 0002", "SYN 0003")):
        c("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})
        c("PUT", "/api/v1/me/passed-courses", {"aprobadas": list(aprobadas), "equivalencias": {}})
        c("PATCH", "/api/v1/me/profile", {"onboarding_completo": True})

    def test_registro_inicio_y_cierre_de_sesion(self):
        self.assertEqual(self.a("GET", "/api/v1/auth/session")[1]["nickname"], "Ana")
        self.assertEqual(self.a("POST", "/api/v1/auth/logout")[0], 204)
        self.assertEqual(codigo(lambda: self.a("GET", "/api/v1/me/profile")), (401, "NO_SESSION"))
        self.assertEqual(codigo(lambda: self.a("POST", "/api/v1/auth/login",
                                               {"usuario": "demo.ana", "password": "incorrecta-xx"})),
                         (401, "INVALID_CREDENTIALS"))
        estado, datos = self.a("POST", "/api/v1/auth/login", {"usuario": "demo.ana", "password": "clave-sintetica-1"})
        self.assertEqual((estado, datos["usuario"]), (200, "demo.ana"))
        self.assertEqual(codigo(lambda: self.a("POST", "/api/v1/auth/register",
                                               {"usuario": "demo.ana", "password": "x" * 12, "nickname": "Otra"})),
                         (409, "USER_EXISTS"))
        self.assertEqual(codigo(lambda: Cliente(self.api)("POST", "/api/v1/auth/register",
                                                          {"usuario": "corta", "password": "123", "nickname": "Ab"})),
                         (400, "WEAK_PASSWORD"))

    def test_perfil_y_progreso_se_recuperan_al_volver(self):
        self.onboarding(self.a)
        self.a("POST", "/api/v1/auth/logout")
        self.a("POST", "/api/v1/auth/login", {"usuario": "demo.ana", "password": "clave-sintetica-1"})
        perfil = self.a("GET", "/api/v1/me/profile")[1]
        self.assertEqual((perfil["carrera"], perfil["onboarding_completo"]), ("1CMP", True))
        self.assertEqual(self.a("GET", "/api/v1/me/passed-courses")[1]["aprobadas"],
                         ["SYN 0001", "SYN 0002", "SYN 0003"])
        eleg = {m["codigo"]: m["estado"] for m in self.a("GET", "/api/v1/me/eligibility")[1]["materias"]}
        self.assertEqual((eleg["SYN 0004"], eleg["SYN 0005"]), ("habilitada", "bloqueada"))
        # Editar el progreso recalcula la elegibilidad.
        self.a("PUT", "/api/v1/me/passed-courses", {"aprobadas": ["SYN 0001", "SYN 0002", "SYN 0003", "SYN 0004"]})
        eleg = {m["codigo"]: m["estado"] for m in self.a("GET", "/api/v1/me/eligibility")[1]["materias"]}
        self.assertEqual(eleg["SYN 0005"], "habilitada")

    def test_codigos_fuera_de_la_malla(self):
        self.a("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})
        self.assertEqual(codigo(lambda: self.a("PUT", "/api/v1/me/passed-courses", {"aprobadas": ["NOE 1234"]})),
                         (400, "UNKNOWN_COURSE"))

    def test_csrf_obligatorio(self):
        self.a.csrf = None
        self.assertEqual(codigo(lambda: self.a("PATCH", "/api/v1/me/profile", {"nickname": "Mal"})), (403, "CSRF"))

    def test_horarios_guardados_y_aislamiento(self):
        self.onboarding(self.a, ())
        self.onboarding(self.b, ())
        estado, h = self.a("POST", "/api/v1/me/schedules",
                           {"nombre": "Plan A", "periodo": "202620", "nrcs": ["1A", "E1", "2A", "L1", "4C"]})
        self.assertEqual(estado, 201)
        self.assertEqual([x["nombre"] for x in self.a("GET", "/api/v1/me/schedules")[1]], ["Plan A"])
        detalle = self.a("GET", f"/api/v1/me/schedules/{h['id']}")[1]["detalle"]
        self.assertTrue(detalle["valido"])
        # Beto no ve ni borra el horario de Ana.
        self.assertEqual(self.b("GET", "/api/v1/me/schedules")[1], [])
        self.assertEqual(codigo(lambda: self.b("GET", f"/api/v1/me/schedules/{h['id']}")), (404, "NOT_FOUND"))
        self.assertEqual(codigo(lambda: self.b("DELETE", f"/api/v1/me/schedules/{h['id']}")), (404, "NOT_FOUND"))
        self.b("PUT", "/api/v1/me/passed-courses", {"aprobadas": ["SYN 1001"]})
        self.assertEqual(self.a("GET", "/api/v1/me/passed-courses")[1]["aprobadas"], [])
        # Un horario inválido no se guarda.
        self.assertEqual(codigo(lambda: self.a("POST", "/api/v1/me/schedules",
                                               {"nombre": "Malo", "periodo": "202620", "nrcs": ["1A", "E2"]})),
                         (422, "INVALID_SCHEDULE"))
        self.assertEqual(self.a("DELETE", f"/api/v1/me/schedules/{h['id']}")[0], 204)

    def test_generacion_usa_el_perfil(self):
        self.onboarding(self.a, ())
        self.a("PUT", "/api/v1/me/preferences", {"profesores_evitar": ["Prof Alfa, Ana"], "k": 3})
        r = self.a("POST", "/api/v1/schedules/generate",
                   {"periodo": "202620", "requeridas": ["SYN 1001", "SYN 1002", "SYN 1004"]})[1]
        self.assertEqual(r["estado"], "optimo")
        self.assertTrue(r["horarios"])
        self.assertTrue(all("1A" not in h["nrcs"] for h in r["horarios"]))
        self.assertLessEqual(len(r["horarios"]), 3)

    def test_cambio_de_carrera_limpia_codigos(self):
        self.onboarding(self.a)
        r = self.a("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})[1]
        self.assertEqual(r["ignoradas"], [])


class VisitaTest(unittest.TestCase):
    def test_explorar_y_simular_sin_crear_una_sesion(self):
        api = Api(ServicioAcademico(catalogo()))
        visitar = Cliente(api)
        perfil = {"carrera": "1CMP"}
        for accion, parametros in (
            ("eligibility", {}),
            ("projection", {"parametros": {}}),
            ("generate", {"solicitud": {"requeridas": ["SYN 1001", "SYN 1002", "SYN 1004"]}}),
            ("validate", {"seleccion": {"nrcs": ["1A", "E1", "2A", "L1", "4C"]}}),
        ):
            self.assertEqual(visitar("POST", "/api/v1/visitor/" + accion,
                                     {"perfil": perfil, **parametros})[0], 200)
        self.assertFalse(api.db.usuarios or api.db.sesiones or visitar.token)
        self.assertEqual(codigo(lambda: visitar("POST", "/api/v1/visitor/generate",
                                               {"perfil": perfil, "usuario": "ficticio"}))[0], 422)


if __name__ == "__main__":
    unittest.main()
