// La búsqueda filtra las raíces. Las ramas siempre consultan la malla completa.
import {crearArbol} from "./arbol-datos.js";
import {esc} from "./ui.js";

export function selectorVista(modo) {
  return `<div class="vista-malla" role="group" aria-label="Vista de la malla">
    <button type="button" id="vista-semestres" aria-pressed="${modo === "semestres"}" aria-controls="malla-semestres">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h16v16H4zM4 10h16M10 10v10"/></svg>Semestres</button>
    <button type="button" id="vista-arbol" aria-pressed="${modo === "arbol"}" aria-controls="arbol-malla">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3h6v5H9zM12 8v4m-7 4v-4h14v4M2 16h6v5H2zM16 16h6v5h-6z"/></svg>Árbol</button>
    <button type="button" id="vista-mapa" aria-pressed="${modo === "mapa"}" aria-controls="mapa-malla">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h6v5H3zM15 4h6v5h-6zM15 15h6v5h-6zM9 6.5h6M6 9v8.5h9"/></svg>Mapa</button>
  </div>`;
}

function ficha(nodo) {
  const {codigo, nombre, tipo, estado, aviso, notas} = nodo;
  const minima = Object.entries(notas).map(([c, nota]) => esc(c) + " · " + esc(nota)).join(", ");
  const contenido = `<span class="arb-codigo">${tipo === "condicion" ? "Condición" : esc(codigo)}</span>
    <span class="arb-estado" data-estado="${esc(estado)}">${esc(estado)}</span>
    <span class="arb-nombre">${esc(nombre)}</span>`;
  const abre = tipo === "materia" || tipo === "marcador";
  return `<div class="arb-ficha">
    ${abre ? `<button type="button" data-detalle-arbol="${esc(codigo)}">${contenido}</button>` : `<div class="arb-info">${contenido}</div>`}
    ${aviso ? `<p class="arb-aviso">${esc(aviso)}</p>` : ""}
    ${minima ? `<p class="arb-aviso">Notas mínimas por verificar · ${minima}</p>` : ""}
  </div>`;
}

export function montarArbol(caja, malla, eleg, vista, abrirDetalle, cambiarRaiz) {
  const {nodo, materias} = crearArbol(malla, eleg);
  const porCodigo = new Map(materias.map(m => [m.codigo, m]));
  let secuencia = 0;
  let origenDetalle = null;
  const detalle = document.getElementById("detalle");
  caja.innerHTML = `<label class="arb-selector field">Materia a explorar<select id="arbol-raiz"></select></label>
    <div class="arb-escena"></div>`;
  const selector = caja.querySelector("#arbol-raiz");
  const escena = caja.querySelector(".arb-escena");

  // Solo se construyen las ramas abiertas. Se corta un ciclo en su propio camino.
  function ramas(padre, camino, destino) {
    const lista = document.createElement("ul");
    lista.className = "arb-lista";
    lista.setAttribute("aria-label", "Prerrequisitos de " + padre.codigo);
    padre.grupos.forEach((grupo, i) => {
      const conjunto = document.createElement("li");
      if (i) conjunto.innerHTML = '<span class="arb-conjuncion">Y</span>';
      if (grupo.length > 1) conjunto.insertAdjacentHTML("beforeend", '<p class="arb-opcion">Una de estas opciones</p>');
      grupo.forEach((codigo, j) => {
        const curso = nodo(codigo, camino);
        const rama = document.createElement("div");
        rama.className = "arb-rama";
        if (j) rama.innerHTML = '<span class="arb-conjuncion">O</span>';
        rama.insertAdjacentHTML("beforeend", ficha(curso));
        if (curso.grupos.length) {
          const id = "ramas-" + ++secuencia;
          const ruta = camino.concat(codigo);
          const clave = JSON.stringify(ruta);
          const boton = document.createElement("button");
          boton.type = "button";
          boton.dataset.rama = codigo;
          boton.setAttribute("aria-controls", id);
          const hijos = document.createElement("div");
          hijos.id = id;
          if (camino.length >= 3) hijos.className = "arb-profundo";
          const desplegar = expandir => {
            boton.setAttribute("aria-expanded", String(expandir));
            const texto = expandir ? "Ocultar requisitos" : "Ver requisitos";
            boton.textContent = texto;
            boton.setAttribute("aria-label", texto + " de " + codigo);
            hijos.hidden = !expandir;
            if (expandir && !hijos.childElementCount) ramas(curso, ruta, hijos);
          };
          boton.onclick = () => {
            if (hijos.hidden) vista.abiertas.add(clave);
            else {
              vista.abiertas.delete(clave);
              if (hijos.contains(origenDetalle) && detalle.childElementCount) {
                detalle.replaceChildren();
                origenDetalle = null;
                boton.focus();
              }
            }
            desplegar(hijos.hidden);
          };
          rama.querySelector(".arb-ficha").append(boton);
          rama.append(hijos);
          desplegar(vista.abiertas.has(clave));
        }
        conjunto.append(rama);
      });
      lista.append(conjunto);
    });
    destino.append(lista);
  }

  function dibujar() {
    const codigo = selector.value;
    if (!codigo) { escena.replaceChildren(); return; }
    const raiz = nodo(codigo);
    const sinRamas = raiz.tipo === "materia" && !raiz.aviso && !raiz.grupos.length;
    escena.innerHTML = `<div class="arb-arbol">
      <div class="arb-principal">${ficha(raiz)}</div>
      ${raiz.grupos.length ? '<h2>Prerrequisitos</h2>' : ""}
      ${sinRamas ? '<p class="muted">Sin prerrequisitos publicados.</p>' : ""}
    </div>
    ${raiz.dependientes.length ? `<section class="arb-siguientes"><h2>Es requisito u opción para</h2>
      ${raiz.dependientes.map(c => `<button type="button" data-raiz="${esc(c)}">
        <strong>${esc(c)}</strong> ${esc(porCodigo.get(c).nombre)}</button>`).join("")}
      </section>` : ""}`;
    if (raiz.grupos.length) ramas(raiz, [codigo], escena.querySelector(".arb-arbol"));
  }

  caja.addEventListener("click", e => {
    const materia = e.target.closest("[data-detalle-arbol]");
    if (materia) {
      origenDetalle = materia;
      abrirDetalle(materia.dataset.detalleArbol, materia);
    }
    const enlace = e.target.closest("[data-raiz]");
    if (enlace) cambiarRaiz(enlace.dataset.raiz);
  });
  selector.addEventListener("change", () => {
    vista.raiz = selector.value;
    vista.abiertas.clear();
    detalle.replaceChildren();
    dibujar();
  });

  return visibles => {
    const opciones = visibles.filter(c => porCodigo.has(c));
    // Empezar por una materia con una cadena que se pueda explorar, si existe.
    const inicial = opciones.includes(vista.raiz) ? vista.raiz :
      opciones.find(c => porCodigo.get(c).grupos?.some(g => g.some(x => porCodigo.get(x)?.grupos?.length))) ||
      opciones.find(c => porCodigo.get(c).grupos?.length) || opciones[0];
    if (inicial && !vista.raiz) vista.raiz = inicial;
    selector.innerHTML = opciones.map(c => `<option value="${esc(c)}">${esc(c)} · ${esc(porCodigo.get(c).nombre)}</option>`).join("");
    selector.disabled = !inicial;
    selector.parentElement.hidden = !inicial;
    if (inicial) selector.value = inicial;
    dibujar();
  };
}
