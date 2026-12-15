"""E2E de Gastón, el asistente académico (Playwright + Chromium).

Por defecto usa el adaptador en memoria. Con ``USFQ_WEB_URL`` (y ``USFQ_WEB_INSECURE=1`` si el
certificado es de prueba) se ejecuta contra la web servida con el backend real de I2; ver
docs/aceptacion_backend_real.md.

    python tests/e2e/test_asistente.py [carpeta_capturas]
"""
from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_web_cuentas import RAIZ, arrancar, opciones_contexto, opciones_navegador, registrar, vigilar_api  # noqa: E402

CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"


def esperar_respuesta(page, n):
    """Espera a que haya n burbujas del asistente terminadas (sin indicador de procesamiento)."""
    expect(page.locator(".asis-asistente")).to_have_count(n, timeout=30000)
    expect(page.locator(".asis-pensando")).to_have_count(0, timeout=30000)
    expect(page.locator("#asis-enviar")).to_be_enabled(timeout=30000)
    expect(page.locator("#asis")).to_have_attribute("data-estado", "reposo", timeout=30000)
    return page.locator(".asis-asistente").nth(n - 1)


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    errores: list[str] = []
    fallos_api: list[str] = []
    sufijo = secrets.token_hex(3)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(**opciones_navegador())
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1366, "height": 900}, locale="es-EC"))
            page = ctx.new_page()
            vigilar_api(page, fallos_api)
            page.on("pageerror", lambda e: errores.append(str(e)))
            page.on("dialog", lambda d: (errores.append("diálogo nativo: " + d.message), d.dismiss()))

            # Sin sesión: el asistente está disponible con preguntas frecuentes.
            page.goto(base + "/")
            boton = page.locator("#asis-boton")
            expect(boton).to_be_visible()
            expect(boton.locator("img")).to_have_attribute("src", re.compile(r"gaston-reposo"))
            boton.click()
            expect(page.locator("#asis-panel")).to_be_visible()
            primera = esperar_respuesta(page, 1)
            expect(primera).to_contain_text("Soy Gastón, tu compañero académico")
            page.click("#asis-faq summary")
            expect(page.locator("#asis-chips .chip")).to_have_count(22)
            page.locator("#asis-chips .chip", has_text="¿Cómo funciona un NRC?").click()
            # Durante la respuesta el avatar reproduce la animación original; al terminar vuelve al reposo.
            avatar = page.locator(".asis-avatar img")
            expect(avatar).to_have_attribute("src", re.compile(r"gaston-habla\.webp"), timeout=5000)
            r = esperar_respuesta(page, 2)
            expect(r).to_contain_text("identifica una sección")
            expect(avatar).to_have_attribute("src", re.compile(r"gaston-reposo"))
            expect(r.locator(".asis-fuentes a").first).to_have_attribute("href", re.compile(r"^https://(www|catalogodecursos)\.usfq\.edu\.ec/"))
            page.screenshot(path=str(CAPTURAS / "11-asistente-faq.png"))

            # Entrada maliciosa: se muestra como texto, sin crear elementos.
            page.fill("#asis-input", "<img src=x onerror=alert(1)><script>alert(2)</script>")
            page.press("#asis-input", "Enter")
            esperar_respuesta(page, 3)
            assert page.locator(".asis-msgs img, .asis-msgs script").count() == 0
            expect(page.locator(".asis-usuario").last).to_contain_text("<img src=x")

            # Teclado: Escape cierra y devuelve el foco al botón; Enter lo abre de nuevo.
            page.keyboard.press("Escape")
            expect(page.locator("#asis-panel")).to_be_hidden()
            expect(boton).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.locator("#asis-panel")).to_be_visible()
            expect(page.locator("#asis-input")).to_be_focused()
            # bienvenida + 2 preguntas y 2 respuestas: el historial se conserva
            expect(page.locator(".asis-msg")).to_have_count(5)
            page.click("#asis-min")
            expect(page.locator("#asis")).to_have_class(re.compile("minimizado"))

            # Con cuenta: respuestas personalizadas desde el perfil.
            registrar(page, base, f"demo.asis.{sufijo}", "Asis", "clave-sintetica-" + sufijo)
            page.click("[data-carrera='1CMP']")
            for c in ("ESL 0001", "ESL 0002", "ESL 0003"):
                page.check(f"input[name=apr][value='{c}']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Asis")).to_be_visible()
            page.click("#asis-boton")
            n = page.locator(".asis-asistente").count()
            page.fill("#asis-input", "Hola Gastón")
            page.press("#asis-input", "Enter")
            expect(esperar_respuesta(page, n + 1)).to_contain_text("Asis")
            n += 1
            # Contexto ligero: la segunda pregunta se refiere a la materia de la primera.
            # (MAT 1201 tiene NRC tanto en la oferta del repositorio como en el catálogo sintético del CI real)
            page.fill("#asis-input", "MAT 1201")
            page.press("#asis-input", "Enter")
            expect(esperar_respuesta(page, n + 1)).to_contain_text("MAT 1201")
            page.fill("#asis-input", "¿Y qué profesores la dan?")
            page.press("#asis-input", "Enter")
            expect(esperar_respuesta(page, n + 2)).to_contain_text("Docentes de MAT 1201")
            n += 2
            page.fill("#asis-input", "¿Qué inglés puedo tomar?")
            page.press("#asis-input", "Enter")
            r = esperar_respuesta(page, n + 1)
            expect(r).to_contain_text("Puedes tomar Inglés Nivel 4")
            expect(r).to_contain_text("Inglés Nivel 5 permanece bloqueado")
            page.fill("#asis-input", "¿Por qué no puedo tomar MAT 1202?")
            page.press("#asis-input", "Enter")
            expect(esperar_respuesta(page, n + 2)).to_contain_text("Debe aprobar MAT 1201")
            page.fill("#asis-input", "¿Qué ejercicios puedo tomar con el NRC 4348?")
            page.press("#asis-input", "Enter")
            expect(esperar_respuesta(page, n + 3)).to_contain_text("Ejercicios NRC 4355")
            page.fill("#asis-input", "Quiero un horario sin clases los viernes")
            page.press("#asis-input", "Enter")
            r = esperar_respuesta(page, n + 4)
            expect(r).to_contain_text("sin clases el viernes")
            horario = r
            page.screenshot(path=str(CAPTURAS / "12-asistente-personalizado.png"))
            page.fill("#asis-input", "¡Gracias, Gastón!")
            page.press("#asis-input", "Enter")
            gracias = esperar_respuesta(page, n + 5)
            expect(gracias).not_to_contain_text("No tengo")
            # Guardar exige confirmación explícita.
            horario.locator(".asis-acciones .btn-red").first.click()
            expect(page.locator(".modal")).to_contain_text("¿Guardar el horario #1")
            page.click(".modal [data-si]")
            expect(horario.locator(".asis-acciones .btn-red").first).to_have_text("Guardado")
            page.click("#asis-cerrar")
            page.click("nav >> text=Mis horarios")
            expect(page.locator(".lista")).to_contain_text("Asistente #1")

            # Backend no disponible: mensaje de error controlado.
            page.route("**/api/v1/assistant/messages", lambda ruta: ruta.abort())
            page.click("#asis-boton")
            m = page.locator(".asis-asistente").count()
            page.fill("#asis-input", "hola")
            page.press("#asis-input", "Enter")
            expect(esperar_respuesta(page, m + 1)).to_contain_text("backend no disponible")
            page.unroute("**/api/v1/assistant/messages")

            # Cerrar sesión borra la conversación.
            page.click("#asis-cerrar")
            page.click("#btn-salir")
            page.click("#asis-boton")
            expect(page.locator(".asis-asistente")).to_have_count(1, timeout=10000)

            # Movimiento reducido: nunca se usa el GIF.
            red = nav.new_context(**opciones_contexto(viewport={"width": 1366, "height": 900}, reduced_motion="reduce"))
            pr = red.new_page()
            pr.goto(base + "/")
            pr.click("#asis-boton")
            pr.locator("#asis-sugerencias .asis-sug").first.click()
            expect(pr.locator(".asis-asistente")).to_have_count(2, timeout=30000)
            assert "habla" not in pr.locator(".asis-avatar img").get_attribute("src")
            animadas = pr.evaluate("performance.getEntriesByType('resource')"
                                   ".filter(e => /habla|\\.gif$/.test(e.name)).length")
            assert animadas == 0, animadas

            # Vista móvil: panel a pantalla completa, botón oculto mientras está abierto.
            mov = nav.new_context(**opciones_contexto(viewport={"width": 390, "height": 844}, is_mobile=True,
                                                      has_touch=True))
            pm = mov.new_page()
            pm.goto(base + "/")
            pm.click("#asis-boton")
            esperar_respuesta(pm, 1)
            caja = pm.locator("#asis-panel").bounding_box()
            assert caja["width"] >= 389, caja
            expect(pm.locator("#asis-boton")).to_be_hidden()
            pm.screenshot(path=str(CAPTURAS / "13-asistente-movil.png"))
            pm.click("#asis-cerrar")
            expect(pm.locator("#asis-boton")).to_be_visible()
            nav.close()
    finally:
        if proc:
            proc.terminate()
        if fallos_api:
            print("respuestas 404/5xx de la API:", sorted(set(fallos_api)))
    reales = [e for e in errores if "Failed to load resource" not in e]
    print("errores:", reales)
    assert not reales, reales
    print("OK: apertura/cierre, animación, FAQ, saludo con nickname, contexto, agradecimiento, fuentes, maliciosa, "
          "teclado, personalizado, guardar con confirmación, backend caído, cierre de sesión, "
          "movimiento reducido y móvil")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
