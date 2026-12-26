"""Visita y enlaces contra FastAPI y PostgreSQL sintéticos, nunca una URL de producción."""
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import opciones_contexto, opciones_navegador, registrar


def elegir(page):
    page.click("[data-carrera='1CMP']")
    for codigo in ('ESL 0001', 'ESL 0002', 'ESL 0003'):
        page.check(f"input[name=apr][value='{codigo}']")
    page.click("form#f-apr button[type=submit]")
    expect(page.locator(".panel-v3")).to_be_visible()


def guardar(page):
    page.click('nav a[href="#/generar"]')
    for codigo in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
        page.select_option(f"select[name='m:{codigo}']", "req")
    page.click("#btn-generar")
    boton = page.locator("[data-guardar='1']")
    boton.click()
    expect(boton).to_have_text("Guardado")
    page.click('nav a[href="#/horarios"]')
    page.locator(".lista a").first.click()
    expect(page.locator("#det")).to_contain_text("sigue siendo válido")


def main():
    base = os.environ["USFQ_WEB_URL"]
    assert urlparse(base).hostname in ("127.0.0.1", "localhost")
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(**opciones_navegador())
        page = b.new_page(**opciones_contexto())
        page.set_default_timeout(8000)
        assert page.request.get(base+"/ready").json()["fuente"] == "synthetic"
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.goto(base)
        expect(page.locator("#visitar")).to_be_visible()
        for ancho in [390, 768, 1440]:
            page.set_viewport_size({"width": ancho, "height": 900})
            page.screenshot(path=str(out / f"entrada-{ancho}.png"))
        page.click("#visitar")
        elegir(page)
        expect(page.locator("#aviso-visita")).to_be_visible()
        page.set_viewport_size({"width": 320, "height": 700})
        page.click("#nav-mas")
        expect(page.locator("#nav-extra")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#nav-mas")).to_be_focused()
        expect(page.locator("#nav-extra")).not_to_be_visible()
        page.click("#nav-mas")
        page.click('#nav-extra a[href="#/plan"]')
        expect(page.locator('#nav-extra a[aria-current="page"]')).to_have_attribute("href", "#/plan")
        page.click('nav a[href="#/panel"]')
        page.check("#avisos-pagina")
        expect(page.locator("#proxima-fecha")).not_to_be_empty()
        with page.expect_download() as d:
            page.click("#avisos-ics")
        archivo = d.value.path().read_text()
        assert archivo.count("BEGIN:VALARM") == 6 and "20270111" in archivo
        for ancho in [390, 768, 1440]:
            page.set_viewport_size({"width": ancho, "height": 900})
            page.screenshot(path=str(out / f"panel-{ancho}.png"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click('nav a[href="#/malla"]')
        page.locator('[data-c="MAT 1201"]').first.click()
        expect(page.locator("[data-aprobar]")).to_be_visible()
        expect(page.locator("[data-eq]")).to_have_count(0)
        guardar(page)
        expect(page.locator("[data-enlace]")).to_have_count(0)
        page.reload()
        expect(page.locator("#visitar")).to_be_visible()
        assert not page.context.cookies()
        registrar(page, base, "v3."+secrets.token_hex(6), "Prueba", secrets.token_urlsafe(22))
        elegir(page)
        guardar(page)
        page.click(".enlace-horario summary")
        page.click("[data-enlace]")
        campo = page.locator(".enlace-horario input")
        expect(campo).to_be_visible()
        externo = b.new_page(**opciones_contexto())
        externo.goto(campo.input_value())
        expect(externo.locator("main")).to_contain_text("MAT 1201")
        expect(externo.locator("main")).not_to_contain_text("Prueba")
        page.click("[data-revocar]")
        expect(page.locator(".enlace-horario")).to_contain_text("Enlace revocado")
        externo.reload()
        expect(externo.locator("main")).not_to_contain_text("MAT 1201")
        expect(externo.locator("main")).to_contain_text("El recurso no existe")
        assert not errores, errores
        b.close()


if __name__ == "__main__":
    main()
