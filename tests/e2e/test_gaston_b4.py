"""E2E del bloque 4 (Playwright): Gastón multicarrera y planificación con sugerencias aceptadas por clic.

Sin sesión: carreras por colegio, materias de un semestre con su fuente (malla digital) y aclaración de
carreras homónimas. Con sesión (cuenta sintética): plan infactible → sugerencias que no se aplican solas →
el usuario elige una → horarios → guardar exige confirmación (se prueba cancelar y aceptar).

    python tests/e2e/test_gaston_b4.py [carpeta_capturas]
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


def preguntar(page, texto, n):
    page.fill("#asis-input", texto)
    page.press("#asis-input", "Enter")
    return esperar_respuesta(page, n)


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    errores: list[str] = []
    sufijo = secrets.token_hex(3)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            page = nav.new_context(**opciones_contexto(viewport={"width": 1366, "height": 900},
                                                       locale="es-EC")).new_page()
            page.on("pageerror", lambda e: errores.append(str(e)))
            page.on("dialog", lambda d: (errores.append("diálogo nativo: " + d.message), d.dismiss()))

            # 1. Sin sesión: carreras y mallas, con procedencia.
            page.goto(base + "/")
            page.click("#asis-boton")
            esperar_respuesta(page, 1)
            r = preguntar(page, "¿Qué carreras tiene el Colegio de Ciencias de la Salud?", 2)
            expect(r).to_contain_text("1MED · Medicina")
            r = preguntar(page, "¿Qué materias tiene 1PSC en primer semestre?", 3)
            expect(r).to_contain_text("1PSC · Psicología Clínica")
            expect(r).to_contain_text("semestre 1")
            expect(r).to_contain_text("extraída automáticamente")
            r.locator(".asis-fuentes summary").click()
            expect(r.locator("a[href^='https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/']")).to_have_count(1)
            r = preguntar(page, "¿y en segundo semestre?", 4)
            expect(r).to_contain_text("semestre 2")
            # Carreras homónimas: Gastón pregunta cuál; el usuario elige con un clic.
            r = preguntar(page, "¿Cuántos créditos tiene la carrera de Arquitectura?", 5)
            expect(r).to_contain_text("Hay varias carreras con ese nombre")
            r.locator(".asis-sug", has_text="1ARQ").click()
            expect(esperar_respuesta(page, 6)).to_contain_text("1ARQ · Arquitectura")
            page.screenshot(path=str(CAPTURAS / "b4-01-gaston-carreras.png"))
            page.click("#asis-cerrar")

            # 2. Con sesión: plan infactible con sugerencias que solo se aplican si el usuario elige.
            registrar(page, base, f"demo.b4.{sufijo}", "Bea", "clave-sintetica-" + sufijo)
            page.click("[data-carrera='1CMP']")
            for c in ("ESL 0001", "ESL 0002", "ESL 0003"):
                page.check(f"input[name=apr][value='{c}']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Bea")).to_be_visible()
            page.click("#asis-boton")
            n = page.locator(".asis-asistente").count()
            esperar_respuesta(page, max(n, 1))
            n = page.locator(".asis-asistente").count()
            r = preguntar(page, "Hazme un horario sin viernes que termine antes de las 12", n + 1)
            expect(r).to_contain_text("No encontré horarios")
            expect(r).to_contain_text("No cambio nada por mi cuenta")
            quitar = r.locator(".asis-sug", has_text="Quitar la hora de salida")
            expect(quitar).to_be_visible()
            page.screenshot(path=str(CAPTURAS / "b4-02-gaston-sugerencias.png"))
            quitar.click()  # el usuario acepta esa sugerencia
            plan = esperar_respuesta(page, n + 2)
            expect(plan).to_contain_text(re.compile(r"Encontré \d opciones sin clases el viernes"))
            expect(plan).to_contain_text("días")
            # Guardar exige confirmación: cancelar no guarda; aceptar sí.
            guardar = plan.locator(".asis-acciones .btn-red").first
            guardar.click()
            expect(page.locator(".modal")).to_contain_text("¿Guardar el horario #1")
            page.click(".modal [data-no]")
            expect(guardar).to_have_text("Guardar #1")
            guardar.click()
            page.click(".modal [data-si]")
            expect(guardar).to_have_text("Guardado")
            page.screenshot(path=str(CAPTURAS / "b4-03-gaston-plan-guardado.png"))
            nav.close()
    finally:
        if proc:
            proc.terminate()
    reales = [e for e in errores if "401" not in e and "Failed to load resource" not in e]
    assert not reales, reales
    print("OK: Gastón multicarrera (colegio, semestre con fuente, seguimiento, homónimas) y plan con sugerencia "
          "aceptada por clic y guardado con confirmación")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
