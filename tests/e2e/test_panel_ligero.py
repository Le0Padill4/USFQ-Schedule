"""Panel móvil y acceso a dos mallas. Solo adaptador local o API de prueba en loopback."""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from test_accesibilidad_v3 import MEDIR
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador, registrar


def probar(page, base, destino):
    errores = []
    page.on("pageerror", lambda error: errores.append(str(error)))
    registrar(page, base, "panel." + secrets.token_hex(5), "Daniela", secrets.token_urlsafe(18))
    page.tap('[data-carrera="1CMP"]')
    page.check('[name="apr"][value="ESP 1001"]')
    page.tap("#f-apr button[type=submit]")
    expect(page.locator(".panel-v3")).to_be_visible()
    expect(page.locator(".toast")).to_have_count(0, timeout=10000)
    boton = page.locator('[aria-controls="panel-herramientas"]')
    acciones = page.locator("#panel-herramientas")
    expect(boton).to_be_visible()
    expect(acciones).to_be_hidden()
    expect(page.locator('.panel-v3 [role="progressbar"]')).to_have_count(1)
    boton.tap()
    expect(acciones.locator('a[href="#/plan"]')).to_be_visible()
    expect(acciones.locator('a[href="#/plan?ver=gpa"]')).to_be_visible()
    boton.press("Enter")
    expect(acciones).to_be_hidden()
    page.tap('[aria-controls="panel-semestres"]')
    expect(page.locator(".avance [role=progressbar]").first).to_be_visible()
    page.tap('[aria-controls="panel-semestres"]')
    page.tap("#nav-mas")
    enlaces = page.locator("#nav-extra a")
    expect(enlaces.first).to_be_focused()
    expect(enlaces).to_have_count(5)
    assert enlaces.evaluate_all("es=>es.every(e=>e.getBoundingClientRect().height>=44)")
    expect(page.locator("#nav-extra #btn-idioma")).to_be_visible()
    expect(page.locator("#nav-extra #btn-tema")).to_be_visible()
    expect(page.locator("#btn-tema")).to_have_count(1)
    if os.environ.get("AXE_CORE_JS"):
        assert not page.evaluate(MEDIR)["hallazgos"]
    page.keyboard.press("Escape")
    expect(page.locator("#nav-mas")).to_be_focused()

    # La segunda carrera ya configurada debe aparecer al volver al Panel, con su propio cómputo.
    sesion = page.request.get(base + "/api/v1/auth/session").json()
    url = base + "/api/v1/me/second-career"
    perfil = page.request.get(url).json()
    datos = dict(carrera="1CMP", segunda_carrera="1MAC", aprobadas_segunda=["MAT 2003"], revision=perfil["revision"])
    assert page.request.put(url, data=datos, headers={"X-CSRF-Token": sesion["csrf"], "Origin": base}).ok
    page.reload()
    expect(page.locator(".panel-v3 [role=progressbar]")).to_have_count(2)
    primera = page.locator('.panel-v3 a[href="#/malla?carrera=1CMP"]')
    segunda = page.locator('.panel-v3 a[href="#/malla?carrera=1MAC"]')
    expect(primera).to_contain_text("1CMP")
    expect(segunda).to_contain_text("1MAC")
    assert primera.locator("[role=progressbar]").get_attribute("aria-valuetext") != (
        segunda.locator("[role=progressbar]").get_attribute("aria-valuetext"))
    for ancho in [320, 390, 768, 1280]:
        page.set_viewport_size({"width": ancho, "height": 820})
        for modo in ("light", "dark"):
            page.emulate_media(color_scheme=modo)
            expect(page.locator("html")).to_have_attribute("data-tema", "claro" if modo == "light" else "oscuro")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if ancho < 720:
                expect(acciones).to_be_hidden()
                assert page.locator('.panel-v3 a[href="#/generar"]').evaluate(
                    "e=>e.getBoundingClientRect().bottom<document.querySelector('#nav').getBoundingClientRect().top")
            else:
                expect(acciones).to_be_visible()
                assert page.locator(".panel-v3").evaluate("""p => {
                  const a = p.querySelector('a[href="#/generar"]').getBoundingClientRect();
                  const h = p.querySelector(".hoy-avance").getBoundingClientRect();
                  return a.bottom <= h.top || h.bottom <= a.top || h.right <= a.left;
                }""")
                expect(page.locator(".avance [role=progressbar]").first).to_be_visible()
            if os.environ.get("AXE_CORE_JS"):
                informe = page.evaluate(MEDIR)
                assert not informe["hallazgos"], (ancho, modo, informe["hallazgos"][:2])
            if destino:
                page.screenshot(path=destino / f"panel-dos-{ancho}-{modo}.png")
    page.set_viewport_size({"width": 390, "height": 820})
    segunda.tap()
    expect(page).to_have_url(base + "/#/malla?carrera=1MAC")
    expect(page.locator('[data-malla-carrera="1MAC"]')).to_have_attribute("aria-pressed", "true")
    # La indisponibilidad del servicio complementario no bloquea el Panel ni falsifica un 0 %.
    page.route("**/me/second-career", lambda r: r.abort(), times=1)
    page.tap('nav a[href="#/panel"]')
    expect(page.locator('.panel-v3 a[href="#/generar"]')).to_be_visible()
    expect(page.locator(".panel-v3 [role=progressbar]")).to_have_count(1)
    expect(page.locator(".panel-v3 [role=status]")).to_contain_text("segunda carrera")
    page.tap("#nav-mas")
    page.tap("#btn-tema")
    expect(page.locator("html")).to_have_attribute("data-tema", "claro")
    page.tap("#btn-idioma")
    expect(page.locator("#nav-mas")).to_have_text("More")
    page.tap("#btn-salir")
    expect(page.locator(".topbar > .preferencias-ui #btn-idioma")).to_be_visible()
    expect(page.locator(".topbar > .preferencias-ui #btn-tema")).to_be_visible()
    assert not errores, errores
    print("OK · Panel móvil compacto, teclado, dos avances, rotación y recuperación sin segunda carrera")


def main():
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if destino:
        destino.mkdir(parents=True, exist_ok=True)
    base, proceso = arrancar()
    try:
        if urlsplit(base).hostname not in {"127.0.0.1", "localhost"}:
            raise RuntimeError("Solo entornos de prueba locales")
        with sync_playwright() as pw:
            navegador = pw.chromium.launch(**opciones_navegador())
            contexto = navegador.new_context(**opciones_contexto(
                viewport={"width": 390, "height": 820}, has_touch=True, is_mobile=True, locale="es-EC",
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
