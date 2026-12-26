"""Visita a cuenta nueva, contra adaptador local o FastAPI U4 sintético en loopback."""
import secrets
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from test_plataforma_v3 import elegir, guardar
from test_web_cuentas import arrancar, opciones_contexto, opciones_navegador


def registro(page, usuario):
    form = page.locator("#f-reg")
    clave = secrets.token_urlsafe(18)
    for nombre, valor in (("usuario", usuario), ("nickname", "Demo"), ("password", clave), ("password2", clave)):
        form.locator(f"input[name={nombre}]").fill(valor)
    boton = form.locator("button[type=submit]")
    expect(boton).to_be_disabled()
    form.locator("#aceptar-copia").check()
    boton.click()


def prueba(b, base):
    page = b.new_page(**opciones_contexto(viewport={"width": 390, "height": 880}))
    page.set_default_timeout(9000)
    errores, altas, grabados = [], [], []
    page.on("pageerror", lambda e: errores.append(str(e)))
    page.on("request", lambda r: altas.append(1) if r.url.endswith("/auth/register") else None)
    page.goto(base)
    page.click("#visitar")
    elegir(page)
    page.click('nav a[href="#/generar"]')
    page.check("input[name=gaps]")
    page.click("#guardar-pref")
    guardar(page)
    page.click("#conservar-visita")
    expect(page.locator("#resumen-visita")).to_contain_text("3 aprobadas")
    page.click("#volver-visita")
    expect(page.locator(".panel-v3")).to_be_visible()
    assert not altas
    page.click("#conservar-visita")

    def perder_respuesta(route):
        if route.request.method != "POST":
            return route.continue_()
        grabados.append(route.request.post_data_json)
        respuesta = route.fetch()
        assert respuesta.status == 201
        route.abort("failed")

    page.route("**/api/v1/me/schedules", perder_respuesta)
    usuario = "v31." + secrets.token_hex(5)
    registro(page, usuario)
    expect(page.locator("#reintentar-copia")).to_be_visible()
    assert len(grabados) == 1
    assert "puntaje" not in grabados[0] and "comprobante_puntaje" not in grabados[0]
    page.click("#reintentar-copia")
    expect(page.get_by_role("heading", name="Hola, Demo")).to_be_visible()
    assert len(altas) == len(grabados) == 1
    assert page.request.get(base+"/api/v1/me/preferences").json()["minimize_gaps"]
    assert len(page.request.get(base+"/api/v1/me/passed-courses").json()["aprobadas"]) == 3
    assert len(page.request.get(base+"/api/v1/me/schedules").json()) == 1
    page.reload()
    expect(page.get_by_role("heading", name="Hola, Demo")).to_be_visible()
    assert not errores
    page.context.close()

    # Intentar reservar un nombre ocupado nunca equivale a iniciar sesión en esa cuenta.
    otra = b.new_page(**opciones_contexto())
    otra.goto(base)
    otra.click("#visitar")
    elegir(otra)
    otra.click("#conservar-visita")
    registro(otra, usuario)
    expect(otra.locator("#f-reg .form-error")).not_to_be_empty()
    otra.click("#volver-visita")
    expect(otra.locator(".panel-v3")).to_be_visible()
    assert not otra.context.cookies()
    otra.context.close()


def main():
    base, proceso = arrancar()
    try:
        assert urlparse(base).hostname in ("127.0.0.1", "localhost")
        with sync_playwright() as pw:
            if not proceso:
                cliente = pw.request.new_context(**opciones_contexto())
                assert cliente.get(base+"/ready").json()["fuente"] == "synthetic"
                cliente.dispose()
            browser = pw.chromium.launch(**opciones_navegador())
            prueba(browser, base)
            browser.close()
        print("Visita, consentimiento, cuenta nueva, progreso y reintento sin duplicados OK")
    finally:
        if proceso:
            proceso.terminate()
            proceso.wait(timeout=5)


if __name__ == "__main__":
    main()
