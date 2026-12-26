// Un nodo por materia de la malla, incluso si varios cursos la comparten como alternativa.
import {crearArbol} from "./arbol-datos.js";
import {esc} from "./ui.js";

const ANCHO = 172, ALTO = 96, PASO_X = ANCHO + 72, PASO_Y = ALTO + 32;
const titulo = s => s === "V" ? "Verano" : /^\d+$/.test(s) ? "Semestre " + s : s;
const orden = s => /^\d+$/.test(s) ? Number(s) : Infinity;

// Redondea las esquinas del recorrido ortogonal que pasa por los espacios entre tarjetas.
function unir(puntos) {
  const hacia = (p, q) => p.map((v, i) => v + Math.sign(q[i] - v) * Math.min(9, Math.abs(q[i] - v) / 2));
  let d = "M" + puntos[0];
  for (let i = 1; i < puntos.length - 1; i++) {
    const p = puntos[i];
    d += " L" + hacia(p, puntos[i - 1]) + " Q" + p + " " + hacia(p, puntos[i + 1]);
  }
  return d + " L" + puntos.at(-1);
}

function conector(a, b) {
  const sentido = b.columna >= a.columna ? 1 : -1;
  const x = a.x + (sentido > 0 ? ANCHO : 0), y = a.y + ALTO / 2;
  const fin = b.x + (sentido > 0 ? 0 : ANCHO), alto = b.y + ALTO / 2;
  const salto = Math.abs(a.columna - b.columna);
  if (!salto) {
    const lado = x + 24, margen = a === b ? 14 : 0;
    return unir([[x, y - margen], [lado, y - margen], [lado, alto + margen], [x + 2, alto + margen]]);
  }
  if (salto === 1) {
    const medio = (x + fin) / 2;
    return `M${x},${y} C${medio},${y} ${medio},${alto} ${fin - sentido * 2},${alto}`;
  }
  // Los saltos largos avanzan entre filas para no atravesar las materias intermedias.
  const carril = y + (alto < y ? -1 : 1) * PASO_Y / 2 + (salto % 5 - 2) * 4;
  const salida = x + sentido * 22, llegada = fin - sentido * 22;
  return unir([[x, y], [salida, y], [salida, carril], [llegada, carril], [llegada, alto], [fin - sentido * 2, alto]]);
}

export function trazarMapa(malla, eleg) {
  const {nodo, materias} = crearArbol(malla, eleg);
  const nodos = new Map(), niveles = new Map();
  for (const m of materias) {
    const semestre = String(m.semestre);
    const n = {...nodo(m.codigo), semestre, creditos: m.creditos};
    nodos.set(n.codigo, n);
    if (!niveles.has(semestre)) niveles.set(semestre, {semestre, materias: []});
    niveles.get(semestre).materias.push(n);
  }
  const columnas = [...niveles.values()].sort((a, b) => orden(a.semestre) - orden(b.semestre));
  // Acerca cada materia a la fila de sus requisitos anteriores. Las materias sin
  // conexiones van al final de su semestre, en el orden publicado.
  columnas.forEach(({materias}, columna) => {
    const prioridad = n => {
      const previas = n.grupos.flat().map(c => nodos.get(c)).filter(m => m?.fila !== undefined);
      if (previas.length) return previas.reduce((t, m) => t + m.fila, 0) / previas.length;
      return n.dependientes.length ? 0 : Infinity;
    };
    materias.sort((a, b) => prioridad(a) - prioridad(b));
    materias.forEach((n, fila) => Object.assign(n, {
      columna, fila, x: columna * PASO_X + (PASO_X - ANCHO) / 2, y: fila * PASO_Y + (PASO_Y - ALTO) / 2,
    }));
  });
  const enlaces = [];
  for (const n of nodos.values()) {
    for (const grupo of n.grupos) {
      for (const desde of grupo) {
        // Incluso si las otras opciones son externas, la arista sigue siendo alternativa.
        if (nodos.has(desde)) enlaces.push({desde, hasta: n.codigo, alternativa: grupo.length > 1,
          trazo: conector(nodos.get(desde), n)});
      }
    }
  }
  return {columnas, nodos, enlaces, nodo};
}

function tarjeta(n) {
  const texto = [titulo(n.semestre), n.codigo, n.nombre, n.estado, n.creditos + " cr"].join(" · ");
  const estado = n.tipo === "marcador" ? "Casilla" : n.estado === "Equivalencia declarada" ? "Equivalencia" : n.estado;
  return `<button type="button" data-nodo-mapa="${esc(n.codigo)}" data-estado="${esc(estado)}"
      aria-description="${esc(texto)}" title="${esc(texto)}" tabindex="-1">
      <b>${esc(n.codigo)}</b><span class="mp-nombre">${esc(n.nombre)}</span>
      <span class="mp-estado">${esc(estado)}</span></button>`;
}

function dibujo({columnas, enlaces}) {
  const ancho = columnas.length * PASO_X, alto = Math.max(...columnas.map(c => c.materias.length)) * PASO_Y;
  return `<div class="mp-plano">
    <div class="mp-semestres" aria-hidden="true">${columnas.map(c => `<b>${esc(titulo(c.semestre))}</b>`).join("")}</div>
    <div class="mp-red" role="group" aria-label="Materias por semestre" aria-describedby="mapa-ayuda">
      <svg viewBox="0 0 ${ancho} ${alto}" aria-hidden="true" preserveAspectRatio="none">
        <defs>${["normal", "activa"].map(tipo => `<marker id="mp-punta-${tipo}" markerUnits="userSpaceOnUse"
          markerWidth="9" markerHeight="10" refX="9" refY="5" orient="auto"><path d="M0,0 L9,5 L0,10Z"/></marker>`).join("")}</defs>
        ${enlaces.map(e => `<path d="${e.trazo}" data-desde="${esc(e.desde)}" data-hasta="${esc(e.hasta)}"
          data-alternativa="${e.alternativa}"/>`).join("")}
      </svg>
      ${columnas.map(c => c.materias.map(tarjeta).join("")).join("")}
    </div>
  </div>`;
}

function relaciones(n, mapa) {
  const salto = codigo => {
    const curso = mapa.nodos.get(codigo);
    if (curso) return `<button type="button" data-ir-mapa="${esc(codigo)}"
       aria-label="Centrar ${esc(codigo)} · ${esc(curso.nombre)}">${esc(codigo)}</button>`;
    const extra = mapa.nodo(codigo);
    return `<span class="mp-extra">${extra.tipo === "condicion" ? esc(extra.nombre) : esc(codigo) + " · Fuera de la malla"}
      <small>${esc(extra.estado)}</small></span>`;
  };
  const grupos = n.grupos.map(g => `<span class="mp-grupo">${g.map(salto).join(" <b>O</b> ")}</span>`);
  const notas = Object.entries(n.notas).map(([c, v]) => esc(c) + " · " + esc(v));
  return `<div class="mp-relaciones">
    <div><h3>Requiere</h3>${grupos.length ? `<div class="mp-opciones">${grupos.join(" <b>Y</b> ")}</div>`
      : n.aviso ? "" : "<p>Sin prerrequisitos publicados.</p>"}
      ${n.aviso ? `<p class="mp-aviso">${esc(n.aviso)}</p>` : ""}
      ${notas.length ? `<p>Notas mínimas por verificar · ${notas.join(", ")}</p>` : ""}</div>
    <div><h3>Es requisito u opción para</h3>
      ${n.dependientes.length ? `<div class="mp-opciones">${n.dependientes.map(salto).join("")}</div>`
        : "<p>Sin dependientes conocidos.</p>"}</div></div>`;
}

export function montarMapa(caja, malla, eleg, vista, abrirDetalle) {
  const mapa = trazarMapa(malla, eleg);
  const {nodos, columnas} = mapa;
  if (!nodos.size) {
    caja.textContent = "No hay materias en esta malla.";
    return () => {};
  }
  caja.innerHTML = `<div class="mp-barra">
      <select id="mapa-centro" aria-label="Centrar materia en el mapa"></select>
      <div class="mp-controles" role="group" aria-label="Ajustar mapa">
        <button type="button" id="mapa-alejar" aria-label="Alejar mapa" title="Alejar mapa">−</button>
        <button type="button" id="mapa-escala" title="Restaurar escala al 100 %"></button>
        <button type="button" id="mapa-acercar" aria-label="Acercar mapa" title="Acercar mapa">+</button>
        <button type="button" id="mapa-centrar" title="Centrar selección">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/>
          <path d="M12 1v5M12 18v5M1 12h5M18 12h5"/></svg>Centrar</button>
      </div>
    </div>
    <div class="mp-leyenda"><span>Requisito</span><span>Alternativa</span></div>
    <div id="mapa-ventana" tabindex="-1">${dibujo(mapa)}</div>
    <div class="mp-seleccion">
      <div id="mapa-actual" aria-live="polite" aria-atomic="true"></div>
      <button type="button" id="mapa-detalle" aria-controls="detalle">Ver detalle</button>
    </div>
    <div id="mapa-resumen"></div>
    <p class="small muted" id="mapa-ayuda">Desplaza el mapa para ver más semestres. Usa las flechas para cambiar de materia.
      Las líneas muestran conexiones dentro de la malla.</p>`;
  const buscar = sel => caja.querySelector(sel);
  const ventana = buscar("#mapa-ventana"), plano = buscar(".mp-plano"), red = buscar(".mp-red");
  const selector = buscar("#mapa-centro"), detalle = buscar("#mapa-detalle");
  const acercar = buscar("#mapa-acercar"), alejar = buscar("#mapa-alejar"), escala = buscar("#mapa-escala");
  const botones = new Map([...red.querySelectorAll("[data-nodo-mapa]")].map(b => [b.dataset.nodoMapa, b]));
  const lineas = [...red.querySelectorAll("path[data-desde]")];
  const filas = Math.max(...columnas.map(c => c.materias.length));
  const cursos = columnas.flatMap(c => c.materias);
  let anchoColumna;

  function centrar() {
    const n = nodos.get(vista.centroMapa);
    if (!n) return;
    ventana.scrollTo({
      left: (n.columna + .5) * anchoColumna - ventana.clientWidth / 2,
      top: (n.fila + .5) * PASO_Y * vista.escalaMapa / 100 - (ventana.clientHeight - red.offsetTop) / 2,
      behavior: "instant",
    });
  }

  function zoom(porcentaje) {
    vista.escalaMapa = Math.min(140, Math.max(60, porcentaje));
    const factor = vista.escalaMapa / 100;
    escala.textContent = vista.escalaMapa + " %";
    escala.setAttribute("aria-label", escala.textContent + " · Restaurar escala al 100 %");
    plano.style.setProperty("--mp-zoom", factor);
    // En modo compacto caben tres semestres, con la materia elegida entre sus vecinos.
    anchoColumna = vista.escalaMapa === 60 ?
      Math.min(PASO_X * factor, Math.max(96, ventana.clientWidth / 3)) : PASO_X * factor;
    plano.style.width = columnas.length * anchoColumna + "px";
    red.style.height = filas * PASO_Y * factor + "px";
    plano.classList.toggle("mp-compacto", vista.escalaMapa === 60);
    for (const [c, b] of botones) {
      const n = nodos.get(c);
      b.style.left = n.x * anchoColumna / PASO_X + "px";
      b.style.top = n.y * factor + "px";
      b.style.width = ANCHO * anchoColumna / PASO_X + "px";
      b.style.height = ALTO * factor + "px";
    }
    if ((vista.escalaMapa === 60 && document.activeElement === alejar) ||
        (vista.escalaMapa === 140 && document.activeElement === acercar)) escala.focus();
    alejar.disabled = vista.escalaMapa === 60;
    acercar.disabled = vista.escalaMapa === 140;
    centrar();
  }
  // Reubicar también si el navegador actualiza el área desplazable tras el zoom o al girar.
  const reajustar = new ResizeObserver(centrar);
  reajustar.observe(red);
  reajustar.observe(ventana);
  zoom(vista.escalaMapa ?? (ventana.clientWidth < 460 ? 60 : 100));
  acercar.onclick = () => zoom(vista.escalaMapa + 20);
  alejar.onclick = () => zoom(vista.escalaMapa - 20);
  escala.onclick = () => zoom(100);
  buscar("#mapa-centrar").onclick = centrar;
  detalle.onclick = () => abrirDetalle(vista.centroMapa, detalle);

  function seleccionar(codigo, enfocar = false) {
    const n = nodos.get(codigo);
    if (!n) return;
    if (vista.centroMapa !== codigo) document.getElementById("detalle")?.replaceChildren();
    vista.centroMapa = codigo;
    selector.value = codigo;
    const requisitos = new Set(n.grupos.flat());
    for (const [c, b] of botones) {
      b.tabIndex = c === codigo ? 0 : -1;
      b.setAttribute("aria-pressed", String(c === codigo));
      b.dataset.vinculo = requisitos.has(c) ? "requisito" : n.dependientes.includes(c) ? "dependiente" : "";
    }
    for (const linea of lineas) {
      const activa = linea.dataset.desde === codigo || linea.dataset.hasta === codigo;
      linea.dataset.activa = String(activa);
      if (activa) linea.parentNode.append(linea);
    }
    buscar("#mapa-actual").innerHTML = `<b>${esc(n.codigo)} · ${esc(n.nombre)}</b>
      <span>${esc(titulo(n.semestre))} · ${esc(n.creditos)} cr · ${esc(n.estado)}</span>`;
    buscar("#mapa-resumen").innerHTML = relaciones(n, mapa);
    centrar();
    if (enfocar) botones.get(codigo).focus({preventScroll: true});
  }
  selector.onchange = () => seleccionar(selector.value);
  red.onclick = ev => {
    const boton = ev.target.closest("[data-nodo-mapa]");
    if (boton) seleccionar(boton.dataset.nodoMapa);
  };
  buscar("#mapa-resumen").onclick = ev => {
    const boton = ev.target.closest("[data-ir-mapa]");
    if (boton) {
      seleccionar(boton.dataset.irMapa, true);
      ventana.scrollIntoView({block: "nearest"});
    }
  };
  red.onkeydown = ev => {
    if (ev.altKey || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    const n = nodos.get(ev.target.dataset.nodoMapa);
    if (!n) return;
    const lista = columnas[n.columna].materias;
    const lateral = i => columnas[i]?.materias[Math.min(n.fila, columnas[i].materias.length - 1)];
    const siguiente = {ArrowUp: lista[n.fila - 1], ArrowDown: lista[n.fila + 1], Home: lista[0], End: lista.at(-1),
      ArrowLeft: lateral(n.columna - 1), ArrowRight: lateral(n.columna + 1)}[ev.key];
    if (siguiente) {
      ev.preventDefault();
      seleccionar(siguiente.codigo, true);
    }
  };

  return visibles => {
    const conjunto = new Set(visibles);
    const coincidencias = cursos.filter(m => conjunto.has(m.codigo));
    const filtrado = coincidencias.length < nodos.size;
    for (const [c, b] of botones) b.dataset.coincide = String(conjunto.has(c));
    plano.classList.toggle("mp-filtrado", filtrado);
    // Todas las materias siguen navegables, incluidas las ramas fuera del filtro.
    const opciones = lista => lista.map(m => `<option value="${esc(m.codigo)}">${esc(m.codigo)} · ${esc(m.nombre)}</option>`).join("");
    selector.innerHTML = filtrado && coincidencias.length ?
      `<optgroup label="Coincidencias">${opciones(coincidencias)}</optgroup>
       <optgroup label="Resto de la malla">${opciones(cursos.filter(m => !conjunto.has(m.codigo)))}</optgroup>` : opciones(cursos);
    const lista = coincidencias.length ? coincidencias : cursos;
    const inicial = lista.find(n => n.codigo === vista.centroMapa) ||
      lista.find(n => n.dependientes.some(c => nodos.get(c).columna > n.columna) &&
        n.grupos.some(g => g.some(c => nodos.get(c)?.columna < n.columna))) || lista[0];
    seleccionar(inicial.codigo);
  };
}
