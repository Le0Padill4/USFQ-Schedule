"""Perfil y progreso de ambas carreras. Solo cuentas sintéticas de prueba en loopback."""
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from test_accesibilidad_v3 import MEDIR
from test_conservar_visita import registro
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador, registrar


def verificar(p, base, destino, visita):
    fallos = []
    p.on("pageerror", lambda e: fallos.append(str(e)))
    p.on("response", lambda r: fallos.append(r.status) if r.status >= 500 else None)

    def abrir(ruta, selector):
        p.goto(base + "/#/" + ruta)
        expect(p.locator(selector).first).to_be_visible()

    def medir(nombre):
        if visita:
            return
        expect(p.locator(".toast")).to_have_count(0, timeout=10000)
        for ancho in [320, 390, 768, 1280]:
            p.set_viewport_size({"width": ancho, "height": 844})
            for modo, tema in [("light", "claro"), ("dark", "oscuro")]:
                p.emulate_media(color_scheme=modo)
                expect(p.locator("html")).to_have_attribute("data-tema", tema)
                p.evaluate("window.scrollTo(0,0)")
                if os.getenv("AXE_CORE_JS"):
                    datos = p.evaluate(MEDIR)
                    assert not datos["hallazgos"], (nombre, ancho, tema, datos["hallazgos"][:2])
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (nombre, ancho)
                if destino:
                    p.screenshot(path=destino / f"perfil-{nombre}-{ancho}-{tema}.png")
        p.emulate_media(color_scheme="light")
        p.set_viewport_size({"width": 390, "height": 844})

    def comprobar():
        r = p.request.get(base + "/api/v1/me/second-career").json()
        assert r["segunda_carrera"] == "1MAC" and r["aprobadas_segunda"] == ["MAT 2003"]
        a = p.request.get(base + "/api/v1/me/passed-courses").json()
        assert a["aprobadas"] == ["ESP 1001"]

    if visita:
        p.goto(base)
        p.tap("#visitar")
    else:
        registrar(p, base, "p." + secrets.token_hex(5), "Estudiante", secrets.token_urlsafe(18))
    p.click('[data-carrera="1CMP"]')
    p.check('[name="apr"][value="ESP 1001"]')
    p.click("#f-apr button[type=submit]")
    expect(p.locator(".panel-v3")).to_be_visible()
    abrir("perfil", "#editar-segunda")
    expect(p.locator("#f-perfil")).to_be_hidden()
    p.tap("#editar-segunda")
    p.fill("#perfil-buscar-segunda", "1MAC")
    p.select_option("#perfil-segunda", "1MAC")
    medir("elegir")
    p.click("#guardar-segunda")
    otra = p.locator('[data-perfil-carrera="1MAC"]')
    expect(otra).to_be_visible()
    if not visita:
        p.reload()
        expect(otra).to_be_visible()
    medir("carreras")
    otra.click()
    primera = p.locator('[data-malla-carrera="1CMP"]')
    segunda = p.locator('[data-malla-carrera="1MAC"]')
    expect(segunda).to_have_attribute("aria-pressed", "true")
    expect(segunda).to_contain_text("1 aprobada")
    p.click('.tile[data-c="ESP 1001"]')
    expect(p.locator('#detalle dialog[open] [data-ver-principal]')).to_be_visible()
    expect(p.locator("[data-quitar]")).to_have_count(0)
    p.click("[data-cerrar]")
    p.fill("#buscar-malla", "MAT 2003")
    p.click('.tile[data-c="MAT 2003"]')
    p.click("[data-aprobar]")
    expect(segunda).to_contain_text("2 aprobadas")
    expect(primera).to_contain_text("1 aprobada")
    p.fill("#buscar-malla", "")
    medir("mallas")
    p.click("#vista-arbol")
    expect(p.locator("#arbol-malla")).to_be_visible()
    p.click("#vista-mapa")
    expect(p.locator("#mapa-malla")).to_be_visible()
    primera.click()
    expect(primera).to_have_attribute("aria-pressed", "true")
    expect(p.locator('.tile[data-c="MAT 2003"]')).to_have_count(0)
    abrir("generar", "#origen-materias")
    expect(p.locator("#gen-doble")).to_have_attribute("aria-pressed", "true")
    aprobada = p.locator('[name="aprobada-segunda"][value="MAT 2003"]')
    expect(aprobada).to_be_checked()
    medir("generador")
    p.click("#aprobadas-segunda > summary")
    p.fill("#buscar-aprobada-segunda", "MAT 2003")
    aprobada.uncheck()
    expect(p.locator("#btn-generar")).to_be_enabled()
    p.click("#gen-una")
    if visita:
        p.click("#conservar-visita")
        expect(p.locator("#resumen-visita")).to_contain_text("1MAC")
        registro(p, "v." + secrets.token_hex(5))
        expect(p.locator(".panel-v3")).to_be_visible()
    comprobar()
    abrir("perfil", "#editar-segunda")
    p.tap("#editar-segunda")
    p.click("#quitar-segunda")
    p.click("[data-si]")
    expect(otra).to_have_count(0)
    p.click("#editar-segunda")
    p.select_option("#perfil-segunda", "1MAC")
    p.click("#guardar-segunda")
    expect(otra).to_be_visible()
    comprobar()
    assert not fallos, fallos
    print("OK", "visita y transferencia" if visita else "cuenta y recarga", "mallas, generador, quitar y recuperar")


def main():
    url = os.getenv("USFQ_WEB_URL")
    if url and urlsplit(url).hostname not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("Solo se permite el entorno local de pruebas")
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if destino:
        destino.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    try:
        with sync_playwright() as pw:
            navegador = (pw.webkit if "webkit" in sys.argv else pw.chromium).launch(**opciones_navegador())
            for visita in [False, True]:
                contexto = navegador.new_context(**opciones_contexto(
                    viewport={"width": 390, "height": 844}, locale="es-EC", has_touch=True, is_mobile=True,
                    reduced_motion="reduce", service_workers="block"))
                if os.getenv("AXE_CORE_JS"):
                    contexto.add_init_script(path=os.environ["AXE_CORE_JS"])
                p = contexto.new_page()
                p.set_default_timeout(10000)
                verificar(p, base, destino, visita)
                contexto.close()
            navegador.close()
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
