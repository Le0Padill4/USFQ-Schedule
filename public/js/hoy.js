// El Panel consulta los mismos registros y el mismo reloj de Quito que Mi semestre.
import {esc} from "./ui.js";
import {horariosElegibles} from "./proxima-clase.js";
import {estadoEvento, fechaQuito, semanaActual, sumarDias} from "./semestre-calculos.js";

const tipos = {tarea:"Tarea", entrega:"Entrega", evento:"Evento", examen:"Examen"};
const formato = opciones => {
  const local = new Intl.DateTimeFormat("es-EC", {timeZone:"UTC", day:"numeric", ...opciones});
  return dia => local.format(new Date(dia + "T12:00Z"));
};
const fechaLarga = formato({weekday:"long", month:"long"});
const fechaCorta = formato({month:"short"});
const fechaConAnio = formato({month:"short", year:"numeric"});
const plural = (n, texto) => n + " " + texto + (n === 1 ? "" : "s");

export function resumenDia(eventos, ahora = new Date()) {
  const fecha = fechaQuito(ahora), semana = semanaActual(eventos, ahora);
  const dia = [], examenes = [], otros = [];
  // Ya vienen en orden de vencimiento. Un examen de hoy tiene una sola ubicación.
  for (const e of semana.pendientes) {
    if (e.tipo === "examen" && estadoEvento(e, ahora) !== "atrasada") examenes.push(e);
    else if (e.fecha === fecha) dia.push(e);
    else otros.push(e);
  }
  return {fecha, semana, dia, examenes, otros};
}

function fila(e, hoy, ahora) {
  const atraso = estadoEvento(e, ahora) === "atrasada";
  const fecha = e.fecha === hoy ? "Hoy" : e.fecha === sumarDias(hoy, 1) ? "Mañana" :
    e.fecha.slice(0,4) === hoy.slice(0,4) ? fechaCorta(e.fecha) : fechaConAnio(e.fecha);
  const tipo = tipos[e.tipo];
  const estado = e.tipo === "tarea" || e.tipo === "entrega" ? "Atrasada" : "Atrasado";
  const examen = e.tipo === "examen" && !atraso;
  return `<li data-tipo="${esc(e.tipo)}">
    <time datetime="${esc(e.fecha)}T${esc(e.hora)}-05:00">
      ${e.fecha !== hoy || examen ? `<span>${esc(fecha)}</span>` : ""}${esc(e.hora)}
    </time>
    <div><strong>${esc(e.titulo)}</strong>
      <span class="hoy-materia">${[examen ? "" : tipo, e.materia].filter(Boolean).map(esc).join(" · ")}
      ${atraso ? `<b>${estado}</b>` : ""}</span></div>
  </li>`;
}

function grupo(clase, titulo, lista, limite, hoy, ahora) {
  const filas = elementos => elementos.map(e => fila(e, hoy, ahora)).join("");
  const restantes = lista.length - limite;
  return `<div class="hoy-${clase}"><h3>${titulo} <span>${lista.length}</span></h3>
    <ul>${filas(lista.slice(0, limite))}</ul>
    ${restantes > 0 ? `<details data-grupo="${clase}"><summary>Ver ${restantes} más<span class="sr-only"> · ${titulo}</span></summary>
      <ul>${filas(lista.slice(limite))}</ul></details>` : ""}</div>`;
}

function actividades(semestre, ahora) {
  if (!semestre) return '<p role="status">No se pudo cargar tu agenda.</p>';
  if (!semestre.eventos.length) return '<p>Añade tareas, entregas y exámenes para ver aquí tus pendientes.</p>';
  const {dia, otros, examenes, fecha, semana} = resumenDia(semestre.eventos, ahora);
  const todas = semana.pendientes.length;
  const avance = `${semana.hechas} de ${semana.total} completadas esta semana`;
  if (!todas && !semana.total) return "<p>Agenda al día. No tienes pendientes.</p>";
  let inicio = "";
  if (dia.length) inicio = grupo("dia", "Para hoy", dia, 3, fecha, ahora);
  else if (!todas) inicio = "<p>Agenda al día. No tienes pendientes.</p>";
  else if (examenes[0]?.fecha !== fecha) inicio = "<p>No tienes actividades pendientes para hoy.</p>";
  return `${inicio}
    ${examenes.length ? grupo("examenes", "Próximos exámenes", examenes, 2, fecha, ahora) : ""}
    ${otros.length ? grupo("otros", "Otras fechas", otros, dia.length || examenes.length ? 1 : 3, fecha, ahora) : ""}
    <div class="hoy-balance">
      ${todas ? `<strong>${plural(todas, "pendiente")}${semana.atrasadas ? ` · ${semana.atrasadas} con atraso` : ""}</strong>` : ""}
      ${semana.total ? `<span>${avance}</span><progress value="${semana.hechas}" max="${semana.total}"
        aria-label="${avance}"></progress>` : ""}
    </div>`;
}

export function panelHoy({nombre, semestre, horarios, periodo}, ahora = new Date()) {
  const fecha = fechaQuito(ahora);
  const hayHorario = horariosElegibles(horarios, periodo).length > 0;
  const vacio = !hayHorario && !semestre?.eventos.length;
  return `<header class="hoy-cabecera">
      <p><time datetime="${fecha}">${fechaLarga(fecha)}</time> · Quito</p>
      <h1>Hola, ${esc(nombre)}</h1>
    </header>
    <div class="hoy-panel${vacio ? " hoy-inicio" : ""}">
      ${hayHorario ? '<div id="proxima-clase"></div>' : ""}
      <section class="sm-resumen hoy-agenda" aria-labelledby="sm-resumen-t">
        <div class="hoy-titulo"><h2 id="sm-resumen-t">Mi semestre</h2>
          <a href="#/semestre">${semestre ? "Abrir agenda" : "Reintentar"} <span aria-hidden="true">→</span></a></div>
        <div class="hoy-actividades">${actividades(semestre, ahora)}</div>
      </section>
      ${hayHorario ? "" : `<section class="hoy-sin-clase">
        <div class="hoy-titulo"><h2>Próxima clase</h2>
          <a href="#/horarios">Mis horarios <span aria-hidden="true">→</span></a></div>
        <p>Guarda un horario de este período para ver la hora y el aula.</p>
      </section>`}
    </div>`;
}

// Solo cambia la parte que depende del reloj. El horario seleccionado se conserva.
export function conectarHoy(app, semestre) {
  const fecha = app.querySelector(".hoy-cabecera time");
  const caja = app.querySelector(".hoy-actividades");
  if (!fecha || !caja) return;
  let anterior;
  function actualizar() {
    if (!caja.isConnected) return;
    const ahora = new Date(), hoy = fechaQuito(ahora);
    if (fecha.dateTime !== hoy) {
      fecha.dateTime = hoy;
      fecha.textContent = fechaLarga(hoy);
    }
    const html = actividades(semestre, ahora);
    if (html !== anterior) {
      const abiertos = [...caja.querySelectorAll("details[open]")].map(d => d.dataset.grupo);
      const foco = caja.contains(document.activeElement) && document.activeElement.closest("details")?.dataset.grupo;
      caja.innerHTML = html;
      for (const d of caja.querySelectorAll("details")) {
        d.open = abiertos.includes(d.dataset.grupo);
        if (foco === d.dataset.grupo) d.querySelector("summary").focus({preventScroll:true});
      }
      anterior = html;
    }
    setTimeout(actualizar, 60050 - Date.now() % 60000);
  }
  setTimeout(actualizar, 60050 - Date.now() % 60000);
}
