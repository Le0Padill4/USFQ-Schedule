"""E2E de «Mi plan de carrera» (Playwright) con una cuenta sintética y el adaptador de desarrollo.

registro → 1CMP → Mi plan: proyección orientativa → carga de 12 créditos → materia en curso → fijar una
materia en un semestre → guardar escenario → duplicar → abrir → borrar la copia → vista móvil sin desbordes.

    python tests/e2e/test_plan_carrera.py [carpeta_capturas]
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_web_cuentas import arrancar, opciones_contexto, registrar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"


def creditos(page):
    return [int(t.split()[0]) for t in page.locator(".plan-semestre p.small").all_inner_texts()]


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    sufijo = secrets.token_hex(3)
    errores: list[str] = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1280, "height": 900}, locale="es-EC"))
            page = ctx.new_page()
            page.on("pageerror", lambda e: errores.append(str(e)))
            registrar(page, base, f"demo.plan.{sufijo}", "Plan", "clave-sintetica-" + sufijo)
            page.get_by_role("searchbox").fill("1CMP")
            page.locator(".choice").first.click()
            page.get_by_role("button", name="Guardar y continuar").click()
            expect(page.get_by_role("heading", name="Hola, Plan")).to_be_visible()

            page.get_by_role("link", name="Mi plan", exact=True).click()
            expect(page.get_by_role("heading", name="Mi plan de carrera")).to_be_visible()
            expect(page.locator("#plan-aviso")).to_contain_text("orientativa")
            expect(page.locator(".plan-semestre").first).to_be_visible()
            expect(page.get_by_role("heading", name="Prioriza estas materias")).to_be_visible()
            assert page.locator("#plan-carga").input_value(), "la carga por defecto viene de la malla"

            page.locator("#plan-carga").fill("12")
            page.get_by_role("button", name="Recalcular").click()
            expect(page.locator(".plan-stats")).to_contain_text("Semestres proyectados")
            page.wait_for_function("() => [...document.querySelectorAll('.plan-semestre p.small')]"
                                   ".every(p => parseInt(p.textContent) <= 12)")
            assert all(c <= 12 for c in creditos(page)), creditos(page)

            primera = page.locator(".plan-semestre").first.locator("li").first.locator("b").inner_text()
            page.locator("details summary", has_text="Materias que estás cursando").click()
            page.locator(f'input[name="en-curso"][value="{primera}"]').check()
            page.get_by_role("button", name="Recalcular").click()
            expect(page.get_by_role("heading", name="En curso")).to_be_visible()
            expect(page.locator(".plan-materias li.en-curso")).to_contain_text(primera)

            # Fijar en el semestre 3 una materia sin prerrequisitos que hoy está en el 1.
            sel = page.locator(".plan-semestre").first.locator("select.plan-fijar").last
            codigo = sel.get_attribute("data-codigo")
            sel.select_option("3")
            tercero = page.locator(".plan-semestre").nth(2)
            expect(tercero).to_contain_text(codigo)
            expect(tercero.locator("li", has_text=codigo).locator(".tag-black")).to_have_text("Fijada")

            page.locator("#plan-nombre").fill("Ritmo ligero")
            page.get_by_role("button", name="Guardar escenario").click()
            expect(page.locator(".plan-lista")).to_contain_text("Ritmo ligero")
            page.locator("[data-duplicar]").first.click()
            expect(page.locator(".plan-lista li")).to_have_count(2)
            page.screenshot(path=str(CAPTURAS / "plan-carrera-escritorio.png"), full_page=True)

            page.get_by_role("button", name="Restablecer").click()
            page.locator("button.link", has_text="Ritmo ligero").first.click()
            expect(page.locator("#plan-carga")).to_have_value("12")
            expect(page.locator(".plan-materias li.en-curso")).to_contain_text(primera)
            page.locator(".plan-lista li", has_text="(copia)").locator("[data-borrar]").click()
            page.get_by_role("dialog").get_by_role("button", name="Borrar").click()
            expect(page.locator(".plan-lista li")).to_have_count(1)

            page.set_viewport_size({"width": 375, "height": 812})
            page.reload()
            expect(page.locator(".plan-semestre").first).to_be_visible()
            ancho = page.evaluate("document.documentElement.scrollWidth")
            assert ancho <= 375, f"la vista móvil desborda: {ancho}px"
            page.screenshot(path=str(CAPTURAS / "plan-carrera-movil.png"), full_page=False)
            nav.close()
        if errores:
            print("Errores de página:", errores)
            return 1
        print("OK: plan de carrera (proyección, carga, en curso, fijada, escenarios guardados/duplicados, móvil)")
        return 0
    finally:
        if proc is not None:
            proc.terminate()


if __name__ == "__main__":
    sys.exit(main())
