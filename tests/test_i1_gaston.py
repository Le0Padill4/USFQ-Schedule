"""Gastón: capa conversacional del asistente (saludos, presentación, variantes, contexto ligero,
sesión y casos desconocidos). Sin modelo de lenguaje: reglas sobre texto normalizado y ServicioAcademico.

Usuarios sintéticos; la malla y la oferta son las del repositorio.
"""
import json
import unittest

from scripts.dev.servidor_dev import Api, ErrorApi
from services import ServicioAcademico
from services.asistente.asistente import Asistente, Contexto
from services.asistente.conversacion import Conversacion, sociales, textos_sociales

SERVICIO = ServicioAcademico()
PERIODO = max(SERVICIO.catalogo.periodos)
APROBADAS = ["MAT 1201", "ESL 0001", "ESL 0002", "ESL 0003"]


def ctx(**k):
    return Contexto("1CMP", PERIODO, list(APROBADAS), nickname="Ana", **k)


def charla(asistente, mensajes, contexto=None):
    conv, salida = None, []
    for m in mensajes:
        r = asistente.responder(m, contexto, conv)
        conv = r["conversacion"]
        salida.append(r)
    return salida


class SocialTest(unittest.TestCase):
    def setUp(self):
        self.a = Asistente(SERVICIO, semilla=1)

    def test_saludos_tolerantes(self):
        for m in ("hola", "Holaa", "HOLAAA!!", "  hola   gastón ", "ola", "holi", "buenas", "Buenos días",
                  "buenas tardes", "buenas noches", "hey", "¿Qué tal?", "Hola Gastón", "Hooolaaa", "holas"):
            with self.subTest(m=m):
                r = self.a.responder(m)
                self.assertEqual((r["tipo"], r["intencion"], r["animo"]), ("conversacion", "saludo", "saludo"))

    def test_presentacion(self):
        for m in ("quién eres", "¿Cómo te llamas?", "qué eres", "¿Qué puedes hacer?", "para qué sirves"):
            with self.subTest(m=m):
                r = self.a.responder(m)
                self.assertEqual(r["intencion"], "presentacion")
                self.assertIn("Gastón", r["texto"])
        # la presentación de referencia está entre las variantes
        self.assertIn("Soy Gastón, tu compañero académico en USFQ Schedule. Puedo ayudarte a entender tus "
                      "prerrequisitos, encontrar materias, consultar profesores y organizar tu horario.",
                      textos_sociales(None, False)["presentacion"])

    def test_agradecimientos_y_despedidas(self):
        for m in ("gracias", "Muchas gracias!", "gracias Gastón", "perfecto", "excelente", "genial", "me sirvió",
                  "graciias"):
            with self.subTest(m=m):
                self.assertEqual(self.a.responder(m)["intencion"], "agradecimiento")
        for m in ("chao", "adiós", "hasta luego", "nos vemos", "eso es todo"):
            with self.subTest(m=m):
                self.assertEqual(self.a.responder(m)["intencion"], "despedida")

    def test_charla(self):
        casos = {"cómo estás": "como_estas", "¿estás ahí?": "estas_ahi", "¿me puedes ayudar?": "ayuda",
                 "no entiendo": "no_entiendo", "explícame mejor": "no_entiendo", "¿qué hago ahora?": "que_hago"}
        for m, esperado in casos.items():
            with self.subTest(m=m):
                self.assertEqual(self.a.responder(m)["intencion"], esperado)

    def test_sin_falsos_positivos_sociales(self):
        for m in ("leer el calendario", "carrera de computación", "holanda", "olas"):
            with self.subTest(m=m):
                self.assertEqual(sociales(m), [])

    def test_variantes_no_se_repiten_seguidas(self):
        for semilla in range(10):
            r = charla(Asistente(SERVICIO, semilla=semilla), ["hola"] * 6)
            textos = [x["texto"] for x in r]
            for a, b in zip(textos, textos[1:], strict=False):
                self.assertNotEqual(a, b, semilla)
        for intencion, opciones in textos_sociales("Ana", True).items():
            self.assertTrue(3 <= len(opciones) <= 5, intencion)

    def test_variantes_deterministas_con_semilla(self):
        a = [x["texto"] for x in charla(Asistente(SERVICIO, semilla=42), ["hola", "gracias", "chao", "asdf"])]
        b = [x["texto"] for x in charla(Asistente(SERVICIO, semilla=42), ["hola", "gracias", "chao", "asdf"])]
        self.assertEqual(a, b)

    def test_nickname_solo_con_sesion(self):
        con = Asistente(SERVICIO, semilla=3).responder("hola", ctx())
        self.assertIn("Ana", con["texto"])
        sin = Asistente(SERVICIO, semilla=3).responder("hola")
        self.assertNotIn("Ana", sin["texto"])


class AcademicoPrimeroTest(unittest.TestCase):
    def test_saludo_mas_pregunta_responde_lo_academico(self):
        a = Asistente(SERVICIO, semilla=5)
        r = a.responder("Hola Gastón, ¿qué materias puedo tomar?", ctx())
        self.assertEqual((r["tipo"], r["intencion"]), ("motor", "materias_disponibles"))
        self.assertTrue(r["texto"].startswith(("¡Hola! ", "¡Buenas! ")))
        disp = [m["codigo"] for m in SERVICIO.elegibilidad("1CMP", APROBADAS)["materias"]
                if m["estado"] == "habilitada" and not m["marcador"]]
        self.assertEqual(r["datos"]["disponibles"], disp)

    def test_gracias_mas_pregunta(self):
        r = Asistente(SERVICIO, semilla=5).responder("gracias, ¿y qué inglés me toca?", ctx())
        self.assertEqual(r["intencion"], "ingles")

    def test_desconocidas_amables_y_sin_inventar(self):
        a = Asistente(SERVICIO, semilla=0)
        r = charla(a, ["cuál es la capital de Francia", "asdf", "recomiéndame una película"])
        for x in r:
            self.assertEqual(x["tipo"], "desconocido")
            self.assertIsNone(x["datos"])
            self.assertTrue(x["acciones"])
        self.assertNotEqual(r[0]["texto"], r[1]["texto"])
        for opcion in textos_sociales(None, False)["desconocido"]:
            self.assertNotRegex(opcion, r"(?i)\b(ia|inteligencia artificial|modelo de lenguaje)\b")

    def test_faq_con_formulaciones_nuevas(self):
        casos = {"¿Por qué tengo que tomar un ejercicio?": "componentes",
                 "¿Puedo cambiar el laboratorio?": "componentes", "La clase está llena": "cupos",
                 "¿Cómo actualizo mi progreso?": "actualizar_aprobadas", "¿Qué significa parcial?": "optimo_parcial",
                 "¿Cómo me exonero del inglés?": "exoneraciones", "¿Qué es un NRC?": "nrc",
                 "¿Qué significa Agrupado con?": "agrupado_con", "¿Cómo guardo mi horario?": "guardar_horario"}
        a = Asistente(SERVICIO, semilla=0)
        for m, esperado in casos.items():
            with self.subTest(m=m):
                r = a.responder(m, ctx())
                self.assertEqual((r["tipo"], r["intencion"]), ("faq", esperado))
                self.assertTrue(r["fuentes"])


class SesionTest(unittest.TestCase):
    PERSONALES = ["¿Qué materias puedo tomar?", "¿Qué puedo coger el próximo semestre?", "¿Qué materias me faltan?",
                  "¿Qué materias tengo bloqueadas?", "¿Qué materias debería tomar primero?", "¿Qué inglés me toca?",
                  "Hazme un horario sin viernes", "¿Tengo cruces?", "¿Dónde están mis horarios?"]

    def test_sin_sesion_invita_a_iniciar_sesion(self):
        a = Asistente(SERVICIO, semilla=0)
        for m in self.PERSONALES:
            with self.subTest(m=m):
                r = a.responder(m)
                self.assertEqual((r["tipo"], r["intencion"]), ("conversacion", "login"))
                self.assertIn("Inicia sesión", r["texto"])
                self.assertIn({"tipo": "abrir", "ruta": "#/entrar", "texto": "Iniciar sesión"}, r["acciones"])
                self.assertIsNone(r["datos"])

    def test_sin_sesion_lo_publico_si_se_responde(self):
        a = Asistente(SERVICIO, semilla=0)
        r = a.responder("¿Cuáles son los prerrequisitos de MAT 1202?")
        self.assertEqual(r["tipo"], "motor")
        self.assertIn("MAT 1201", r["texto"])
        self.assertIn("malla pública", r["texto"])
        r = a.responder("¿Quién da MAT 1202?")
        self.assertEqual(r["intencion"], "profesores")
        oferta = SERVICIO.oferta(PERIODO, "MAT 1202")["secciones"]
        self.assertTrue(all(s["nrc"] in r["texto"] for s in oferta))

    def test_con_sesion_personaliza_desde_el_servicio(self):
        a = Asistente(SERVICIO, semilla=0)
        c = ctx()
        bloq = [m for m in SERVICIO.elegibilidad("1CMP", APROBADAS)["materias"]
                if m["estado"] == "bloqueada" and not m["marcador"]]
        r = a.responder("¿Qué materias tengo bloqueadas?", c)
        self.assertEqual(r["datos"]["bloqueadas"], [m["codigo"] for m in bloq])
        r = a.responder("¿Qué inglés me toca?", c)
        self.assertEqual(r["datos"]["disponibles"], ["ESL 0004"])
        r = a.responder("Hazme un horario sin viernes", c)
        self.assertEqual(r["intencion"], "generar")
        for h in r["datos"]["generacion"]["horarios"]:
            for m in h["materias"]:
                for s in m["secciones"]:
                    self.assertNotIn(4, [x["dia"] for x in s["reuniones"]])
        self.assertTrue(any(x["tipo"] == "guardar_horario" for x in r["acciones"]))  # se guarda solo al confirmar

    def test_preferencias_de_horario(self):
        a = Asistente(SERVICIO, semilla=0)
        r = a.responder("quiero menos huecos", ctx())
        self.assertEqual(r["intencion"], "generar")
        self.assertIn("menos huecos", r["texto"])
        r = a.responder("no quiero clases temprano", ctx())
        self.assertIn("7:00", r["texto"])
        self.assertIn("preferencia", r["texto"])

    def test_cruces_del_ultimo_horario(self):
        r = charla(Asistente(SERVICIO, semilla=0), ["Hazme un horario", "¿Tengo cruces?"], ctx())
        self.assertEqual(r[1]["intencion"], "tengo_cruces")
        self.assertIn("no tiene cruces", r[1]["texto"])
        self.assertEqual(r[1]["conversacion"]["ultimo_horario"], r[0]["datos"]["generacion"]["horarios"][0]["nrcs"])


class ContextoLigeroTest(unittest.TestCase):
    def test_referencia_a_la_ultima_materia(self):
        r = charla(Asistente(SERVICIO, semilla=0), ["MAT 1202", "¿Y qué profesores la dan?"])
        self.assertEqual(r[0]["conversacion"]["ultima_materia"], "MAT 1202")
        self.assertEqual(r[1]["intencion"], "profesores")
        self.assertIn("MAT 1202", r[1]["texto"])

    def test_referencia_sin_materia_pide_aclaracion(self):
        r = Asistente(SERVICIO, semilla=0).responder("¿Y qué profesores la dan?")
        self.assertNotEqual(r["tipo"], "motor")

    def test_nombre_ambiguo_pide_aclaracion(self):
        r = Asistente(SERVICIO, semilla=0).responder("¿Cuáles son los prerrequisitos de Cálculo?", ctx())
        self.assertEqual(r["intencion"], "aclaracion")
        self.assertTrue(all(x["tipo"] == "preguntar" for x in r["acciones"]))
        self.assertIn("MAT 1201", r["texto"])

    def test_ultimo_profesor(self):
        docente = SERVICIO.oferta(PERIODO, "MAT 1202")["secciones"][0]["docentes"][0]
        r = charla(Asistente(SERVICIO, semilla=0), [f"¿Qué horarios tiene {docente}?",
                                                     "¿qué horarios tiene ese profesor?"])
        self.assertEqual(r[0]["conversacion"]["ultimo_profesor"], docente)
        self.assertIn(docente, r[1]["texto"])

    def test_conversacion_manipulada_se_descarta(self):
        malas = {"ultima_materia": "<script>", "ultima_intencion": "borrar_todo", "ultimo_profesor": "x" * 500,
                 "ultimo_horario": ["1; DROP"], "variantes": {"saludo": 99, "otra": 1}}
        c = Conversacion.desde_dict(malas)
        self.assertEqual(c.como_dict(), Conversacion().como_dict())
        self.assertEqual(Conversacion.desde_dict("no es un dict").como_dict(), Conversacion().como_dict())
        r = Asistente(SERVICIO, semilla=0).responder("¿Y qué profesores la dan?", None, malas)
        self.assertNotIn("<script>", r["texto"])

    def test_contexto_no_reemplaza_el_progreso_verificado(self):
        # la conversación no puede declarar materias aprobadas ni cambiar la carrera
        r = Asistente(SERVICIO, semilla=0).responder("¿Qué materias puedo tomar?", None,
                                                     {"aprobadas": ["MAT 1202"], "carrera": "1MAC"})
        self.assertEqual(r["intencion"], "login")
        self.assertNotIn("aprobadas", r["conversacion"])


class AdaptadorTest(unittest.TestCase):
    """El servidor de desarrollo pasa la conversación y el nickname; cerrar sesión deja de personalizar."""

    def setUp(self):
        from tests.test_i1_api_contrato import Cliente
        self.api = Api(SERVICIO)
        self.c = Cliente(self.api, "10.0.0.9")

    def msg(self, mensaje, conversacion=None):
        cuerpo = {"mensaje": mensaje} if conversacion is None else {"mensaje": mensaje, "conversacion": conversacion}
        return self.c("POST", "/api/v1/assistant/messages", cuerpo)[1]["respuesta"]

    def test_conversacion_y_cierre_de_sesion(self):
        self.c("POST", "/api/v1/auth/register", {"usuario": "gaston.prueba", "password": "clave-sintetica-9",
                                                 "nickname": "Ana"})
        self.c("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})
        r1 = self.msg("hola")
        self.assertIn("Ana", r1["texto"])
        r2 = self.msg("MAT 1202", r1["conversacion"])
        r3 = self.msg("¿Y qué profesores la dan?", r2["conversacion"])
        self.assertIn("MAT 1202", r3["texto"])
        self.c("POST", "/api/v1/auth/logout", {})
        self.c.csrf = None
        r4 = self.msg("¿Qué materias puedo tomar?")
        self.assertEqual(r4["intencion"], "login")
        self.assertNotIn("Ana", self.msg("hola")["texto"])

    def test_conversacion_invalida_o_enorme(self):
        with self.assertRaises(ErrorApi):
            self.msg("hola", "texto")
        with self.assertRaises(ErrorApi):
            self.msg("hola", {"x": "y" * 5000})
        self.assertLess(len(json.dumps(Conversacion().como_dict())), 4000)


if __name__ == "__main__":
    unittest.main()
