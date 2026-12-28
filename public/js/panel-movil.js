// Una preferencia de la cuenta, nunca un identificador guardado en el navegador.
import {esc, toast} from "./ui.js";
import {abrirHorarioCompleto, prepararSemana, miniSemana} from "./pantalla-horario.js";
import {fechas} from "./fechas.js";
import {fechaQuito} from "./semestre-calculos.js";
import {abrirMatricula, permiteMatricula} from "./matricula.js";

export async function consultarHorarios(api) {
  const horarios = await api.horarios();
  if (!horarios.length) return {horarios, principal:{id:null}};
  // Si falla la preferencia se conserva el acceso a la lista sin sobrescribir la elección.
  const principal = await api.horarioPrincipal().catch(() => null);
  return {horarios, principal};
}

export function etapaHorario(h, ahora = new Date()) {
  const hoy = fechaQuito(ahora);
  const {bloques, sinHora} = prepararSemana(h.detalle.secciones, h.periodo);
  if (!bloques.length || sinHora.length || bloques.some(b => !b.rango)) return "clases";
  if (bloques.every(b => b.rango.desde > hoy)) return "preparar";
  const regulares = h.periodo === "202620" && bloques.every(b =>
    !b.seccion.sesion || /^(semestre )?regular$/i.test(b.seccion.sesion));
  const fin = regulares && fechas.find(([,titulo]) => titulo === "Fin de exámenes finales")?.[0];
  if (bloques.every(b => b.rango.hasta < hoy) && (!fin || fin < hoy)) return "cierre";
  return "clases";
}

const estrella = `<svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none"
  stroke="currentColor" stroke-linejoin="round" stroke-width="1.8">
  <path d="M12 2.8l2.9 6 6.6.9-4.8 4.6 1.1 6.5-5.8-3.1-5.8 3.1 1.1-6.5-4.8-4.6 6.6-.9Z"/></svg>`;

// La preferencia es compartida por los selectores de una vista. Cambiar de opción
// sirve para consultar. Solo el botón de la estrella cambia la cuenta.
export function conectarPrincipal(caja, h, api, principal, selector) {
  if (!principal) {
    caja.innerHTML = '<span class="small muted" role="status">No se pudo consultar tu horario principal.</span>';
    return;
  }
  caja.innerHTML = `<button type="button" class="boton-principal" data-fijar-principal>
    ${estrella}<span></span></button>`;
  const b = caja.firstElementChild;
  function marcar() {
    const activo = principal.id === h.id;
    b.setAttribute("aria-pressed", String(activo));
    b.querySelector("span").textContent = activo ? "Principal" : "Fijar como principal";
    b.title = activo ? "Quitar como principal" : "Usar al volver al Panel";
    b.setAttribute("aria-label", activo ? "Principal · Quitar como principal" : "Fijar como principal");
  }
  marcar();
  b.onclick = async () => {
    b.disabled = true;
    if (selector) selector.disabled = true;
    const id = principal.id === h.id ? null : h.id;
    try {
      const r = await api.fijarHorarioPrincipal(id);
      if (r?.id !== id) throw new Error("No se pudo confirmar tu elección.");
      principal.id = id;
      if (b.isConnected) {
        marcar();
        toast(id ? "Horario principal actualizado" : "Ya no hay un horario principal");
      }
    } catch (error) {
      if (b.isConnected) toast(error.message, "error");
    } finally {
      b.disabled = false;
      if (selector) selector.disabled = false;
    }
  };
}

function verPorDia(b, h, etapa) {
  b.textContent = etapa === "clases" ? "Ver hoy" : "Ver por día";
  b.onclick = () => abrirHorarioCompleto(h.detalle.secciones,
    {titulo:h.nombre, periodo:h.periodo, origen:b, porDia:true, hoy:etapa === "clases"});
}

export function atajosPanel(caja, h, periodo, etapa) {
  const matricula = etapa === "preparar" && permiteMatricula(h, periodo);
  const cierre = etapa === "cierre";
  caja.innerHTML = `${matricula ? `<button type="button" class="btn btn-red" id="pc-nrc">Ver ${h.nrcs.length} NRC</button>` : ""}
    ${cierre ? '<a class="btn btn-red" href="#/malla">Actualizar aprobadas</a>' : ""}
    <button type="button" class="btn ${matricula || cierre ? "btn-ghost" : "btn-red"}" data-ver-hoy></button>`;
  if (matricula) {
    const b = caja.querySelector("#pc-nrc");
    b.onclick = () => abrirMatricula(h, b);
  }
  verPorDia(caja.querySelector("[data-ver-hoy]"), h, etapa);
}

// El resto de horarios y su comparador siguen disponibles aunque el elegido falle.
export function portadaPrincipal(app, h) {
  const portada = app.querySelector("#portada-principal");
  const lista = app.querySelector("#otras-propuestas");
  if (!portada || !lista || !h?.detalle?.valido || h.historico || h.simulacion) return;
  portada.innerHTML = `<div class="resumen-principal">
      <span>${estrella} Principal</span><h2>${esc(h.nombre)}</h2>
      <p class="small muted">${esc(h.periodo)} · ${h.detalle.creditos} créditos · ${h.nrcs.length} NRC</p>
      ${miniSemana(prepararSemana(h.detalle.secciones, h.periodo), {porDia:true})}
      <div class="principal-acciones">
        <button class="btn btn-red" type="button" data-ver-hoy></button>
        <a class="btn btn-ghost" href="#/horarios?id=${encodeURIComponent(h.id)}">Ver detalle</a>
      </div></div>
    <button class="panel-desplegar solo-movil" type="button" aria-expanded="false" aria-controls="otras-propuestas">Ver todos y comparar</button>`;
  verPorDia(portada.querySelector("[data-ver-hoy]"), h, etapaHorario(h));
  for (const boton of portada.querySelectorAll("[data-mini-dia]")) {
    boton.onclick = () => abrirHorarioCompleto(h.detalle.secciones, {
      titulo:h.nombre, periodo:h.periodo, origen:boton, porDia:true, dia:Number(boton.dataset.miniDia),
    });
  }
  const desplegar = portada.querySelector("button[aria-controls]");
  desplegar.onclick = () => {
    const abrir = desplegar.getAttribute("aria-expanded") !== "true";
    desplegar.setAttribute("aria-expanded", String(abrir));
    desplegar.textContent = abrir ? "Ocultar lista" : "Ver todos y comparar";
  };
}
