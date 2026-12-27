"""Comprueba el generador y la preparación de NRC sin usar el portapapeles del equipo."""
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import arrancar


def recorrido(page, base, carpeta):
    errores = []
    page.on("pageerror", lambda error: errores.append(str(error)))
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {value: {
      writeText: async t => { if(window.rechazar) throw Error('Bloqueado'); window.copia=t; }
    }});""")
    page.goto(base)
    page.tap("#visitar")
    page.tap('[data-carrera="1CMP"]')
    page.tap("#f-apr button[type=submit]")
    expect(page.locator(".panel-v3")).to_be_visible()
    page.tap('nav a[href="#/generar"]')
    page.fill("#buscar-generador", "esp 1001")
    expect(page.locator(".tabla-materias .check:visible")).to_have_count(1)
    page.select_option('select[name="m:ESP 1001"]', "req")
    page.fill("#buscar-generador", "CMP 1001")
    page.select_option('select[name="m:CMP 1001"]', "opt")
    expect(page.locator("#cuenta-gen")).to_contain_text("2 materias")
    page.fill("#buscar-generador", "inexistente 9999")
    expect(page.locator("#sin-materias-gen")).to_be_visible()
    page.fill("#buscar-generador", "")
    expect(page.locator('select[name="m:ESP 1001"]')).to_have_value("req")
    for codigo in ("CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
        page.select_option(f'select[name="m:{codigo}"]', "req")
    expect(page.locator("#cuenta-gen")).to_contain_text("5 materias")
    page.tap("#btn-generar")
    primera = page.locator(".resultado").first
    expect(primera).to_be_visible(timeout=30000)
    primera.locator("[data-detalle-gen]").tap()
    abrir = primera.locator("[data-matricula]")
    abrir.tap()
    ficha = page.locator("#matricula")
    expect(ficha).to_be_visible()
    expect(ficha).to_contain_text("Oferta histórica")
    codigos = ficha.locator(".mat-nrc strong").all_text_contents()
    assert len(codigos) == len(set(codigos)) == primera.locator("table [data-sustituir]").count()
    assert len(codigos) > 5
    ficha.locator(".mat-nrc button").first.tap()
    page.wait_for_function("n => window.copia === n", arg=codigos[0])
    grupo = ficha.locator(".mat-grupo").filter(has=page.locator(".mat-fila > [aria-label^='Copiar grupo']")).first
    grupo.locator("[aria-label^='Copiar grupo']").tap()
    assert page.evaluate("window.copia") == "\n".join(grupo.locator(".mat-nrc strong").all_text_contents())
    for formato, separador in (("lineas", "\n"), ("comas", ","), ("espacios", " ")):
        ficha.locator("#mat-formato").select_option(formato)
        ficha.locator("footer button").tap()
        page.wait_for_function("n => window.copia === n", arg=separador.join(codigos))
    if carpeta:
        ficha.locator(".mat-contenido").evaluate("e => e.scrollTop = 0")
        page.wait_for_timeout(500)  # termina el resaltado táctil antes de capturar
        page.screenshot(path=carpeta / "matricula.png")
    page.evaluate("window.rechazar=true")
    ficha.locator("footer button").tap()
    expect(ficha.locator("textarea")).to_have_value(" ".join(codigos))
    expect(ficha.locator("textarea")).to_be_focused()
    assert ficha.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    page.keyboard.press("Escape")
    expect(abrir).to_be_focused()
    primera.locator("[data-guardar]").tap()
    expect(primera.locator("[data-guardar]")).to_have_text("Guardado")
    page.tap('#nav a[href="#/horarios"]')
    page.locator(".lista a").first.tap()
    page.tap("#det [data-matricula]")
    assert ficha.locator(".mat-nrc strong").all_text_contents() == codigos
    ficha.locator("[data-salir]").tap()

    page.tap("#editar")
    preparacion = page.locator("#panel-sel [data-matricula]")
    expect(preparacion).to_be_visible()
    pendientes = []
    page.route("**/visitor/validate", lambda ruta: pendientes.append(ruta))
    with page.expect_request("**/visitor/validate"):
        page.locator("#panel-sel [data-quitar]").first.tap()
    page.fill("#buscar", "CMP")
    expect(preparacion).to_have_count(0)
    pendientes.pop().continue_()
    page.unroute("**/visitor/validate")
    expect(preparacion).to_be_visible()

    page.tap('#nav a[href="#/malla"]')
    page.tap('[data-c="ESP 1001"]')
    page.tap("[data-aprobar]")
    expect(page.locator('[data-c="ESP 1001"].aprobada')).to_be_visible()
    page.tap('#nav a[href="#/generar"]')
    expect(page.locator("#buscar-generador")).to_be_visible()
    expect(page.locator('select[name="m:ESP 1001"]')).to_have_count(0)
    expect(page.locator(".resultado")).to_have_count(0)

    page.tap("#asis-boton")
    selector = page.locator("#personalizar-gaston")
    selector.tap()
    estilo = page.locator("#estilos-gaston")
    estilo.locator('[data-estilo="musica"]').tap()
    page.keyboard.press("Escape")
    expect(selector).to_be_focused()
    assert not page.evaluate("localStorage.getItem('gaston:estilo')")
    selector.tap()
    page.set_viewport_size({"width": 844, "height": 390})
    page.keyboard.press("Escape")
    page.wait_for_function("() => ['personalizar-gaston','asis-limpiar'].includes(document.activeElement.id)")
    page.set_viewport_size({"width": 375, "height": 812})
    selector.tap()
    estilo.locator('[data-estilo="concentrado"]').tap()
    if carpeta:
        page.wait_for_timeout(500)  # termina el resaltado táctil antes de capturar
        page.screenshot(path=carpeta / "personalizar.png")
    estilo.locator("[data-aplicar]").tap()
    expect(page.locator("#asis")).to_have_attribute("data-estilo", "concentrado")
    page.tap("#asis-cerrar")
    page.tap("#nav-mas")
    page.tap('#nav-extra a[href="#/perfil"]')
    page.tap("#perfil-gaston")
    expect(estilo.locator('[data-estilo="concentrado"]')).to_have_attribute("aria-pressed", "true")
    estilo.locator('[data-estilo="graduado"]').tap()
    estilo.locator("[data-aplicar]").tap()
    page.reload()
    expect(page.locator("#asis")).to_have_attribute("data-estilo", "graduado")
    page.wait_for_function("()=>document.querySelector('#asis-boton img').currentSrc.endsWith('gaston-graduado.png')")
    page.tap("#asis-boton")
    selector.tap()
    estilo.locator('[data-estilo="clasico"]').tap()
    estilo.locator("[data-aplicar]").tap()
    expect(page.locator("#asis")).to_have_attribute("data-estilo", "clasico")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errores, errores


def main():
    if os.environ.get("USFQ_WEB_URL"):
        raise RuntimeError("Solo se usa el adaptador de desarrollo local")
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if carpeta:
        carpeta.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    try:
        with sync_playwright() as pw:
            motor = pw.webkit if "webkit" in sys.argv else pw.chromium
            navegador = motor.launch()
            page = navegador.new_page(viewport={"width": 375, "height": 812}, has_touch=True, is_mobile=True,
                                      locale="es-EC", reduced_motion="reduce", service_workers="block")
            page.set_default_timeout(9000)
            recorrido(page, base, carpeta)
            navegador.close()
            print("OK · selección, matrícula, copia manual, perfil y personalización de Gastón")
    finally:
        proc.terminate()
        proc.wait(timeout=6)


if __name__ == "__main__":
    main()
