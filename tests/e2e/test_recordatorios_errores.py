"""E2E de recordatorios y reportes de error con consentimiento (Playwright, adaptador de desarrollo).

- Recordatorio opcional: el .ics sin elegir nada no trae VALARM; con «15 minutos antes» cada clase lleva su
  VALARM. Lo muestra el calendario del estudiante; no hay notificaciones del servidor ni vigilancia de cupos.
- Error de la página: aparece un aviso, no se envía nada solo; al elegir «Revisar reporte» el texto llega
  precargado (sin correos ni números largos) y solo se envía al pulsar «Enviar reporte».

    python tests/e2e/test_recordatorios_errores.py [carpeta_capturas]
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


def descargar_ics(page, aviso: str | None) -> str:
    formulario = page.locator("#f-ics")
    formulario.locator("[name=desde]").fill("2027-01-11")
    formulario.locator("[name=hasta]").fill("2027-05-07")
    if aviso is not None:
        formulario.locator("[name=aviso]").select_option(aviso)
    with page.expect_download() as info:
        formulario.locator("button").click()
    return Path(info.value.path()).read_bytes().decode("utf-8")


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    sufijo = secrets.token_hex(3)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1280, "height": 900}, locale="es-EC"),
                                  accept_downloads=True)
            page = ctx.new_page()
            envios: list[str] = []
            page.on("request", lambda r: envios.append(r.url) if r.method == "POST" and "/me/reports" in r.url
                    else None)
            registrar(page, base, f"demo.aviso.{sufijo}", "Aviso", "clave-sintetica-" + sufijo)
            page.click("[data-carrera='1CMP']")
            for c in ("ESL 0001", "ESL 0002", "ESL 0003"):
                page.check(f"input[name=apr][value='{c}']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Aviso")).to_be_visible()

            page.click("nav >> text=Generar")
            for c in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
                page.select_option(f"select[name='m:{c}']", "req")
            page.click("#btn-generar")
            expect(page.locator(".resultado").first).to_be_visible(timeout=60000)
            page.locator("[data-guardar='1']").click()
            expect(page.locator("[data-guardar='1']")).to_have_text("Guardado")
            page.click("nav >> text=Mis horarios")
            page.locator(".lista a").first.click()
            expect(page.locator("#det #borrar")).to_be_visible()
            page.click(".exportar summary")

            # 1. Recordatorio: apagado por defecto, opcional al elegirlo.
            expect(page.locator("#f-ics [name=aviso]")).to_have_value("0")
            sin = descargar_ics(page, None)
            assert "BEGIN:VALARM" not in sin
            con = descargar_ics(page, "15")
            eventos, alarmas = con.count("BEGIN:VEVENT"), con.count("BEGIN:VALARM")
            assert eventos and eventos == alarmas, (eventos, alarmas)
            assert con.count("TRIGGER:-PT15M") == eventos
            assert "notificaciones" in page.locator(".exportar").inner_text()

            # 2. Error de la página: se ofrece, no se envía solo.
            page.evaluate("""setTimeout(() => {
                throw new Error('fallo sintético persona.sintetica@example.com 1712345678');
            })""")
            aviso = page.locator(".aviso-error")
            expect(aviso).to_be_visible()
            expect(aviso).to_contain_text("Nada se envía sin tu confirmación")
            page.screenshot(path=str(CAPTURAS / "reporte-error-aviso.png"))
            aviso.get_by_role("button", name="Revisar reporte").click()
            expect(page.get_by_role("heading", name="Reportar un problema")).to_be_visible()
            texto = page.locator("textarea[name=mensaje]").input_value()
            assert "fallo sintético" in texto and "/horarios" in texto, texto
            assert "example.com" not in texto and "1712345678" not in texto, texto  # se limpian antes de mostrarse
            expect(page.locator("select[name=tipo]")).to_have_value("otro")
            assert not envios, "nada se envía sin pulsar «Enviar reporte»"
            assert "fallo" not in page.url and "error" not in page.url.split("#")[-1]
            page.locator("textarea[name=mensaje]").fill(texto + "estaba exportando el calendario")
            page.get_by_role("button", name="Enviar reporte").click()
            expect(page.locator("#mis-reportes")).to_contain_text("estaba exportando el calendario")
            assert len(envios) == 1, envios

            # Un segundo error en la misma carga no vuelve a interrumpir.
            page.evaluate("setTimeout(() => { throw new Error('otro fallo'); })")
            page.wait_for_timeout(300)
            expect(page.locator(".aviso-error")).to_have_count(0)
            nav.close()
        print("OK: recordatorio .ics opcional (apagado por defecto, VALARM al elegirlo) y reporte de error "
              "con consentimiento (limpio, sin envío automático, una vez por carga)")
        return 0
    finally:
        if proc is not None:
            proc.terminate()


if __name__ == "__main__":
    sys.exit(main())
