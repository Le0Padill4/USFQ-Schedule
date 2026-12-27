"""Doble carrera en navegador. Solo adaptador local o catálogo sintético de ensayo."""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from test_accesibilidad_v3 import MEDIR
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador, registrar

CURSOS = ["CMP 1001", "MAC 1001", "ESP 1001", "MAT 1201", "MAT 1401"]


def recorrido(p, base, carpeta, visita):
    errores, cambios = [], []
    p.on("pageerror", lambda error: errores.append(str(error)))
    if visita:
        p.goto(base)
        p.click("#visitar")
    else:
        sufijo = secrets.token_hex(4)
        registrar(p, base, "dual." + sufijo, "Estudiante", "clave-sintetica-" + sufijo)
    p.click('[data-carrera="1CMP"]')
    p.click("#f-apr button[type=submit]")
    expect(p.locator(".panel-v3")).to_be_visible()
    p.on("request", lambda r: cambios.append(r.method) if r.method in {"PATCH", "PUT"}
         and r.url.endswith(("/me/profile", "/me/passed-courses")) else None)
    expect(p.locator(".toast")).to_have_count(0, timeout=10000)

    def materia(codigo):
        return p.locator(f'select[name="m:{codigo}"]')

    def revisar(nombre, selector):
        expect(p.locator(".toast")).to_have_count(0, timeout=10000)
        for ancho in ([320, 390] if visita else [768, 1280]):
            p.set_viewport_size({"width": ancho, "height": 850})
            for modo, tema in [("light", "claro"), ("dark", "oscuro")]:
                p.emulate_media(color_scheme=modo)
                expect(p.locator("html")).to_have_attribute("data-tema", tema)
                p.locator(selector).first.evaluate("e => e.scrollIntoView({block:'start'})")
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (nombre, ancho)
                if os.environ.get("AXE_CORE_JS"):
                    datos = p.evaluate(MEDIR)
                    assert not datos["hallazgos"], (nombre, ancho, tema, datos["hallazgos"][:2])
                if carpeta:
                    p.screenshot(path=carpeta / f"doble-{nombre}-{ancho}-{tema}.png")
        p.emulate_media(color_scheme="light")

    if visita:
        p.click('nav a[href="#/generar"]')
        expect(materia("MAC 1001")).to_have_count(0)
        p.tap("#gen-doble")
        p.fill("#buscar-segunda", "1MAC")
        p.select_option("#segunda-carrera", "1MAC")
    else:
        p.goto(base + "/#/plan?ver=carreras&tipo=doble&destino=1MAC")
        p.click("#generar-doble-plan")
    expect(materia("MAC 1001")).to_be_visible()
    expect(materia("ESP 1001")).to_have_count(1)
    revisar("carreras", "#gen-carreras")
    p.locator("#aprobadas-segunda > summary").click()
    p.fill("#buscar-aprobada-segunda", "MAT 2003")
    extra = p.locator('[name="aprobada-segunda"][value="MAT 2003"]')
    with p.expect_response("**/eligibility") as consulta:
        extra.check()
    assert consulta.value.ok
    expect(extra).to_be_checked()
    if p.locator("#aprobadas-segunda").evaluate("e => e.open"):
        p.locator("#aprobadas-segunda > summary").click()
    p.select_option("#origen-materias", "segunda")
    expect(materia("MAC 1001")).to_be_visible()
    expect(materia("CMP 1001")).to_be_hidden()
    materia("MAC 1001").select_option("req")
    if visita:
        p.tap('nav a[href="#/panel"]')
        continuar = p.locator('.panel-v3 a[href="#/generar"]')
        expect(continuar).to_have_accessible_name("Continuar borrador")
        continuar.tap()
        expect(p.locator("#origen-materias")).to_have_value("segunda")
        expect(materia("MAC 1001")).to_have_value("req")
        expect(materia("CMP 1001")).to_be_hidden()
        expect(extra).to_be_checked()
    p.select_option("#origen-materias", "ambas")
    expect(materia("ESP 1001")).to_be_visible()
    expect(materia("MAC 1001")).to_be_hidden()
    p.select_option("#origen-materias", "todas")
    expect(materia("MAC 1001")).to_have_value("req")
    for codigo in CURSOS:
        materia(codigo).select_option("req")
    expect(p.locator("#cuenta-gen")).to_contain_text("15")
    revisar("materias", ".filtros-materias")
    with p.expect_response("**/generate", timeout=45000) as generacion:
        p.click("#btn-generar")
    assert generacion.value.ok, generacion.value.status
    g = generacion.value.json()
    assert g["segunda_carrera"] == "1MAC" and g["aprobadas_segunda"] == ["MAT 2003"]
    assert g["horarios"]
    for h in g["horarios"]:
        assert h["creditos"] == 15
        assert sorted(m["codigo"] for m in h["materias"]) == sorted(CURSOS)
        assert len(h["nrcs"]) == len(set(h["nrcs"]))
    primera = p.locator(".resultado").first
    expect(primera).to_contain_text("MAC 1001")
    revisar("opciones", ".resultado")
    primera.locator("[data-guardar]").click()
    expect(primera.locator("[data-guardar]")).to_have_text("Guardado")
    p.click('nav a[href="#/horarios"]')
    if not visita:
        expect(p.locator(".lista a").first).to_be_visible()
        p.reload()
    p.locator(".lista a").first.click()
    expect(p.locator("#det")).to_contain_text("MAC 1001")
    expect(p.locator("#det")).to_contain_text("1MAC")
    p.click("#det [data-ampliar-horario]")
    expect(p.locator('.ph-bloque[data-ph-codigo="MAC 1001"]').first).to_be_visible()
    p.click("[data-ph-salir]")
    p.click("#regenerar-doble")
    for codigo in CURSOS:
        expect(materia(codigo)).to_have_value("req")
    expect(extra).to_be_checked()
    p.click("#gen-una")
    expect(materia("MAC 1001")).to_have_count(0)
    expect(materia("CMP 1001")).to_be_visible()
    expect(p.locator(".resultado")).to_have_count(0)
    if visita:
        # Nunca reutilizar aprobadas, avisos ni resultados de un contexto anterior tras un fallo de red.
        p.route("**/visitor/eligibility", lambda ruta: ruta.abort(), times=1)
        p.click("#gen-doble")
        p.select_option("#segunda-carrera", "1MAC")
        expect(p.locator("#reintentar-doble")).to_be_visible()
        expect(p.locator("#btn-generar")).to_be_disabled()
        expect(p.locator("#avisos-doble")).to_be_empty()
        p.click("#reintentar-doble")
        expect(materia("MAC 1001")).to_be_visible()
        expect(extra).not_to_be_checked()
        expect(p.locator("#btn-generar")).to_be_enabled()
    assert not cambios and not errores, (cambios, errores)
    print("OK", "visita" if visita else "cuenta", "dos mallas, filtros, 15 créditos, guardado y regeneración")


def main():
    base_prueba = os.environ.get("USFQ_WEB_URL")
    if base_prueba and urlsplit(base_prueba).hostname not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("Se requiere una base de prueba local")
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if carpeta:
        carpeta.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    try:
        with sync_playwright() as pw:
            motor = pw.webkit if "webkit" in sys.argv else pw.chromium
            navegador = motor.launch(**opciones_navegador())
            for visita in (True, False):
                contexto = navegador.new_context(**opciones_contexto(
                    viewport={"width": 390 if visita else 1280, "height": 850},
                    has_touch=visita, is_mobile=visita, locale="es-EC",
                    reduced_motion="reduce", service_workers="block"))
                if os.environ.get("AXE_CORE_JS"):
                    contexto.add_init_script(path=os.environ["AXE_CORE_JS"])
                p = contexto.new_page()
                p.set_default_timeout(12000)
                recorrido(p, base, carpeta, visita)
                contexto.close()
            navegador.close()
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
