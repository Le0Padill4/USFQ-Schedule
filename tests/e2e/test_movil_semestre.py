"""Regresión visual local de Mi semestre. Ejecutar con AXE_CORE_JS y Chromium.

    python tests/e2e/test_movil_semestre.py [directorio_de_capturas]

Sirve los módulos reales desde el disco con datos sintéticos y sin servidor.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_accesibilidad_v3 import MEDIR, contexto_local  # noqa: E402

PUBLIC = Path(__file__).resolve().parents[2] / "public"
BASE = "https://semestre.invalid"
VISTAS = """
import {vistaSemestre, resumenSemestre} from './js/semestre.js';
import {montarProximaClase} from './js/proxima-clase.js';
const app = document.querySelector('main');
const periodo = '202620';
const datos = {revision:0, asistencias:[], metas:[],
  eventos:['Práctica de funciones','Primer parcial','Proyecto de investigación'].map((titulo,i)=>({
    titulo, tipo:['tarea','examen','entrega'][i], fecha:'2027-01-1'+(i===2?4:1),
    id:crypto.randomUUID(), materia:'MAT 1201', hora:'11:30', aviso:30,
    hecho:i===0, peso:20, nota:i===0?85:null,
  }))};
const vacia = new URLSearchParams(location.search).has('vacia');
if (vacia) datos.eventos=[];
if(location.hash==='#panel'){
  const horarios=[1,2].map(i=>({id:String(i), nombre:'Mi horario '+i,periodo,creado:'2026-12-0'+i+'T12:00Z'}));
  const api={horario:async id=>({...horarios.find(h=>h.id===id),detalle:{valido:true,secciones:[{
    codigo:'SYN 100'+id,nrc:'500'+id,nombre:'Introducción al cálculo',lugar:'Aula de prueba',
    componente:'Laboratorio',reuniones:[{dia:0,inicio:'08:00',fin:'10:00'}]}]}})};
  app.innerHTML = '<div id="proxima-clase"></div>'+resumenSemestre(datos);
  await montarProximaClase(app.firstElementChild,{periodo,horarios:vacia?[]:horarios,api});
}else{
  const api={semestre:async ()=>datos, guardarSemestre:async (_,doc)=>({...doc,revision:doc.revision+1})};
  await vistaSemestre(app,{periodo,eleg:{materias:[]},visitante:false,api});
}
"""
# Comparamos las cajas y los estilos calculados para evitar diferencias de
# rasterizado entre capturas idénticas del cuadro de diálogo en Chromium.
ESTILOS = """() => Array.from(document.querySelectorAll('main *'), el=>{
  const s = getComputedStyle(el);
  return [el.getBoundingClientRect().toJSON(), ...Array.from(s, k=>s.getPropertyValue(k))];
})"""
MEDIDAS = """() => {
  const controles = document.querySelectorAll(
    ':is(.semestre, .pc-bloque, .sm-resumen) :is(button,select,input:not([type=checkbox]),a,.check)');
  return Array.from(controles).flatMap(el=>{
    const {width, height} = el.getBoundingClientRect();
    if (!width || !height) return [];
    const texto = el.matches('input, select') && parseFloat(getComputedStyle(el).fontSize)<16;
    // Incluso en 320 px, siete días en una sola fila, siempre con 44 px de alto.
    const minimo = el.hasAttribute('data-dia') && innerWidth < 375 ? 36 : 44;
    if (texto || height<44 || width<minimo) {
      return [[el.id || el.className || el.name, width, height, getComputedStyle(el).fontSize]];
    }
    return [];
  });
}"""


def servir(ruta):
    archivo = (PUBLIC / urlsplit(ruta.request.url).path.lstrip("/")).resolve()
    if archivo == PUBLIC:
        html = (PUBLIC / "index.html").read_text().split("<body>")[0]
        if "movil-semestre.css" not in html:
            html = html.replace("</head>", '<link rel="stylesheet" href="movil-semestre.css"></head>')
        html += '<body><main id="app"></main>'
        html += '<script type="module" src="muestra.js"></script></body></html>'
        ruta.fulfill(body=html, content_type="text/html")
    elif archivo == PUBLIC / "muestra.js":
        ruta.fulfill(body=VISTAS, content_type="text/javascript")
    elif archivo.is_relative_to(PUBLIC) and archivo.is_file():
        ruta.fulfill(path=archivo)
    else:
        ruta.abort()


def comprobar(page, nombre, destino):
    for ancho, alto, modo in (
        (320, 568, "dark"),
        (375, 812, "dark"),
        (390, 844, "light"),
        (768, 1024, "dark"),
        (1280, 900, "light"),
    ):
        page.set_viewport_size({"width": ancho, "height": alto})
        page.emulate_media(color_scheme=modo)
        page.mouse.move(0, 0)
        expect(page.locator("html")).to_have_attribute("data-tema", "oscuro" if modo == "dark" else "claro")
        resultado = page.evaluate(MEDIR)
        assert not resultado["hallazgos"], (nombre, ancho, resultado["hallazgos"])
        assert resultado["desborde"] == 0
        opciones = {"full_page": nombre != "actividad", "animations": "disabled"}
        if destino:
            page.screenshot(path=destino / f"{nombre}-{ancho}.png", **opciones)
        if ancho <= 720:
            fallos = page.evaluate(MEDIDAS)
            assert not fallos, (nombre, ancho, fallos)
            assert page.locator(".sm-editor[open]").evaluate_all("ds=>ds.every(d=>d.scrollWidth<=d.clientWidth)")
        else:
            enlace = page.locator('link[href$="movil-semestre.css"]')
            antes = page.evaluate(ESTILOS)
            enlace.evaluate("l=>l.disabled=true")
            assert antes == page.evaluate(ESTILOS), (nombre, ancho)
            enlace.evaluate("l=>l.disabled=false")
        print(nombre, ancho, resultado["tema"], "OK")


def main():
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if destino:
        destino.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        navegador = pw.chromium.launch()
        contexto = contexto_local(navegador, BASE)
        contexto.route("**/*", servir)
        page = contexto.new_page()
        page.clock.set_fixed_time(datetime(2027, 1, 11, 12, 30, tzinfo=UTC))
        page.goto(BASE + "/")
        expect(page.locator(".sm-dias button")).to_have_count(7)
        comprobar(page, "agenda", destino)
        page.click('[data-vista="calendario"]')
        page.click('[data-dia="2027-01-14"]')
        expect(page.locator(".sm-lista")).to_contain_text("Proyecto de investigación")
        comprobar(page, "calendario", destino)
        page.click("#sm-agregar")
        comprobar(page, "actividad", destino)
        page.set_viewport_size({"width": 320, "height": 568})
        page.fill("[name=titulo]", "Actividad de prueba")
        page.fill("[name=hora]", "11:45")
        page.click("#sm-form [type=submit]")
        expect(page.locator(".sm-lista")).to_contain_text("Actividad de prueba")
        expect(page.locator(".toast")).to_have_count(0, timeout=10000)
        page.click('[data-vista="notas"]')
        comprobar(page, "notas", destino)
        page.goto(BASE + "/?vista=panel#panel")
        page.select_option("#pc-horario", "1")
        expect(page.locator(".pc-ficha")).to_contain_text("SYN 1001")
        comprobar(page, "panel", destino)
        page.goto(BASE + "/?vacia")
        expect(page.locator("#sm-exportar")).to_be_disabled()
        comprobar(page, "sin-actividades", destino)
        page.goto(BASE + "/?vista=panel&vacia#panel")
        expect(page.locator(".pc-bloque")).to_contain_text("Mis horarios")
        comprobar(page, "sin-horario", destino)
        navegador.close()


if __name__ == "__main__":
    main()
