"""Bloque 2: comportamiento multicarrera de los servicios, el asistente y el adaptador de desarrollo.

Usa el catálogo del repositorio (66 mallas públicas + oferta seudonimizada) y cuentas sintéticas.
"""
import unittest

from scripts.dev.servidor_dev import Api, ErrorApi
from services import ServicioAcademico
from services.asistente.asistente import Asistente
from services.catalogo import MallasPerezosas, cargar_json
from services.restricciones_seccion import revisar

PERIODO = "202620"


def servicio():
    if not hasattr(servicio, "s"):
        servicio.s = ServicioAcademico(cargar_json())
    return servicio.s


class RestriccionesDeCarreraTest(unittest.TestCase):
    def seccion(self, nrc):
        return next(s for s in servicio().catalogo.periodos[PERIODO].secciones if s.nrc == nrc)

    def test_nombre_banner_confirmado_en_la_oferta_se_aplica(self):
        s = servicio()
        sec = self.seccion("4523")  # restringido a «COMPUTACIÓN»
        self.assertEqual(s._nombres_banner("1MAT", PERIODO), (("MATEMÁTICA",), True))
        rev = s._revisar(sec, "1MAT", None)
        self.assertFalse(rev.permitida)
        self.assertTrue(s._revisar(sec, "1CMP", None).permitida)

    def test_nombre_banner_sin_confirmar_queda_sin_verificar_y_no_excluye(self):
        s = servicio()
        nombres, confirmados = s._nombres_banner("1ADM", PERIODO)
        self.assertFalse(confirmados)  # el nombre no aparece en ninguna restricción cargada
        rev = s._revisar(self.seccion("4523"), "1ADM", None)
        self.assertTrue(rev.permitida)
        self.assertTrue(any("no se pudo confirmar" in x for x in rev.sin_verificar), rev.sin_verificar)

    def test_compatibilidad_sin_nombres(self):
        sec = self.seccion("4523")
        self.assertFalse(revisar(sec, "1MAC").permitida)
        self.assertTrue(revisar(sec, "1CMP").permitida)
        self.assertTrue(revisar(sec, "9XYZ").permitida)  # carrera sin nombre conocido: no se excluye


class CargaPerezosaTest(unittest.TestCase):
    def test_listar_carreras_no_construye_mallas(self):
        cat = cargar_json()
        self.assertIsInstance(cat.mallas, MallasPerezosas)
        carreras = ServicioAcademico(cat).carreras()["carreras"]
        self.assertGreaterEqual(len(carreras), 60)
        self.assertEqual(cat.mallas._hechas, {})
        ids = {c["id"] for c in carreras}
        self.assertTrue({"1CMP", "1MAC", "1ADM", "1MAT"} <= ids)
        por_id = {c["id"]: c for c in carreras}
        self.assertEqual(por_id["1CMP"]["verificacion"], "verificada_manualmente")
        self.assertEqual(por_id["1ADM"]["verificacion"], "extraida_automaticamente")
        self.assertTrue(por_id["1ADM"]["colegio"])
        self.assertEqual(cat.mallas.carreras_con("CMP 3005")[:1], ["1CMP"])


class AsistenteMulticarreraTest(unittest.TestCase):
    def test_sin_sesion_cita_una_malla_que_contiene_la_materia(self):
        r = Asistente(servicio(), semilla=1).responder("¿qué requisitos tiene ADM 2005?")
        self.assertIn("ADM 2005", r["texto"])
        # Bloque 4: se citan las carreras que comparten el requisito (hasta 5 y «y N más»), no una sola.
        citadas = r["texto"].split("malla pública (")[1].split(")")[0].split(" y ")[0].split(", ")
        self.assertTrue(citadas)
        for carrera in citadas:
            self.assertIn(carrera, servicio().catalogo.mallas.carreras_con("ADM 2005"))

    def test_sin_sesion_prefiere_malla_verificada(self):
        r = Asistente(servicio(), semilla=1).responder("¿qué requisitos tiene CMP 3005?")
        self.assertIn("malla pública (1CMP", r["texto"])  # la verificada se cita primero


class CambioDeCarreraDevTest(unittest.TestCase):
    def setUp(self):
        from tests.test_i1_api_contrato import Cliente
        self.api = Api(servicio())
        self.c = Cliente(self.api, "10.0.0.9")
        self.c("POST", "/api/v1/auth/register", {"usuario": "demo.multi", "password": "clave-sintetica-9",
                                                 "nickname": "Multi"})

    def test_conserva_historial_y_lo_recupera(self):
        c = self.c
        c("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})
        cmp_ = {m["codigo"] for m in servicio().malla("1CMP")["materias"]}
        mat = {m["codigo"] for m in servicio().malla("1MAT")["materias"]}
        compartida = sorted(cmp_ & mat - {x for x in cmp_ if " " not in x})[0]
        propia = sorted(x for x in cmp_ - mat if x.startswith("CMP "))[0]
        c("PUT", "/api/v1/me/passed-courses", {"aprobadas": [compartida, propia]})
        perfil = c("PATCH", "/api/v1/me/profile", {"carrera": "1MAT"})[1]
        self.assertEqual(perfil["ignoradas"], [propia])
        progreso = c("GET", "/api/v1/me/passed-courses")[1]
        self.assertEqual(progreso["aprobadas"], [compartida])
        self.assertEqual(progreso["historial"]["aprobadas"], [propia])
        c("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})
        self.assertEqual(sorted(c("GET", "/api/v1/me/passed-courses")[1]["aprobadas"]), sorted([compartida, propia]))

    def test_componentes_sin_sesion_exigen_carrera(self):
        from tests.test_i1_api_contrato import Cliente
        anon = Cliente(self.api, "10.0.0.10")
        with self.assertRaises(ErrorApi) as e:
            anon("GET", f"/api/v1/offerings/{PERIODO}/4523/components")
        self.assertEqual(e.exception.codigo, "UNKNOWN_CAREER")
        self.assertEqual(anon("GET", f"/api/v1/offerings/{PERIODO}/4523/components", career="1CMP")[0], 200)


if __name__ == "__main__":
    unittest.main()
