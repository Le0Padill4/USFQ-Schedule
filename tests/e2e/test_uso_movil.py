"""Primer ingreso, segunda carrera opcional, navegación y Gastón táctil en loopback."""
import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador


def recorrido(p, base, ancho):
    errores, preguntas = [], []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.on("request", lambda r: preguntas.append(r.method) if "/assistant/messages" in r.url else None)
    p.goto(base)
    p.tap("#visitar")
    p.tap('[data-carrera="1CMP"]')
    expect(p.locator("#f-apr")).to_be_visible()
    expect(p.locator("main h1")).to_be_in_viewport()
    assert p.evaluate("scrollY") == 0
    p.tap("#cambiar-carrera")
    expect(p.locator("#buscar-carrera")).to_be_in_viewport()
    p.tap('[data-carrera="1CMP"]')
    p.tap("#inicio-doble > summary")
    p.fill("#inicio-buscar", "1mac")
    p.select_option("#inicio-segunda", "1MAC")
    expect(p.locator("#inicio-segunda")).to_have_value("1MAC")
    p.select_option("#f-apr [name=nivel]", index=2)
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    p.tap("#f-apr button[type=submit]")
    expect(p.locator(".panel-malla")).to_have_count(2)
    p.tap('nav a[href="#/malla"]')
    expect(p.locator("[data-malla-carrera]")).to_have_count(2)
    p.tap("#asis-boton")
    expect(p.locator("#asis-sugerencias")).to_contain_text("prerrequisitos")
    assert not preguntas
    p.tap("#asis-cerrar")
    expect(p.locator("#asis-panel")).to_be_hidden()
    p.tap("#asis-boton")
    p.locator(".asis-tit").evaluate("""tit => {
        for (const [tipo, clientY] of [["pointerdown", 20], ["pointerup", 115]]) {
            tit.dispatchEvent(new PointerEvent(tipo, {pointerId: 1, bubbles:true, pointerType:'touch', clientY}));
        }
    }""")
    expect(p.locator("#asis-panel")).to_be_hidden()
    expect(p.locator("#asis-boton")).to_be_focused()
    assert not preguntas and not errores, errores
    print(f"OK {ancho}px · doble desde el inicio, navegación y ayuda contextual")


def main():
    base, proc = arrancar()
    try:
        assert urlsplit(base).hostname in ("127.0.0.1", "localhost")
        with sync_playwright() as pw:
            motor = sys.argv[2] if len(sys.argv) > 2 else "chromium"
            with getattr(pw, motor).launch(**opciones_navegador()) as nav:
                for ancho, tema in [(320, "dark"), (390, "light")]:
                    with nav.new_context(**opciones_contexto(viewport={"width": ancho, "height": 844},
                                                             has_touch=True, is_mobile=True, color_scheme=tema,
                                                             reduced_motion="reduce", locale="es-EC")) as ctx:
                        recorrido(ctx.new_page(), base, ancho)
    finally:
        if proc:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    main()
