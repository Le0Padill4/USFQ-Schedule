"""E2E del Bloque 3 (Playwright): hora de salida, sugerencias aceptadas por clic, resumen y cancelación.

Usa el adaptador en memoria (scripts/dev/servidor_dev.py) y una cuenta sintética nueva.

    python tests/e2e/test_generador_b3.py [carpeta_capturas]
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
OBLIGATORIAS = ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401")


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
            page.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
            registrar(page, base, f"demo.gen.{sufijo}", "Gen", "clave-sintetica-" + sufijo)
            page.click("[data-carrera='1CMP']")
            for c in ("ESL 0001", "ESL 0002", "ESL 0003"):
                page.check(f"input[name=apr][value='{c}']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Gen")).to_be_visible()

            page.click("nav >> text=Generar")
            for c in OBLIGATORIAS:
                page.select_option(f"select[name='m:{c}']", "req")

            # 1. Hora de salida obligatoria imposible: sin horarios, con sugerencias que NO se aplican solas.
            page.fill("input[name=hora_salida]", "12:00")
            page.click("#btn-generar")
            expect(page.locator("#resultados")).to_contain_text("No hay horarios que cumplan", timeout=60000)
            expect(page.locator(".sugerencias li", has_text="Quitar la hora de salida")).to_be_visible()
            assert page.input_value("input[name=hora_salida]") == "12:00"  # nada cambió sin clic
            page.screenshot(path=str(CAPTURAS / "b3-01-sugerencias.png"), full_page=True)

            # 2. El usuario elige la sugerencia: se aplica al formulario y se vuelve a buscar.
            page.locator(".sugerencias li", has_text="Quitar la hora de salida").locator("button").click()
            expect(page.locator(".resultado").first).to_be_visible(timeout=60000)
            assert page.input_value("input[name=hora_salida]") == ""
            expect(page.locator(".resultado").first).to_contain_text("días de clase")
            expect(page.locator(".resultado").first).to_contain_text("min de huecos")
            page.screenshot(path=str(CAPTURAS / "b3-02-sugerencia-aplicada.png"), full_page=True)

            # 3. Horarios variados: la interfaz dice que no son necesariamente los de mayor puntaje.
            page.check("input[name=diversidad]")
            page.click("#btn-generar")
            expect(page.locator("#resultados")).to_contain_text("No son necesariamente", timeout=60000)
            page.uncheck("input[name=diversidad]")

            # 4. Cancelar: la respuesta se retiene y el usuario cancela; no se muestra nada.
            retenidas = []
            page.route("**/api/v1/schedules/generate", lambda ruta: retenidas.append(ruta))
            page.click("#btn-generar")
            expect(page.locator("#transcurrido")).to_be_visible()
            page.click("#cancelar")
            expect(page.locator("#resultados")).to_contain_text("Búsqueda cancelada")
            expect(page.locator("#btn-generar")).to_be_enabled()
            for ruta in retenidas:  # el navegador ya abortó la petición; se libera la ruta retenida
                try:
                    ruta.abort()
                except Exception:  # noqa: BLE001 - puede estar cerrada
                    pass
            page.unroute("**/api/v1/schedules/generate")
            page.screenshot(path=str(CAPTURAS / "b3-03-cancelada.png"))
            nav.close()
    finally:
        if proc:
            proc.terminate()
    reales = [e for e in errores if "401" not in e and "Failed to load resource" not in e]
    assert not reales, reales
    print("OK: generador B3 (hora de salida, sugerencia aceptada, resumen, diversidad, cancelación)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
