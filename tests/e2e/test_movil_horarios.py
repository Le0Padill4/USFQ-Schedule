"""Validación de las vistas móviles de horarios con cuenta y secciones sintéticas."""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador, registrar


def verificar(page, base, carpeta):
    errores = []
    page.on("pageerror", lambda e: errores.append(str(e)))
    sufijo = secrets.token_hex(3)
    registrar(page, base, "demo.movil." + sufijo, "Movil", "clave-sintetica-" + sufijo)
    page.locator("[data-carrera='1CMP']").click()
    page.locator("form#f-apr button[type=submit]").click()
    expect(page.get_by_role("heading", name="Hola, Movil")).to_be_visible()

    def abrir(vista, control):
        page.goto(f"{base}/#/{vista}")
        expect(page.locator(control).first).to_be_visible()

    def capturar(vista, selector):
        for ancho in (320, 390):
            page.emulate_media(color_scheme="light" if ancho == 390 else "dark")
            tema = "claro" if ancho == 390 else "oscuro"
            expect(page.locator("html")).to_have_attribute("data-tema", tema)
            page.set_viewport_size({"width": ancho, "height": 844})
            elem = page.locator(selector).first
            elem.evaluate("e => e.scrollIntoView({block:'start',behavior:'instant'})")
            if vista in {"nrc", "bloques", "dias", "semana"}:
                page.evaluate("scrollBy(0, -74)")
            page.screenshot(path=str(carpeta / f"{vista}-{ancho}.png"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (vista, ancho)
            assert elem.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), (vista, ancho, selector)

    expect(page.locator(".toast")).to_have_count(0, timeout=10000)
    abrir("clases", "#panel-sel")
    capturar("clases", "main h1")
    capturar("nrc", ".course table.nrc")
    page.locator("button[data-elegir]").first.click()
    expect(page.locator("#guardar-sel")).to_be_visible()
    page.locator("#ir-seleccion").press("Enter")
    expect(page.locator("#panel-sel h2")).to_be_focused()
    capturar("seleccion", "#panel-sel")
    page.locator("#volver-clases").press("Enter")
    expect(page.locator("#buscar")).to_be_focused()
    abrir("generar", "#f-gen")
    for codigo in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
        page.select_option(f"select[name='m:{codigo}']", "req")
    capturar("generar", "main h1")
    assert page.locator("#f-gen select").first.bounding_box()["height"] >= 44
    page.locator("#ir-ajustes").press("Enter")
    expect(page.locator("#agregar-franja")).to_be_focused()
    page.locator("#agregar-franja").click()
    capturar("bloques", "#f-gen > fieldset")
    page.locator("#franjas-personales button").click()
    capturar("dias", 'fieldset:has([name="bloq"])')
    expect(page.locator("#ir-generar")).to_be_disabled()
    page.locator("#gen-ajustes").focus()
    webkit_mac = sys.platform == "darwin" and page.context.browser.browser_type.name == "webkit"
    page.keyboard.press("Alt+Tab" if webkit_mac else "Tab")
    expect(page.locator("#btn-generar")).to_be_focused()
    page.set_viewport_size({"width": 768, "height": 920})
    expect(page.locator("#ir-generar")).to_be_hidden()
    expect(page.locator("select[name='m:ESP 1001']")).to_have_value("req")
    page.set_viewport_size({"width": 390, "height": 844})
    page.click("#btn-generar")
    expect(page.locator(".resultado").nth(1)).to_be_visible(timeout=30000)
    capturar("resultados", ".resultado")
    page.locator("#ir-materias").press("Enter")
    expect(page.locator("#buscar-generador")).to_be_visible()
    page.locator("#ir-generar").press("Enter")
    expect(page.locator("#resultados")).to_be_focused()
    page.locator(".resultado [data-detalle-gen]").first.press("Enter")
    semana = page.locator(".resultado .cal").first
    capturar("semana", ".resultado .cal .week")
    semana.get_by_role("button", name="Ver por día").click()
    expect(semana.locator(".week")).to_be_hidden()
    expect(semana.locator("ul li").first).to_be_visible()
    capturar("agenda", ".resultado .cal")
    semana.get_by_role("button", name="Ver semana").click()
    expect(semana.locator(".week")).to_be_visible()
    for i in ("1", "2"):
        page.locator(f"[data-guardar='{i}']").click()
        expect(page.locator(f"[data-guardar='{i}']")).to_have_text("Guardado")
    abrir("horarios", ".sel-comparar")
    expect(page.locator(".toast")).to_have_count(0, timeout=10000)
    page.locator(".lista a").first.click()
    expect(page.locator("#det .cal")).to_be_visible()
    capturar("guardados", "main h1")
    expect(page.locator("#det .cal .h-agenda")).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 844})
    page.locator("#det figure.cal").press("ArrowRight")
    page.wait_for_function("document.querySelector('#det figure.cal').scrollLeft > 0")
    assert page.locator("#btn-comparar").evaluate("b => b.clientHeight < 54")
    capturar("detalle", "#det table.nrc")
    page.locator(".sel-comparar").nth(0).check()
    page.locator(".sel-comparar").nth(1).check()
    page.click("#btn-comparar")
    expect(page.locator(".cmp-ventajas")).to_be_visible()
    capturar("comparador", ".comparacion")
    expect(page.locator(".comparacion .h-agenda")).to_have_count(2)
    assert not errores, errores


def main():
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/playwright/horarios")
    carpeta.mkdir(exist_ok=True, parents=True)
    base, proc = arrancar()
    try:
        with sync_playwright() as pw:
            motor = getattr(pw, sys.argv[2]) if len(sys.argv) > 2 else pw.chromium
            navegador = motor.launch(**opciones_navegador())
            page = navegador.new_page(**opciones_contexto(
                viewport={"width": 390, "height": 844}, locale="es-EC", has_touch=True, reduced_motion="reduce"))
            page.set_default_timeout(10000)
            verificar(page, base, carpeta)
            navegador.close()
            print(f"OK · {motor.name} · Generar, constructor, guardados y comparador")
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
