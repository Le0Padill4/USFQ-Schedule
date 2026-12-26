"""E2E del comparador de horarios (Playwright) con una cuenta sintética y el adaptador de desarrollo.

registro → 1CMP → generar sin viernes → guardar los dos mejores → Mis horarios: comparar (explicación,
tabla de créditos, días, huecos, docentes y preferencias cumplidas, calendarios lado a lado) → duplicar →
editar en el constructor (no modifica el guardado) → vista móvil sin desborde.

    python tests/e2e/test_comparador.py [carpeta_capturas]
"""
from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_web_cuentas import arrancar, opciones_contexto, registrar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CAPTURAS = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "capturas"


def main() -> int:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    base, proc = arrancar()
    sufijo = secrets.token_hex(3)
    errores: list[str] = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            ctx = nav.new_context(**opciones_contexto(viewport={"width": 1280, "height": 900}, locale="es-EC"))
            page = ctx.new_page()
            page.on("pageerror", lambda e: errores.append(str(e)))
            registrar(page, base, f"demo.comparar.{sufijo}", "Compara", "clave-sintetica-" + sufijo)
            page.click("[data-carrera='1CMP']")
            for c in ("ESL 0001", "ESL 0002", "ESL 0003"):
                page.check(f"input[name=apr][value='{c}']")
            page.click("form#f-apr button[type=submit]")
            expect(page.get_by_role("heading", name="Hola, Compara")).to_be_visible()

            page.click("nav >> text=Generar")
            for c in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"):
                page.select_option(f"select[name='m:{c}']", "req")
            page.check("input[name=bloq][value='4']")
            page.click("#guardar-pref")  # preferencias guardadas: el comparador dice cuáles se cumplen
            page.click("#btn-generar")
            expect(page.locator(".resultado").first).to_be_visible(timeout=60000)
            assert page.locator("[data-guardar]").count() >= 2, "se necesitan dos horarios para comparar"
            for i in ("1", "2"):
                page.locator(f"[data-guardar='{i}']").click()
                expect(page.locator(f"[data-guardar='{i}']")).to_have_text("Guardado")

            page.click("nav >> text=Mis horarios")
            boton = page.get_by_role("button", name="Comparar")
            expect(boton).to_be_disabled()
            page.locator(".sel-comparar").nth(0).check()
            page.locator(".sel-comparar").nth(1).check()
            expect(boton).to_be_enabled()
            boton.click()
            comp = page.locator(".comparacion")
            expect(comp.get_by_role("heading", name="Comparación")).to_be_visible()
            expect(comp.locator(".explicacion li").first).to_be_visible()
            expect(comp.locator(".cmp-ventajas dt")).to_have_count(3)
            for criterio in ("Días libres", "Huecos por semana", "Salida más tarde"):
                fila = comp.locator("tr", has_text=criterio)
                expect(fila.locator(".cmp-mejor").first).to_contain_text(re.compile("Mejor|Empate"))
            for fila in ("Créditos", "Días con clases", "Huecos por semana", "Docentes", "Días bloqueados libres"):
                expect(comp.locator("th[scope=row]", has_text=fila)).to_be_visible()
            celdas = comp.locator("tr", has_text="Días bloqueados libres").locator("td .tag")
            expect(celdas).to_have_count(2)
            assert celdas.all_inner_texts() == ["SÍ", "SÍ"] or celdas.all_inner_texts() == ["Sí", "Sí"], \
                celdas.all_inner_texts()
            expect(comp.locator(".comparar-calendarios .week")).to_have_count(2)
            assert "comparar=" in page.url  # enlace compartible dentro de la sesión
            expect(page.locator(".toast")).to_have_count(0, timeout=10000)
            page.screenshot(path=str(CAPTURAS / "comparador-escritorio.png"), full_page=True)

            # Duplicar y editar: el original no cambia.
            page.locator(".lista a").first.click()
            expect(page.locator("#det #borrar")).to_be_visible()  # el detalle reemplazó a la comparación
            nombre = page.locator("#det h2").inner_text()
            nrcs = page.locator("#det table.nrc tbody td.num").all_inner_texts()
            page.get_by_role("button", name="Duplicar").click()
            expect(page.locator("#det h2")).to_have_text(f"{nombre} (copia)")
            expect(page.locator(".lista li")).to_have_count(3)
            page.get_by_role("button", name="Editar en el constructor").click()
            expect(page.get_by_role("heading", name="Clases y NRC")).to_be_visible()
            for nrc in nrcs:
                expect(page.locator("#panel-sel")).to_contain_text(nrc)

            page.set_viewport_size({"width": 375, "height": 812})
            page.goto(base + "/#/horarios")
            page.locator(".sel-comparar").nth(0).check()
            page.locator(".sel-comparar").nth(2).check()
            page.get_by_role("button", name="Comparar").click()
            expect(page.locator(".comparacion")).to_be_visible()
            ancho = page.evaluate("document.documentElement.scrollWidth")
            assert ancho <= 375, f"la vista móvil desborda: {ancho}px"
            expect(comp.locator(".cmp-ventajas")).to_be_visible()
            assert comp.locator(".cmp-ventajas").evaluate("e => e.scrollWidth <= e.clientWidth")
            expect(page.locator(".toast")).to_have_count(0, timeout=10000)
            comp.locator(".cmp-ventajas").evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
            comp.locator(".cmp-ventajas").screenshot(path=str(CAPTURAS / "comparador-movil-ventajas.png"))
            # Casos deterministas, independientes del orden de los resultados del catálogo.
            datos = page.evaluate("""async () => {
              const {comparacionHtml} = await import("./js/comparar.js");
              const hora = (dia, inicio, fin) => ({dia, inicio, fin});
              const horario = (nombre, reuniones) => ({nombre, detalle: {secciones: [
                {nrc: "12345", codigo: "MAT 1000", reuniones, docentes: []}]}});
              const a = horario("Uno", [hora(0, "08:00", "09:00"), hora(0, "10:00", "11:00")]);
              const b = horario("Dos", [hora(1, "08:00", "10:00"), hora(2, "08:00", "10:00")]);
              const c = horario("Tres", [hora(2, "08:00", "11:00")]);
              function leer(lista) {
                const cont = document.createElement("div");
                cont.innerHTML = comparacionHtml(lista, {});
                return [...cont.querySelectorAll(".cmp-ventajas dd")].map(e => e.textContent);
              }
              const prueba = document.createElement("div");
              prueba.innerHTML = comparacionHtml([a, b, c], {});
              const diferencias = [...prueba.querySelectorAll(".cmp-delta")].map(e => e.textContent);
              return [leer([a, b, c]), leer([a, horario("Sin datos", [])]), diferencias];
            }""")
            libres, huecos, salida = datos[0]
            assert "Uno" in libres and "Tres" in libres and "Empate" in libres, libres
            assert "Dos" in huecos and "Tres" in huecos and "Empate" in huecos, huecos
            assert "Dos" in salida and "10:00" in salida and "Empate" not in salida, salida
            assert len(datos[1]) == 3 and all("Sin datos" in x for x in datos[1])
            # Dos pierde un día libre. Uno y Tres terminan una hora más tarde y Uno suma una hora de huecos.
            assert datos[2] == ["1 día menos", "+60 min", "+60 min", "+60 min"], datos[2]
            nav.close()
        if errores:
            print("Errores de página:", errores)
            return 1
        print("OK: comparador (explicación, métricas, preferencias cumplidas, calendarios, duplicar, editar, móvil)")
        return 0
    finally:
        if proc is not None:
            proc.terminate()


if __name__ == "__main__":
    sys.exit(main())
