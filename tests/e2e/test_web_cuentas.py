"""Prueba de extremo a extremo de la web con cuentas (Playwright, Chromium).

Por defecto arranca el adaptador en memoria (scripts/dev/servidor_dev.py), que es solo
un entorno de desarrollo. Para la aceptación contra el backend real de I2 (FastAPI +
PostgreSQL), sirve la web y la API en el mismo origen HTTPS y define:

    USFQ_WEB_URL=https://host:puerto   # la web, con public/config.js apuntando a la API real
    USFQ_WEB_INSECURE=1                # solo si el certificado es autofirmado de prueba

    python tests/e2e/test_web_cuentas.py [carpeta_capturas]

Al terminar imprime las respuestas de la API con estado 404 o 5xx, para ubicar rutas
que el backend aún no implementa. Ver docs/aceptacion_backend_real.md.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import socket
import subprocess
import sys
import time
import traceback
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"


def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def opciones_contexto(**extra) -> dict:
    """Opciones de Playwright; con USFQ_WEB_INSECURE=1 acepta un certificado HTTPS de prueba."""
    if os.environ.get("USFQ_WEB_INSECURE") == "1" or os.environ.get("USFQ_TEST_HTTPS") == "1":
        extra["ignore_https_errors"] = True
    return extra


def opciones_navegador(**extra) -> dict:
    """Con un certificado de prueba autofirmado, Chromium rechaza el service worker aunque el contexto ignore
    errores HTTPS. Este indicador lo acepta para que la PWA también se pruebe contra el backend real."""
    if os.environ.get("USFQ_WEB_INSECURE") == "1" or os.environ.get("USFQ_TEST_HTTPS") == "1":
        extra["args"] = [*extra.get("args", []), "--ignore-certificate-errors"]
    return extra


def vigilar_api(page, fallos: list[str]) -> None:
    """Anota las respuestas de la API con 404 o 5xx (rutas pendientes o errores del backend)."""
    def anotar(r):
        if "/api/" in r.url and (r.status == 404 or r.status >= 500):
            fallos.append(str(r.status))
    page.on("response", anotar)


def arrancar() -> tuple[str, subprocess.Popen | None]:
    if os.environ.get("USFQ_WEB_URL"):
        return os.environ["USFQ_WEB_URL"].rstrip("/"), None
    puerto = puerto_libre()
    proc = subprocess.Popen([sys.executable, str(RAIZ / "scripts/dev/servidor_dev.py"), "--puerto", str(puerto)],
                            env=dict(os.environ, USFQ_DEV="1"), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", puerto), timeout=0.2).close()
            return f"http://127.0.0.1:{puerto}", proc
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("el adaptador de prueba no arrancó")


def registrar(page, base, usuario, nickname, password):
    page.goto(base + "/#/registro")
    formulario = page.locator("form#f-reg")
    expect(formulario).to_be_visible()
    formulario.locator("input[name=usuario]").fill(usuario)
    formulario.locator("input[name=nickname]").fill(nickname)
    formulario.locator("input[name=password]").fill(password)
    formulario.locator("input[name=password2]").fill(password)
    formulario.locator("button[type=submit]").click()
    expect(page.get_by_role("heading", name="¿Cuál es tu carrera?")).to_be_visible()


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    sufijo = secrets.token_hex(3)
    ana, beto = f"demo.ana.{sufijo}", f"demo.beto.{sufijo}"
    clave = "clave-sintetica-" + sufijo
    errores: list[str] = []
    fallos_api: list[str] = []
    diagnostico: list[dict] = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(**opciones_navegador())
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1366, "height": 900}, locale="es-EC"))
            page = ctx.new_page()
            vigilar_api(page, fallos_api)
            rutas_seguras = {"/api/v1/auth/register", "/api/v1/auth/login", "/api/v1/auth/logout",
                             "/api/v1/auth/session", "/api/v1/me/profile"}
            def registrar_respuesta(r):
                from urllib.parse import urlsplit
                ruta = urlsplit(r.url).path
                if ruta in rutas_seguras:
                    diagnostico.append({"ruta": ruta, "metodo": r.request.method, "estado": r.status})
            page.on("response", registrar_respuesta)
            page.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errores.append(str(e)))

            # 1. Sin sesión se pide iniciar sesión.
            page.goto(base + "/")
            expect(page.get_by_role("heading", name="Inicia sesión")).to_be_visible()
            page.screenshot(path=str(CAPTURAS / "01-login.png"))

            # 2. Registro y onboarding: 1CMP con Inglés 1–3 aprobados.
            registrar(page, base, ana, "Ana", clave)
            page.screenshot(path=str(CAPTURAS / "02-onboarding-carrera.png"))
            page.click("[data-carrera='1CMP']")
            expect(page.get_by_role("heading", name="¿Qué materias ya aprobaste?")).to_be_visible()
            for c in ("ESL 0001", "ESL 0002", "ESL 0003"):
                page.check(f"input[name=apr][value='{c}']")
            page.screenshot(path=str(CAPTURAS / "03-onboarding-aprobadas.png"), full_page=False)
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Ana")).to_be_visible()
            page.screenshot(path=str(CAPTURAS / "04-panel.png"))

            # 3. Malla: Inglés 4 disponible; Inglés 5 bloqueado con motivo.
            page.click("nav >> text=Malla")
            tile4 = page.locator(".tile[data-c='ESL 0004']")
            expect(tile4).to_have_class(re.compile("habilitada"))
            expect(page.locator(".tile[data-c='ESL 0005']")).to_have_class(re.compile("bloqueada"))
            expect(page.locator(".tile[data-c='ESL 0003']")).to_have_class(re.compile("aprobada"))
            page.click(".tile[data-c='ESL 0005']")
            expect(page.locator(".drawer")).to_contain_text("ESL 0004")
            page.screenshot(path=str(CAPTURAS / "05-malla-bloqueada.png"))
            page.click("[data-f='bloqueada']")
            expect(page.locator(".tile.habilitada")).to_have_count(0)

            # 4. Clases: solo disponibles; elegir teoría MAT 1201 añade su ejercicio vinculado.
            page.click("nav >> text=Clases y NRC")
            expect(page.locator(".course .code", has_text="ESL 0005")).to_have_count(0)
            page.fill("#buscar", "MAT 1201")
            fila = page.locator("button[data-elegir]").first
            destino = page.locator("#panel-sel")
            destino.evaluate("""x => {
                const dataTransfer = new DataTransfer();
                dataTransfer.setData('text/plain', '1001');
                x.dispatchEvent(new DragEvent('drop', {dataTransfer, bubbles:true}));
            }""")
            expect(destino.locator(".sel-item")).to_have_count(0)
            fila.locator("xpath=ancestor::tr").drag_to(destino)
            expect(destino).to_contain_text("+")
            page.click("#panel-sel [data-quitar]")
            expect(destino.locator(".sel-item")).to_have_count(0)
            fila.click()
            expect(page.locator("#panel-sel")).to_contain_text("+")
            elegidos = page.locator("#panel-sel .sel-item .small").nth(1).inner_text()
            assert re.fullmatch(r"\d+ \+ \d+", elegidos.strip()), elegidos
            page.screenshot(path=str(CAPTURAS / "06-constructor-vinculos.png"))

            # 5. Generador con restricciones: 5 obligatorias, sin viernes.
            page.click("nav >> text=Generar")
            for c in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
                page.select_option(f"select[name='m:{c}']", "req")
            if os.environ.get("USFQ_E2E_SYNTHETIC_CATALOG") == "1":
                page.select_option("select[name='m:ESL 0004']", "req")
            page.check("input[name=bloq][value='4']")
            page.click("#btn-generar")
            expect(page.locator(".resultado").first).to_be_visible(timeout=60000)
            if os.environ.get("USFQ_E2E_SYNTHETIC_CATALOG") == "1":
                expect(page.locator(".resultado").first).to_contain_text("ESL 0004")
            estado = page.locator("#resultados .tag").first.text_content().strip()
            assert estado in ("Óptimos verificados", "Resultados parciales"), estado
            assert "Viernes" not in page.locator(".resultado .week").first.inner_text()
            page.screenshot(path=str(CAPTURAS / "07-generador.png"), full_page=True)
            page.locator("[data-guardar='1']").click()
            expect(page.locator("[data-guardar='1']")).to_have_text("Guardado")

            # 6. Horarios guardados y recarga: la sesión y los datos se conservan.
            page.click("nav >> text=Mis horarios")
            page.locator(".lista a").first.click()
            expect(page.locator("#det")).to_contain_text("sigue siendo válido")
            url_horario = page.url
            page.reload()
            expect(page.locator("#det")).to_contain_text("sigue siendo válido")
            page.screenshot(path=str(CAPTURAS / "08-horario-guardado.png"))

            # 7. Cerrar sesión; otro usuario no ve el horario de Ana.
            page.click("#btn-salir")
            expect(page.get_by_role("heading", name="Inicia sesión")).to_be_visible()
            registrar(page, base, beto, "Beto", clave)
            page.click("[data-carrera='1MAC']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Beto")).to_be_visible()
            page.evaluate("h => { location.hash = h }", url_horario.split("#", 1)[1])
            expect(page.locator("#det")).to_contain_text("no existe")
            page.click("nav >> text=Mis horarios")
            expect(page.locator("main")).to_contain_text("Aún no guardaste horarios")

            # 8. Volver a entrar como Ana recupera carrera y progreso sin onboarding.
            page.click("#btn-salir")
            page.fill("input[name=usuario]", ana)
            page.fill("input[name=password]", clave)
            page.click("button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Ana")).to_be_visible()
            expect(page.locator(".stat").first).to_contain_text("3")

            # 9. Vista móvil.
            movil = nav.new_context(**opciones_contexto(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                                        is_mobile=True, has_touch=True,
                                                        storage_state=ctx.storage_state()))
            pm = movil.new_page()
            pm.on("pageerror", lambda e: errores.append(str(e)))
            pm.goto(base + "/#/malla")
            expect(pm.locator(".tile").first).to_be_visible()
            pm.screenshot(path=str(CAPTURAS / "09-movil-malla.png"))
            pm.goto(base + "/#/panel")
            expect(pm.get_by_role("heading", name="Hola, Ana")).to_be_visible()
            pm.screenshot(path=str(CAPTURAS / "10-movil-panel.png"))
            nav.close()
    except Exception as exc:
        frames = traceback.extract_tb(exc.__traceback__)
        informe = {"tipo": type(exc).__name__, "ubicaciones": [
            {"archivo": Path(f.filename).name, "linea": f.lineno, "funcion": f.name}
            for f in frames if Path(f.filename).resolve() == Path(__file__).resolve()
        ], "respuestas": diagnostico}
        (CAPTURAS / "diagnostico-seguro.json").write_text(json.dumps(informe, indent=2), encoding="utf-8")
        print("Falló el E2E; ver diagnostico-seguro.json (sin valores de formularios).", file=sys.stderr)
        return 1
    finally:
        if proc:
            proc.terminate()
        if fallos_api:
            print("Estados 404/5xx de la API:", sorted(set(fallos_api)))
    reales = [e for e in errores if "401" not in e and "Failed to load resource" not in e]
    print("Cantidad de errores de consola:", len(reales))
    assert not reales, "Se detectaron errores de consola"
    print("OK: registro, onboarding, malla, constructor con vínculos, generador, guardado, recarga, "
          "aislamiento y móvil")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
