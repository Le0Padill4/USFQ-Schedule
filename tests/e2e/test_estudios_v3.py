"""Playwright. Grafo, auditoría, importación consentida, GPA local y segunda carrera."""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ux_b5 import revisar_a11y  # noqa: E402
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador, registrar  # noqa: E402


def main():
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/playwright")
    destino.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    errores, cambios = [], []
    # El catálogo de CI de scripts/synthetic_e2e_catalog.py contiene dos mallas
    # ficticias. Sus modalidades no permiten confirmar una doble carrera.
    sintetico = os.environ.get("USFQ_E2E_SYNTHETIC_CATALOG") == "1"
    curso, previo = ("MAT 1202", "MAT 1201") if sintetico else ("CMP 2102", "CMP 1101")
    comun = "ECN 1001" if sintetico else "CMP 1101"
    sin_modalidad = "Se requieren dos carreras presenciales"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**opciones_navegador())
            page = browser.new_page(**opciones_contexto(viewport={"width": 1280, "height": 900}, locale="es-EC"))
            page.on("pageerror", lambda e: errores.append(str(e)))
            page.on("request", lambda r: cambios.append(r.post_data_json)
                    if r.method in {"PATCH", "PUT"} and r.url.endswith("/me/passed-courses") else None)
            sufijo = secrets.token_hex(4)
            registrar(page, base, "demo.estudios." + sufijo, "Estudios", "clave-sintetica-" + sufijo)
            page.locator("[data-carrera='1CMP']").click()
            page.locator("input[name=apr][value='ESP 1001']").check()
            page.locator("form#f-apr button[type=submit]").click()
            expect(page.get_by_role("heading", name="Hola, Estudios")).to_be_visible()
            cambios.clear()
            expect(page.locator(".toast")).to_have_count(0, timeout=10000)

            def abrir(tab, selector):
                page.goto(f"{base}/#/plan?ver={tab}")
                expect(page.locator(selector)).to_be_visible()

            def captura(nombre):
                revisar_a11y(page, nombre)
                # No insertar hojas de estilo en la página. El backend real usa style-src 'self'.
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), nombre
                page.screenshot(path=str(destino / f"plan-v3-{nombre}.png"))

            abrir("grafo", "#grafo-materia")
            page.locator("#grafo-materia").select_option(curso)
            expect(page.locator("#grafo")).to_contain_text(previo)
            captura("grafo")
            escala = page.locator("#grafo-escala")
            centro = page.locator("#nodo-actual")
            alto = centro.bounding_box()["height"]
            page.get_by_role("button", name="Acercar mapa").press("Enter")
            expect(escala).to_have_text("120 %")
            assert centro.bounding_box()["height"] > alto
            page.get_by_role("button", name="Alejar mapa").click()
            page.get_by_role("button", name="Alejar mapa").click()
            expect(escala).to_have_text("80 %")
            expect(page.get_by_role("button", name="Alejar mapa")).to_be_disabled()
            page.get_by_role("button", name="Restaurar tamaño").click()
            expect(escala).to_have_text("100 %")
            expect(page.locator("#grafo-materia")).to_have_value(curso)
            page.get_by_role("button", name="Ir a requisitos").press("Enter")
            expect(page.locator(f'#grafo [data-nodo="{previo}"]').first).to_be_focused()
            page.keyboard.press("Enter")
            expect(centro).to_be_focused()
            expect(page.locator("#grafo-materia")).to_have_value(previo)
            page.keyboard.press("ArrowRight")
            expect(page.locator("#grafo [data-lado=dependientes] button").first).to_be_focused()
            page.keyboard.press("ArrowLeft")
            expect(centro).to_be_focused()
            page.get_by_role("button", name="Ir a dependientes").click()
            page.keyboard.press("End")
            expect(page.locator("#grafo [data-lado=dependientes] button").last).to_be_focused()
            page.keyboard.press("Home")
            expect(page.locator("#grafo [data-lado=dependientes] button").first).to_be_focused()
            assert not cambios
            abrir("historial", "#archivo-historial")
            archivo = page.locator("#archivo-historial")
            for invalido in (b"codigo\n=1+1", b"codigo,nota\nCMP 1101,A", b"a" * 65537):
                archivo.set_input_files({"name": "mal.csv", "mimeType": "text/csv", "buffer": invalido})
                expect(page.locator("#resultado-historial")).not_to_be_empty()
                expect(page.locator("[data-fila]")).to_have_count(0)
                assert not cambios
            archivo.set_input_files({"name": "sintetico.csv", "mimeType": "text/csv",
                                     "buffer": f"codigo\n{comun}\n{comun}\nZZZ 5000".encode()})
            filas = page.locator("[data-fila]")
            expect(filas).to_have_count(3)
            filas.last.select_option("MAT 1201")
            captura("historial")
            page.locator("#agregar-historial").click()
            page.get_by_role("dialog").get_by_role("button", name="Cancelar").click()
            assert cambios == []
            page.locator("#agregar-historial").click()
            page.get_by_role("dialog").get_by_role("button", name="Agregar", exact=True).click()
            expect(page.locator("#resultado-historial")).to_contain_text("2")
            assert cambios == [{"carrera": "1CMP", "aprobadas": [comun, "MAT 1201"]}]
            abrir("auditoria", "#auditoria")
            expect(page.locator("#auditoria")).to_contain_text("Colegio General")
            expect(page.locator("#auditoria")).to_contain_text("ESP 1001")
            captura("auditoria")
            abrir("gpa", "#gpa-form")
            requests = []
            page.on("request", lambda r: requests.append(r.method) if r.method != "GET" else None)
            actual = page.locator('[data-periodo="actual"]').first
            actual.locator("input").fill("3")
            actual.locator("select").select_option("A")
            futuro = page.locator('[data-periodo="futuro"]').first
            futuro.locator("input").fill("3")
            futuro.locator("select").select_option("C")
            expect(page.locator("#resumen-gpa")).to_contain_text("3,00")
            page.locator("#meta-gpa").fill("3.5")
            expect(page.locator("#meta-resultado")).to_contain_text("3,00")
            captura("gpa")
            page.locator("#limpiar-notas").click()
            expect(actual.locator("input")).to_have_value("")
            assert not requests
            abrir("carreras", "#otra-carrera")
            page.locator("#otra-carrera").select_option("1MAC")
            expect(page.locator("#simulacion")).to_contain_text(comun)
            captura("cambio")
            page.locator("#tipo-estudio").select_option("doble")
            expect(page.locator("#simulacion")).to_contain_text(sin_modalidad if sintetico else "PASEM")
            page.locator("#tipo-estudio").select_option("emprendimiento")
            expect(page.locator("#simulacion")).to_contain_text("FIN 3084")
            page.locator("#tipo-estudio").select_option("computacion")
            referencia = "No hay una malla de referencia disponible" if sintetico else "18 créditos"
            expect(page.locator("#simulacion")).to_contain_text(referencia)
            captura("minor")
            abrir("carreras&tipo=emprendimiento", "#cade")
            page.locator("#cade").select_option("cade")
            expect(page.locator("#simulacion")).to_contain_text("FIN 2001")
            for ancho, modo in ((768, "light"), (375, "dark"), (320, "light")):
                page.set_viewport_size({"width": ancho, "height": 850})
                page.emulate_media(color_scheme=modo)
                for tab, sel in (("grafo", "#grafo-materia"), ("historial", "#archivo-historial"),
                                 ("auditoria", "#auditoria"), ("gpa", "#gpa-form"), ("carreras", "#otra-carrera")):
                    abrir(tab, sel)
                    if tab == "grafo":
                        for _ in range(3):
                            page.get_by_role("button", name="Acercar mapa").click()
                        expect(page.locator("#grafo-escala")).to_have_text("160 %")
                        expect(page.get_by_role("button", name="Acercar mapa")).to_be_disabled()
                        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                        page.get_by_role("button", name="Restaurar tamaño").click()
                    if tab == "carreras":
                        page.locator(sel).select_option("1MAC" if sintetico else "1MED")
                        expect(page.locator("#simulacion")).to_contain_text("1MAC" if sintetico else "Medicina")
                        page.locator("#tipo-estudio").select_option("doble")
                        aviso = sin_modalidad if sintetico else "excluye Medicina"
                        expect(page.locator("#simulacion")).to_contain_text(aviso)
                    captura(f"{tab}-{ancho}")
            assert not errores, errores
            browser.close()
    finally:
        if proc is not None:
            proc.terminate()
    print("OK estudios v3 · grafo, historial, auditoría, GPA y escenarios en cuatro anchos")


if __name__ == "__main__":
    main()
