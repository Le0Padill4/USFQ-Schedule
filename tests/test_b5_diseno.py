"""Bloque 5: el sistema de diseño se puede verificar sin navegador.

- Contraste WCAG 2.x (AA, 4.5:1 para texto normal) de los pares de tokens que usa la interfaz.
- Toda variable CSS usada está definida (en :root o en el propio componente).
- La página tiene idioma, enlace para saltar al contenido y un <main> enfocable.
- Sin manejadores de eventos en línea (la CSP solo permite scripts del mismo origen).
"""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PUBLICO = RAIZ / "public"
CSS = [PUBLICO / "styles.css", PUBLICO / "app.css", PUBLICO / "tema-oscuro.css"]
JS = sorted((PUBLICO / "js").glob("*.js"))

# (texto, fondo, dónde se usa)
PARES = [
    ("ink", "paper", "texto general"),
    ("ink", "bg", "texto sobre el fondo de la página"),
    ("muted", "paper", "texto secundario"),
    ("muted", "bg", "texto secundario en fichas y fondo"),
    ("muted", "red-soft", "texto secundario dentro de avisos"),
    ("on-dark", "red", "botón principal y navegación activa"),
    ("on-dark", "red-dark", "botón principal al pasar el cursor"),
    ("on-dark", "black", "botón oscuro, barra superior y calendario"),
    ("on-dark-muted", "black", "enlaces de navegación inactivos"),
    ("red-dark", "paper", "enlaces"),
    ("red", "paper", "errores de formulario y motivos"),
    ("red-dark", "red-soft", "aviso sin conexión"),
    ("warn", "warn-soft", "etiqueta «Extraída automáticamente»"),
    ("ok", "paper", "mensajes de éxito"),
    ("info", "info-soft", "avisos neutrales"),
]
# Modo oscuro (tema-oscuro.css): el texto rojo usa --link; los fondos rojos con texto blanco no cambian.
PARES_OSCURO = [
    ("ink", "paper", "texto general"), ("ink", "bg", "texto sobre el fondo"), ("muted", "paper", "texto secundario"),
    ("muted", "bg", "texto secundario en el fondo"), ("muted", "red-soft", "texto secundario en avisos"),
    ("on-dark", "red", "botón principal"), ("on-dark", "red-dark", "botón principal al pasar el cursor"),
    ("on-dark", "black", "botón oscuro y calendario"), ("on-dark-muted", "black", "navegación inactiva"),
    ("link", "paper", "enlaces y errores"), ("link", "bg", "enlaces del pie"),
    ("link", "red-soft", "aviso sin conexión"),
    ("warn", "warn-soft", "avisos de advertencia"), ("ok", "paper", "mensajes de éxito"),
    ("info", "info-soft", "avisos neutrales"),
]


def tokens() -> dict[str, str]:
    raiz = re.search(r":root\s*\{(.*?)\n\}", (PUBLICO / "styles.css").read_text(encoding="utf-8"), re.S)
    assert raiz, "styles.css define :root"
    crudos = dict(re.findall(r"--([a-z0-9-]+)\s*:\s*([^;]+);", raiz.group(1)))
    resueltos = {}
    for nombre in crudos:
        valor = crudos[nombre].strip()
        for _ in range(5):
            ref = re.fullmatch(r"var\(--([a-z0-9-]+)\)", valor)
            if not ref:
                break
            valor = crudos[ref.group(1)].strip()
        resueltos[nombre] = valor
    return resueltos


def luminancia(hexa: str) -> float:
    hexa = hexa.lstrip("#")
    if len(hexa) == 3:
        hexa = "".join(c * 2 for c in hexa)
    canales = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lineal = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lineal[0] + 0.7152 * lineal[1] + 0.0722 * lineal[2]


def contraste(a: str, b: str) -> float:
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class ContrasteTest(unittest.TestCase):
    def test_formula(self):
        self.assertAlmostEqual(contraste("#000000", "#ffffff"), 21.0, places=2)
        self.assertAlmostEqual(contraste("#777777", "#ffffff"), 4.48, places=2)

    def test_pares_de_tokens_cumplen_aa(self):
        t = tokens()
        for texto, fondo, uso in PARES:
            with self.subTest(par=f"{texto} sobre {fondo}", uso=uso):
                self.assertRegex(t[texto], r"^#[0-9a-fA-F]{3,6}$")
                self.assertGreaterEqual(contraste(t[texto], t[fondo]), 4.5)


def tokens_oscuros() -> dict[str, str]:
    base = tokens()
    css = (PUBLICO / "tema-oscuro.css").read_text(encoding="utf-8")
    bloque = re.search(r':root\[data-tema="oscuro"\]\s*\{(.*?)\n\}', css, re.S)
    assert bloque, "tema-oscuro.css define los tokens oscuros"
    base.update({k: v.strip() for k, v in re.findall(r"--([a-z0-9-]+)\s*:\s*([^;]+);", bloque.group(1))})
    return base


class ModoOscuroTest(unittest.TestCase):
    def test_pares_oscuros_cumplen_aa(self):
        t = tokens_oscuros()
        for texto, fondo, uso in PARES_OSCURO:
            with self.subTest(par=f"{texto} sobre {fondo}", uso=uso):
                self.assertRegex(t[texto], r"^#[0-9a-fA-F]{3,6}$")
                self.assertGreaterEqual(contraste(t[texto], t[fondo]), 4.5)

    def test_solo_se_activa_con_el_atributo(self):
        css = re.sub(r"/\*.*?\*/", "", (PUBLICO / "tema-oscuro.css").read_text(encoding="utf-8"), flags=re.S)
        selectores = [b.split("{")[0].strip() for b in css.split("}") if "{" in b]
        self.assertTrue(selectores)
        for lista in selectores:
            partes, nivel, actual = [], 0, ""
            for ch in lista:  # comas de primer nivel (las de :is(...) no separan reglas)
                nivel += (ch == "(") - (ch == ")")
                if ch == "," and nivel == 0:
                    partes.append(actual)
                    actual = ""
                else:
                    actual += ch
            partes.append(actual)
            for parte in partes:
                with self.subTest(selector=parte.strip()):
                    self.assertTrue(parte.strip().startswith(':root[data-tema="oscuro"]'))


class TokensTest(unittest.TestCase):
    def test_escalas_completas(self):
        t = tokens()
        for nombre in ("s-1", "s-2", "s-3", "s-4", "s-5", "s-6", "fs-xs", "fs-sm", "fs-md", "fs-base", "fs-lg",
                       "fs-xl", "radius", "radius-sm", "radius-pill", "focus", "dur-fast", "dur"):
            self.assertIn(nombre, t)
        espacios = [int(t[f"s-{i}"].removesuffix("px")) for i in range(1, 7)]
        self.assertEqual(espacios, sorted(espacios))
        self.assertTrue(all(e % 4 == 0 for e in espacios), espacios)

    def test_toda_variable_usada_esta_definida(self):
        textos = [p.read_text(encoding="utf-8") for p in CSS + JS]
        definidas = set().union(*(re.findall(r"--([a-z0-9-]+)\s*:", t) for t in textos))
        usadas = set().union(*(re.findall(r"var\(--([a-z0-9-]+)", t) for t in textos))
        self.assertEqual(usadas - definidas, set())


class PaginaTest(unittest.TestCase):
    def setUp(self):
        self.html = (PUBLICO / "index.html").read_text(encoding="utf-8")

    def test_idioma_saltar_y_main(self):
        self.assertIn('<html lang="es">', self.html)
        cuerpo = self.html.split("<body>", 1)[1]
        primero = re.search(r"<(a|button|input|select|textarea)\b[^>]*>", cuerpo)
        self.assertIn('id="saltar"', primero.group(0))  # lo primero enfocable
        self.assertRegex(self.html, r'<main id="app" tabindex="-1">')

    def test_sin_manejadores_en_linea(self):
        patron = re.compile(r"""<[a-z][^>]*\son[a-z]+\s*=\s*["'{$]""", re.I)
        for archivo in [PUBLICO / "index.html", *JS]:
            with self.subTest(archivo=archivo.name):
                self.assertIsNone(patron.search(archivo.read_text(encoding="utf-8")))

    def test_movimiento_reducido_global(self):
        app = (PUBLICO / "app.css").read_text(encoding="utf-8")
        self.assertRegex(app, r"@media \(prefers-reduced-motion: reduce\) \{\s*\*, \*::before, \*::after")


if __name__ == "__main__":
    unittest.main()
