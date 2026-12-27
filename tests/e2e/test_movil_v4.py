"""El cambio de foco al tocar otro enlace no debe cerrar el menú antes de activar la ruta."""
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_plataforma_v3 import elegir
from test_web_cuentas import opciones_contexto


def comprobar_controles(page, selectores):
    # Un control visible puede quedar detrás de otro, incluso sin desbordar el documento.
    for selector in selectores:
        control = page.locator(selector)
        expect(control).to_be_visible()
        control.scroll_into_view_if_needed()
        assert control.evaluate("""e => {
            const r = e.getBoundingClientRect();
            const libre = x => e.contains(document.elementFromPoint(x, r.top + r.height/2));
            return r.height >= 44 && r.width >= 44 && libre(r.left+8) && libre(r.right-8);
        }"""), (page.viewport_size, selector)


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
        expect(page.locator(".toast")).to_have_count(0, timeout=10000)
        page.tap('#nav > a[href="#/horarios"]')
        expect(page.locator('.primer-horario a[href="#/generar"]')).to_be_visible()
        expect(page.locator('.primer-horario a[href="#/clases"]')).to_be_visible()
        expect(page.locator("#det")).to_be_hidden()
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
        # Completar el recorrido táctil antes de cambiar repetidamente la geometría del dispositivo.
        for ancho in (320, 390, 430, 844, 375):
            page.set_viewport_size({"width": ancho, "height": 390 if ancho == 844 else 812})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            expect(page.locator(".stat").first).to_contain_text("3")
            if ancho == 844:
                expect(page.locator("#nav-mas")).to_be_hidden()
                expect(page.locator('#nav-extra a[href="#/semestre"]')).to_be_visible()
                continue
            comprobar_controles(page, [
                "#btn-salir", "#conservar-visita", ".panel-v3 a[href='#/generar']",
                *[f"#nav > a[href='#/{ruta}']" for ruta in ("panel", "malla", "generar", "horarios")],
                "#nav-mas",
            ])
            assert page.locator(".panel-v3 [role=progressbar]").get_attribute("aria-valuenow") is not None
        # La prueba del teclado y el giro con el chat abierto parte de una visita independiente.
        page.close()
        page = navegador.new_page(**opciones_contexto(
            viewport={"width": 375, "height": 812}, has_touch=True, is_mobile=True, locale="es-EC"))
        page.set_default_timeout(10000)
        page.on("pageerror", lambda exc: errores.append(str(exc)))
        page.goto(base)
        expect(page.locator("#visitar")).to_be_visible()
        page.wait_for_function("""() => {
            const logo = document.querySelector('#asis-boton img');
            return logo.complete && logo.naturalWidth > 0 && logo.currentSrc.includes('/assets/icons/gaston-');
        }""")
        comprobar_controles(page, ["#btn-tema", "#btn-idioma", "#asis-boton", "#visitar", "#f-entrar button"])
        page.tap("#asis-boton")
        # El toque inicial deja ver las sugerencias sin activar el teclado en pantalla.
        expect(page.locator("#asis-cerrar")).to_be_focused()
        page.keyboard.press("Escape")
        page.locator("#asis-boton").press("Enter")
        expect(page.locator("#asis-input")).to_be_focused()
        expect(page.locator("#asis-panel")).to_have_attribute("aria-modal", "true")
        page.locator("#asis-enviar").press("Tab")
        expect(page.locator("#asis-limpiar")).to_be_focused()
        page.keyboard.press("Shift+Tab")
        expect(page.locator("#asis-enviar")).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("#asis-boton")).to_be_focused()
        page.tap("#asis-boton")
        page.set_viewport_size({"width": 844, "height": 390})
        expect(page.locator("#asis-panel")).to_have_attribute("aria-modal", "true")
        comprobar_controles(page, ["#asis-input", "#asis-enviar", "#asis-cerrar"])
        page.tap("#asis-cerrar")
        page.set_viewport_size({"width": 375, "height": 812})
        expect(page.locator("#asis-boton")).to_be_focused()
        page.tap("#visitar")
        expect(page.locator("[data-carrera='1CMP']")).to_be_visible()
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
