"""E2E de PWA, modo oscuro e inglés (Playwright, adaptador de desarrollo, cuenta sintética).

- Tema: sistema → claro → oscuro; se recuerda al recargar y respeta prefers-color-scheme en «sistema».
- Inglés: la estructura cambia de idioma y vuelve a español.
- PWA: el service worker se registra; tras usar la app con sesión ninguna respuesta de /api/ queda en
  caché; sin conexión, la página recarga desde la caché y muestra el aviso sin conexión.

    python tests/e2e/test_pwa_tema.py [carpeta_capturas]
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


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    sufijo = secrets.token_hex(3)
    errores: list[str] = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1280, "height": 900}, locale="es-EC",
                                                      color_scheme="dark"))
            page = ctx.new_page()
            page.on("pageerror", lambda e: errores.append(str(e)))
            raiz = page.locator("html")

            # «Sistema» sigue al sistema operativo (aquí, oscuro).
            page.goto(base + "/#/entrar")
            expect(raiz).to_have_attribute("data-tema", "oscuro")
            expect(page.locator("#btn-tema")).to_have_text("Tema: sistema")
            page.click("#btn-tema")
            expect(raiz).to_have_attribute("data-tema", "claro")
            page.click("#btn-tema")
            expect(raiz).to_have_attribute("data-tema", "oscuro")
            fondo = page.evaluate("getComputedStyle(document.documentElement).backgroundColor")
            assert fondo == "rgb(18, 18, 21)", fondo
            page.reload()
            expect(raiz).to_have_attribute("data-tema", "oscuro")
            expect(page.locator("#btn-tema")).to_have_text("Tema: oscuro")

            # Inglés y vuelta a español.
            page.click("#btn-idioma")
            expect(raiz).to_have_attribute("lang", "en")
            expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
            expect(page.locator(".foot")).to_contain_text("Not an official USFQ system")
            page.reload()
            expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
            page.click("#btn-idioma")
            expect(page.get_by_role("heading", name="Inicia sesión")).to_be_visible()

            registrar(page, base, f"demo.pwa.{sufijo}", "Pwa", "clave-sintetica-" + sufijo)
            page.click("[data-carrera='1CMP']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Pwa")).to_be_visible()
            page.screenshot(path=str(CAPTURAS / "modo-oscuro-panel.png"))
            page.click("nav >> text=Malla")
            expect(page.locator(".tile").first).to_be_visible()

            # Service worker activo y sin respuestas de la API en caché.
            page.wait_for_function("navigator.serviceWorker.controller !== null || "
                                   "navigator.serviceWorker.ready.then(() => true)")
            page.evaluate("navigator.serviceWorker.ready")
            page.reload()
            page.wait_for_function("navigator.serviceWorker.controller !== null", timeout=15000)
            expect(page.locator(".tile").first).to_be_visible()  # sigue en «Malla», con sesión
            guardadas = page.evaluate("""async () => {
                const salida = [];
                for (const k of await caches.keys()) {
                    for (const r of await (await caches.open(k)).keys()) salida.push(new URL(r.url).pathname);
                }
                return salida;
            }""")
            assert guardadas, "la caché de recursos públicos está vacía"
            assert not [u for u in guardadas if u.startswith("/api/")], guardadas

            # Sin conexión: la estructura carga desde la caché y avisa.
            ctx.set_offline(True)
            page.reload()
            expect(page.locator("#banda-red")).to_be_visible()
            expect(page.locator(".topbar")).to_be_visible()
            ctx.set_offline(False)
            nav.close()
        if errores:
            reales = [e for e in errores if "Failed to fetch" not in e and "NetworkError" not in e]
            if reales:
                print("Errores de página:", reales)
                return 1
        print("OK: modo oscuro (sistema/claro/oscuro, persistente), inglés, service worker sin /api/ en caché y "
              "arranque sin conexión")
        return 0
    finally:
        if proc is not None:
            proc.terminate()


if __name__ == "__main__":
    sys.exit(main())
