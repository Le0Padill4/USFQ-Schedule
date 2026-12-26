"""Flujo personal y revisión de accesibilidad de Mi semestre en FastAPI sintético de loopback."""

from __future__ import annotations

import os
import re
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_accesibilidad_v3 import MEDIR, contexto_local  # noqa: E402
from test_web_cuentas import registrar  # noqa: E402


def auditar(page, destino, fase):
    for ancho, alto, modo in ((1280, 900, "light"), (768, 1024, "dark"), (375, 812, "light"), (320, 740, "dark")):
        page.set_viewport_size({"width": ancho, "height": alto})
        page.emulate_media(color_scheme=modo)
        if fase == "proxima":
            page.locator("#proxima-clase").evaluate("n => n.scrollIntoView({block: 'center'})")
        elif fase != "actividad":
            page.evaluate("window.scrollTo(0, 0)")
        r = page.evaluate(MEDIR)
        print(fase, ancho, r["tema"], r["desborde"], [x["id"] for x in r["hallazgos"]])
        page.screenshot(path=str(destino / f"semestre-{fase}-{ancho}.png"), full_page=ancho >= 1024)
        assert not r["hallazgos"] and r["desborde"] == 0, r
    page.set_viewport_size({"width": 1280, "height": 900})
    page.emulate_media(color_scheme="light")


def guardar(page, **campos):
    formulario = page.locator("#sm-form")
    for nombre, valor in campos.items():
        campo = formulario.locator(f"[name={nombre}]")
        if nombre in ("tipo", "estado"):
            campo.select_option(valor)
        else:
            campo.fill(valor)
    formulario.locator("[type=submit]").click()


def actividad(page, titulo, tipo="tarea", **datos):
    page.click("#sm-agregar")
    guardar(page, titulo=titulo, tipo=tipo, materia="MAT 1201", fecha="2027-03-26", hora="09:30", **datos)
    expect(page.locator("#sm-form")).not_to_be_visible()


def recorrer(page, destino):
    expect(page.locator("#sm-agregar")).to_be_visible()
    expect(page.locator("#sm-exportar")).to_be_disabled()
    page.click("#sm-agregar")
    dialogo = page.locator(".sm-editor")
    expect(dialogo).to_be_visible()
    dialogo.locator("input[name=titulo]").fill("Entrega del proyecto")
    dialogo.locator("input[name=materia]").fill("MAT 1201")
    dialogo.locator("input[name=hora]").fill("09:30")
    dialogo.locator("select[name=tipo]").select_option("entrega")
    dialogo.locator("input[name=fecha]").fill("2027-03-26")
    dialogo.locator("input[name=aviso]").fill("30")
    dialogo.locator("input[name=peso]").fill("40")
    dialogo.locator("input[name=nota]").fill("80")
    dialogo.locator("input[name=titulo]").focus()
    auditar(page, destino, "actividad")
    guardar(page)
    expect(page.locator(".sm-fila")).to_have_count(1)
    actividad(page, "Parcial de cálculo", "examen", peso="60")
    actividad(page, "Resolver ejercicios <b>")
    expect(page.locator(".sm-actividad b")).to_have_count(0)
    page.locator("[data-editar]").last.click()
    guardar(page, peso="0.01")
    expect(page.locator("#sm-form-error")).to_contain_text("100 %")
    guardar(page, peso="0", titulo="Resolver ejercicios")
    expect(page.locator(".sm-fila")).to_have_count(3)
    page.locator("[data-hecho]").last.click()
    expect(page.locator('[data-estado="hecha"]')).to_have_count(1)
    page.select_option("#sm-estado", "pendientes")
    expect(page.locator(".sm-fila")).to_have_count(2)
    with page.expect_download() as descarga:
        page.click("#sm-exportar")
    texto = descarga.value.path().read_text()
    assert texto.count("BEGIN:VEVENT") == 2 and texto.count("BEGIN:VALARM") == 1
    assert "TRIGGER:-PT30M" in texto and "20270326T143000Z" in texto and "Resolver ejercicios" not in texto
    page.select_option("#sm-estado", "todas")
    expect(page.locator(".toast")).to_have_count(0, timeout=8000)
    auditar(page, destino, "agenda")
    page.click('[data-vista="calendario"]')
    page.click('[data-mes="1"]')
    page.locator(".sm-cuadricula button").first.click()
    expect(page.locator('.sm-cuadricula [aria-pressed="true"]')).to_have_count(1)
    page.click("#sm-agregar")
    dia = page.locator(".sm-cuadricula [aria-pressed=true]").get_attribute("data-dia")
    expect(page.locator('#sm-form [name="fecha"]')).to_have_value(dia)
    guardar(page, titulo="Tutoría", tipo="evento", hora="08:00")
    expect(page.locator(".sm-lista")).to_contain_text("Tutoría")
    expect(page.locator(".toast")).to_have_count(0, timeout=8000)
    auditar(page, destino, "calendario")
    page.click('[data-vista="notas"]')
    page.click("[data-meta]")
    page.fill('#sm-form [name="objetivo"]', "85")
    expect(page.locator("#sm-calculo")).to_contain_text("88,34/100")
    guardar(page, asistencia="75")
    expect(page.locator(".sm-medidas")).to_contain_text("88,34/100")
    page.click("[data-asistencia]")
    guardar(page, fecha="2027-03-22", estado="presente")
    expect(page.locator("[data-clase]")).to_have_count(1)
    page.click("[data-asistencia]")
    guardar(page, fecha="2027-03-23", estado="falta")
    expect(page.locator(".sm-medidas")).to_contain_text("Estás por debajo")
    page.locator("[data-clase]").first.click()
    guardar(page, estado="justificada")
    expect(page.locator(".sm-medidas")).to_contain_text("1 justificada")
    expect(page.locator(".toast")).to_have_count(0, timeout=8000)
    auditar(page, destino, "notas")
    page.locator("[data-clase]").first.click()
    page.click("[data-borrar]")
    page.click("[data-volver]")
    page.click("[data-borrar]")
    page.click("[data-confirmar]")
    expect(page.locator("[data-clase]")).to_have_count(1)


def proxima_clase(page, base, destino):
    # En el catálogo sintético solo MAT 1201 tiene clase a las 08:00 del lunes.
    page.goto(base + "/#/generar")
    for codigo in ("ESP 1001", "CMP 1001", "ECN 1001", "MAT 1401"):
        page.select_option(f"select[name='m:{codigo}']", "req")
    page.select_option("select[name='m:MAT 1201']", "opt")
    page.click("#btn-generar")
    for posicion in (1, 2):
        boton = page.locator(f"[data-guardar='{posicion}']")
        boton.click()
        expect(boton).to_have_text("Guardado")
    page.clock.set_fixed_time(datetime(2027, 1, 11, 12, 30, tzinfo=UTC))
    page.goto(base + "/#/panel")
    selector = page.locator("#pc-horario")
    expect(selector.locator("option")).to_have_count(2)
    ids = selector.locator("option").evaluate_all("opciones => opciones.map(o => o.value)")
    materias = set()
    for horario in ids:
        selector.select_option(horario)
        expect(page.locator("#pc-enlace")).to_have_attribute("href", "#/horarios?id=" + horario)
        ficha = page.locator(".pc-ficha")
        expect(ficha).to_be_visible()
        materias.add(ficha.locator("b").inner_text().split(" · ")[0])
    assert materias == {"MAT 1201", "ESP 1001"}, materias
    expect(page.locator(".toast")).to_have_count(0, timeout=8000)
    auditar(page, destino, "proxima")


def main():
    base = os.environ["USFQ_WEB_URL"].rstrip("/")
    if not re.fullmatch(r"https://127\.0\.0\.1:\d{1,5}", base):
        raise ValueError("Usa un backend de pruebas local en HTTPS")
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/playwright")
    destino.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        navegador = pw.chromium.launch()
        contexto = contexto_local(navegador, base)
        estado = contexto.request.get(base + "/ready", max_redirects=0).json()
        if estado.get("entorno") != "test" or estado.get("fuente") != "synthetic":
            raise ValueError("Se requieren datos sintéticos y entorno de pruebas")
        page = contexto.new_page()
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.goto(base + "/#/entrar")
        page.click("#visitar")
        page.click("[data-carrera='1CMP']")
        page.click("#f-apr button[type=submit]")
        expect(page.locator(".panel-grid")).to_be_visible()
        page.goto(base + "/#/semestre")
        expect(page.locator(".sm-privacidad")).to_contain_text("Visita temporal")
        actividad(page, "Prueba sin cuenta")
        page.goto(base + "/#/panel")
        expect(page.locator(".sm-resumen")).to_contain_text("Prueba sin cuenta")
        page.reload()
        expect(page.locator("#visitar")).to_be_visible()
        registrar(page, base, "demo.agenda." + secrets.token_hex(4), "Agenda", "Demo-" + secrets.token_hex(16))
        page.click("[data-carrera='1CMP']")
        page.click("#f-apr button[type=submit]")
        expect(page.locator(".panel-grid")).to_be_visible()
        page.goto(base + "/#/semestre")
        recorrer(page, destino)
        page.reload()
        expect(page.locator(".sm-fila")).to_have_count(4)
        otra = contexto.new_page()
        otra.goto(base + "/#/semestre")
        expect(otra.locator(".sm-fila")).to_have_count(4)
        actividad(page, "Proyecto")
        otra.click("#sm-agregar")
        guardar(otra, titulo="Conflicto", hora="18:00")
        expect(otra.locator("[data-recargar]")).to_be_visible()
        expect(otra.locator('[name="titulo"]')).to_have_value("Conflicto")
        otra.click("[data-recargar]")
        expect(otra.locator(".sm-fila")).to_have_count(5)
        page.goto(base + "/#/panel")
        expect(page.locator(".sm-resumen")).to_contain_text("4 pendientes")
        proxima_clase(page, base, destino)
        assert not errores, errores
        navegador.close()
    print("OK semestre, visita, ponderaciones, asistencia, ICS, concurrencia y próxima clase")


if __name__ == "__main__":
    main()
