"""El cambio de foco al tocar otro enlace no debe cerrar el menú antes de activar la ruta."""
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_plataforma_v3 import elegir
from test_web_cuentas import opciones_contexto


def probar(motor, base, carpeta):
    navegador = motor.launch()
    try:
        page = navegador.new_page(**opciones_contexto(
            viewport={"width": 375, "height": 812}, has_touch=True, is_mobile=True, locale="es-EC"))
        page.set_default_timeout(10000)
        assert page.request.get(base + "/ready", max_redirects=0).json()["fuente"] == "synthetic"
        errores = []
        page.on("pageerror", lambda exc: errores.append(str(exc)))
        page.goto(base)
        page.tap("#visitar")
        elegir(page)
        page.tap("#nav-mas")
        page.tap('#nav-extra a[href="#/semestre"]')
        expect(page.locator("#sm-agregar")).to_be_visible()
        expect(page.locator("#nav-extra")).to_be_hidden()
        page.tap('nav a[href="#/panel"]')
        page.tap(".suscripcion summary")
        expect(page.locator("#grado-url")).to_have_value("https://usfq-schedule.vercel.app/grado-202620.ics")
        expect(page.get_by_role("button", name="Copiar URL del calendario de grado")).to_be_visible()
        expect(page.get_by_role("link", name="Abrir en mi calendario las fechas públicas de grado")).to_be_visible()
        page.tap("#nav-mas")
        page.tap("main h1")
        expect(page.locator("#nav-extra")).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(carpeta / f"movil-{motor.name}.png"))
        assert not errores, errores
        print(motor.name, "OK menú táctil, suscripción y cierre desde fuera")
    finally:
        navegador.close()


if __name__ == "__main__":
    url = os.environ["USFQ_WEB_URL"].rstrip("/")
    assert re.fullmatch(r"https://127\.0\.0\.1:\d{1,5}", url)
    destino = Path(sys.argv[1])
    destino.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        for nombre in sys.argv[2:] or ("chromium", "webkit"):
            probar(getattr(pw, nombre), url, destino)
