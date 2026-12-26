"""Horario ampliado con el adaptador local y datos sintéticos. Sin peticiones externas."""
import os
import re
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import arrancar, registrar


def comprobar_contraste(bloque):
    # Convertir color-mix a sRGB en el mismo navegador, incluidos los tokens de modo oscuro.
    razones = bloque.evaluate("""boton => {
      const ctx = document.createElement("canvas").getContext("2d");
      const luminancia = color => {
        ctx.fillStyle = color;
        ctx.fillRect(0, 0, 1, 1);
        const [r, g, b] = Array.from(ctx.getImageData(0, 0, 1, 1).data, n => n / 255)
          .map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4);
        return .2126 * r + .7152 * g + .0722 * b;
      };
      const copia = boton.cloneNode(true);
      boton.after(copia);
      const razones = Array.from({length:6}, (_, i) => {
        copia.dataset.tono = i;
        const estilo = getComputedStyle(copia.querySelector('.ph-tinta'));
        const a = luminancia(estilo.color), b = luminancia(estilo.backgroundColor);
        return (Math.max(a,b) + .05) / (Math.min(a,b) + .05);
      });
      copia.remove();
      return razones;
    }""")
    assert min(razones) >= 4.5, razones


def comprobar_vista(page, ancho, alto, capturas=None, nombre="semana"):
    page.set_viewport_size({"width": ancho, "height": alto})
    page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    dialogo = page.locator("#pantalla-horario")
    expect(dialogo).to_be_visible()
    assert dialogo.evaluate("""e => e.matches(':modal') && e.clientWidth === innerWidth &&
      Math.abs(e.clientHeight - innerHeight) <= 1 && e.scrollWidth <= e.clientWidth &&
      document.documentElement.scrollWidth <= innerWidth"""), (nombre, ancho, alto)
    if capturas:
        page.screenshot(path=str(capturas / f"horario-{nombre}-{ancho}.png"))


def verificar(page, base, capturas):
    errores = []
    page.on("pageerror", lambda e: errores.append(str(e)))
    sufijo = secrets.token_hex(4)
    registrar(page, base, "demo.ampliar." + sufijo, "Demo", "clave-sintetica-" + sufijo)
    page.click('[data-carrera="1CMP"]')
    page.click("#f-apr button[type=submit]")
    expect(page.locator(".panel-v3")).to_be_visible()
    page.goto(base + "/#/generar")
    for codigo in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
        page.select_option(f"select[name='m:{codigo}']", "req")
    page.click("#btn-generar")
    resultado = page.locator(".resultado").first
    expect(resultado).to_be_visible(timeout=30000)
    origen = resultado.locator("[data-ampliar-horario]")
    original = resultado.locator("table.nrc").inner_text()
    almacenamiento = "() => [JSON.stringify(localStorage), JSON.stringify(sessionStorage)]"
    antes = page.evaluate(almacenamiento)
    escrituras = []
    page.on("request", lambda r: escrituras.append(r.method) if r.method not in {"GET", "HEAD", "OPTIONS"} else None)
    origen.press("Enter")
    dialogo = page.locator("dialog#pantalla-horario")
    salir = dialogo.locator("[data-ph-salir]")
    expect(salir).to_be_focused()
    # WebKit en macOS incluye los botones en el recorrido de Opción + Tab.
    webkit_mac = sys.platform == "darwin" and page.context.browser.browser_type.name == "webkit"
    page.keyboard.press("Alt+Tab" if webkit_mac else "Tab")
    expect(dialogo.locator('[data-ph-vista="semana"]')).to_be_focused()
    expect(dialogo).to_contain_text("No confirma inscripción")
    expect(dialogo.locator('[data-ph-vista="semana"]')).to_have_attribute("aria-pressed", "true")
    for ancho, alto in ((320, 720), (375, 812), (390, 844), (844, 390), (1280, 800)):
        comprobar_vista(page, ancho, alto, capturas)
    comprobar_vista(page, 320, 740)
    expect(dialogo.locator(".ph-cab-dia").first).to_have_accessible_name(re.compile(r"^Lun\b"))
    bloques = dialogo.locator('.ph-bloque[data-ph-codigo="ESP 1001"]')
    expect(bloques.first).to_be_visible()
    expect(bloques.first).to_have_accessible_name(re.compile(r"^ESP\s+1001"))
    comprobar_contraste(bloques.first)
    tono = bloques.first.get_attribute("data-tono")
    colores = dialogo.locator("[data-ph-colores]")
    colores.tap()
    grupo = dialogo.get_by_role("group", name="ESP 1001", exact=True)
    opcion = grupo.locator('input[type="radio"]:not(:checked)').last
    elegido = opcion.get_attribute("value")
    assert elegido != tono
    opcion.check()
    comprobar_vista(page, 320, 740, capturas, "colores")
    colores.tap()
    assert bloques.evaluate_all("xs => xs.map(x => x.dataset.tono)") == [elegido] * bloques.count()
    bloques.first.tap()
    expect(dialogo.locator('[data-ph-vista="dia"]')).to_have_attribute("aria-pressed", "true")
    expect(dialogo.locator('.ph-agenda [data-ph-codigo="ESP 1001"]')).to_be_focused()
    expect(dialogo.locator(".ph-agenda")).to_contain_text("NRC")
    dia = dialogo.locator("[data-ph-dia][aria-pressed=true]")
    expect(dialogo.locator('[data-ph-dia="0"]')).to_have_accessible_name(re.compile(r"^Lun\b"))
    elegido_dia = dia.get_attribute("data-ph-dia")
    for ancho, alto in ((390, 844), (740, 320)):
        comprobar_vista(page, ancho, alto, capturas, "dia")
        expect(dia).to_have_attribute("data-ph-dia", elegido_dia)
    dialogo.locator('[data-ph-dia="6"]').tap()
    expect(dialogo.locator(".ph-agenda")).to_contain_text("Sin reuniones")
    page.emulate_media(color_scheme="dark")
    expect(page.locator("html")).to_have_attribute("data-tema", "oscuro")
    dialogo.locator('[data-ph-vista="semana"]').press("Enter")
    comprobar_vista(page, 390, 844, capturas, "oscuro")
    comprobar_contraste(bloques.first)
    expect(bloques.first).to_have_attribute("data-tono", elegido)
    page.keyboard.press("Escape")
    expect(dialogo).to_have_count(0)
    expect(origen).to_be_focused()
    origen.tap()
    expect(bloques.first).to_have_attribute("data-tono", elegido)
    salir.tap()
    expect(dialogo).to_have_count(0)
    alternativo = """async () => {
      const {abrirHorarioCompleto} = await import('/js/pantalla-horario.js');
      abrirHorarioCompleto([{codigo:'ESP 1001', nombre:'Prueba', nrc:'9999',
        reuniones:[{dia:1,inicio:'08:00',fin:'09:30'}]}]);
    }"""
    page.evaluate(alternativo)
    expect(bloques.first).to_have_attribute("data-tono", elegido)
    otra = page.context.new_page()
    try:
        otra.goto(base + "/#/panel")
        expect(otra.locator(".panel-v3")).to_be_visible()
        otra.evaluate(alternativo)
        expect(otra.locator(".ph-bloque")).to_have_attribute("data-tono", "0")
        otra.locator("[data-ph-colores]").tap()
        otra.locator('input[type="radio"][value="2"]').check()
        otra.reload()
        expect(otra.locator(".panel-v3")).to_be_visible()
        otra.evaluate(alternativo)
        expect(otra.locator(".ph-bloque")).to_have_attribute("data-tono", "0")
    finally:
        otra.close()
    page.bring_to_front()
    expect(bloques.first).to_have_attribute("data-tono", elegido)
    page.evaluate('window.dispatchEvent(new Event("usfq:salir"))')
    expect(dialogo).to_have_count(0)
    origen.tap()
    expect(bloques.first).to_have_attribute("data-tono", tono)
    salir.tap()
    expect(dialogo).to_have_count(0)
    expect(origen).to_be_focused()
    assert resultado.locator("table.nrc").inner_text() == original
    assert page.evaluate(almacenamiento) == antes
    assert not escrituras, escrituras

    # La zona del navegador es distinta. Usar fechas sintéticas conocidas sin tocar el catálogo.
    page.clock.set_fixed_time("2027-01-11T15:05:00Z")
    origen.evaluate("""async origen => {
      const {abrirHorarioCompleto} = await import('/js/pantalla-horario.js');
      abrirHorarioCompleto([{codigo:'SYN 1001', nombre:'Clase <prueba>', nrc:'9001', bloques_publicados:[
        {dias:'L', inicio:'10:00', fin:'11:00', fecha_inicio:'2027-01-11', fecha_fin:'2027-01-11', aula:'002'}
      ]}], {titulo:'Mi <prueba>', periodo:'202620', origen});
    }""")
    expect(dialogo.locator("[data-ph-ahora]")).to_be_visible()
    expect(dialogo.locator("[data-ph-ahora]")).to_have_attribute("data-ph-ahora", "0")
    expect(dialogo).to_contain_text("10:05")
    page.clock.set_fixed_time("2027-01-11T16:00:00Z")
    page.evaluate('document.dispatchEvent(new Event("visibilitychange"))')
    expect(dialogo.locator("[data-ph-ahora]")).to_have_count(0)
    expect(dialogo.locator("time")).to_have_text("11:00")
    expect(dialogo).to_contain_text("Mi <prueba>")
    dialogo.locator(".ph-bloque").tap()
    expect(dialogo.locator(".ph-agenda")).to_contain_text("Aula 002")
    expect(dialogo.locator(".ph-agenda")).to_contain_text("Clase <prueba>")
    page.goto(base + "/#/panel")
    expect(dialogo).to_have_count(0)
    assert not errores, errores


def main():
    if os.environ.get("USFQ_WEB_URL"):
        raise RuntimeError("Esta prueba usa únicamente el adaptador local.")
    capturas = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if capturas:
        capturas.mkdir(parents=True, exist_ok=True)
    base, proceso = arrancar()
    try:
        with sync_playwright() as pw:
            navegador = pw.chromium.launch()
            contexto = navegador.new_context(locale="es-EC", reduced_motion="reduce", timezone_id="Asia/Tokyo",
                                              has_touch=True, is_mobile=True, service_workers="block",
                                              viewport={"width": 390, "height": 844})
            contexto.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
            verificar(contexto.new_page(), base, capturas)
            print("OK · pantalla completa · semana, día, giro, colores, Quito, teclado y privacidad")
            navegador.close()
    finally:
        proceso.terminate()
        proceso.wait(timeout=5)


if __name__ == "__main__":
    main()
