"""Exploración táctil y por teclado del mapa con el adaptador local."""
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import arrancar


def comprobar(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.locator("#mapa-malla").evaluate("m => m.scrollWidth <= m.clientWidth + 1")
    assert page.locator("#mapa-malla :is(button, select):visible").evaluate_all(
        "xs => xs.every(x => x.getBoundingClientRect().height >= 44)")


def recorrido(page, base, destino):
    page.set_default_timeout(5000)
    errores, operaciones = [], []
    page.on("pageerror", lambda error: errores.append(str(error)))
    page.goto(base)
    page.click("#visitar")
    page.fill("#buscar-carrera", "1cmp")
    page.click('[data-carrera="1CMP"]')
    page.check('[name="apr"][value="ESP 1001"]')
    page.click("#f-apr [type=submit]")
    expect(page.locator(".panel-v3")).to_be_visible()
    page.goto(base + "/#/malla")
    expect(page.locator(".tile").first).to_be_visible()
    codigos = page.locator(".tile").evaluate_all("xs => xs.map(x => x.dataset.c)")
    page.on("request", lambda r: operaciones.append(r.method) if r.method not in {"GET", "HEAD"} else None)
    ancho = page.viewport_size["width"]
    if ancho <= 390:
        page.tap("#vista-mapa")
    else:
        page.press("#vista-mapa", "Enter")
    expect(page.locator("#vista-mapa")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#malla-semestres")).to_be_hidden()
    expect(page.locator("#arbol-malla")).to_be_hidden()
    nodos = page.locator("[data-nodo-mapa]")
    expect(nodos).to_have_count(len(codigos))
    assert sorted(nodos.evaluate_all("xs => xs.map(x => x.dataset.nodoMapa)")) == sorted(codigos)
    ventana = page.locator("#mapa-ventana")
    assert ventana.evaluate("v => v.scrollWidth > v.clientWidth && v.scrollHeight > v.clientHeight")
    centro = page.locator("#mapa-centro")
    buscar = page.locator("#buscar-malla")
    buscar.fill("cmp 4004e")
    expect(centro).to_have_value("CMP 4004E")
    expect(page.locator("[data-nodo-mapa][data-coincide=true]")).to_have_count(1)
    expect(page.locator('[data-desde="CMP 3002"][data-hasta="CMP 4004E"]')).to_have_attribute("data-activa", "true")
    alternativa = page.locator('[data-desde="ESL 0006"][data-hasta="CMP 4004E"]')
    expect(alternativa).to_have_attribute("data-alternativa", "true")
    resumen = page.locator("#mapa-resumen")
    expect(resumen).to_contain_text("inglés")
    expect(resumen).to_contain_text("ENG 1001E")
    expect(nodos).to_have_count(len(codigos))
    comprobar(page)
    buscar.fill("sin coincidencias en esta carrera")
    expect(page.locator("#malla-vacia")).to_be_visible()
    expect(nodos).to_have_count(len(codigos))
    buscar.clear()
    centro.select_option("CMP 2102")
    nodo = page.locator('[data-nodo-mapa="CMP 2102"]')
    expect(nodo).to_have_attribute("aria-pressed", "true")
    expect(page.locator('[data-nodo-mapa="CMP 1101"]')).to_have_attribute("data-vinculo", "requisito")
    expect(page.locator('[data-nodo-mapa="CMP 3002"]')).to_have_attribute("data-vinculo", "dependiente")
    if destino:
        expect(page.locator(".toast")).to_have_count(0, timeout=10000)
        page.locator("#mapa-malla").evaluate("e => e.scrollIntoView({block:'start'})")
        page.screenshot(path=str(destino / f"mapa-{ancho}.png"))

    def centrado(altura=0):
        page.wait_for_function("""minimo => {
          const v = document.querySelector("#mapa-ventana").getBoundingClientRect();
          const n = document.querySelector("[data-nodo-mapa][aria-pressed=true]").getBoundingClientRect();
          return n.height > minimo && n.left >= v.left && n.right <= v.right && n.top >= v.top && n.bottom <= v.bottom;
        }""", arg=altura)

    alto = nodo.evaluate("n => n.getBoundingClientRect().height")
    escala = page.locator("#mapa-escala")
    porcentaje = int(escala.text_content().split()[0])
    page.click("#mapa-acercar")
    expect(escala).to_have_text(f"{porcentaje + 20} %")
    centrado(alto)
    page.click("#mapa-alejar")
    expect(escala).to_have_text(f"{porcentaje} %")
    centrado()
    page.wait_for_function("""alto => Math.abs(
        document.querySelector("[data-nodo-mapa][aria-pressed=true]").getBoundingClientRect().height - alto
    ) < 1""", arg=alto)
    for _ in range(5):
        if page.locator("#mapa-alejar").is_enabled():
            page.click("#mapa-alejar")
    comprobar(page)
    expect(page.locator("#mapa-alejar")).to_be_disabled()
    page.click("#mapa-escala")
    expect(page.locator("#mapa-escala")).to_have_text("100 %")
    ventana.evaluate("v => v.scrollTo(v.scrollWidth, v.scrollHeight)")
    page.click("#mapa-centrar")
    centrado()
    nodo.press("ArrowDown")
    expect(nodo).to_have_attribute("aria-pressed", "false")
    expect(page.locator('[data-nodo-mapa][aria-pressed=true]')).to_be_focused()
    page.keyboard.press("ArrowUp")
    expect(nodo).to_be_focused()
    page.click('#mapa-resumen [data-ir-mapa="CMP 1101"]')
    expect(centro).to_have_value("CMP 1101")
    detalle = page.locator("#mapa-detalle")
    detalle.press("Enter")
    expect(page.locator("#det-t")).to_contain_text("CMP 1101")
    page.keyboard.press("Escape")
    expect(detalle).to_be_focused()
    page.click('#vista-arbol')
    page.click('#vista-mapa')
    expect(centro).to_have_value("CMP 1101")
    page.click('[data-f="aprobada"]')
    expect(centro).to_have_value("ESP 1001")
    expect(nodos).to_have_count(len(codigos))
    comprobar(page)
    assert not errores, errores
    assert not operaciones, operaciones


def main():
    if os.environ.get("USFQ_WEB_URL"):
        raise RuntimeError("Esta prueba usa únicamente el adaptador local.")
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if destino:
        destino.mkdir(parents=True, exist_ok=True)
    base, proceso = arrancar()
    try:
        with sync_playwright() as pw:
            navegador = pw.chromium.launch()
            for ancho, tema in ((320, "dark"), (390, "light"), (768, "dark"), (1280, "light")):
                contexto = navegador.new_context(viewport={"width": ancho, "height": 850}, locale="es-EC",
                                                is_mobile=ancho <= 390, has_touch=ancho <= 390,
                                                color_scheme=tema, service_workers="block", reduced_motion="reduce")
                contexto.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
                try:
                    recorrido(contexto.new_page(), base, destino)
                    print(f"OK · mapa de malla · {ancho}px · {tema}")
                finally:
                    contexto.close()
            navegador.close()
    finally:
        proceso.terminate()
        proceso.wait(timeout=5)


if __name__ == "__main__":
    main()
