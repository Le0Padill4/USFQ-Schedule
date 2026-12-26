"""Malla, cobertura histórica y consulta voluntaria de cohorte sin modificar progreso."""
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ux_b5 import revisar_a11y, sin_desborde  # noqa: E402
from test_web_cuentas import arrancar, opciones_contexto, registrar  # noqa: E402


def main():
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if destino:
        destino.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            page = nav.new_page(**opciones_contexto(viewport={"width": 390, "height": 860}, locale="es-EC"))
            errores = []
            page.on("pageerror", lambda e: errores.append(str(e)))
            sufijo = secrets.token_hex(3)
            registrar(page, base, "sintetica." + sufijo, "Prueba", "sintetica-" + sufijo)
            page.click("[data-carrera='1ADM']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Prueba")).to_be_visible()
            page.click("nav >> text=Malla")
            bloque = page.locator("[data-cobertura]")
            expect(bloque).to_contain_text("históricos")
            bloque.locator("summary").first.click()
            expect(bloque).to_contain_text("ADM 3001E")
            bloque.get_by_label("Año de ingreso").fill("2026")
            bloque.get_by_role("button", name="Consultar versión").click()
            expect(bloque.locator("[data-resultado-cohorte]")).to_contain_text("sin confirmar")
            bloque.get_by_role("button", name="Comparar carreras").click()
            bloque.get_by_label("Otra carrera").select_option("1CMP")
            expect(bloque.locator("[data-resultado-cobertura]")).to_contain_text("45 de 46")
            expect(page.locator("#toasts .toast")).to_have_count(0)
            for ancho in (390, 768, 1366):
                page.set_viewport_size({"width": ancho, "height": 900})
                sin_desborde(page, "Cobertura")
                revisar_a11y(page, "Cobertura")
                if destino:
                    page.screenshot(path=str(destino / f"cobertura-{ancho}.png"))
            assert not errores, errores
            nav.close()
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=5)
    print("Cobertura y cohorte verificadas en 390, 768 y 1366 px.")


if __name__ == "__main__":
    main()
