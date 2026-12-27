import { abrirHorarioCompleto } from "./pantalla-horario.js";
import { esc } from "./ui.js";

// Preparación local. Un NRC ambiguo invalida la lista en vez de omitir un componente.
export function agruparNrc(secciones) {
  if (!Array.isArray(secciones)) return [];
  const materias = new Map();
  const vistos = new Map();
  for (const sec of secciones) {
    const nrc = String(sec?.nrc ?? "");
    if (!/^[0-9]{1,12}$/.test(nrc) || !sec.codigo) return [];
    if (vistos.has(nrc)) {
      if (vistos.get(nrc) !== sec.codigo) return [];
      continue;
    }
    vistos.set(nrc, sec.codigo);
    if (!materias.has(sec.codigo)) materias.set(sec.codigo, {codigo: sec.codigo, nombre: sec.nombre, secciones: []});
    materias.get(sec.codigo).secciones.push({nrc, componente: sec.componente || "Sección"});
  }
  return [...materias.values()];
}

// El generador devuelve avisos para la unión de todos los resultados.
export function avisosDeOpcion(avisos, nrcs) {
  const elegidos = new Set(nrcs.map(String));
  return (avisos || []).filter(aviso => {
    const codigo = /^NRC ([^:]+):/.exec(aviso)?.[1];
    return !codigo || elegidos.has(codigo);
  });
}

export function permiteMatricula(h, periodo) {
  if (!periodo || h.periodo !== periodo || h.historico || h.simulacion || h.detalle?.valido !== true) return false;
  const grupos = agruparNrc(h.detalle.secciones);
  if (!grupos.length || !Array.isArray(h.nrcs) || h.detalle.secciones.some(s => s.llena)) return false;
  const nrcs = new Set(grupos.flatMap(g => g.secciones.map(s => s.nrc)));
  const guardados = new Set(h.nrcs.map(String));
  return guardados.size === nrcs.size && [...guardados].every(n => nrcs.has(n));
}

const icono = d => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;
const copiar = icono("M8 8h12v13H8zM4 16V3h12");
const ampliar = icono("M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6");

export function accionesHorario(caja, h, periodo) {
  const secciones = h.detalle?.secciones;
  if (!secciones?.length) return;
  const acciones = document.createElement("div");
  acciones.className = "acciones-rapidas no-print";
  acciones.innerHTML = `<button type="button" class="btn btn-ghost" data-ampliar-horario>${ampliar} Pantalla completa</button>`;
  const origen = acciones.firstElementChild;
  origen.onclick = () => abrirHorarioCompleto(secciones, { titulo: h.nombre, periodo: h.periodo, origen });
  if (permiteMatricula(h, periodo)) {
    acciones.insertAdjacentHTML("beforeend", `<button type="button" class="btn btn-ghost" data-matricula>${copiar} Modo matrícula</button>`);
    const boton = acciones.lastElementChild;
    boton.onclick = () => abrirMatricula(h, boton);
  }
  (caja.querySelector("table.nrc, .cal") || caja.lastElementChild).before(acciones);
}

export function abrirMatricula(h, origen) {
  const grupos = agruparNrc(h.detalle.secciones);
  const todos = grupos.flatMap(g => g.secciones.map(s => s.nrc));
  const avisos = h.detalle.restricciones_sin_verificar || [];
  const modal = document.createElement("dialog");
  modal.id = "matricula";
  modal.setAttribute("aria-labelledby", "mat-titulo");
  modal.setAttribute("aria-describedby", "mat-aviso");
  modal.innerHTML = `<header><div><h2 id="mat-titulo">Modo matrícula</h2>
      <p class="muted">${esc(h.nombre)} · ${esc(h.periodo)}</p></div>
      <button type="button" class="btn btn-ghost" data-salir autofocus>Cerrar</button></header>
    <div class="mat-contenido" tabindex="0" role="region" aria-label="Secciones de tu horario">
      <p id="mat-aviso"><strong>Oferta histórica.</strong> Confirma los NRC, vínculos y cupos en el sistema oficial. Copiarlos no te inscribe.</p>
      ${avisos.length ? `<details class="notice"><summary>Restricciones por verificar (${avisos.length})</summary><ul>${avisos.map(x => `<li>${esc(x)}</li>`).join("")}</ul></details>` : ""}
      ${grupos.map(g => `<section class="mat-grupo">
        <div class="mat-fila"><h3>${esc(g.codigo)}</h3>
        ${g.secciones.length > 1 ? `<button type="button" data-copiar="${g.secciones.map(s => s.nrc).join(" ")}"
          aria-label="Copiar grupo de ${esc(g.codigo)}">${copiar} Copiar grupo</button>` : ""}</div>
        ${g.nombre ? `<p>${esc(g.nombre)}</p>` : ""}
        ${g.secciones.map(s => `<div class="mat-fila mat-nrc"><span>${esc(s.componente)}</span>
          <button type="button" data-copiar="${s.nrc}" aria-label="Copiar NRC ${s.nrc}"><strong>${s.nrc}</strong>${copiar}</button></div>`).join("")}
      </section>`).join("")}
    </div>
    <footer><div class="mat-opciones"><label for="mat-formato">Separar con</label>
      <select id="mat-formato"><option value="lineas">Saltos de línea</option><option value="comas">Comas</option>
      <option value="espacios">Espacios</option></select></div>
      <textarea rows="2" aria-label="NRC para copiar manualmente" readonly hidden></textarea>
      <button type="button" class="btn btn-red" data-copiar="${todos.join(" ")}">${copiar} Copiar ${todos.length === 1 ? "1 NRC" : `los ${todos.length} NRC`}</button>
      <p role="status" aria-live="polite">Incluye todas las secciones del horario.</p></footer>`;
  const campo = modal.querySelector("textarea");
  const estado = modal.querySelector("[role=status]");
  const formato = modal.querySelector("#mat-formato");
  let intento = 0;
  formato.onchange = () => {
    intento++;
    campo.hidden = true;
    estado.textContent = "Elige qué NRC copiar.";
  };
  modal.querySelectorAll("[data-copiar]").forEach(boton => {
    boton.onclick = async () => {
      const id = ++intento;
      const nrcs = boton.dataset.copiar.split(" ");
      const texto = nrcs.join({lineas: "\n", comas: ",", espacios: " "}[formato.value]);
      campo.hidden = true;
      try {
        await navigator.clipboard.writeText(texto);
        if (id === intento) estado.textContent = nrcs.length === 1 ? `NRC ${texto} copiado.` : `${nrcs.length} NRC copiados.`;
      } catch {
        if (id !== intento || !modal.open) return;
        campo.hidden = false;
        campo.value = texto;
        campo.focus();
        campo.select();
        estado.textContent = "Copia manualmente el texto seleccionado.";
      }
    };
  });
  const salir = () => modal.close();
  modal.querySelector("[data-salir]").onclick = salir;
  window.addEventListener("hashchange", salir);
  modal.onclose = () => {
    window.removeEventListener("hashchange", salir);
    modal.remove();
    if (origen.isConnected) origen.focus({preventScroll:true});
  };
  document.body.append(modal);
  modal.showModal();
}
