"""Panel contextual y horario principal con dos horarios sintéticos en loopback."""

from __future__ import annotations

import os
import re
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from test_accesibilidad_v3 import MEDIR
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador, registrar


def comprobar(page, destino, nombre):
    for ancho, modo in ((320, "dark"), (390, "light"), (768, "dark"), (1280, "light")):
        page.set_viewport_size({"width": ancho, "height": 844})
        page.emulate_media(color_scheme=modo)
        expect(page.locator("html")).to_have_attribute("data-tema", "oscuro" if modo == "dark" else "claro")
        # En WebKit los colores heredados pueden terminar de cambiar después de data-tema.
        if page.context.browser.browser_type.name == "webkit":
            page.wait_for_timeout(500)
        page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (nombre, ancho)
        if os.environ.get("AXE_CORE_JS"):
            informe = page.evaluate(MEDIR)
            assert not informe["hallazgos"], (nombre, ancho, informe["hallazgos"])
        if destino:
            page.evaluate("scrollTo(0,0)")
            page.screenshot(path=destino / f"{nombre}-{ancho}.png")
    page.set_viewport_size({"width": 390, "height": 844})


def probar(page, base, destino):
    errores = []
    page.on("pageerror", lambda error: errores.append(str(error)))
    registrar(page, base, "inicio." + secrets.token_hex(5), "Daniela", secrets.token_urlsafe(18))
    page.click('[data-carrera="1CMP"]')
    page.click("#f-apr button[type=submit]")
    expect(page.locator('.panel-v3 a[href="#/generar"]')).to_be_visible()
    page.goto(base + "/#/generar")
    for codigo in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001"):
        page.select_option(f"select[name='m:{codigo}']", "req")
    page.select_option("select[name='m:MAT 1401']", "opt")
    page.click("#btn-generar")
    for indice in (1, 2):
        boton = page.locator(f'[data-guardar="{indice}"]')
        boton.click()
        expect(boton).to_have_text("Guardado")
    page.set_viewport_size({"width": 390, "height": 844})
    page.clock.set_fixed_time(datetime(2026, 12, 15, 14, tzinfo=UTC))
    page.goto(base + "/#/panel")
    selector = page.locator("#pc-horario")
    expect(selector.locator("option")).to_have_count(2)
    expect(page.locator('.panel-v3 a[href="#/generar"]')).to_have_accessible_name("Continuar borrador")
    ids = selector.locator("option").evaluate_all("xs => xs.map(x => x.value)")
    selector.select_option(ids[1])
    expect(page.locator("#pc-enlace")).to_have_attribute("href", "#/horarios?id=" + ids[1])
    fijar = page.locator("#proxima-clase [data-fijar-principal]")
    expect(fijar).to_have_attribute("aria-pressed", "false")
    fijar.tap()
    expect(fijar).to_have_attribute("aria-pressed", "true")
    page.reload()
    expect(selector).to_have_value(ids[1])
    expect(fijar).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#pc-nrc")).to_be_visible()
    expect(page.locator('.panel-v3 a[href="#/generar"]')).to_have_accessible_name("Generar horario")
    expect(page.locator('.panel-v3 a[href="#/generar"]')).to_have_count(1)
    comprobar(page, destino, "matricula")
    page.tap("#pc-nrc")
    expect(page.locator("#matricula")).to_contain_text("Oferta histórica")
    page.tap("#matricula [data-salir]")
    page.clock.set_fixed_time(datetime(2027, 1, 11, 12, 30, tzinfo=UTC))
    page.reload()
    expect(page.locator(".pc-ficha")).to_be_visible()
    expect(selector).to_have_value(ids[1])
    comprobar(page, destino, "clases")
    page.tap("#proxima-clase [data-ver-hoy]")
    expect(page.locator('[data-ph-vista="dia"]')).to_have_attribute("aria-pressed", "true")
    expect(page.locator('[data-ph-dia="0"]')).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".ph-agenda h3")).to_contain_text("11/01/2027")
    page.tap("[data-ph-salir]")
    expect(page.locator("#proxima-clase [data-ver-hoy]")).to_be_focused()
    # El domingo en Quito sigue siendo domingo aunque ya sea lunes en UTC.
    page.clock.set_fixed_time(datetime(2027, 1, 18, 3, 30, tzinfo=UTC))
    page.tap('nav a[href="#/horarios"]')
    expect(page.locator("#mis-horarios [data-ver-hoy]")).to_be_visible()
    comprobar(page, destino, "principal")
    martes = page.locator('#portada-principal [data-mini-dia="1"]')
    expect(martes).to_have_accessible_name(re.compile("Martes"))
    martes.tap()
    expect(page.locator('[data-ph-dia="1"]')).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".ph-agenda h3")).to_have_text("Martes")
    page.keyboard.press("Escape")
    expect(martes).to_be_focused()
    page.tap("#mis-horarios [data-ver-hoy]")
    expect(page.locator('[data-ph-dia="6"]')).to_have_attribute("aria-pressed", "true")
    page.tap("[data-ph-salir]")
    page.tap("#mis-horarios [aria-controls='otras-propuestas']")
    expect(page.locator("#otras-propuestas .sel-comparar")).to_have_count(2)
    page.tap(f'#otras-propuestas a[href="#/horarios?id={ids[0]}"]')
    detalle = page.locator("#det [data-fijar-principal]")
    expect(detalle).to_have_attribute("aria-pressed", "false")
    detalle.tap()
    expect(detalle).to_have_attribute("aria-pressed", "true")
    page.clock.set_fixed_time(datetime(2027, 6, 1, 14, tzinfo=UTC))
    page.tap('nav a[href="#/panel"]')
    expect(selector).to_have_value(ids[0])
    expect(page.locator('#proxima-clase a[href="#/malla"]')).to_be_visible()
    comprobar(page, destino, "cierre")
    fijar.tap()
    expect(fijar).to_have_attribute("aria-pressed", "false")
    page.reload()
    expect(fijar).to_have_attribute("aria-pressed", "false")
    assert all(page.evaluate("id => ![localStorage, sessionStorage].some(s => JSON.stringify(s).includes(id))", i)
               for i in ids)
    assert not errores, errores
    print("OK · Fijar y cambiar el principal, matrícula, día de Quito, cierre y cuatro anchos")


def main():
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if destino:
        destino.mkdir(parents=True, exist_ok=True)
    base, proceso = arrancar()
    try:
        if urlsplit(base).hostname not in {"127.0.0.1", "localhost"}:
            raise RuntimeError("Solo entornos de prueba locales")
        with sync_playwright() as pw:
            motor = pw.webkit if sys.argv[2:3] == ["webkit"] else pw.chromium
            navegador = motor.launch(**(opciones_navegador() if motor == pw.chromium else {}))
            contexto = navegador.new_context(**opciones_contexto(
                viewport={"width": 1280, "height": 844}, has_touch=True, locale="es-EC",
                reduced_motion="reduce", service_workers="block"))
            if os.environ.get("AXE_CORE_JS"):
                contexto.add_init_script(path=os.environ["AXE_CORE_JS"])
            probar(contexto.new_page(), base, destino)
            navegador.close()
    finally:
        if proceso:
            proceso.terminate()
            proceso.wait(timeout=5)


if __name__ == "__main__":
    main()
