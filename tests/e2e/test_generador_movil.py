"""Borrador de sesión y flujo móvil. Solo desarrollo local o FastAPI sintético de ensayo."""
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from test_accesibilidad_v3 import MEDIR
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador


def verificar(p, base, capturas):
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.goto(base)
    p.tap("#visitar")
    p.tap('[data-carrera="1CMP"]')
    p.tap("#f-apr button[type=submit]")
    expect(p.locator(".panel-v3")).to_be_visible()
    expect(p.locator(".toast")).to_have_count(0, timeout=9000)

    def ir(ruta, selector):
        p.tap(f'nav a[href="#/{ruta}"]')
        expect(p.locator(selector).first).to_be_visible()

    def comprobar(nombre):
        for ancho in (320, 390):
            p.set_viewport_size({"width": ancho, "height": 844})
            for sistema, tema in (("dark", "oscuro"), ("light", "claro")):
                p.emulate_media(color_scheme=sistema)
                expect(p.locator("html")).to_have_attribute("data-tema", tema)
                if p.context.browser.browser_type.name == "webkit":
                    # WebKit puede completar el repintado del texto después de cambiar data-tema.
                    p.wait_for_timeout(500)
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if os.getenv("AXE_CORE_JS"):
                    datos = p.evaluate(MEDIR)
                    assert not datos["hallazgos"], (nombre, ancho, datos["hallazgos"][:3])
                if capturas:
                    p.screenshot(path=capturas / f"gen-{nombre}-{ancho}-{tema}.png")

    ir("generar", "#buscar-generador")
    almacenamiento = "() => [JSON.stringify(localStorage), JSON.stringify(sessionStorage)]"
    antes = p.evaluate(almacenamiento)
    esp = p.locator('[name="m:ESP 1001"]')
    esp.select_option("req")
    p.fill("#buscar-generador", "ESP")
    ir("malla", "#buscar-malla")
    ir("generar", "#buscar-generador")
    expect(esp).to_have_value("req")
    expect(p.locator("#buscar-generador")).to_have_value("ESP")
    p.fill("#buscar-generador", "")
    p.tap('[data-elegir-materia="ESP 1001"]')
    expect(esp).to_have_value("")
    for materia in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
        p.tap(f'[data-elegir-materia="{materia}"]')
    expect(p.locator("#cuenta-gen")).to_contain_text("5 materias")
    esp.select_option("alta")
    expect(p.locator("#cuenta-gen")).to_contain_text("hasta 15")
    esp.select_option("req")
    p.evaluate("scrollTo(0, 0)")
    comprobar("materias")
    p.tap("#gen-ajustes")
    p.tap("#agregar-franja")
    p.select_option("[data-tipo]", "Transporte")
    p.select_option("[data-dia]", "6")
    p.fill("[data-inicio]", "08:00")
    p.fill("[data-fin]", "10:00")
    p.tap("#gen-docentes")
    p.fill("[name=pref]", "Docente de prueba")
    p.check("[name=gaps]")
    p.evaluate("scrollTo(0,270)")
    y = p.evaluate("scrollY")
    assert y > 0
    ir("malla", "#buscar-malla")
    ir("generar", "#gen-preferencias")
    expect(p.locator("[name=pref]")).to_have_value("Docente de prueba")
    expect(p.locator("[data-dia]")).to_have_value("6")
    expect(p.locator("[data-inicio]")).to_have_value("08:00")
    expect(p.locator("[data-fin]")).to_have_value("10:00")
    expect(p.locator("[data-tipo]")).to_have_value("Transporte")
    expect(p.locator("[name=gaps]")).to_be_checked()
    p.wait_for_function("y => Math.abs(scrollY-y) < 5", arg=y, timeout=2500)
    assert p.evaluate(almacenamiento) == antes
    p.fill("[name=pref]", "")
    p.uncheck("[name=gaps]")
    p.evaluate("scrollTo(0, 0)")
    comprobar("preferencias")
    with p.expect_response("**/visitor/generate", timeout=30000) as consulta:
        p.tap("#btn-generar")
    assert consulta.value.ok, consulta.value.status
    horarios = consulta.value.json()["horarios"]
    assert horarios and all(h["creditos"] == 15 for h in horarios)
    if not os.getenv("USFQ_WEB_URL"):
        assert len(horarios) == 5  # El catálogo de ensayo U4 tiene menos paralelos.
    primera = p.locator(".resultado").first
    expect(primera).to_be_visible(timeout=30000)
    expect(p.locator(".resultado")).to_have_count(len(horarios))
    expect(primera.locator("table")).to_be_hidden()
    expect(primera.locator(".mini-semana")).to_be_visible()
    expect(primera.locator(".mini-dia")).to_have_count(7)
    expect(primera.locator("[data-guardar]")).to_be_visible()
    expect(primera.locator("[data-ampliar-horario]")).to_be_visible()
    p.wait_for_function("""() => document.querySelector('.resultado [data-guardar]').getBoundingClientRect().bottom
       <= document.querySelector('#nav').getBoundingClientRect().top""", timeout=2500)
    print("Alto de la página de resultados a 390 px", p.evaluate("document.documentElement.scrollHeight"))
    comprobar("resultados")
    primera.locator("[data-detalle-gen]").tap()
    expect(primera.locator("table")).to_be_visible()
    expect(primera.locator(".mini-semana")).to_be_hidden()
    expect(primera.locator("[data-sustituir]").first).to_be_visible()
    ir("malla", "#buscar-malla")
    ir("generar", ".resultado")
    expect(primera.locator("table")).to_be_visible()
    primera.locator("[data-detalle-gen]").tap()
    p.tap("#ir-materias")
    expect(esp).to_have_value("req")
    p.tap("#btn-salir")
    expect(p.locator("#visitar")).to_be_visible()
    p.tap("#visitar")
    p.tap('[data-carrera="1CMP"]')
    p.tap("#f-apr button[type=submit]")
    ir("generar", "#buscar-generador")
    expect(esp).to_have_value("")
    expect(p.locator("[data-tipo]")).to_have_count(0)
    assert not errores, errores
    print("OK · Materias, borrador, bloques, resultados compactos y aislamiento al salir")


def main():
    url = os.getenv("USFQ_WEB_URL")
    if url and urlsplit(url).hostname not in ("localhost", "127.0.0.1"):
        raise RuntimeError("Solo se aceptan desarrollos locales")
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if carpeta:
        carpeta.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    try:
        with sync_playwright() as pw:
            motor = pw.webkit if "webkit" in sys.argv else pw.chromium
            navegador = motor.launch(**opciones_navegador())
            p = navegador.new_page(**opciones_contexto(
                viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True,
                locale="es-EC", reduced_motion="reduce", service_workers="block"))
            p.set_default_timeout(9000)
            if os.getenv("AXE_CORE_JS"):
                p.add_init_script(path=os.environ["AXE_CORE_JS"])
            verificar(p, base, carpeta)
            navegador.close()
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
