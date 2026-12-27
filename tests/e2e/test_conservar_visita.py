"""Visita a cuenta nueva, contra adaptador local o FastAPI U4 sintético en loopback."""
import json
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
    page.click("#nav-mas")
    page.click('nav a[href="#/semestre"]')
    page.click("#sm-agregar")
    form = page.locator("#sm-form")
    form.locator('[name=titulo]').fill("Actividad\u00a0privada 👩\u200d🔬")
    form.locator('[name=hora]').fill("17:30")
    form.locator('[name=fecha]').fill("2027-03-20")
    form.locator('[type=submit]').click()
    expect(page.locator(".sm-fila")).to_have_count(1)
    with page.expect_download() as descarga:
        page.click("#sm-exportar")
    assert "SEQUENCE:0" in descarga.value.path().read_text()
    page.click('nav a[href="#/generar"]')
    page.click("#gen-ajustes")
    page.check("input[name=gaps]")
    page.click("#guardar-pref")
    page.uncheck("input[name=gaps]")
    page.fill("input[name=cmin]", "16")
    page.fill("input[name=cmax]", "12")
    page.click("#guardar-pref")
    expect(page.locator("#toasts")).to_contain_text("Revisa el rango de créditos")
    # Descarta el borrador inválido. Las preferencias guardadas sí pasan a la cuenta.
    page.click("#descartar-borrador")
    page.click(".modal [data-si]")
    expect(page.locator("[name=cmin]")).to_have_value("12")
    expect(page.locator("[name=gaps]")).to_be_checked()
    page.click('nav a[href="#/panel"]')
    expect(page.locator(".panel-v3")).to_be_visible()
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
    semestres = page.request.get(base+"/api/v1/me/export").json()["semestres"]
    assert len(semestres) == 1
    agenda = next(iter(semestres.values()))
    assert agenda["revision"] == 1 and len(agenda["eventos"]) == 1
    assert agenda["eventos"][0]["titulo"] == "Actividad privada 👩\u200d🔬"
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
    # Otra identidad en la lectura de sesión tras el alta. Ninguna escritura académica.
    otra.click("#conservar-visita")
    escrituras = []
    otra.on("request", lambda r: escrituras.append(1) if "/me/" in r.url and r.method != "GET" else None)

    def cambio_sesion(route):
        respuesta = route.fetch()
        if respuesta.ok:
            return route.fulfill(response=respuesta, json={**respuesta.json(), "usuario": "otra.cuenta"})
        route.fulfill(response=respuesta)

    otra.route("**/api/v1/auth/session", cambio_sesion)
    registro(otra, "v31." + secrets.token_hex(5))
    expect(otra.locator("#app")).to_contain_text("La sesión ha cambiado")
    assert not escrituras
    otra.context.close()


def incompatibles(b, base):
    page = b.new_page(**opciones_contexto(viewport={"width": 320, "height": 800}))
    page.goto(base)
    page.click("#visitar")
    elegir(page)
    guardar(page)
    page.click("#duplicar")
    expect(page.locator(".lista a")).to_have_count(2)
    page.click("#conservar-visita")
    rechazos = []

    def rechazar_uno(route):
        if route.request.method != "POST" or rechazos:
            return route.continue_()
        rechazos.append(route.request.post_data_json["nombre"])
        route.fulfill(status=422, json={"error": {"codigo": "INVALID_SCHEDULE", "mensaje": "Prueba"}})

    page.route("**/api/v1/me/schedules", rechazar_uno)
    registro(page, "v31." + secrets.token_hex(5))
    expect(page.locator("#omitir-copia")).to_be_visible()
    expect(page.locator("#app")).to_contain_text(rechazos[0])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    with page.expect_download() as archivo:
        page.click("#descargar-visita")
    datos = json.loads(archivo.value.path().read_text())
    assert set(datos) == {"perfil", "aprobadas", "preferencias", "horarios"}
    assert len(datos["horarios"]) == 2
    assert all(set(h) <= {"nombre", "nrcs", "periodo", "origen", "simulacion"} for h in datos["horarios"])
    assert not page.evaluate("JSON.stringify(localStorage).includes('ESL 0001')")
    page.click("#omitir-copia")
    page.click("[data-no]")
    expect(page.locator("#omitir-copia")).to_be_visible()
    page.click("#omitir-copia")
    page.click("[data-si]")
    expect(page.get_by_role("heading", name="Hola, Demo")).to_be_visible()
    guardados = page.request.get(base + "/api/v1/me/schedules").json()
    assert len(guardados) == 1 and guardados[0]["nombre"] != rechazos[0]
    page.context.close()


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
            incompatibles(browser, base)
            browser.close()
        print("Visita, consentimiento, cuenta nueva, progreso y reintento sin duplicados OK")
    finally:
        if proceso:
            proceso.terminate()
            proceso.wait(timeout=5)


if __name__ == "__main__":
    main()
