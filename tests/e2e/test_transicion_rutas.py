"""E2E de regresión: la vista anterior no debe quedar interactiva mientras el router resuelve la nueva ruta.

Causa raíz del fallo de U4 en #52 (``f6ef1ec``, ``test_web_cuentas.py`` línea 165):
1. después de «Salir», la página muestra el formulario de inicio de sesión;
2. ``#/registro`` es un cambio de hash en el mismo documento; ``enrutar()`` espera ``api.sesion()`` antes de
   pintar el registro, y mientras tanto el formulario de inicio de sesión sigue en pantalla y acepta escritura;
3. lo que se escribe en ``usuario`` cae en ese formulario viejo y se pierde al pintar el registro, que se envía
   sin usuario (400, «Revisa los datos ingresados») y nunca llega al onboarding.

Con ``/auth/session`` retrasado de forma determinista, esta prueba reproduce el fallo sin la corrección y lo
descarta con ella (la vista anterior se reemplaza por «Cargando…» en cuanto cambia la ruta).

    python tests/e2e/test_transicion_rutas.py           # adaptador en memoria
    USFQ_WEB_URL=https://… USFQ_WEB_INSECURE=1 python tests/e2e/test_transicion_rutas.py
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_web_cuentas import arrancar, opciones_contexto  # noqa: E402

RETRASO_MS = 1500
RETRASAR_SESION = """(() => {
  const original = window.fetch;
  window.fetch = async (...args) => {
    const respuesta = await original(...args);
    if (String(args[0]).includes('/api/v1/auth/session')) await new Promise(r => setTimeout(r, RETRASO));
    return respuesta;
  };
})();""".replace("RETRASO", str(RETRASO_MS))


def main() -> int:
    base, proc = arrancar()
    sufijo = secrets.token_hex(3)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(locale="es-EC"))
            ctx.add_init_script(RETRASAR_SESION)
            page = ctx.new_page()
            page.goto(base + "/#/entrar")
            expect(page.locator("form#f-entrar")).to_be_visible(timeout=10000)

            # 1. Al cambiar de ruta, el formulario anterior desaparece antes de que responda /auth/session.
            page.evaluate("location.hash = '#/registro'")
            expect(page.locator("form#f-entrar")).to_have_count(0, timeout=RETRASO_MS // 3)

            # 2. La forma de escribir que falló en CI (selectores sin limitar al formulario) ahora es segura:
            #    no hay un campo «usuario» ajeno donde caiga el texto.
            usuario, clave = f"demo.ruta.{sufijo}", f"clave-sintetica-{sufijo}"
            page.fill("input[name=usuario]", usuario)
            page.fill("input[name=nickname]", "Ruta")
            page.fill("input[name=password]", clave)
            page.fill("input[name=password2]", clave)
            expect(page.locator("form#f-reg input[name=usuario]")).to_have_value(usuario)
            page.click("form#f-reg button[type=submit]")
            expect(page.get_by_role("heading", name="¿Cuál es tu carrera?")).to_be_visible(timeout=10000)

            # 3. Una navegación duplicada a la misma ruta no borra lo escrito (caso de test_navigation_race).
            page.evaluate("location.hash = '#/onboarding'")
            expect(page.get_by_role("heading", name="¿Cuál es tu carrera?")).to_be_visible()
            nav.close()
    finally:
        if proc:
            proc.terminate()
    print("OK: la vista anterior no queda interactiva durante la transición de rutas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
