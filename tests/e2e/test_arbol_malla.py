"""Prerrequisitos de la malla, con visita y cuenta sintética sobre el adaptador local."""
import os
import re
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import arrancar, registrar


def comprobar_ancho(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.viewport_size
    arbol = page.locator("#arbol-malla")
    if arbol.is_visible():
        assert arbol.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), page.viewport_size


def comprobar_vista(page, *, arbol):
    for nombre, selector, activa in (("semestres", ".malla", not arbol), ("arbol", "#arbol-malla", arbol)):
        expect(page.locator("#vista-" + nombre)).to_have_attribute("aria-pressed", str(activa).lower())
        contenedor = page.locator(selector)
        expect(contenedor).to_have_js_property("hidden", not activa)
        if activa:
            expect(contenedor).to_be_visible()
        else:
            expect(contenedor).to_be_hidden()
    comprobar_ancho(page)


def comprobar_cambio_en_otra_pestana(page, base):
    # La primera pestaña conserva la malla de Computación en memoria.
    page.goto(base + "/#/panel")
    expect(page.locator(".panel-v3")).to_be_visible()
    otra = page.context.new_page()
    try:
        otra.goto(base + "/#/perfil")
        carrera = otra.locator('#f-perfil select[name="carrera"]')
        expect(carrera).to_have_value("1CMP")
        carrera.select_option("1MAC")
        otra.click("#f-perfil button.btn-red")
        otra.click(".modal [data-si]")
        expect(otra.locator(".toast").filter(has_text=re.compile("guardado", re.I))).to_be_visible()
    finally:
        otra.close()

    # Volver desde el panel sin recargar la aplicación debe sincronizar ambas vistas.
    page.bring_to_front()
    page.goto(base + "/#/malla")
    expect(page.locator('.malla [data-c="MAC 1001"]')).to_be_visible()
    materias = page.locator(".malla .tile:visible").evaluate_all("xs => xs.map(x => x.dataset.c)")
    page.click("#vista-arbol")
    comprobar_vista(page, arbol=True)
    opciones = page.locator("#arbol-raiz option").evaluate_all("xs => xs.map(x => x.value)")
    assert sorted(opciones) == sorted(materias)
    # Una raíz compartida no debe abrir la ficha de una materia exclusiva de la malla anterior.
    page.select_option("#arbol-raiz", "CMP 3005")
    expect(page.locator('#arbol-malla [data-detalle-arbol="MAT 2004"]')).to_have_count(0)
    page.fill("#buscar-malla", "MAC 1001")
    expect(page.locator("#arbol-raiz")).to_have_value("MAC 1001")
    nueva = page.locator('#arbol-malla [data-detalle-arbol="MAC 1001"]')
    nueva.press("Enter")
    expect(page.locator(".drawer #det-t")).to_contain_text("MAC 1001")
    page.keyboard.press("Escape")
    expect(nueva).to_be_focused()


def recorrido(page, base, *, visita, capturas):
    errores, escrituras = [], []
    page.on("pageerror", lambda e: errores.append(str(e)))
    if visita:
        page.goto(base)
        page.tap("#visitar")
    else:
        sufijo = secrets.token_hex(5)
        registrar(page, base, "demo.arbol." + sufijo, "Demo", "clave-sintetica-" + sufijo)
    page.fill("#buscar-carrera", "1cmp")
    page.click('[data-carrera="1CMP"]')
    page.check('input[name="apr"][value="ESP 1001"]')
    page.click("#f-apr button[type=submit]")
    expect(page.locator(".panel-v3")).to_be_visible()
    page.goto(base + "/#/malla")
    expect(page.locator('.malla [data-c="ESP 1001"].aprobada')).to_be_visible()
    comprobar_vista(page, arbol=False)

    def vigilar(peticion):
        ruta = urlsplit(peticion.url).path
        if peticion.method == "POST" and ruta == "/api/v1/visitor/eligibility":
            return  # Solo calcula elegibilidad, sin guardar el perfil de visita.
        if peticion.method not in {"GET", "HEAD", "OPTIONS"}:
            escrituras.append((peticion.method, ruta))

    page.on("request", vigilar)
    semestres = page.locator("#vista-semestres")
    arbol = page.locator("#vista-arbol")
    buscar = page.locator("#buscar-malla")
    raiz = page.locator("#arbol-raiz")
    opciones = page.locator('#arbol-raiz option:not([value=""]):not([disabled])')
    fichas = page.locator(".malla .tile:visible")
    orden = fichas.evaluate_all("xs => xs.map(x => [x.dataset.c, x.querySelector('.est').textContent])")
    assert len(orden) > 1

    arbol.click()
    comprobar_vista(page, arbol=True)
    raiz.select_option("ESL 0005")
    expect(raiz).to_have_value("ESL 0005")
    rama = page.locator('#arbol-malla [data-rama="ESL 0004"]')
    nieta = page.locator('#arbol-malla [data-detalle-arbol="ESL 0003"]')
    detalle = page.locator('#arbol-malla [data-detalle-arbol="ESL 0004"]')
    expect(rama).to_be_visible()
    expect(nieta).to_be_hidden()
    activar = rama.tap if visita else rama.click
    activar()
    expect(nieta).to_be_visible()
    comprobar_ancho(page)
    if capturas:
        expect(page.locator(".toast")).to_have_count(0, timeout=10000)
        rama.scroll_into_view_if_needed()
        page.screenshot(path=str(capturas / f"arbol-malla-{page.viewport_size['width']}.png"))
    activar()
    expect(nieta).to_be_hidden()
    rama.press("Enter")
    expect(nieta).to_be_visible()
    detalle.press("Enter")
    expect(page.locator(".drawer #det-t")).to_contain_text("ESL 0004")
    expect(page.locator("#det-t")).to_be_focused()
    comprobar_ancho(page)
    page.keyboard.press("Escape")
    expect(page.locator(".drawer")).to_be_hidden()
    expect(detalle).to_be_focused()
    expect(raiz).to_have_value("ESL 0005")

    # Si se oculta el botón que abrió la ficha, el foco debe quedar en la rama que se plegó.
    nieta.press("Enter")
    expect(page.locator(".drawer #det-t")).to_contain_text("ESL 0003")
    expect(page.locator("#det-t")).to_be_focused()
    if page.locator("dialog[open] .drawer, dialog.drawer[open]").count():
        page.click("dialog[open] [data-cerrar]")
        expect(nieta).to_be_focused()
    activar()
    expect(nieta).to_be_hidden()
    expect(page.locator(".drawer")).to_be_hidden()
    expect(rama).to_be_focused()
    expect(rama).to_have_attribute("aria-expanded", "false")
    rama.press("Enter")
    expect(nieta).to_be_visible()

    buscar.fill("esl 0005")
    expect(opciones).to_have_count(1)
    expect(raiz).to_have_value("ESL 0005")
    expect(nieta).to_be_visible()
    buscar.fill("esl 0004")
    expect(raiz).to_have_value("ESL 0004")
    page.click('[data-raiz="ESL 0005"]')
    expect(raiz).to_have_value("ESL 0005")
    expect(buscar).to_have_value("")
    expect(raiz).to_be_focused()
    expect(nieta).to_be_hidden()
    buscar.fill("materia inexistente 9999")
    expect(opciones).to_have_count(0)
    aviso = page.locator("#malla-vacia:visible, #conteo-malla:visible, #arbol-malla:visible")
    vacio = re.compile(r"ninguna materia|sin resultados|no hay|0 materias|sin coincidencias", re.I)
    expect(aviso.filter(has_text=vacio).first).to_be_visible()
    comprobar_ancho(page)
    buscar.clear()
    expect(page.locator('#arbol-raiz option[value="ESL 0005"]')).to_have_count(1)
    expect(page.locator('#arbol-raiz option[value="ESP 1001"]')).to_have_count(1)

    # El árbol y los semestres deben compartir búsqueda y filtro, incluso al cambiar de vista dos veces.
    semestres.click()
    comprobar_vista(page, arbol=False)
    bloqueadas = page.locator('[data-f="bloqueada"]')
    bloqueadas.click()
    buscar.fill("esl")
    expect(page.locator('.malla [data-c="ESL 0005"]')).to_be_visible()
    filtradas = fichas.evaluate_all("xs => xs.map(x => x.dataset.c)")
    arbol.press("Enter")
    comprobar_vista(page, arbol=True)
    expect(buscar).to_have_value("esl")
    expect(bloqueadas).to_have_attribute("aria-pressed", "true")
    assert sorted(opciones.evaluate_all("xs => xs.map(x => x.value)")) == sorted(filtradas)
    semestres.press("Enter")
    comprobar_vista(page, arbol=False)
    expect(buscar).to_have_value("esl")
    expect(bloqueadas).to_have_attribute("aria-pressed", "true")
    assert fichas.evaluate_all("xs => xs.map(x => x.dataset.c)") == filtradas
    buscar.clear()
    page.click('[data-f="todas"]')
    assert fichas.evaluate_all("xs => xs.map(x => [x.dataset.c, x.querySelector('.est').textContent])") == orden
    if not visita:
        comprobar_cambio_en_otra_pestana(page, base)
    assert not escrituras, escrituras
    assert not errores, errores


def main():
    if os.environ.get("USFQ_WEB_URL"):
        raise RuntimeError("Esta prueba solo usa el adaptador local.")
    capturas = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if capturas:
        capturas.mkdir(parents=True, exist_ok=True)
    base, proceso = arrancar()
    try:
        with sync_playwright() as pw:
            navegador = pw.chromium.launch()
            for ancho, tema in ((320, "dark"), (390, "light"), (768, "dark"), (1280, "light")):
                movil = ancho < 720
                contexto = navegador.new_context(viewport={"width": ancho, "height": 844}, locale="es-EC",
                                                  has_touch=movil, is_mobile=movil, color_scheme=tema,
                                                  reduced_motion="reduce", service_workers="block")
                contexto.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
                try:
                    recorrido(contexto.new_page(), base, visita=movil, capturas=capturas)
                    print(f"OK · árbol de prerrequisitos · {ancho}px · {tema}")
                finally:
                    contexto.close()
            navegador.close()
    finally:
        proceso.terminate()
        proceso.wait(timeout=5)


if __name__ == "__main__":
    main()
