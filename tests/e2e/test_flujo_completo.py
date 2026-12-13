"""E2E del flujo completo del producto (Playwright), con una cuenta sintética y el adaptador de desarrollo:

visitante pregunta a Gastón → registro → onboarding (búsqueda de carrera, ficha de malla, aprobadas) → panel →
malla → clases y NRC (componente vinculado) → oferta y docentes → generar y guardar → mis horarios (.ics) →
Gastón con sesión (cruces del horario guardado, plan con hora de salida, guardar con confirmación) →
recarga con sesión → cerrar sesión (la conversación se borra).

    python tests/e2e/test_flujo_completo.py [carpeta_capturas]

Corre contra el adaptador de desarrollo (catálogo del repositorio, docentes seudonimizados). El backend real
(FastAPI + PostgreSQL) se prueba con test_web_cuentas.py y test_asistente.py en u4-e2e-real.yml.
"""
from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_asistente import esperar_respuesta  # noqa: E402
from test_web_cuentas import arrancar, opciones_contexto, registrar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"


def preguntar(page, texto):
    n = page.locator(".asis-asistente").count()
    page.fill("#asis-input", texto)
    page.press("#asis-input", "Enter")
    return esperar_respuesta(page, n + 1)


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    errores: list[str] = []
    sufijo = secrets.token_hex(3)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1366, "height": 900}, locale="es-EC"),
                                  accept_downloads=True)
            page = ctx.new_page()
            page.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errores.append(str(e)))
            page.on("dialog", lambda d: (errores.append("diálogo nativo: " + d.message), d.dismiss()))

            # 1. Visitante: Gastón responde lo público sin sesión.
            page.goto(base + "/")
            expect(page.get_by_role("heading", name="Inicia sesión")).to_be_visible()
            page.click("#asis-boton")
            esperar_respuesta(page, 1)
            r = preguntar(page, "¿Qué carreras tiene el Colegio de Ciencias de la Salud?")
            expect(r).to_contain_text("1MED · Medicina")
            page.click("#asis-cerrar")

            # 2. Registro y onboarding con búsqueda de carrera.
            registrar(page, base, f"demo.flujo.{sufijo}", "Flor", "clave-sintetica-" + sufijo)
            page.fill("#buscar-carrera", "ciencias de la computacion")
            page.click("[data-carrera='1CMP']")
            expect(page.locator(".ficha-malla")).to_contain_text("Verificada a mano")
            for c in ("ESL 0001", "ESL 0002", "ESL 0003"):
                page.check(f"input[name=apr][value='{c}']")
            expect(page.locator("#resumen-apr")).to_contain_text("3 materias marcadas")
            page.click("form#f-apr button[type=submit]")

            # 3. Panel y malla.
            expect(page.get_by_role("heading", name="Hola, Flor")).to_be_visible()
            expect(page.locator(".avance [role=progressbar]").first).to_be_visible()
            page.click("nav >> text=Malla")
            expect(page.locator(".tile[data-c='ESL 0004']")).to_have_class(re.compile("habilitada"))

            # 4. Clases y NRC: la teoría trae su componente vinculado.
            page.click("nav >> text=Clases y NRC")
            page.fill("#buscar", "MAT 1201")
            page.locator("button[data-elegir]").first.click()
            expect(page.locator("#panel-sel")).to_contain_text("+")

            # 5. Oferta y docentes.
            page.click("nav >> text=Oferta y docentes")
            page.fill("#q-oferta", "MAT 1401")
            docente = page.locator("#res-oferta [data-docente]").first
            nombre = docente.inner_text()
            docente.click()
            expect(page.locator("#t-docente")).to_have_text(nombre)

            # 6. Generar sin viernes y guardar.
            page.click("nav >> text=Generar")
            for c in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
                page.select_option(f"select[name='m:{c}']", "req")
            page.check("input[name=bloq][value='4']")
            page.click("#btn-generar")
            expect(page.locator(".resultado").first).to_be_visible(timeout=60000)
            page.locator("[data-guardar='1']").click()
            expect(page.locator("[data-guardar='1']")).to_have_text("Guardado")

            # 7. Mis horarios: válido y exportable a .ics.
            page.click("nav >> text=Mis horarios")
            page.locator(".lista a").first.click()
            expect(page.locator("#det")).to_contain_text("sigue siendo válido")
            page.click(".exportar summary")
            page.fill("#f-ics [name=desde]", "2027-01-11")  # fechas de prueba escritas por el usuario
            page.fill("#f-ics [name=hasta]", "2027-05-07")
            with page.expect_download() as info:
                page.click("#f-ics button")
            contenido = Path(info.value.path()).read_bytes().decode("utf-8")
            assert contenido.startswith("BEGIN:VCALENDAR") and "BYDAY=FR" not in contenido, "sin viernes"

            # 8. Gastón con sesión: revisa el horario guardado y planifica con hora de salida.
            page.click("#asis-boton")
            esperar_respuesta(page, page.locator(".asis-asistente").count() or 1)
            r = preguntar(page, "¿Tengo cruces?")
            expect(r).to_contain_text("no tiene cruces de horario")
            r = preguntar(page, "Hazme un horario sin viernes que termine antes de las 18")
            plan = re.compile(r"Encontré \d opciones sin clases el viernes, terminando antes de las 18:00")
            expect(r).to_contain_text(plan)
            guardar = r.locator(".asis-acciones .btn-red").first
            guardar.click()
            expect(page.locator(".modal")).to_contain_text("¿Guardar el horario #1")
            page.click(".modal [data-si]")
            expect(guardar).to_have_text("Guardado")
            page.screenshot(path=str(CAPTURAS / "flujo-gaston-con-sesion.png"))
            page.click("#asis-cerrar")
            page.click("nav >> text=Mis horarios")
            expect(page.locator(".lista li")).to_have_count(2)

            # 9. Recarga con sesión y cierre de sesión (la conversación con Gastón se borra).
            page.reload()
            expect(page.locator(".lista li")).to_have_count(2)
            page.click("#btn-salir")
            expect(page.get_by_role("heading", name="Inicia sesión")).to_be_visible()
            page.click("#asis-boton")
            expect(page.locator(".asis-asistente", has_text="no tiene cruces")).to_have_count(0)
            nav.close()
    finally:
        if proc:
            proc.terminate()
    reales = [e for e in errores if "Failed to load resource" not in e]
    assert not reales, reales
    print("OK: flujo completo visitante → registro → onboarding → panel → malla → clases → oferta → generar → "
          "guardar → .ics → Gastón con sesión → recarga → salir")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
