"""Panel con un reloj de Quito, dos planes y tareas sintéticas, sin servidor.

AXE_CORE_JS=/ruta/axe.min.js python tests/e2e/test_hoy.py [directorio_de_capturas]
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
BASE = "https://panel.invalid"
MUESTRA = """
import {panelHoy, conectarHoy} from "./js/hoy.js";
import {montarProximaClase} from "./js/proxima-clase.js";
import {agenda, conectarAgenda} from "./js/fechas.js";
const app = document.querySelector("main");
const modo = location.search.slice(1);
const periodo = "202620";
const horarios = [1,2,3,4].map(i=>({
  nombre:"Plan "+i, id:String(i), creado:"2027-01-0"+i+"T00:00:00Z",
  historico:i===3||modo==="vacio", simulacion:i===4, periodo,
}));
const datos = [
  ["tarea","Ejercicios de límites","2027-01-10","12:00"],
  ["entrega","Informe del laboratorio","2027-01-10","23:00"],
  ["examen","Primer parcial","2027-01-10","21:00"],
  ["examen","Evaluación de lectura","2027-01-12","08:00"],
  ["tarea","Práctica anterior","2027-01-08","14:00",true],
  ["evento","Tutoría","2027-01-11","14:30"],
];
const semestre = modo==="error" ? null : {eventos:modo==="vacio"?[]:
  datos.map(([tipo,titulo,fecha,hora,hecho=false],i)=>({
    id:crypto.randomUUID(),tipo,titulo,fecha,hora,hecho,materia:i%2?"SYN 1001":"MAT 1201",
  }))};
const api = {horario:async id=>({...horarios.find(h=>h.id===id),detalle:{
  valido:true,secciones:[{codigo:"SYN 100"+id, nombre:"Cálculo diferencial",nrc:"500"+id,
    lugar:"Aula de prueba",componente:"Clase",reuniones:[{dia:0,inicio:"08:00",fin:"09:30"}]}]}})};
app.innerHTML = panelHoy({nombre:"Daniela",semestre,horarios,periodo}) + agenda(periodo);
conectarHoy(app, semestre);
await montarProximaClase(app.querySelector("#proxima-clase"), {horarios,periodo,api});
conectarAgenda(app);
"""


def servir(ruta):
    recurso = (PUBLIC / urlsplit(ruta.request.url).path.lstrip("/")).resolve()
    if recurso == PUBLIC:
        html = (PUBLIC / "index.html").read_text().split("<body>")[0]
        html += '<body><main id="app"></main><script type="module" src="muestra.js"></script></body></html>'
        ruta.fulfill(body=html, content_type="text/html")
    elif recurso == PUBLIC / "muestra.js":
        ruta.fulfill(body=MUESTRA, content_type="text/javascript")
    elif recurso.is_relative_to(PUBLIC) and recurso.is_file():
        ruta.fulfill(path=recurso)
    else:
        ruta.abort()


def revisar(page, nombre, destino):
    for ancho, alto, modo in ((320, 568, "dark"), (390, 844, "light"), (768, 1024, "dark"), (1280, 900, "light")):
        page.set_viewport_size({"width": ancho, "height": alto})
        page.emulate_media(color_scheme=modo)
        expect(page.locator("html")).to_have_attribute("data-tema", "oscuro" if modo == "dark" else "claro")
        resultado = page.evaluate(MEDIR)
        assert not resultado["hallazgos"], (nombre, ancho, resultado["hallazgos"])
        assert resultado["desborde"] == 0
        if ancho <= 720:
            assert page.locator(".hoy-panel :is(a,select,summary,button):visible").evaluate_all(
                """nodos => nodos.every(el=>{
                  const {width,height}=el.getBoundingClientRect();
                  const legible = !el.matches("select") || parseFloat(getComputedStyle(el).fontSize)>=16;
                  return width>=44 && height>=44 && legible;
                })"""
            )
        if destino:
            page.screenshot(path=destino / f"{nombre}-{ancho}.png", full_page=True)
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
        page.set_default_timeout(6000)
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.clock.install(time=datetime(2027, 1, 10, 18, 30, tzinfo=UTC))
        page.goto(BASE + "/")
        expect(page.get_by_role("heading", name="Hola, Daniela")).to_be_visible()
        expect(page.locator(".hoy-dia li")).to_have_count(2)
        expect(page.locator(".hoy-dia")).to_contain_text("Atrasada")
        expect(page.locator(".hoy-examenes li")).to_have_count(2)
        expect(page.get_by_text("Primer parcial", exact=True)).to_have_count(1)
        expect(page.locator(".sm-resumen")).to_contain_text("5 pendientes")
        expect(page.locator("#pc-horario option")).to_have_count(2)
        expect(page.locator(".pc-ficha")).to_contain_text("SYN 1002")
        page.select_option("#pc-horario", "1")
        expect(page.locator(".pc-ficha")).to_contain_text("SYN 1001")
        expect(page.locator("#pc-enlace")).to_have_attribute("href", "#/horarios?id=1")
        expect(page.locator(".suscripcion summary")).to_be_visible()
        revisar(page, "hoy", destino)
        page.clock.fast_forward(11 * 60 * 60 * 1000)
        expect(page.locator(".hoy-cabecera time")).to_have_attribute("datetime", "2027-01-11")
        expect(page.locator(".hoy-dia")).to_contain_text("Tutoría")
        expect(page.locator(".hoy-examenes li")).to_have_count(1)
        expect(page.locator("#pc-horario")).to_have_value("1")
        page.goto(BASE + "/?vacio")
        expect(page.locator(".hoy-sin-clase a")).to_have_attribute("href", "#/horarios")
        expect(page.locator(".sm-resumen a")).to_have_attribute("href", "#/semestre")
        revisar(page, "inicio", destino)
        page.goto(BASE + "/?error")
        expect(page.locator(".sm-resumen")).to_contain_text("No se pudo cargar")
        expect(page.locator(".pc-ficha")).to_contain_text("SYN 1002")
        expect(page.locator(".sm-resumen a")).to_contain_text("Reintentar")
        assert not errores, errores
        navegador.close()


if __name__ == "__main__":
    main()
