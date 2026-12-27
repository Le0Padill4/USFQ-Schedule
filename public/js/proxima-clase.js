// El panel calcula una referencia para un solo horario elegido, sin afirmar matrícula.
import {DIAS, esc} from "./ui.js";
import {fechas} from "./fechas.js";
import {atajosPanel, conectarPrincipal, etapaHorario} from "./panel-movil.js";
import {fechaQuito, sumarDias} from "./semestre-calculos.js";

const regular = {
  desde:fechas.find(([, titulo]) => titulo === "Inicio de clases")?.[0],
  hasta:fechas.find(([, titulo]) => titulo === "Último día de clases")?.[0],
};
const hora = /^(?:[01]\d|2[0-3]):[0-5]\d$/;
const fechaValida = d => /^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(Date.parse(d)) && sumarDias(d, 0) === d;
const diaSemana = d => (new Date(d + "T12:00Z").getUTCDay() + 6) % 7;
const tiempo = (fecha, hhmm) => Date.parse(fecha + "T" + hhmm + ":00-05:00");
const elegible = h => !!h && !h.historico && !h.simulacion && h.detalle?.valido !== false;

export function horariosElegibles(horarios, periodo) {
  return horarios.filter(h => elegible(h) && h.periodo === periodo)
    .sort((a, b) => Date.parse(b.creado) - Date.parse(a.creado));
}

function fechasBloque(bloque, seccion, periodo) {
  const desde = bloque.fecha_inicio;
  const hasta = bloque.fecha_fin;
  if (desde || hasta) {
    if ((desde && !fechaValida(desde)) || (hasta && !fechaValida(hasta)) || (desde && hasta && desde > hasta))
      return null;
    return {desde, hasta, fuente:desde && hasta ? "seccion" : "patron"};
  }
  // El calendario regular transcrito no cubre módulos, posgrados ni otras sesiones.
  if (periodo === "202620" && (!seccion.sesion || /^(semestre )?regular$/i.test(seccion.sesion))
      && regular.desde && regular.hasta) return {...regular, fuente:"regular"};
  return {fuente:"patron"};
}

function reuniones(seccion) {
  if (!seccion.bloques_publicados?.length) return seccion.reuniones || [];
  return seccion.bloques_publicados.flatMap(b =>
    [...String(b.dias || "")].map(letra => ({...b, dia:"LMXJVSD".indexOf(letra)})));
}

export function proximaClase(horario, ahora = new Date()) {
  if (!elegible(horario) || !horario.detalle?.valido) return null;
  const hoy = fechaQuito(ahora);
  const opciones = [];
  for (const s of horario.detalle.secciones || []) {
    for (const b of reuniones(s)) {
      if (!Number.isInteger(b.dia) || b.dia < 0 || b.dia > 6 || !hora.test(b.inicio) ||
          (!hora.test(b.fin) && b.fin !== "24:00") || b.fin <= b.inicio) continue;
      const rango = fechasBloque(b, s, horario.periodo);
      if (!rango) continue;
      const base = rango.desde > hoy ? rango.desde : hoy;
      let fecha = sumarDias(base, (b.dia - diaSemana(base) + 7) % 7);
      if (tiempo(fecha,b.fin) <= +ahora) fecha = sumarDias(fecha, 7);
      if (rango.hasta && fecha > rango.hasta) continue;
      const inicio = tiempo(fecha,b.inicio);
      const lugar = [b.campus, b.edificio, b.aula && "Aula " + b.aula].filter(Boolean).join(" · ");
      opciones.push({orden:inicio, fecha:rango.fuente === "patron" ? null : fecha, fuente:rango.fuente,
        enCurso:rango.fuente !== "patron" && inicio <= +ahora, dia:b.dia, inicio:b.inicio, fin:b.fin,
        nrc:s.nrc, codigo:s.codigo, nombre:s.nombre, componente:s.componente, lugar:lugar || s.lugar});
    }
  }
  // No dejar que un patrón sin fechas reemplace a una reunión con límites conocidos.
  opciones.sort((a,b) => Number(!a.fecha) - Number(!b.fecha) || a.orden - b.orden);
  const primero = opciones[0];
  if (!primero) return null;
  delete primero.orden;
  return primero;
}

function contenido(h, breve) {
  if (!elegible(h) || !h.detalle?.valido) return "<p>Revisa este horario. Su vigencia no se pudo confirmar.</p>";
  const ahora = new Date(), r = proximaClase(h, ahora);
  if (!r) return "<p>No quedan reuniones con día y hora disponibles en este horario.</p>";
  const fecha = r.fecha ? new Date(r.fecha + "T12:00Z").toLocaleDateString("es-EC",
    {weekday:"long", day:"numeric", month:"short", year:"numeric", timeZone:"UTC"}) : DIAS[r.dia];
  const ayuda = {
    seccion:"Según las fechas publicadas para esta sección.",
    regular:"Proyección para el semestre regular de grado 202620. Confirma si tu sección sigue ese calendario.",
    patron:"Sin un calendario completo. Solo se muestra el patrón semanal.",
  }[r.fuente];
  if (breve) {
    const hoy = fechaQuito(ahora);
    const dia = !r.fecha ? DIAS[r.dia] + " · Patrón semanal" :
      r.enCurso ? "En curso" : r.fecha === hoy ? "Hoy" : r.fecha === sumarDias(hoy, 1) ? "Mañana" : fecha;
    const origen = {seccion:"Fechas de la sección.", regular:"Proyección de grado regular 202620.",
      patron:"Sin fechas completas."}[r.fuente];
    return `<div class="pc-ficha"><div><strong>${esc(r.inicio)} – ${esc(r.fin)}</strong>
        <span>${esc(dia)}</span></div>
      <div><b>${esc(r.codigo)} · ${esc(r.nombre)}</b>
        <span>NRC ${esc(r.nrc)} · ${esc(r.componente || "Clase")} · ${esc(r.lugar || "Lugar por confirmar")}</span>
      </div></div><p class="small muted">${origen} Confirma fechas, feriados y aula.</p>`;
  }
  return `<div class="pc-ficha"><div><span>${r.fecha ? (r.enCurso ? "En curso según el horario" :
    "Siguiente bloque") : "Patrón semanal"}</span>
    <strong>${esc(r.inicio)} – ${esc(r.fin)}</strong><span>${esc(fecha)}</span></div>
    <div><b>${esc(r.codigo)} · ${esc(r.nombre)}</b>
      <span>NRC ${esc(r.nrc)} · ${esc(r.componente || "Clase")}</span>
      <span>${esc(r.lugar || "Lugar por confirmar")}</span></div></div>
    <p class="small muted">${ayuda} Verifica feriados y cambios de aula.</p>`;
}

export async function montarProximaClase(caja, {horarios, periodo, api, principal, alMostrar}) {
  if (!caja) return;
  const lista = horariosElegibles(horarios, periodo);
  if (!lista.length) {
    caja.innerHTML = `<section class="card pc-bloque"><h2>Próxima clase</h2>
      <p class="small muted">Guarda un horario válido de este período para consultar su siguiente clase.
      Las simulaciones y los horarios históricos quedan fuera.</p>
      <a class="btn btn-sm btn-ghost" href="#/horarios">Mis horarios</a></section>`;
    return;
  }
  const breve = !!caja.closest(".hoy-panel");
  const personal = principal !== undefined;
  // En pantallas estrechas el prefijo taparía el final de «Generado #2».
  const numerar = !breve || new Set(lista.map(h => h.nombre)).size < lista.length;
  caja.innerHTML = `<section class="card pc-bloque" aria-labelledby="pc-titulo">
    <div class="pc-cabecera"><h2 id="pc-titulo">Próxima clase</h2>
      <label class="field"><span${breve ? ' class="sr-only"' : ""}>Horario guardado</span><select id="pc-horario">${lista.map((h,i) =>
        `<option value="${esc(h.id)}">${numerar ? (i+1) + ". " : ""}${esc(h.nombre)}</option>`).join("")}</select></label></div>
    <div class="pc-contenido" role="status"></div>
    ${personal ? '<div class="principal-acciones" id="pc-acciones"></div>' : ""}
    <div class="pc-pie">${personal ? '<div class="fijar-horario"></div>' :
      `<span class="small muted">${breve ? "" : "Hora de Quito · "}Plan personal. No confirma inscripción.</span>`}
      <a class="small" id="pc-enlace">Ver horario</a></div></section>`;
  const selector = caja.querySelector("#pc-horario"), destino = caja.querySelector(".pc-contenido");
  if (lista.some(h => h.id === principal?.id)) selector.value = principal.id;
  const atajos = caja.querySelector("#pc-acciones"), fijar = caja.querySelector(".fijar-horario");
  const titulo = caja.querySelector("#pc-titulo");
  let revision = 0, reloj;
  async function actualizar() {
    const n = ++revision;
    clearTimeout(reloj);
    const id = selector.value;
    caja.querySelector("#pc-enlace").href = "#/horarios?id=" + encodeURIComponent(id);
    destino.textContent = "Consultando el horario…";
    try {
      atajos?.replaceChildren();
      fijar?.replaceChildren();
      alMostrar?.(null);
      const h = await api.horario(id);
      if (n !== revision || !destino.isConnected) return;
      if (h.id !== id || h.periodo !== periodo) throw new Error("Horario desactualizado");
      const valido = elegible(h) && h.detalle?.valido;
      if (valido) {
        alMostrar?.(h);
        if (personal) conectarPrincipal(fijar, h, api, principal, selector);
      }
      let anterior;
      function mostrar() {
        if (n !== revision || !destino.isConnected) return;
        const etapa = personal && valido ? etapaHorario(h) : "clases";
        if (etapa !== anterior) {
          titulo.textContent = {preparar:"Prepara tu matrícula", clases:"Próxima clase", cierre:"Fin de semestre"}[etapa];
          if (personal && valido) atajosPanel(atajos, h, periodo, etapa);
          anterior = etapa;
        }
        const html = etapa === "preparar" ?
          `<p class="small muted">${esc(h.detalle.creditos)} créditos · Oferta histórica. Revisa los cupos antes de inscribirte.</p>` :
          etapa === "cierre" ? '<p class="small muted">Ya puedes revisar las materias que aprobaste en tu malla.</p>' :
          contenido(h, breve);
        if (destino.innerHTML !== html) destino.innerHTML = html;
        if (valido) reloj = setTimeout(mostrar, 60020 - Date.now() % 60000);
      }
      mostrar();
    } catch {
      if (n === revision && destino.isConnected)
        destino.innerHTML = '<p>No se pudo consultar el horario.</p><button class="btn btn-ghost btn-sm">Reintentar</button>';
    }
  }
  selector.addEventListener("change", actualizar);
  destino.addEventListener("click", ev => { if (ev.target.closest("button")) actualizar(); });
  await actualizar();
}
