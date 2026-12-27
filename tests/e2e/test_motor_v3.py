"""Playwright con usuario sintético. Un reemplazo debe conservar las materias y retirar el NRC."""
from __future__ import annotations

import json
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
            errores = []
            page.on("pageerror", lambda e: errores.append(str(e)))
            sufijo = secrets.token_hex(3)
            registrar(page, base, f"demo.motor.{sufijo}", "Demo", "clave-sintetica-" + sufijo)
            page.click("[data-carrera='1CMP']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Demo")).to_be_visible()
            page.click('nav a[href="#/generar"]')
            for c in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
                page.select_option(f"select[name='m:{c}']", "req")
            page.click("#ir-ajustes")
            page.click("#agregar-franja")
            page.select_option("[data-tipo]", "Transporte")
            page.select_option("[data-dia]", "6")
            page.fill("[data-inicio]", "08:00")
            page.fill("[data-fin]", "07:00")
            page.click("#btn-generar")
            assert not page.locator("[data-fin]").evaluate("e => e.validity.valid")
            page.fill("[data-fin]", "09:00")
            with page.expect_request("**/schedules/generate") as req:
                page.click("#btn-generar")
            cuerpo = req.value.post_data_json
            assert cuerpo["franjas_bloqueadas"] == [{"dia": 6, "inicio": "08:00", "fin": "09:00"}]
            assert "Transporte" not in req.value.post_data
            expect(page.locator(".resultado").first).to_contain_text("Principal", timeout=20000)
            expect(page.locator(".resultado").nth(1)).to_contain_text("Respaldo")
            page.click("#comparar-generados")
            expect(page.locator("#comparacion-generados h2")).to_have_text("Comparación")
            page.click("#comparar-generados")
            # La teoría MAT 1201 tiene múltiples pares válidos en la oferta sintética.
            page.locator(".resultado").first.locator("[data-detalle-gen]").click()
            cambio = page.locator(".resultado").first.locator("tr", has_text="MAT 1201").locator("[data-sustituir]")
            nrc = cambio.get_attribute("data-sustituir")
            cambio.click()
            expect(page.locator("[name=excluidos]")).to_have_value(nrc)
            with page.expect_response("**/schedules/generate") as resp:
                page.click("#btn-generar")
            r = resp.value.json()
            assert r["excluidos"] == [nrc] and r["horarios"]
            assert all(nrc not in h["nrcs"] for h in r["horarios"])
            for h in r["horarios"]:
                mat = next(m for m in h["materias"] if m["codigo"] == "MAT 1201")
                teoria, ejercicio = mat["secciones"]
                assert set(teoria["vinculos"]) & set(ejercicio["vinculos"])
            expect(page.locator("#resultados")).to_contain_text("Simulación sin")
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            page.locator(".resultado").first.locator("[data-detalle-gen]").click()
            expect(page.locator(".resultado table").first).to_be_visible()
            assert page.locator(".resultado table").first.evaluate("t => t.scrollWidth <= t.clientWidth")
            if salida:
                expect(page.locator(".toast")).to_have_count(0, timeout=10000)
                page.click("#gaston-ocultar")
                salida.mkdir(exist_ok=True, parents=True)
                page.locator(".resultado").first.screenshot(path=str(salida / "motor-v3-movil.png"))
                for ancho in (820, 1440):
                    page.set_viewport_size({"width": ancho, "height": 950})
                    page.locator(".resultado").first.screenshot(path=str(salida / f"motor-v3-{ancho}.png"))
            page.click('nav a[href="#/perfil"]')
            page.get_by_text("Progreso para MCP local").click()
            page.click("#exportar-progreso-mcp")
            expect(page.locator(".modal")).to_contain_text("progreso")
            with page.expect_download() as evento:
                page.click(".modal [data-si]")
            descarga = evento.value
            datos = json.loads(descarga.path().read_text("utf-8"))
            assert set(datos) == {"carrera", "version", "aprobadas", "ingles_exonerado", "exoneracion_posgrado",
                                  "autorizar_mcp"}
            assert datos["carrera"] == "1CMP" and datos["autorizar_mcp"] is True
            descarga.delete()
            # La pregunta GPA no envía las notas o el mensaje al servidor.
            peticiones = []
            page.on("request", lambda r: peticiones.append(r.url) if "/assistant/messages" in r.url else None)
            if salida:
                page.click("#gaston-mostrar")
            page.click("#asis-boton")
            page.fill("#asis-input", "¿Cuál es mi GPA?")
            page.press("#asis-input", "Enter")
            expect(page.locator(".asis-asistente").last).to_contain_text("GPA")
            assert not peticiones
            page.set_viewport_size({"width": 1440, "height": 950})
            page.get_by_role("button", name="Simular GPA").click()
            expect(page.locator("#gpa-form")).to_be_visible()
            actual = page.locator('[data-periodo="actual"]').first
            actual.locator("input").fill("3")
            actual.locator("select").select_option("A")
            futuro = page.locator('[data-periodo="futuro"]').first
            futuro.locator("input").fill("3")
            futuro.locator("select").select_option("C")
            page.fill("#asis-input", "¿Cuál es mi GPA?")
            page.press("#asis-input", "Enter")
            expect(page.locator(".asis-asistente").last).to_contain_text("Proyectado 3,00")
            if salida:
                page.screenshot(path=str(salida / 'gpa-integracion.png'))
            page.click("#limpiar-notas")
            expect(page.locator(".asis-asistente", has_text="Proyectado 3,00")).to_have_count(0)
            assert not peticiones
            page.fill("#asis-input", "Quiero una doble carrera con 1MAC")
            page.press("#asis-input", "Enter")
            expect(page.locator(".asis-asistente").last).to_contain_text("confirmación oficial")
            assert len(peticiones) == 1
            assert not errores, errores
            nav.close()
            print("OK · Generación, privacidad de bloques, comparación y sustitución")
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
