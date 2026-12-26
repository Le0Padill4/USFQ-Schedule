"""Escenarios con la malla U4 sintética. Los códigos y requisitos proceden de su propia importación."""
import os
import secrets
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from test_plataforma_v3 import elegir
from test_web_cuentas import opciones_contexto, opciones_navegador, registrar


def main():
    base = os.environ["USFQ_WEB_URL"]
    assert urlparse(base).hostname in ("127.0.0.1", "localhost")
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(**opciones_navegador())
        page = navegador.new_page(**opciones_contexto(viewport={"width": 320, "height": 780}))
        page.set_default_timeout(9000)
        assert page.request.get(base + "/ready").json()["fuente"] == "synthetic"
        registrar(page, base, "ruta." + secrets.token_hex(5), "Demo", secrets.token_urlsafe(20))
        elegir(page)
        page.click("#asis-boton")
        respuesta = page.locator(".asis-asistente").last

        def preguntar(mensaje):
            with page.expect_response("**/assistant/messages") as consulta:
                page.fill("#asis-input", mensaje)
                page.press("#asis-input", "Enter")
            assert consulta.value.ok
            expect(page.locator("#asis-enviar")).to_be_enabled()
            return consulta.value.json()["respuesta"]

        caso = preguntar("¿Qué pasa si repruebo MAT 1201?")
        assert caso["datos"]["materia"] == "MAT 1201"
        expect(respuesta.locator(".asis-ruta")).to_have_count(2)
        assert preguntar("¿Y si la retiro?")["datos"]["evento"] == "retirar"
        rutas = preguntar("Compara rutas de 12 y 15 créditos")["datos"]["rutas"]
        assert [ruta["carga"] for ruta in rutas] == [12, 15]
        expect(respuesta.locator(".asis-ruta")).to_have_count(2)
        for ruta in rutas:
            assert all(s["creditos"] <= ruta["carga"] for s in ruta["semestres"])
        assert page.locator("#asis-msgs").evaluate("e => e.scrollWidth <= e.clientWidth")
        navegador.close()
    print("OK Gastón con catálogo sintético, retiro y rutas de 12 y 15 créditos")


if __name__ == "__main__":
    main()
