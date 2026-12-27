"""Malla 4.3 en móvil. Solo visita y cuenta sintética en loopback."""
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from test_accesibilidad_v3 import MEDIR
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador, registrar


def recorrido(p, base, capturas, visita):
    fallos = []
    p.on("pageerror", lambda e: fallos.append(str(e)))
    p.on("response", lambda r: fallos.append(r.status) if r.status >= 500 else None)

    def medir(nombre):
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), nombre
        if os.getenv("AXE_CORE_JS"):
            datos = p.evaluate(MEDIR)
            assert not datos["hallazgos"], (nombre, datos["hallazgos"][:2])
        if capturas:
            p.screenshot(path=capturas / f"{nombre}-{p.viewport_size['width']}.png")

    def semestre(n):
        return p.locator(f'[data-semestre="{n}"]')

    def curso(codigo):
        return p.locator(f'.tile[data-c="{codigo}"]')

    def aprobar(codigo):
        return p.locator(f'[data-aprobacion="{codigo}"]')

    if visita:
        p.goto(base)
        p.tap("#visitar")
    else:
        registrar(p, base, "mv." + secrets.token_hex(5), "Estudiante", secrets.token_urlsafe(18))
    p.tap('[data-carrera="1CMP"]')
    if not visita:
        p.select_option('#f-apr [name="nivel"]', label="Primer Año, Semestre 2")
    p.tap("#f-apr button[type=submit]")
    expect(p.locator(".panel-v3")).to_be_visible()
    p.tap('nav a[href="#/malla"]')
    expect(semestre(1 if visita else 2)).to_have_attribute("aria-expanded", "true")
    expect(semestre(3)).to_have_attribute("aria-expanded", "false")
    if not visita:
        expect(curso("ESP 1001")).to_be_hidden()
        semestre(1).tap()
    expect(curso("ESP 1001")).to_be_visible()
    buscar = p.locator("#buscar-malla")
    buscar.fill("CMP 4007")
    expect(curso("CMP 4007")).to_be_visible()
    buscar.clear()
    expect(curso("CMP 4007")).to_be_hidden()
    expect(semestre(1)).to_have_attribute("aria-expanded", "true")
    expect(p.locator(".toast")).to_have_count(0, timeout=10000)
    p.evaluate("document.activeElement.blur(); window.scrollTo(0,0)")
    medir("semestres")
    curso("ESP 1001").tap()
    ficha = p.locator("#detalle dialog[open]")
    expect(ficha).to_be_visible()
    expect(ficha.locator("#det-t")).to_be_focused()
    medir("ficha")
    for _ in range(4):
        p.keyboard.press("Tab")
        assert ficha.evaluate("el => el.contains(document.activeElement)")
    p.keyboard.press("Escape")
    expect(ficha).to_have_count(0)
    expect(curso("ESP 1001")).to_be_focused()
    curso("ESP 1001").tap()
    ficha.locator("#det-t").evaluate("""titulo => {
        for (const [tipo, clientY] of [["pointerdown", 20], ["pointermove", 80], ["pointerup", 300]]) {
            titulo.dispatchEvent(new PointerEvent(tipo, {pointerId: 3, pointerType: "touch", bubbles: true, clientY}));
        }
    }""")
    expect(ficha).to_have_count(0)
    expect(curso("ESP 1001")).to_be_focused()
    p.tap("#ocultar-aprobadas")
    aprobar("ESP 1001").tap()
    deshacer = p.locator("[data-deshacer-malla]")
    expect(deshacer).to_be_visible()
    expect(curso("ESP 1001")).to_be_hidden()
    deshacer.tap()
    expect(curso("ESP 1001")).to_be_visible()
    expect(aprobar("ESP 1001")).to_have_attribute("aria-pressed", "false")
    p.tap("#ocultar-aprobadas")
    semestre(7).tap()
    p.evaluate("window.scrollTo(0,500)")
    p.tap('nav a[href="#/panel"]')
    expect(p.locator(".panel-v3")).to_be_visible()
    p.tap('nav a[href="#/malla"]')
    expect(semestre(7)).to_have_attribute("aria-expanded", "true")
    p.wait_for_function("() => Math.abs(scrollY - 500) <= 2")
    if not visita:
        curso("MAT 1201").tap()
        ficha.locator("[name=eq]").fill("Estudios previos")
        p.set_viewport_size({"width": 900, "height": 844})
        expect(ficha.locator("[name=eq]")).to_have_value("Estudios previos")
        p.set_viewport_size({"width": 390, "height": 844})
        expect(ficha.locator("[name=eq]")).to_have_value("Estudios previos")
        ficha.locator("[data-eq] button").click()
        expect(curso("MAT 1201")).to_contain_text("Equivalencia")
        expect(aprobar("MAT 1201")).to_have_count(0)
        aprobar("ESP 1001").tap()
        expect(deshacer).to_be_visible()
        deshacer.tap()
        expect(deshacer).to_have_count(0)
        expect(curso("MAT 1201")).to_contain_text("Equivalencia")
    p.tap('[data-f="habilitada"]')
    p.goto(base + "/#/perfil")
    p.tap("#editar-segunda")
    p.select_option("#perfil-segunda", "1MAC")
    p.tap("#guardar-segunda")
    p.tap('[data-perfil-carrera="1MAC"]')
    principal = p.locator('[data-malla-carrera="1CMP"]')
    otra = p.locator('[data-malla-carrera="1MAC"]')
    expect(otra).to_have_attribute("aria-pressed", "true")
    expect(aprobar("ESP 1001")).to_have_count(0)
    buscar.fill("MAT 2003")
    aprobar("MAT 2003").tap()
    expect(otra).to_contain_text("1 aprobada")
    deshacer.tap()
    expect(otra).to_contain_text("0 aprobadas")
    principal.tap()
    expect(p.locator('[data-f="habilitada"]')).to_have_attribute("aria-pressed", "true")
    expect(buscar).to_have_value("")
    otra.tap()
    expect(buscar).to_have_value("MAT 2003")
    expect(curso("MAT 2003")).to_be_visible()
    buscar.clear()
    p.tap('[data-f="habilitada"]')
    expect(p.locator('[data-f="habilitada"]')).to_have_attribute("aria-pressed", "true")
    expect(p.locator(".toast")).to_have_count(0, timeout=10000)
    p.evaluate("window.scrollTo(0, 0)")
    medir("disponibles")
    p.set_viewport_size({"width": 900, "height": 844})
    p.tap('[data-f="todas"]')
    expect(curso("CMP 4007")).to_be_visible()
    expect(semestre(1)).to_be_hidden()
    expect(p.locator(".tile:visible")).to_have_count(p.locator(".tile").count())
    if visita:
        p.set_viewport_size({"width": 320, "height": 844})
        principal.tap()
        buscar.fill("MAT 1201")
        p.tap("#btn-salir")
        p.tap("#visitar")
        p.tap('[data-carrera="1CMP"]')
        p.tap("#f-apr button[type=submit]")
        expect(p.locator(".panel-v3")).to_be_visible()
        p.tap('nav a[href="#/malla"]')
        expect(buscar).to_have_value("")
        expect(p.locator('[data-f="todas"]')).to_have_attribute("aria-pressed", "true")
        expect(semestre(7)).to_have_attribute("aria-expanded", "false")
    assert not fallos, fallos


def main():
    url = os.getenv("USFQ_WEB_URL")
    if url and urlsplit(url).hostname not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("Solo se permite el entorno local de prueba")
    capturas = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if capturas:
        capturas.mkdir(parents=True, exist_ok=True)
    base, proceso = arrancar()
    try:
        with sync_playwright() as pw:
            navegador = (pw.webkit if "webkit" in sys.argv else pw.chromium).launch(**opciones_navegador())
            for ancho, visita in [(320, True), (390, False)]:
                contexto = navegador.new_context(**opciones_contexto(
                    viewport={"width": ancho, "height": 844}, locale="es-EC", is_mobile=True,
                    has_touch=True, color_scheme="dark" if visita else "light", service_workers="block",
                    reduced_motion="reduce"))
                if os.getenv("AXE_CORE_JS"):
                    contexto.add_init_script(path=os.environ["AXE_CORE_JS"])
                pagina = contexto.new_page()
                pagina.set_default_timeout(9000)
                recorrido(pagina, base, capturas, visita)
                contexto.close()
                print(f"OK · {ancho}px · semestres, ficha, avance, filtros y dos mallas")
            navegador.close()
    finally:
        if proceso:
            proceso.terminate()
            proceso.wait(timeout=5)


if __name__ == "__main__":
    main()
