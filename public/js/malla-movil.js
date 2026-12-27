import {esc} from "./ui.js";
import {deslizarPanel} from "./deslizar.js";

export const movilMalla = window.matchMedia("screen and (max-width: 720px)");

// Solo memoria de esta pestaña. El perfil y la API siguen siendo la fuente del avance.
let sesion, clave, vistas;
window.addEventListener("usfq:salir", () => { sesion = clave = vistas = null; });

export function memoriaMalla(estado, mallas) {
  const id = JSON.stringify([estado.periodo, estado.perfil.nivel, mallas.principal.malla.carrera,
    mallas.principal.malla.version]);
  if (sesion !== estado.sesion || clave !== id || !movilMalla.matches) {
    clave = id;
    sesion = estado.sesion;
    vistas = {actual:null, porCarrera:new Map()};
  }
  return vistas;
}

export function estadoInicial(grupos, nivel) {
  const declarado = /semestre (\d+)$/i.exec(nivel || "")?.[1];
  const grupo = grupos.find(([s]) => String(s) === declarado)
    || grupos.find(([, ms]) => ms.some(m => !m.marcador && !["aprobada", "exonerada"].includes(m.estado)))
    || grupos[0];
  return {consulta:"", filtro:"todas", ocultar:false, y:0,
    semestres:new Set(grupo ? [String(grupo[0])] : []), modo:"semestres", raiz:null, abiertas:new Set()};
}

export function etiquetaMateria(m) {
  if (m.estado === "aprobada") return m.origen === "equivalencia" ? "Equivalencia" : "Aprobada";
  if (m.estado === "habilitada") return "Disponible";
  if (m.estado === "bloqueada") return "Bloqueada";
  if (m.estado === "exonerada") return "Exonerada";
  return "Por verificar";
}

export function grupoSemestre(s, nombre, lista, indice, ficha) {
  const aprobadas = lista.filter(m => m.estado === "aprobada").length;
  return `<div class="semcol"><h3><span class="texto-amplio">${esc(nombre)}</span>
    <button class="solo-movil" type="button" data-semestre="${esc(s)}" aria-controls="mm-grupo-${indice}">
      ${esc(nombre)}<span class="mm-total">${aprobadas}/${lista.length} ${lista.length === 1 ? "aprobada" : "aprobadas"}</span>
    </button></h3>
    <div class="mm-materias" id="mm-grupo-${indice}">${lista.map(ficha).join("")}</div>
  </div>`;
}

export function aprobacionRapida({materia:m, compartida, aprobadas, equivalencias}) {
  if (m.marcador || compartida || m.estado === "exonerada" || m.origen === "equivalencia" ||
      Object.hasOwn(equivalencias, m.codigo)) return "";
  return `<button type="button" class="solo-movil" data-aprobacion="${esc(m.codigo)}"
    aria-pressed="${aprobadas.has(m.codigo)}" aria-label="Aprobada · ${esc(m.codigo)} · ${esc(m.nombre)}">
    <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
      <circle cx="12" cy="12" r="10"/><path d="m7 12 3 3 7-7"/>
    </svg>
  </button>`;
}

// Los resultados de búsqueda se abren incluso en semestres cerrados. No cambian
// las secciones que el estudiante había dejado abiertas antes de buscar.
export function conectarSemestres(app, vista) {
  const titulos = app.querySelectorAll("[data-semestre]");
  for (const boton of titulos) {
    boton.onclick = () => {
      const abrir = boton.getAttribute("aria-expanded") !== "true";
      boton.setAttribute("aria-expanded", String(abrir));
      const conFiltro = vista.consulta || vista.filtro !== "todas";
      const conjunto = conFiltro ? vista.plegados : vista.semestres;
      if (conFiltro ? !abrir : abrir) conjunto.add(boton.dataset.semestre);
      else conjunto.delete(boton.dataset.semestre);
    };
  }
  return () => {
    const resultados = vista.consulta || vista.filtro !== "todas";
    const patron = JSON.stringify([vista.consulta, vista.filtro]);
    if (vista.patron !== patron) {
      vista.patron = patron;
      vista.plegados = new Set();
    }
    for (const boton of titulos) {
      const id = boton.dataset.semestre;
      const abierto = resultados ? !vista.plegados.has(id) : vista.semestres.has(id);
      boton.setAttribute("aria-expanded", String(abierto));
      const total = boton.querySelector(".mm-total");
      total.hidden = Boolean(resultados || vista.ocultar);
    }
  };
}

export function avisoAprobacion(app, codigo, aprobada, deshacer) {
  const aviso = document.createElement("div");
  aviso.className = "mm-aviso";
  aviso.setAttribute("role", "status");
  aviso.innerHTML = `<span>${esc(codigo)} · ${aprobada ? "Aprobada" : "Retirada"}</span>
    <button type="button" data-deshacer-malla>Deshacer</button>`;
  aviso.querySelector("button").onclick = deshacer;
  app.append(aviso);
  setTimeout(() => {
    if (aviso.matches(":focus-within")) aviso.addEventListener("focusout", () => aviso.remove(), {once:true});
    else aviso.remove();
  }, 8000);
}

// El mismo formulario se presenta como diálogo modal en móvil y como ficha
// integrada en escritorio. Al girar se conservan tanto los datos como el foco.
function presentar(dialogo) {
  const foco = dialogo.contains(document.activeElement) ? document.activeElement : dialogo.querySelector("#det-t");
  if (dialogo.open) dialogo.close();
  if (movilMalla.matches) dialogo.showModal();
  else {
    dialogo.show();
    dialogo.scrollIntoView({block:"nearest"});
  }
  foco.focus({preventScroll:true});
}

movilMalla.addEventListener("change", () => {
  const ficha = document.querySelector("#detalle dialog[open]");
  if (ficha) presentar(ficha);
});

export function mostrarFicha(box, cerrar) {
  const dialogo = document.createElement("dialog");
  dialogo.className = "mm-ficha";
  dialogo.setAttribute("aria-labelledby", "det-t");
  dialogo.append(box.firstElementChild);
  box.append(dialogo);
  dialogo.addEventListener("cancel", ev => { ev.preventDefault(); cerrar(); });
  dialogo.addEventListener("keydown", ev => {
    if (ev.key === "Escape") { ev.preventDefault(); cerrar(); return; }
    if (ev.key !== "Tab" || !movilMalla.matches) return;
    const campos = [...dialogo.querySelectorAll("button:enabled, input:enabled")];
    // En WebKit, Tab puede omitir todos los botones del formulario.
    ev.preventDefault();
    const actual = campos.indexOf(ev.target);
    const siguiente = ev.shiftKey ? Math.max(0, actual) - 1 : actual + 1;
    campos.at(siguiente % campos.length).focus();
  });
  dialogo.onclick = ev => {
    if (ev.target === dialogo && ev.clientY < dialogo.getBoundingClientRect().top) cerrar();
  };
  const titulo = dialogo.querySelector(".row.between");
  const soltar = deslizarPanel(dialogo, titulo, movilMalla, cerrar);
  dialogo.addEventListener("close", soltar);
  presentar(dialogo);
}
