"""E2E de la mascota Gastón (Playwright + Chromium): estado flotante, máquina de estados, globos,
ocultar/mostrar, minimizar sin perder la conversación, conversación nueva, sugerencias, acceso al
planificador, compatibilidad con un backend que aún no acepta «conversacion», movimiento reducido y móvil.

Usa el adaptador en memoria (con la malla y la oferta del repositorio). El flujo de Gastón contra el
backend real (FastAPI + PostgreSQL) lo cubre ``test_asistente.py`` en el flujo U4.

    python tests/e2e/test_gaston.py [carpeta_capturas]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_asistente import esperar_respuesta  # noqa: E402
from test_web_cuentas import RAIZ, arrancar, opciones_contexto, vigilar_api  # noqa: E402

CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"


def preguntar(page, texto, n):
    page.fill("#asis-input", texto)
    page.press("#asis-input", "Enter")
    return esperar_respuesta(page, n)


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    errores: list[str] = []
    fallos_api: list[str] = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1366, "height": 900}, locale="es-EC"))
            page = ctx.new_page()
            vigilar_api(page, fallos_api)
            page.on("pageerror", lambda e: errores.append(str(e)))
            page.on("dialog", lambda d: (errores.append("diálogo nativo: " + d.message), d.dismiss()))
            page.goto(base + "/")

            # Estado cerrado: personaje flotante sin círculo ni recuadro, abajo a la derecha, con sombra suave.
            raiz, boton = page.locator("#asis"), page.locator("#asis-boton")
            expect(boton).to_be_visible()
            estilo = boton.evaluate("b => { const s = getComputedStyle(b);"
                                    " const i = getComputedStyle(b.querySelector('img'));"
                                    " return {borde: s.borderTopWidth, fondo: s.backgroundColor, sombra: i.filter} }")
            assert estilo["borde"] == "0px" and estilo["fondo"] in ("rgba(0, 0, 0, 0)", "transparent"), estilo
            assert "drop-shadow" in estilo["sombra"], estilo
            caja = boton.bounding_box()
            assert caja["x"] + caja["width"] > 1366 - 40 and caja["y"] + caja["height"] > 900 - 40, caja
            # Saludo breve al cargar, una sola vez por sesión del navegador.
            globo = page.locator("#gaston-globo")
            expect(globo).to_have_text("¡Hola!", timeout=5000)
            page.screenshot(path=str(CAPTURAS / "14-gaston-flotante.png"))
            expect(globo).to_be_hidden(timeout=8000)
            page.reload()
            page.wait_for_timeout(2500)
            expect(globo).to_be_hidden()

            # HOVER: reacciona al cursor sin abrir nada.
            boton.hover()
            expect(raiz).to_have_attribute("data-estado", "hover")
            page.mouse.move(10, 10)
            expect(raiz).to_have_attribute("data-estado", "reposo")

            # Abrir: cabecera con nombre y descripción, bienvenida y sugerencias.
            boton.click()
            expect(page.locator("#asis-titulo")).to_have_text("Gastón")
            expect(page.locator(".asis-sub")).to_have_text("Tu compañero académico")
            esperar_respuesta(page, 1)
            expect(page.locator("#asis-sugerencias .asis-sug")).to_have_count(4)

            # THINKING → TALKING → regreso al reposo (con la API demorada para observar el procesamiento).
            def lenta(ruta):
                page.wait_for_timeout(700)
                ruta.continue_()
            page.route("**/api/v1/assistant/messages", lenta)
            page.fill("#asis-input", "hola")
            page.press("#asis-input", "Enter")
            expect(raiz).to_have_attribute("data-estado", "pensando")
            expect(page.locator(".asis-pensando")).to_have_count(1)
            expect(page.locator("#asis-estado")).to_contain_text("estoy revisando")
            expect(raiz).to_have_attribute("data-estado", "hablando", timeout=5000)
            expect(page.locator(".asis-avatar img")).to_have_attribute("src", re.compile(r"gaston-habla\.webp"))
            r = esperar_respuesta(page, 2)
            page.unroute("**/api/v1/assistant/messages")
            expect(r).to_contain_text(re.compile(r"Hola|Buenas|Qué gusto"))
            expect(page.locator(".asis-avatar img")).to_have_attribute("src", re.compile(r"gaston-reposo"))

            # Sin sesión: lo personal invita a iniciar sesión con un acceso directo.
            r = preguntar(page, "¿Qué materias puedo tomar?", 3)
            expect(r).to_contain_text("Inicia sesión")
            entrar = r.locator(".asis-acciones button", has_text="Iniciar sesión")
            expect(entrar).to_be_visible()
            # Aclaración con opciones que se pueden pulsar.
            r = preguntar(page, "¿Cuáles son los prerrequisitos de Cálculo?", 4)
            expect(r).to_contain_text("¿A cuál materia te refieres?")
            r.locator(".asis-acciones .asis-sug", has_text="MAT 1202").click()
            expect(esperar_respuesta(page, 5)).to_contain_text("MAT 1202 Cálculo Integral + Ej requiere")
            page.screenshot(path=str(CAPTURAS / "15-gaston-conversacion.png"))

            # Minimizar conserva la conversación; el aviso indica que sigue en curso.
            page.click("#asis-min")
            expect(page.locator("#asis-panel")).to_be_hidden()
            expect(raiz).to_have_attribute("data-panel", "minimizado")
            expect(page.locator(".gaston-aviso")).to_be_visible()
            boton.click()
            expect(page.locator(".asis-asistente")).to_have_count(5)
            # Acceso al planificador desde una acción.
            entrar.click()
            expect(page).to_have_url(re.compile(r"#/entrar$"))
            # Conversación nueva: limpia mensajes y contexto.
            page.click("#asis-limpiar")
            expect(page.locator(".asis-asistente")).to_have_count(1, timeout=10000)
            r = preguntar(page, "¿Y qué profesores la dan?", 2)
            expect(r).not_to_contain_text("MAT 1202")

            # Ocultar y mostrar a Gastón (se recuerda en este navegador).
            page.click("#asis-cerrar")
            boton.hover()
            page.click("#gaston-ocultar")
            expect(boton).to_be_hidden()
            expect(page.locator("#gaston-mostrar")).to_be_visible()
            page.reload()
            expect(page.locator("#gaston-mostrar")).to_be_visible()
            page.click("#gaston-mostrar")
            expect(boton).to_be_visible()

            # Backend anterior al contrato: si rechaza «conversacion» (422), se reintenta sin ella.
            cuerpos: list[dict] = []

            def antiguo(ruta):
                cuerpo = json.loads(ruta.request.post_data or "{}")
                cuerpos.append(cuerpo)
                if "conversacion" in cuerpo:
                    ruta.fulfill(status=422, content_type="application/json",
                                 body=json.dumps({"error": {"codigo": "INVALID_INPUT",
                                                            "mensaje": "Revisa los datos."}}))
                else:
                    ruta.continue_()
            page.route("**/api/v1/assistant/messages", antiguo)
            boton.click()
            n = page.locator(".asis-asistente").count()
            preguntar(page, "MAT 1202", n + 1)  # conversación recién limpiada: todavía no hay contexto
            expect(preguntar(page, "gracias", n + 2)).not_to_have_class(re.compile("asis-error"))
            expect(preguntar(page, "chao", n + 3)).not_to_have_class(re.compile("asis-error"))
            # con contexto → 422 → reintento sin él; desde entonces ya no se envía
            assert [("conversacion" in c) for c in cuerpos] == [False, True, False, False], cuerpos
            page.unroute("**/api/v1/assistant/messages")

            # Movimiento reducido: sin animación en la mascota ni descarga de la animación de hablar.
            red = nav.new_context(**opciones_contexto(viewport={"width": 1366, "height": 900}, reduced_motion="reduce"))
            pr = red.new_page()
            pr.goto(base + "/")
            anim = pr.locator(".gaston-figura img").evaluate("i => getComputedStyle(i).animationName")
            assert anim == "none", anim
            pr.click("#asis-boton")
            pr.locator("#asis-sugerencias .asis-sug").first.click()
            expect(pr.locator(".asis-asistente")).to_have_count(2, timeout=30000)
            assert pr.evaluate("performance.getEntriesByType('resource').filter(e => /habla/.test(e.name)).length") == 0

            # Móvil: la mascota no tapa el contenido (hay margen inferior) y el panel ocupa el ancho.
            mov = nav.new_context(**opciones_contexto(viewport={"width": 390, "height": 844}, is_mobile=True,
                                                      has_touch=True))
            pm = mov.new_page()
            pm.goto(base + "/")
            relleno = pm.locator("main#app").evaluate("m => parseFloat(getComputedStyle(m).paddingBottom)")
            alto = pm.locator("#asis-boton").bounding_box()["height"]
            assert relleno >= alto, (relleno, alto)
            expect(pm.locator("#gaston-ocultar")).to_be_visible()   # en táctil no hay hover
            pm.screenshot(path=str(CAPTURAS / "16-gaston-movil-cerrado.png"))
            pm.click("#asis-boton")
            esperar_respuesta(pm, 1)
            assert pm.locator("#asis-panel").bounding_box()["width"] >= 389
            expect(pm.locator("#asis-boton")).to_be_hidden()
            pm.screenshot(path=str(CAPTURAS / "17-gaston-movil-abierto.png"))
            nav.close()
    finally:
        if proc:
            proc.terminate()
        if fallos_api:
            print("respuestas 404/5xx de la API:", sorted(set(fallos_api)))
    reales = [e for e in errores if "Failed to load resource" not in e]
    print("errores:", reales)
    assert not reales, reales
    print("OK: flotante sin círculo, saludo único, hover, pensando/hablando/reposo, invitación a iniciar sesión, "
          "aclaración, minimizar, acceso al planificador, conversación nueva, ocultar/mostrar, reintento sin "
          "conversación, movimiento reducido y móvil")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
