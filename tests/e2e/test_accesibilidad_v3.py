"""Auditoría en Chromium. Requiere FastAPI + catálogo sintético local y axe-core local.

    AXE_CORE_JS=/ruta/axe.min.js USFQ_WEB_URL=https://127.0.0.1:18763 \
        python tests/e2e/test_accesibilidad_v3.py [informe.json]

No sustituye la revisión manual de teclado, foco, lectores de pantalla y zoom.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

PANTALLAS = ((1280, 900), (768, 1024), (375, 812))
MEDIR = """async () => {
  await document.fonts.ready;
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const {violations, incomplete} = await axe.run(document, {
    runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]},
    resultTypes: ["violations", "incomplete"]
  });
  return {
    ancho: innerWidth, tema: document.documentElement.dataset.tema, axe: axe.version,
    desborde: document.documentElement.scrollWidth - innerWidth,
    revision: Object.fromEntries(incomplete.map(r => [r.id, r.nodes.length])),
    hallazgos: violations.map(({id, nodes}) => ({
      id, n: nodes.length, ejemplos: nodes.slice(0, 8).map(n => ({
        selector: n.target, detalle: n.failureSummary
      }))
    }))
  };
}"""


def auditar(page, base: str, registros: list, alta_admin=None):
    def abrir(ruta, selector):
        page.goto(f"{base}/#/{ruta}")
        expect(page.locator(selector).first).to_be_visible(timeout=15000)

    def medir(nombre):
        expect(page.locator(".toast")).to_have_count(0, timeout=10000)
        for ancho, alto in PANTALLAS:
            page.set_viewport_size({"width": ancho, "height": alto})
            for modo, tema in (("light", "claro"), ("dark", "oscuro")):
                page.emulate_media(color_scheme=modo)
                expect(page.locator("html")).to_have_attribute("data-tema", tema)
                r = page.evaluate(MEDIR)
                registros.append({"vista": nombre, **r})
                print(nombre, ancho, tema, r["desborde"], {v["id"]: v["n"] for v in r["hallazgos"]}, flush=True)

    for ruta, selector in (
        ("entrar", "#f-entrar"), ("recuperar", "#f-recuperar"), ("terminos", 'h1:has-text("Términos")'),
        ("privacidad", 'h1:has-text("privacidad")'), ("registro", "#f-reg"),
    ):
        abrir(ruta, selector)
        medir(ruta)

    nombre = f"demo.axe.{secrets.token_hex(5)}"
    clave = "Demo-" + secrets.token_hex(16)
    for campo, valor in [("usuario", nombre), ("nickname", "Demo"), ("password", clave), ("password2", clave)]:
        page.fill(f"#f-reg [name={campo}]", valor)
    page.click("#f-reg button[type=submit]")
    expect(page.locator("#buscar-carrera")).to_be_visible()
    if alta_admin:
        alta_admin(nombre)
    medir("carreras")
    page.click("[data-carrera='1CMP']")
    for codigo in ("ESL 0001", "ESL 0002", "ESL 0003"):
        page.check(f"input[name=apr][value='{codigo}']")
    medir("aprobadas")
    page.click("#f-apr button[type=submit]")
    expect(page.locator(".panel-grid")).to_be_visible()
    medir("panel")
    page.click("#asis-boton")
    expect(page.locator("#asis-form")).to_be_visible()
    medir("gaston")
    page.click("#asis-cerrar")
    abrir("perfil", "#f-clave")
    medir("perfil")
    abrir("malla", "#buscar-malla")
    medir("malla")
    page.click(".tile[data-c='ESL 0005']")
    expect(page.locator(".drawer")).to_be_visible()
    medir("materia")
    abrir("clases", "#panel-sel")
    medir("clases")
    page.fill("#buscar", "MAT 1201")
    page.locator("button[data-elegir]").first.click()
    expect(page.locator("#guardar-sel")).to_be_visible()
    medir("seleccion")
    abrir("oferta", "#q-oferta")
    medir("oferta")
    profesor = page.locator("[data-docente]").first.inner_text()
    page.click('[data-modo="docentes"]')
    expect(page.locator("#q-docente")).to_be_visible()
    page.fill("#q-docente", profesor)
    expect(page.locator("[data-docente]").first).to_be_visible()
    medir("docentes")
    page.locator("[data-docente]").first.click()
    expect(page.locator("#t-docente")).to_be_visible()
    medir("docente")
    for vista, selector in (
        ("proyeccion", ".plan-semestre"), ("grafo", "#grafo-materia"), ("auditoria", "#auditoria"),
        ("gpa", "#gpa-form"), ("historial", "#archivo-historial"), ("carreras", "#otra-carrera"),
    ):
        abrir("plan" if vista == "proyeccion" else f"plan?ver={vista}", selector)
        if vista == "carreras":
            page.select_option(selector, "1MAC")
            expect(page.locator("#simulacion")).to_contain_text("1MAC")
        if vista == "grafo":
            page.select_option(selector, "ESL 0005")
            expect(page.locator("#grafo")).to_contain_text("ESL 0004")
        if vista == "historial":
            page.locator(selector).set_input_files({
                "name": "demo.csv", "mimeType": "text/csv", "buffer": b"codigo\nESP 1001\n",
            })
            expect(page.locator("[data-fila]").first).to_be_visible()
        medir("plan-" + vista)
    page.select_option("#tipo-estudio", "doble")
    expect(page.locator("#simulacion")).to_contain_text("Se requieren dos carreras presenciales")
    medir("doble")
    page.select_option("#tipo-estudio", "emprendimiento")
    expect(page.locator("#simulacion")).to_contain_text("15 créditos")
    medir("minor")
    abrir("reportar", "#f-reporte")
    medir("reportar")
    if alta_admin:
        page.reload()
        abrir("admin", "#tabla-snapshots")
        medir("admin")
    abrir("generar", "#btn-generar")
    medir("generar")
    for codigo in ("ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001"):
        page.select_option(f"select[name='m:{codigo}']", "req")
    page.select_option("select[name='m:MAT 1401']", "opt")
    page.click("#btn-generar")
    expect(page.locator(".resultado").first).to_be_visible(timeout=60000)
    medir("resultados")
    for posicion in (1, 2):
        boton = page.locator(f"[data-guardar='{posicion}']")
        boton.click()
        expect(boton).to_have_text("Guardado")
    abrir("horarios", "#btn-comparar")
    for i in (0, 1):
        page.locator(".sel-comparar").nth(i).check()
    page.click("#btn-comparar")
    expect(page.locator(".comparacion").first).to_be_visible()
    medir("comparacion")
    page.locator(".lista a").first.click()
    page.click("details.exportar summary")
    expect(page.locator("#f-ics")).to_be_visible()
    medir("calendario")


def ejecutar(alta_admin=None):
    base = os.environ["USFQ_WEB_URL"].rstrip("/")
    if not re.fullmatch(r"https://127\.0\.0\.1:\d{1,5}", base):
        raise ValueError("Usa una instancia sintética HTTPS de loopback")
    registros = []
    with sync_playwright() as pw:
        navegador = pw.chromium.launch()
        contexto = navegador.new_context(ignore_https_errors=True, reduced_motion="reduce", locale="es-EC")
        contexto.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
        listo = contexto.request.get(base + "/ready", max_redirects=0).json()
        if listo.get("entorno") != "test" or listo.get("fuente") != "synthetic" or not listo.get("plataforma"):
            raise ValueError("Se requiere la plataforma de pruebas con datos sintéticos")
        page = contexto.new_page()
        page.add_init_script(path=os.environ["AXE_CORE_JS"])
        try:
            auditar(page, base, registros, alta_admin)
        finally:
            navegador.close()
            if len(sys.argv) == 2:
                Path(sys.argv[1]).write_text(json.dumps(registros, indent=2, ensure_ascii=False), encoding="utf-8")
    fallos = [r for r in registros if r["hallazgos"] or r["desborde"] > 0]
    print(f"{len(registros)} combinaciones, {len(fallos)} con hallazgos o desborde")
    assert not fallos, fallos[:2]


if __name__ == "__main__":
    ejecutar()
