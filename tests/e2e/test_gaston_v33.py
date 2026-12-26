"""Gastón y sus acciones desde una cuenta ficticia, con API local."""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador, registrar


def main():
    salida = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    base, proc = arrancar()
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(**opciones_navegador())
            page = nav.new_context(**opciones_contexto(viewport={"width": 390, "height": 844},
                                                       reduced_motion="reduce")).new_page()
            page.set_default_timeout(10000)
            errores = []
            page.on("pageerror", lambda e: errores.append(str(e)))
            sufijo = secrets.token_hex(3)
            registrar(page, base, f"demo.gaston.{sufijo}", "Demo", "clave-sintetica-" + sufijo)
            page.click("[data-carrera='1CMP']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Demo")).to_be_visible()
            page.click("#asis-boton")
            respuesta = page.locator(".asis-asistente").last

            def preguntar(texto):
                with page.expect_response("**/assistant/messages") as consulta:
                    page.fill("#asis-input", texto)
                    page.press("#asis-input", "Enter")
                assert consulta.value.ok
                expect(page.locator("#asis-enviar")).to_be_enabled()

            preguntar("Si repruebo Cálculo II, ¿cuánto se retrasa mi graduación?")
            with page.expect_response("**/assistant/messages"):
                respuesta.get_by_role("button", name="MAT 1202").click()
            expect(respuesta.locator(".asis-ruta")).to_have_count(2)
            respuesta.locator(".asis-ruta summary").last.click()
            expect(respuesta.locator(".asis-ruta").last).to_contain_text("Sin aprobar")
            preguntar("¿Y si la retiro?")
            expect(respuesta).to_contain_text("Retiro")
            preguntar("Organízame los próximos cinco semestres")
            expect(respuesta.locator(".asis-ruta")).to_have_count(1)
            respuesta.locator(".asis-ruta summary").click()
            expect(respuesta.locator(".asis-ruta li")).to_have_count(5)
            assert page.locator("#asis-msgs").evaluate("e => e.scrollWidth <= e.clientWidth")
            if salida:
                salida.mkdir(exist_ok=True, parents=True)
                expect(page.locator(".toast")).to_have_count(0, timeout=10000)
                respuesta.locator(".asis-ruta").scroll_into_view_if_needed()
                page.screenshot(path=str(salida / "gaston-ruta-movil.png"))
            preguntar("Quiero trabajar por las tardes y mantener 15 créditos")
            expect(respuesta).to_contain_text("15 créditos")
            expect(respuesta).to_contain_text("12:00")
            preguntar("¿Qué materias debería priorizar para desbloquear más asignaturas?")
            expect(respuesta).to_contain_text("habilitarían")
            preguntar("¿Qué pasa si cambio de Computación a Inteligencia Artificial?")
            expect(respuesta).to_contain_text("publicadas")
            preguntar("¿Qué pasa si cambio de Computación a 1MAC?")
            respuesta.get_by_role("button", name="Comparar con 1MAC").click()
            expect(page.locator("#otra-carrera")).to_have_value("1MAC")
            expect(page.locator("#tipo-estudio")).to_have_value("cambio")
            expect(page.locator("#simulacion")).to_contain_text("créditos")
            assert not errores, errores
            nav.close()
            print("OK · Gastón, simulación, comparación, disponibilidad laboral y cambio de carrera")
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
