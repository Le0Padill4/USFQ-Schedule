"""E2E de cuentas completas (Playwright) con una cuenta sintética y el adaptador de desarrollo.

registro → privacidad y términos → perfil: generar y verificar códigos de recuperación → exportar datos →
sesiones (cerrar otra sesión) → cerrar sesión → recuperar con un código → el código no se reutiliza →
eliminar la cuenta (confirmación) → ya no se puede entrar.

    python tests/e2e/test_cuentas_plataforma.py [carpeta_capturas]
"""
from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_web_cuentas import arrancar, opciones_contexto, registrar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"


def entrar(page, base, usuario, clave):
    page.goto(base + "/#/entrar")
    f = page.locator("form#f-entrar")
    f.locator("input[name=usuario]").fill(usuario)
    f.locator("input[name=password]").fill(clave)
    f.locator("button[type=submit]").click()


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    sufijo = secrets.token_hex(3)
    usuario, clave, nueva = f"demo.cuenta.{sufijo}", "clave-sintetica-" + sufijo, "otra-clave-" + sufijo
    errores: list[str] = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1280, "height": 900}, locale="es-EC",
                                                      accept_downloads=True))
            page = ctx.new_page()
            page.on("pageerror", lambda e: errores.append(str(e)))

            # Aviso de privacidad y términos: públicos, enlazados en el registro y el pie.
            page.goto(base + "/#/privacidad")
            expect(page.get_by_role("heading", name="Aviso de privacidad")).to_be_visible()
            page.get_by_role("link", name="Términos de uso").first.click()
            expect(page.get_by_role("heading", name="Términos de uso")).to_be_visible()
            page.goto(base + "/#/entrar")
            expect(page.get_by_role("link", name="¿Olvidaste tu contraseña?")).to_be_visible()

            registrar(page, base, usuario, "Cuenta", clave)
            page.get_by_role("searchbox").fill("1CMP")
            page.locator(".choice").first.click()
            page.get_by_role("button", name="Guardar y continuar").click()
            expect(page.get_by_role("heading", name="Hola, Cuenta")).to_be_visible()

            # Segunda sesión (otro navegador) para revocarla desde el perfil.
            otra = nav.new_context(**opciones_contexto()).new_page()
            entrar(otra, base, usuario, clave)
            expect(otra.get_by_role("heading", name="Hola, Cuenta")).to_be_visible()

            page.goto(base + "/#/perfil")
            seg = page.locator("#seguridad")
            expect(seg.get_by_role("heading", name="Cuenta y seguridad")).to_be_visible()
            expect(seg.get_by_text("No tienes códigos.")).to_be_visible()

            # Códigos de recuperación: generar (con contraseña) y verificar el canal escribiendo uno.
            fc = seg.locator("#f-codigos")
            fc.locator("input[name=password]").fill(clave)
            fc.get_by_role("button").click()
            expect(seg.locator(".codigos code")).to_have_count(10)
            codigos = seg.locator(".codigos code").all_inner_texts()
            assert len(codigos) == 10 and len(set(codigos)) == 10, codigos
            with page.expect_download() as d:
                seg.get_by_role("button", name="Descargar .txt").click()
            assert codigos[0] in Path(d.value.path()).read_text(encoding="utf-8")
            seg.locator("#f-confirmar input[name=codigo]").fill(codigos[3].lower())
            seg.locator("#f-confirmar").get_by_role("button", name="Verificar").click()
            expect(seg.get_by_text("Verificada")).to_be_visible()
            expect(seg.get_by_text("Te quedan 10 de 10 códigos")).to_be_visible()
            page.screenshot(path=str(CAPTURAS / "cuentas-01-seguridad.png"), full_page=True)

            # Exportación: JSON sin secretos.
            with page.expect_download() as d:
                seg.get_by_role("button", name="Exportar mis datos").click()
            doc = json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
            assert doc["cuenta"]["usuario"] == usuario and doc["perfil"]["carrera"] == "1CMP", doc
            assert clave not in json.dumps(doc) and not any(c in json.dumps(doc) for c in codigos)

            # Sesiones: hay dos; se cierra la otra.
            expect(seg.locator(".lista-sesiones li")).to_have_count(2)
            seg.get_by_role("button", name="Cerrar las demás sesiones").click()
            expect(seg.locator(".lista-sesiones li")).to_have_count(1)
            otra.reload()
            expect(otra.get_by_role("heading", name="Inicia sesión")).to_be_visible()

            # Cerrar sesión y recuperar con un código.
            page.get_by_role("button", name="Salir").click()
            expect(page.get_by_role("heading", name="Inicia sesión")).to_be_visible()
            page.get_by_role("link", name="¿Olvidaste tu contraseña?").click()
            fr = page.locator("#f-recuperar")
            fr.locator("input[name=usuario]").fill(usuario)
            fr.locator("input[name=codigo]").fill(codigos[0])
            fr.locator("input[name=nueva]").fill(nueva)
            fr.locator("input[name=nueva2]").fill(nueva)
            fr.get_by_role("button").click()
            expect(page.get_by_role("heading", name="Hola, Cuenta")).to_be_visible()
            page.get_by_role("button", name="Salir").click()
            expect(page.get_by_role("heading", name="Inicia sesión")).to_be_visible()
            page.goto(base + "/#/recuperar")
            fr = page.locator("#f-recuperar")
            fr.locator("input[name=usuario]").fill(usuario)
            fr.locator("input[name=codigo]").fill(codigos[0])
            fr.locator("input[name=nueva]").fill(clave)
            fr.locator("input[name=nueva2]").fill(clave)
            fr.get_by_role("button").click()
            expect(fr.locator(".form-error")).to_contain_text("incorrectos")  # un solo uso

            # Eliminar la cuenta.
            entrar(page, base, usuario, nueva)
            expect(page.get_by_role("heading", name="Hola, Cuenta")).to_be_visible()
            page.goto(base + "/#/perfil")
            fe = page.locator("#f-eliminar")
            fe.locator("input[name=confirmacion]").fill(usuario)
            fe.locator("input[name=password]").fill(nueva)
            fe.get_by_role("button", name="Eliminar mi cuenta").click()
            page.get_by_role("button", name="Eliminar definitivamente").click()
            expect(page.get_by_role("heading", name="Inicia sesión")).to_be_visible()
            entrar(page, base, usuario, nueva)
            expect(page.locator("#f-entrar .form-error")).to_contain_text("incorrectos")
            nav.close()
        if errores:
            print("Errores de página:", errores)
            return 1
        print("OK: cuentas (privacidad, términos, códigos de recuperación verificados, exportación, sesiones, "
              "recuperación de un solo uso y eliminación con confirmación)")
        return 0
    finally:
        if proc:
            proc.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
