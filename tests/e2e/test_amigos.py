"""Dos cuentas independientes, un enlace revocable y un cotejo local sobre U4 sintético."""
import os
import secrets
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from test_plataforma_v3 import elegir, guardar
from test_web_cuentas import opciones_contexto, opciones_navegador, registrar


def abrir(browser, base, apodo):
    pagina = browser.new_page(**opciones_contexto(service_workers="block", locale="es-EC"))
    pagina.set_default_timeout(9000)
    registrar(pagina, base, "amigo." + secrets.token_hex(6), apodo, secrets.token_urlsafe(20))
    elegir(pagina)
    guardar(pagina)
    return pagina


def comparar(pagina, enlace):
    pagina.locator("#amigo-enlace").fill(enlace)
    pagina.click("#amigo-comparar")


def prueba(browser, base):
    amigo = abrir(browser, base, "Invitado")
    amigo.click(".enlace-horario summary")
    amigo.click("[data-enlace]")
    campo = amigo.locator(".enlace-horario input")
    expect(campo).to_be_visible()
    enlace = campo.input_value()
    propia = abrir(browser, base, "Titular")
    peticiones, errores = [], []
    propia.on("pageerror", lambda exc: errores.append(str(exc)))
    def observar(req):
        # La mascota cambia de imagen en segundo plano incluso sin conversar con ella.
        if req.resource_type == "image" and req.url.startswith(base + "/assets/asistente/") and "?" not in req.url:
            return
        peticiones.append(req)

    propia.on("request", observar)
    propia.click(".amigos summary")
    estado = propia.locator("#amigo-estado")
    resultado = propia.locator("#amigo-resultado")
    for invalido in (enlace.replace("://", "://otro."), enlace + "&dato=0", "javascript:alert(1)"):
        comparar(propia, invalido)
        expect(estado).to_contain_text("este sitio")
    assert not peticiones

    comparar(propia, enlace)
    expect(resultado).to_contain_text("MAT 1201")
    expect(resultado).to_contain_text("NRC 4348")
    expect(resultado).to_contain_text("10:00–11:00")
    expect(resultado).not_to_contain_text("Invitado")
    expect(resultado).not_to_contain_text("Docente")
    expect(propia.locator("#amigo-enlace")).to_have_value("")
    assert len(peticiones) == 1
    req = peticiones[0]
    assert req.method == "POST" and req.url == base + "/api/v1/shared-schedules"
    assert req.post_data_json == {"token": enlace.split("?t=")[1]}
    assert not {"cookie", "authorization", "x-csrf-token"}.intersection(req.all_headers())
    assert enlace.split("?t=")[1] not in propia.evaluate("JSON.stringify([localStorage,sessionStorage,location.href])")
    propia.select_option("#amigo-minimo", "90")
    expect(resultado).not_to_contain_text("10:00–11:00")
    propia.check("#amigo-fin-semana")
    expect(resultado).to_contain_text("Domingo")
    assert len(peticiones) == 1
    for ancho in (320, 390, 768, 1366):
        propia.set_viewport_size({"width": ancho, "height": 900})
        assert propia.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    propia.click("#amigo-borrar")
    expect(resultado).to_be_empty()
    expect(propia.locator("#amigo-enlace")).to_be_focused()

    # Los datos inesperados del servidor nunca se convierten en HTML.
    def adulterar(ruta):
        r = ruta.fetch()
        contenido = r.json()
        contenido["secciones"][0]["codigo"] = '<img src="x" onerror="alert(1)">'
        ruta.fulfill(response=r, json=contenido)

    propia.route("**/api/v1/shared-schedules", adulterar, times=1)
    comparar(propia, enlace)
    expect(estado).to_contain_text("No se pudo comparar")
    expect(resultado).to_be_empty()
    assert not propia.locator(".amigos img").count()
    comparar(propia, enlace)
    expect(resultado).to_contain_text("MAT 1201")
    propia.click(".amigos summary")
    expect(resultado).to_be_empty()
    propia.click(".amigos summary")
    propia.locator("#amigo-enlace").fill(enlace)
    propia.click(".amigos summary")
    expect(propia.locator("#amigo-enlace")).to_have_value("")
    propia.click(".amigos summary")
    amigo.click("[data-revocar]")
    expect(amigo.locator(".enlace-horario")).to_contain_text("Enlace revocado")
    comparar(propia, enlace)
    expect(estado).to_contain_text("revocado")
    expect(resultado).to_be_empty()
    assert not errores
    propia.context.close()
    amigo.context.close()


def main():
    base = os.environ["USFQ_WEB_URL"].rstrip("/")
    assert urlparse(base).hostname in ("127.0.0.1", "localhost")
    with sync_playwright() as pw:
        cliente = pw.request.new_context(**opciones_contexto())
        assert cliente.get(base + "/ready").json()["fuente"] == "synthetic"
        cliente.dispose()
        browser = pw.chromium.launch(**opciones_navegador())
        prueba(browser, base)
        browser.close()
    print("Comparación local de horarios, privacidad y revocación OK")


if __name__ == "__main__":
    main()
