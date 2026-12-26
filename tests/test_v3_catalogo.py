"""Regresiones de mallas y cohortes sobre datos sintéticos, sin red ni base de datos."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from persistence.catalog_import import InvalidCatalog, validate
from scripts.mallas.extraer_mallas import Cliente, normalizar, url_malla
from scripts.mallas.parsear import huella, parsear_malla, parsear_prerrequisitos
from scripts.mallas.verificar import comparar, validar_catalogo
from tests.test_mallas_extraccion import pagina_malla


def datos():
    raiz = Path(__file__).resolve().parents[1] / "integration_tests/fixtures"
    return tuple(json.loads((raiz / nombre).read_text(encoding="utf-8")) for nombre in ("mallas.json", "oferta.json"))


def carrera():
    html = pagina_malla([("SYN 1001", "Inicio", "3"), ("SYN 2001", "En medio", "3")])
    pagina = {"malla": parsear_malla(html), "sha256": huella(html),
              "meta": {"url": url_malla("9SYN"), "consultado": "2026-01-01T00:00:00Z"}}
    d = {"inventario": [{"codigo": "9SYN", "nombre_banner": "Sintética", "titulos_otorgados": []}],
         "paginas": {"9SYN": pagina}, "requisitos": {}}
    return normalizar(d)[0]["careers"]["9SYN"], pagina


class ComparacionTest(unittest.TestCase):
    def test_cambio_html_y_reorden_sin_cambio_academico(self):
        anterior, pagina = carrera()
        anterior["courses"].reverse()
        self.assertEqual(comparar(anterior, pagina, "otra")["estado"], "pagina_modificada")
        self.assertEqual(comparar(anterior, pagina, pagina["sha256"])["estado"], "coincide")

    def test_cambio_academico_aun_si_la_huella_coincide(self):
        anterior, pagina = carrera()
        anterior["courses"][0]["credits"] = 100
        anterior["courses"][1]["sem"] = 9
        r = comparar(anterior, pagina, pagina["sha256"])
        self.assertEqual(r["estado"], "diferencias")
        self.assertEqual({x["campo"] for x in r["cambios"]}, {"credits", "sem"})

    def test_codigo_de_otra_malla_rechazado(self):
        anterior, pagina = carrera()
        pagina["malla"].codigo = "9XYZ"
        with self.assertRaises(ValueError):
            comparar(anterior, pagina, pagina["sha256"])

    def test_respuesta_inesperada_no_es_carta_blanca(self):
        for html in ("", "<h1>Error</h1>", "<table><tr><td>SYN</td></tr></table>", "<table><tr>"):
            with self.subTest(html=html):
                self.assertEqual(parsear_prerrequisitos(html).estado, "no_interpretable")

    def test_urls_fuera_de_alcance_y_esperas_inseguras(self):
        with tempfile.TemporaryDirectory() as cache, patch("urllib.request.urlopen") as abrir:
            for espera in (0.99, float("nan"), float("inf")):
                with self.assertRaises(ValueError):
                    Cliente(Path(cache), espera, False)
            cliente = Cliente(Path(cache), 1.2, False)
            for url in ("https://example.invalid", url_malla("9SYN") + "&extra=1", url_malla("../otro")):
                with self.assertRaises(ValueError):
                    cliente.obtener(url)
            abrir.assert_not_called()

    def test_validacion_determinista_del_catalogo_real(self):
        r = validar_catalogo(Path("public/data/mallas.json"), Path("data/mallas/conteos.json"))
        self.assertGreaterEqual(len(r), 66)
        self.assertIn("DIC 1101", " ".join(r["1ARF"]["avisos"]))
        self.assertIn("ADM 3001E", r["1ADM"]["desconocidas"])
        self.assertEqual(len({v["version"] for v in r.values()}), len(r))


class ImportadorTest(unittest.TestCase):
    def test_estado_incoherente_o_ambiguedad_anticipada(self):
        m, o = datos()
        c = m["careers"]["1CMP"]["courses"][0]
        for estado, req in (("publicado", ""), ("sin_requisitos", "SYN 1002"), ("casilla", ""),
                            ("publicado", "SYN 2001 | SYN 3001 & SYN 4001")):
            with self.subTest(estado=estado, req=req), self.assertRaises(InvalidCatalog):
                c.update(estado_requisito=estado, req=req)
                validate(m, o)

    def test_cohortes_exigen_una_referencia_exacta_y_fuente_oficial(self):
        m, o = datos()
        enlace = {"version": "actual", "fuente": url_malla("1CMP"), "consultado": "2026-01-01"}
        c = m["careers"]["1CMP"]
        c["cohortes"] = {"2024": copy.deepcopy(enlace), "2023": dict(enlace, version="f" * 64)}
        validate(m, o)
        for invalido in ({"24": enlace}, {"2024": dict(enlace, version="ayer")},
                         {"2024": dict(enlace, fuente="https://usfq.edu.ec.ejemplo.invalid/mallas")},
                         {"2024": dict(enlace, consultado="2026-02-30")}, {"2024": dict(enlace, dato="x")}):
            with self.subTest(invalido=invalido), self.assertRaises(InvalidCatalog):
                c["cohortes"] = invalido
                validate(m, o)


class CoberturaTest(unittest.TestCase):
    def test_por_carrera_sin_construir_grafos_ni_divulgar_secciones(self):
        from scripts.dev.servidor_dev import Api
        from services import ServicioAcademico, cargar_json

        cat = cargar_json()
        api = Api(ServicioAcademico(cat))
        _, respuesta, _ = api.manejar("GET", "/api/v1/careers/coverage", {"term": ["202620"]},
                                      None, None, None, "127.0.0.1")
        self.assertEqual(cat.mallas.construidas, 0)
        self.assertEqual(len(respuesta["carreras"]), len(cat.mallas))
        for fila in respuesta["carreras"]:
            self.assertEqual(set(fila), {"id", "titulo", "materias", "con_oferta", "nrc"})
            self.assertLessEqual(fila["con_oferta"], fila["materias"])
            self.assertLessEqual(fila["con_oferta"], fila["nrc"])
        comp = next(x for x in respuesta["carreras"] if x["id"] == "1CMP")
        self.assertEqual(comp["materias"], 46)
        self.assertEqual(comp["con_oferta"], 45)
        self.assertEqual(comp["nrc"], 603)

    def test_no_se_deduce_el_ingreso_de_la_fecha_de_descarga(self):
        from scripts.dev.servidor_dev import Api
        from services import ServicioAcademico, cargar_json

        api = Api(ServicioAcademico(cargar_json()))
        _, respuesta, _ = api.manejar("GET", "/api/v1/careers/1CMP/curriculum/cohorts/2026", {},
                                      None, None, None, "127.0.0.1")
        self.assertEqual(respuesta["estado"], "sin_confirmar")
        self.assertIsNone(respuesta["malla"])


class ProteccionesDeActualizacion(unittest.TestCase):
    def test_no_invalida_una_cohorte_publicada_al_refrescar_el_html(self):
        from scripts.mallas.construir_catalogo import combinar

        anterior, _ = carrera()
        anterior["cohortes"] = {"2022": {"version": "actual", "fuente": url_malla("9SYN"),
                                           "consultado": "2026-01-01"}}
        datos_base = {"careers": {"9SYN": anterior}}
        inv = {"carreras": [{"codigo": "9SYN"}]}
        nueva = copy.deepcopy(datos_base)
        nueva["careers"]["9SYN"].pop("cohortes")
        nueva["careers"]["9SYN"]["consultado"] = "2026-01-03"
        resultado, _, _ = combinar(datos_base, nueva, inv, {})
        self.assertEqual(resultado["careers"]["9SYN"]["cohortes"], anterior["cohortes"])
        nueva["careers"]["9SYN"]["courses"][0]["name"] = "Cambio de título"
        with self.assertRaisesRegex(ValueError, "COHORTE_REQUIERE_REVISION"):
            combinar(datos_base, nueva, inv, {})
        with self.assertRaisesRegex(ValueError, "EXTRACCION_INCOMPLETA"):
            combinar(datos_base, {"careers": {}}, inv, {})

    def test_error_http_en_cache_no_reintenta_ni_sigue_redireccion(self):
        import io
        from urllib.error import HTTPError

        from scripts.mallas.extraer_mallas import ErrorHTTP

        with tempfile.TemporaryDirectory() as cache:
            cliente = Cliente(Path(cache), 1.2, False)
            url = url_malla("9SYN")
            respuesta = HTTPError(url, 500, "Servicio", {}, io.BytesIO(b"detalle privado"))
            with patch.object(cliente, "_abrir", side_effect=respuesta) as abrir:
                for _ in range(2):
                    with self.assertRaises(ErrorHTTP) as err:
                        cliente.obtener(url)
                    self.assertEqual(err.exception.datos["estado"], 500)
                abrir.assert_called_once()
            self.assertNotIn("detalle privado", next(Path(cache).glob("*.error")).read_text())

    def test_creditos_fraccionarios_y_duplicados_no_se_inventan(self):
        from scripts.mallas.extraer_mallas import normalizar

        _, p = carrera()
        p["malla"].materias.append(copy.deepcopy(p["malla"].materias[0]))
        d = {"inventario": [{"codigo": "9SYN", "nombre_banner": "Sintética", "titulos_otorgados": []}],
             "paginas": {"9SYN": p}, "requisitos": {}}
        resultado = normalizar(d)[0]["careers"]["9SYN"]
        self.assertEqual(len(resultado["courses"]), 3)
        self.assertTrue(any("más de una vez" in a for a in resultado["avisos"]))
        p["malla"].materias[0].creditos_texto = "1,5"
        with self.assertRaisesRegex(ValueError, "CREDITOS_NO_REPRESENTABLES"):
            normalizar(d)
