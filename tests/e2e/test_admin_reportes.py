"""E2E del panel de administración y los reportes (Playwright, adaptador de desarrollo, cuentas sintéticas).

Estudiante: reporta un problema → lo ve en «Mis reportes» → no ve «Admin» y /admin le responde sin permiso.
Administrador (USFQ_DEV_ADMINS): ve métricas agregadas, configuración, snapshots, valida una importación en
seco con los archivos del repositorio, cambia el estado del reporte con una nota (queda en la auditoría) y el
estudiante ve la respuesta.

    python tests/e2e/test_admin_reportes.py [carpeta_capturas]
"""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
RAIZ = Path(__file__).resolve().parents[2]
CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"
SUFIJO = secrets.token_hex(3)
ADMIN = f"demo.admin.{SUFIJO}"
os.environ["USFQ_DEV_ADMINS"] = ADMIN  # el adaptador hereda el entorno al arrancar
from test_web_cuentas import arrancar, opciones_contexto, registrar  # noqa: E402


def cuenta(nav, base, usuario, nick):
    ctx = nav.new_context(**opciones_contexto(viewport={"width": 1280, "height": 900}, locale="es-EC"))
    page = ctx.new_page()
    registrar(page, base, usuario, nick, "clave-sintetica-" + SUFIJO)
    page.click("[data-carrera='1CMP']")
    page.click("form#f-apr button[type=submit]")
    expect(page.get_by_role("heading", name=f"Hola, {nick}")).to_be_visible()
    return page


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    errores: list[str] = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            est = cuenta(nav, base, f"demo.estudiante.{SUFIJO}", "Estu")
            est.on("pageerror", lambda e: errores.append(str(e)))
            expect(est.locator("nav a", has_text="Admin")).to_have_count(0)
            est.get_by_role("link", name="Reportar un problema").click()
            expect(est.get_by_role("heading", name="Reportar un problema")).to_be_visible()
            est.select_option("select[name=tipo]", "requisito")
            est.fill("input[name=materia]", "CMP 1001")
            est.fill("textarea[name=mensaje]", "El requisito publicado no coincide con la malla")
            est.get_by_role("button", name="Enviar reporte").click()
            expect(est.locator("#mis-reportes")).to_contain_text("CMP 1001")
            expect(est.locator("#mis-reportes .tag")).to_have_text("Abierto")
            est.goto(base + "/#/admin")
            expect(est.locator(".notice")).to_contain_text("No tienes permiso")

            adm = cuenta(nav, base, ADMIN, "Admin")
            adm.on("pageerror", lambda e: errores.append(str(e)))
            adm.locator("nav a", has_text="Admin").click()
            expect(adm.get_by_role("heading", name="Administración")).to_be_visible()
            expect(adm.locator(".admin-stats")).to_contain_text("Cuentas")
            expect(adm.locator("tr", has_text="CRON_SECRET configurado")).to_be_visible()
            expect(adm.locator("#tabla-snapshots tbody tr")).to_have_count(1)
            expect(adm.get_by_text("las carreras con menos de 5 estudiantes")).to_be_visible()
            adm.set_input_files("input[name=mallas]", str(RAIZ / "public/data/mallas.json"))
            adm.set_input_files("input[name=oferta]", str(RAIZ / "public/data/oferta.json"))
            adm.get_by_role("button", name="Validar").click()
            expect(adm.locator("#resultado-validacion")).to_contain_text("Válido", timeout=30000)
            expect(adm.locator("#resultado-validacion")).to_contain_text("no se importó ni publicó nada")

            rep = adm.locator(".admin-reporte", has_text="CMP 1001")
            expect(rep).to_be_visible()
            assert f"demo.estudiante.{SUFIJO}" not in adm.content(), "el panel no debe mostrar al usuario"
            rep.locator("select[name=estado]").select_option("resuelto")
            rep.locator("input[name=nota]").fill("Revisado con la malla oficial")
            rep.get_by_role("button", name="Guardar").click()
            expect(adm.locator("#admin-auditoria")).to_contain_text("reporte_estado")
            adm.screenshot(path=str(CAPTURAS / "admin-panel.png"), full_page=True)

            est.goto(base + "/#/reportar")
            expect(est.locator("#mis-reportes .tag")).to_have_text("Resuelto")
            expect(est.locator("#mis-reportes")).to_contain_text("Revisado con la malla oficial")
            nav.close()
        if errores:
            print("Errores de página:", errores)
            return 1
        print("OK: reportes de estudiantes y panel de administración (autorización, métricas, validación en seco, "
              "estado con nota y auditoría)")
        return 0
    finally:
        if proc is not None:
            proc.terminate()


if __name__ == "__main__":
    sys.exit(main())
