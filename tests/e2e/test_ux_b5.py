"""E2E del bloque 5 (Playwright): sistema de diseño, onboarding multicarrera, panel, malla, oferta y docentes,
calendario .ics, estados de la interfaz y accesibilidad. Cuenta sintética; adaptador de desarrollo.

    python tests/e2e/test_ux_b5.py [carpeta_capturas]
"""
from __future__ import annotations

import re
import secrets
import sys
from datetime import date
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_web_cuentas import arrancar, opciones_contexto, registrar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"
BYDAY = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


MEDIR = "[document.documentElement.scrollWidth, window.innerWidth]"


def sin_desborde(page, donde):
    ancho = page.evaluate(MEDIR)
    assert ancho[0] <= ancho[1] + 1, f"{donde}: la página se desborda horizontalmente {ancho}"
    if ancho[1] < 500:
        # Las fuentes cambian entre sistemas: DejaVu Sans (Linux, CI) es más ancha que Segoe UI (Windows).
        # Se repite la medición con una fuente ancha para que el desborde aparezca en cualquier sistema.
        estilo = page.add_style_tag(content='*{font-family:Verdana,"DejaVu Sans",sans-serif !important}')
        ancho = page.evaluate(MEDIR)
        estilo.evaluate("e => e.remove()")
        assert ancho[0] <= ancho[1] + 1, f"{donde}, fuente ancha: la página se desborda horizontalmente {ancho}"


A11Y = """() => {
  const visible = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden";
  const fallos = [];
  for (const e of document.querySelectorAll("input:not([type=hidden]), select, textarea")) {
    if (!visible(e)) continue;
    if (!((e.labels && e.labels.length) || e.getAttribute("aria-label") || e.getAttribute("aria-labelledby")))
      fallos.push("control sin nombre: " + e.outerHTML.slice(0, 90));
  }
  for (const e of document.querySelectorAll("button, a[href]")) {
    if (!visible(e)) continue;
    if (!((e.innerText || "").trim() || e.getAttribute("aria-label") || e.getAttribute("title") ||
          e.querySelector("img[alt]:not([alt=''])")))
      fallos.push("botón o enlace sin nombre: " + e.outerHTML.slice(0, 90));
  }
  for (const i of document.querySelectorAll("img")) if (!i.hasAttribute("alt")) fallos.push("img sin alt: " + i.src);
  const ids = [...document.querySelectorAll("[id]")].map((e) => e.id);
  for (const d of new Set(ids.filter((x, i) => ids.indexOf(x) !== i))) fallos.push("id duplicado: " + d);
  if (document.querySelectorAll("main h1").length !== 1) fallos.push("main debe tener un único h1");
  return fallos;
}"""


def revisar_a11y(page, donde):
    """Heurísticas automáticas (no reemplazan una auditoría manual ni axe-core)."""
    fallos = page.evaluate(A11Y)
    assert not fallos, f"{donde}: {fallos}"


def revisar_ics(texto: str, desde: str, hasta: str) -> int:
    assert texto.startswith("BEGIN:VCALENDAR\r\n") and texto.endswith("END:VCALENDAR\r\n"), texto[:80]
    assert "\n" not in texto.replace("\r\n", ""), "solo CRLF"
    for linea in texto.split("\r\n"):
        assert len(linea.encode()) <= 75, linea
    desplegado = texto.replace("\r\n ", "")
    eventos = desplegado.split("BEGIN:VEVENT")[1:]
    assert eventos
    for ev in eventos:
        inicio = re.search(r"DTSTART;TZID=America/Guayaquil:(\d{8})T(\d{4})00", ev)
        regla = re.search(r"RRULE:FREQ=WEEKLY;BYDAY=(\w\w);UNTIL=(\d{8})T045959Z", ev)
        assert inicio and regla, ev
        dia = date(int(inicio[1][:4]), int(inicio[1][4:6]), int(inicio[1][6:]))
        assert BYDAY[dia.weekday()] == regla[1], ev  # el primer evento cae en su día de la semana
        assert desde <= dia.isoformat() <= hasta, ev
        assert "SUMMARY:" in ev and "(NRC " in ev
    return len(eventos)


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    errores: list[str] = []
    sufijo = secrets.token_hex(3)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1366, "height": 900}, locale="es-EC"),
                                  accept_downloads=True)
            page = ctx.new_page()
            page.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errores.append(str(e)))
            page.on("dialog", lambda d: (errores.append("diálogo nativo: " + d.message), d.dismiss()))

            # 1. Onboarding multicarrera: buscar por nombre (sin tildes), código y colegio; estado vacío.
            registrar(page, base, f"demo.b5.{sufijo}", "Dani", "clave-sintetica-" + sufijo)
            conteo = page.locator("#conteo-carreras")
            expect(conteo).to_have_text(re.compile(r"^\d+ carreras$"))
            total = page.locator("[data-carrera]").count()
            assert total >= 60, total
            page.fill("#buscar-carrera", "psicologia")
            expect(page.locator("[data-carrera='1PSC']")).to_be_visible()
            expect(conteo).to_contain_text(f"de {total} carreras")
            page.fill("#buscar-carrera", "")
            page.select_option("#colegio", "Colegio de Ciencias de la Salud")
            expect(page.locator("#lista-carreras [data-carrera='1MED']")).to_be_visible()
            expect(page.locator("#lista-carreras [data-carrera='1CMP']")).to_have_count(0)
            page.fill("#buscar-carrera", "zzzz")
            expect(page.locator("#lista-carreras")).to_contain_text("No hay carreras que coincidan")
            page.click("#limpiar-carreras")
            expect(page.locator("#buscar-carrera")).to_be_focused()
            expect(page.locator("[data-carrera]")).to_have_count(total)
            page.fill("#buscar-carrera", "1cmp")
            expect(page.locator("[data-carrera]")).to_have_count(1)
            expect(page.locator("[data-carrera='1CMP'] .tag")).to_have_text("Verificada a mano")
            revisar_a11y(page, "onboarding: carrera")
            page.screenshot(path=str(CAPTURAS / "b5-01-onboarding-busqueda.png"))
            page.click("[data-carrera='1CMP']")

            # 2. Versión y procedencia de la malla; búsqueda y «marcar semestre» en aprobadas.
            expect(page.get_by_role("heading", name="¿Qué materias ya aprobaste?")).to_be_visible()
            ficha = page.locator(".ficha-malla")
            expect(ficha).to_contain_text("Versión de la malla")
            expect(ficha).to_contain_text(re.compile(r"malla pública del \d{4}-\d{2}-\d{2}"))
            expect(ficha.locator("a")).to_have_attribute("href", re.compile(r"codigoCarrera=1CMP"))
            resumen = page.locator("#resumen-apr")
            expect(resumen).to_have_text("0 materias marcadas · 0 créditos")
            revisar_a11y(page, "onboarding: aprobadas")
            primer = page.locator("fieldset.sem").first
            primer.locator("[data-sem-todo]").click()
            expect(resumen).not_to_have_text("0 materias marcadas · 0 créditos")
            expect(primer.locator("[data-sem-todo]")).to_have_text("Desmarcar el semestre")
            primer.locator("[data-sem-todo]").click()
            expect(resumen).to_have_text("0 materias marcadas · 0 créditos")
            page.fill("#buscar-apr", "ESL")
            expect(page.locator("label.check:visible input[name=apr]")).to_have_count(
                page.locator("input[name=apr][value^='ESL']").count())
            for c in ("ESL 0001", "ESL 0002", "ESL 0003"):
                page.check(f"input[name=apr][value='{c}']")
            page.fill("#buscar-apr", "no existe ninguna")
            expect(page.locator("#apr-vacio")).to_be_visible()
            page.fill("#buscar-apr", "")
            expect(resumen).to_contain_text("3 materias marcadas")
            page.screenshot(path=str(CAPTURAS / "b5-02-onboarding-aprobadas.png"))
            page.click("form#f-apr button[type=submit]")

            # 3. Panel: período, avance por semestre y estado vacío de horarios.
            expect(page.get_by_role("heading", name="Hola, Dani")).to_be_visible()
            barra = page.locator(".avance [role=progressbar]").first
            expect(barra).to_have_attribute("aria-label", re.compile(r"de \d+ créditos"))
            expect(page.locator(".panel-grid")).to_contain_text("tienen NRC en este período")
            expect(page.locator("main")).to_contain_text("Todavía no guardaste horarios")
            expect(page.locator("main .lista")).to_have_count(0)  # una sola .lista por vista (otras E2E lo asumen)
            page.screenshot(path=str(CAPTURAS / "b5-03-panel.png"), full_page=True)

            # 4. Saltar al contenido sin cambiar la ruta.
            page.locator("a.brand").focus()
            page.keyboard.press("Shift+Tab")  # el enlace es lo primero enfocable de la página
            expect(page.locator("#saltar")).to_be_focused()
            assert page.locator("#saltar").bounding_box()["y"] >= 0, "visible al recibir el foco"
            page.keyboard.press("Enter")
            expect(page.locator("#app")).to_be_focused()
            assert page.url.endswith("#/panel"), page.url

            # 5. Malla: búsqueda sin tildes, filtros con aria-pressed y detalle con foco y Escape.
            page.click("nav >> text=Malla")
            page.fill("#buscar-malla", "calculo")
            expect(page.locator("#conteo-malla")).to_contain_text("materias coinciden")
            visibles = page.locator(".tile:visible")
            assert visibles.count() >= 1 and all("lculo" in t for t in visibles.all_inner_texts())
            expect(page.locator("[data-f='todas']")).to_have_attribute("aria-pressed", "true")
            visibles.first.click()
            expect(page.locator("#det-t")).to_be_focused()
            page.keyboard.press("Escape")
            expect(page.locator(".drawer")).to_have_count(0)
            expect(page.locator(".tile:visible").first).to_be_focused()

            # 6. Oferta y docentes: toda la oferta, filtros, enlace a un docente y búsqueda de docentes.
            page.click("nav >> text=Oferta y docentes")
            conteo_of = page.locator("#conteo-oferta")
            expect(conteo_of).to_contain_text(re.compile(r"\d+ NRC en \d+ materias"))
            page.fill("#q-oferta", "MAT 1201")
            expect(page.locator("#res-oferta .course .code").first).to_have_text("MAT 1201")
            n_todos = int(conteo_of.inner_text().split()[0])
            page.check("#cupo-oferta")
            expect(conteo_of).not_to_have_text("")
            assert int(conteo_of.inner_text().split()[0]) <= n_todos
            page.uncheck("#cupo-oferta")
            page.select_option("#dia-oferta", "0")
            expect(conteo_of).to_contain_text("NRC en")
            docente = page.locator("#res-oferta [data-docente]").first
            nombre = docente.inner_text()
            docente.click()
            expect(page.locator("#t-docente")).to_have_text(nombre)
            expect(page.locator("#t-docente")).to_be_focused()
            expect(page.locator("#res-oferta .cal figcaption")).to_contain_text("Calendario semanal")
            expect(page.locator("[data-modo='docentes']")).to_have_attribute("aria-pressed", "true")
            page.screenshot(path=str(CAPTURAS / "b5-04-docente.png"), full_page=True)
            page.click("#volver-docentes")
            page.fill("#q-docente", nombre.split()[-1])
            expect(page.locator("#res-oferta [data-docente]").first).to_be_visible()
            page.fill("#q-docente", "x")
            expect(page.locator("#res-oferta")).to_contain_text("al menos dos letras")

            # 7. Generar y guardar un horario; exportarlo a .ics y probar el modal accesible.
            page.click("nav >> text=Generar")
            for c in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
                page.select_option(f"select[name='m:{c}']", "req")
            page.click("#btn-generar")
            expect(page.locator(".resultado").first).to_be_visible(timeout=60000)
            page.locator("[data-guardar='1']").click()
            expect(page.locator("[data-guardar='1']")).to_have_text("Guardado")
            page.click("nav >> text=Panel")
            expect(page.locator("#ultimo-horario .cal")).to_be_visible()
            page.click("nav >> text=Mis horarios")
            page.locator(".lista a").first.click()
            expect(page.locator("#det")).to_contain_text("sigue siendo válido")
            lista_cal = page.locator("#det .cal ul.sr-only li")
            expect(lista_cal.first).to_contain_text(re.compile(r"de \d\d:\d\d a \d\d:\d\d"))
            page.click(".exportar summary")
            formulario = page.locator("#f-ics")
            formulario.locator("[name=desde]").fill("2027-01-11")
            formulario.locator("[name=hasta]").fill("2027-01-04")
            formulario.locator("button").click()
            expect(page.locator(".exportar .form-error")).to_contain_text("posterior")
            formulario.locator("[name=hasta]").fill("2027-05-07")  # fechas de prueba que escribe el usuario
            with page.expect_download() as info:
                formulario.locator("button").click()
            descarga = info.value
            assert descarga.suggested_filename.endswith(".ics"), descarga.suggested_filename
            texto_ics = Path(descarga.path()).read_bytes().decode("utf-8")
            assert "BEGIN:VALARM" not in texto_ics, "el recordatorio es opcional y viene apagado"
            eventos = revisar_ics(texto_ics, "2027-01-11", "2027-05-07")
            reuniones = page.locator("#det .cal ul.sr-only li").count()
            assert eventos == reuniones, (eventos, reuniones)
            page.screenshot(path=str(CAPTURAS / "b5-05-horario-ics.png"), full_page=True)
            borrar = page.locator("#borrar")
            borrar.click()
            modal = page.locator(".modal")
            expect(modal).to_be_visible()
            for _ in range(3):
                page.keyboard.press("Tab")
                assert page.evaluate("document.activeElement.closest('.modal') !== null"), "el foco salió del modal"
            page.keyboard.press("Escape")
            expect(modal).to_have_count(0)
            expect(borrar).to_be_focused()
            expect(page.locator(".lista a")).to_have_count(1)

            # 8. Perfil: carreras agrupadas por colegio con código y modalidad.
            page.click("nav >> text=Perfil")
            # Esperar a que la vista se pinte: en CI el perfil tarda más que en local.
            expect(page.get_by_role("heading", name="Perfil")).to_be_visible()
            assert page.locator("select[name=carrera] optgroup").count() >= 10
            expect(page.locator("select[name=carrera] option:checked")).to_have_text(re.compile(r"^1CMP · "))

            # 9. Estados: error con reintento y aviso sin conexión.
            page.route("**/api/v1/me/eligibility**", lambda r: r.abort())
            page.click("nav >> text=Malla")
            expect(page.locator(".estado-error")).to_contain_text("Sin conexión con el servidor")
            page.unroute("**/api/v1/me/eligibility**")
            page.click("[data-reintentar]")
            expect(page.locator(".tile").first).to_be_visible()
            ctx.set_offline(True)
            expect(page.locator("#banda-red")).to_be_visible()
            ctx.set_offline(False)
            expect(page.locator("#banda-red")).to_be_hidden()

            # 10. Escritorio y móvil: accesibilidad automática y ninguna vista se desborda horizontalmente.
            for ancho, alto in ((1366, 900), (375, 812)):
                page.set_viewport_size({"width": ancho, "height": alto})
                for ruta in ("/panel", "/malla", "/clases", "/oferta", "/generar", "/horarios", "/perfil"):
                    page.goto(base + "/#" + ruta)
                    expect(page.locator("main h1").first).to_be_visible()
                    expect(page.locator(".estado-carga")).to_have_count(0)
                    revisar_a11y(page, f"{ruta} ({ancho} px)")
                    sin_desborde(page, f"{ruta} ({ancho} px)")
                    if ruta == "/oferta" and ancho == 375:
                        page.screenshot(path=str(CAPTURAS / "b5-06-oferta-movil.png"))
            nav.close()
    finally:
        if proc:
            proc.terminate()
    reales = [e for e in errores if "Failed to load resource" not in e and "ERR_INTERNET_DISCONNECTED" not in e]
    assert not reales, reales
    print("OK: onboarding multicarrera (nombre, código, colegio, vacío, versión, semestre), panel, saltar al "
          "contenido, "
          "malla con búsqueda y foco, oferta y docentes, .ics válido, modal accesible, perfil agrupado, error con "
          "reintento, sin conexión y móvil sin desborde")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
