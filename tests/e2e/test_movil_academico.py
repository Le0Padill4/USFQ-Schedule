"""Recorrido móvil de visita con el adaptador local y el catálogo sintético."""

import os

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import arrancar


def comprobar_pantalla(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url
    controles = page.locator("#app :is(button, .btn, .check, select, input:not([type=checkbox])):visible")
    pequenos = controles.evaluate_all("""elementos => elementos.filter(e =>
      e.getBoundingClientRect().height < 44 ||
      (e.matches("select,input") && parseFloat(getComputedStyle(e).fontSize) < 16)
    ).map(e => e.id || e.className || e.tagName)""")
    assert not pequenos, (page.url, pequenos)


def recorrido(page, base):
    page.goto(base)
    page.tap("#visitar")
    page.fill("#buscar-carrera", "1cmp")
    comprobar_pantalla(page)
    page.tap('[data-carrera="1CMP"]')
    page.locator("[data-sem-todo]").first.tap()
    expect(page.locator("[name=apr]").first).to_be_checked()
    acciones = page.locator("#f-apr .sticky-bottom button")
    assert acciones.count() == 2
    assert acciones.evaluate_all("([a,b]) => a.offsetTop === b.offsetTop")
    comprobar_pantalla(page)
    page.tap("#f-apr button[type=submit]")
    expect(page.locator(".panel-v3")).to_be_visible()

    page.goto(base + "/#/malla")
    semestres = page.locator(".malla .semcol")
    expect(semestres.nth(1)).to_be_visible()
    assert semestres.evaluate_all("([a,b]) => a.getBoundingClientRect().bottom <= b.getBoundingClientRect().top")
    movil = page.viewport_size
    page.set_viewport_size({"width": 768, "height": 900})
    assert semestres.evaluate_all("([a,b]) => a.getBoundingClientRect().right <= b.getBoundingClientRect().left")
    page.set_viewport_size(movil)
    page.tap('[data-f="aprobada"]')
    page.fill("#buscar-malla", "esp 1001")
    expect(page.locator(".tile:visible")).to_have_count(1)
    comprobar_pantalla(page)

    page.goto(base + "/#/oferta")
    tabla = page.locator("#res-oferta table.nrc").first
    expect(tabla).to_be_visible()
    assert tabla.evaluate("t => t.scrollWidth <= t.clientWidth")
    expect(tabla.locator("tbody tr").first.locator("td:visible")).to_have_count(5)
    comprobar_pantalla(page)
    tabla.locator("[data-docente]").first.tap()
    expect(page.locator("#t-docente")).to_be_visible()
    comprobar_pantalla(page)

    page.goto(base + "/#/plan")
    expect(page.locator(".plan-fijar").first).to_be_visible()
    comprobar_pantalla(page)


def main():
    if os.environ.get("USFQ_WEB_URL"):
        raise RuntimeError("Esta prueba solo usa el adaptador local.")
    base, proceso = arrancar()
    try:
        with sync_playwright() as pw:
            navegador = pw.chromium.launch()
            for ancho, tema in [(320, "dark"), (390, "light")]:
                page = navegador.new_page(viewport={"width": ancho, "height": 812},
                                          has_touch=True, is_mobile=True, color_scheme=tema, locale="es-EC")
                recorrido(page, base)
                page.context.close()
                print(f"OK {ancho}px · {tema} · carrera, avance, malla, oferta, docente y plan")
            navegador.close()
    finally:
        proceso.terminate()
        proceso.wait()


if __name__ == "__main__":
    main()
