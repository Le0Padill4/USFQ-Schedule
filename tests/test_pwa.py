"""PWA verificable sin navegador: manifiesto, íconos, service worker sin datos privados y encabezados."""
import json
import re
import struct
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PUBLICO = RAIZ / "public"


def tamano_png(ruta: Path) -> tuple[int, int]:
    datos = ruta.read_bytes()[:24]
    assert datos[:8] == b"\x89PNG\r\n\x1a\n", ruta
    return struct.unpack(">II", datos[16:24])


class ManifiestoTest(unittest.TestCase):
    def setUp(self):
        self.m = json.loads((PUBLICO / "manifest.webmanifest").read_text(encoding="utf-8"))

    def test_campos_instalables(self):
        for campo in ("name", "short_name", "start_url", "scope", "display", "icons", "theme_color",
                      "background_color"):
            self.assertIn(campo, self.m)
        self.assertEqual(self.m["display"], "standalone")
        self.assertEqual(self.m["lang"], "es")

    def test_iconos_existen_con_su_tamano(self):
        propositos = set()
        for icono in self.m["icons"]:
            ancho, alto = (int(x) for x in icono["sizes"].split("x"))
            self.assertEqual(tamano_png(PUBLICO / icono["src"]), (ancho, alto))
            propositos.add(icono["purpose"])
        self.assertTrue({"any", "maskable"} <= propositos)
        self.assertIn((192, 192), [tuple(int(x) for x in i["sizes"].split("x")) for i in self.m["icons"]])

    def test_iconos_del_inicio_y_de_pestana(self):
        html = (PUBLICO / "index.html").read_text(encoding="utf-8")
        sw = (PUBLICO / "sw.js").read_text(encoding="utf-8")
        iconos = self.m["icons"]
        self.assertTrue(all("gaston" in i["src"] for i in iconos))
        for relacion, tamano in [("apple-touch-icon", 180), ("icon", 32), ("icon", 16)]:
            patron = rf'<link rel="{relacion}"[^>]*sizes="{tamano}x{tamano}" href="([^"]+)"'
            ruta = re.search(patron, html).group(1)
            self.assertEqual(tamano_png(PUBLICO / ruta), (tamano, tamano))
            self.assertIn(f'"{ruta}"', sw)
            if tamano == 180:
                self.assertEqual((PUBLICO / ruta).read_bytes(), (PUBLICO / "apple-touch-icon.png").read_bytes())
        for archivo in [i["src"] for i in iconos] + ["apple-touch-icon.png", "favicon.ico"]:
            self.assertIn(f'"{archivo}"', sw)
        ico = (PUBLICO / "favicon.ico").read_bytes()
        self.assertEqual(struct.unpack_from("<HHH", ico), (0, 1, 3))
        for i, size in enumerate((16, 32, 48)):
            w, h, largo, inicio = struct.unpack_from("<BB6xII", ico, 6 + 16 * i)
            self.assertEqual((w, h), (size, size))
            self.assertEqual(struct.unpack_from(">II", ico[inicio:inicio+largo], 16), (w, h))

    def test_index_enlaza_manifiesto_y_tema_antes_de_pintar(self):
        html = (PUBLICO / "index.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="manifest" href="manifest.webmanifest">', html)
        cabeza = html.split("</head>")[0]
        self.assertIn('<script src="js/tema.js"></script>', cabeza)  # sin type=module: corre antes de pintar


class ServiceWorkerTest(unittest.TestCase):
    def setUp(self):
        self.sw = (PUBLICO / "sw.js").read_text(encoding="utf-8")

    def test_nunca_toca_la_api_ni_peticiones_con_credenciales(self):
        self.assertIn('url.pathname.startsWith("/api/")', self.sw)
        self.assertIn('peticion.method !== "GET"', self.sw)
        self.assertIn("url.origin !== self.location.origin", self.sw)
        self.assertIn('headers.get("set-cookie")', self.sw)
        self.assertNotRegex(self.sw, r"localStorage|indexedDB|document\.cookie")

    def test_precache_solo_estaticos_existentes(self):
        lista = re.search(r"const ESTATICOS = \[(.*?)\];", self.sw, re.S).group(1)
        rutas = re.findall(r'"([^"]+)"', lista)
        self.assertTrue(rutas)
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                self.assertFalse(ruta.startswith(("api", "/api", "data/")), "nada privado ni del catálogo")
                if ruta != "./":
                    self.assertTrue((PUBLICO / ruta).is_file(), ruta)

    def test_estilos_del_documento_tambien_disponibles_sin_red(self):
        html = (PUBLICO / "index.html").read_text(encoding="utf-8")
        estilos = re.findall(r'<link rel="stylesheet" href="([^"]+)"', html)
        self.assertIn("movil.css", estilos)
        lista = re.search(r"const ESTATICOS = \[(.*?)\];", self.sw, re.S).group(1)
        for hoja in estilos:
            self.assertIn(f'"{hoja}"', lista, hoja)

    def test_todos_los_modulos_de_la_web_estan_precargados(self):
        lista = re.search(r"const ESTATICOS = \[(.*?)\];", self.sw, re.S).group(1)
        for js in (PUBLICO / "js").glob("*.js"):
            self.assertIn(f'"js/{js.name}"', lista, js.name)

    def test_actualizacion_controlada(self):
        self.assertIn("skipWaiting()", self.sw)
        self.assertRegex(self.sw, r'ev\.data\.tipo === "ACTUALIZAR"\) self\.skipWaiting\(\)')
        self.assertNotRegex(self.sw.split('addEventListener("install"')[1].split("});")[0], r"skipWaiting")

    def test_sw_sin_cache_http(self):
        config = json.loads((RAIZ / "vercel.json").read_text(encoding="utf-8"))
        sw = next(h for h in config["headers"] if h["source"] == "/sw.js")
        self.assertIn({"key": "Cache-Control", "value": "no-cache"}, sw["headers"])


if __name__ == "__main__":
    unittest.main()
