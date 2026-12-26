// Vistas de «Mi plan». Cada navegación destruye el formulario y las notas locales.
import { api } from "./api.js";
import { confirmar, esc, errorHtml, cargando } from "./ui.js";
import {
  MAX_BYTES, NOTAS, auditar, calcularGpa, comparar, completa, computacion, emprendimiento, incierta,
  incompatibilidadDoble, leerHistorial, proyectar, rutaCritica, segundaCarrera, suma,
} from "./academico.js";

const VISTAS = new Map([
  ["proyeccion", ["Proyección"]],
  ["grafo", ["Prerrequisitos", grafo]],
  ["auditoria", ["Graduación", auditoria]],
  ["historial", ["Importar aprobadas", historial]],
  ["gpa", ["Simular GPA", gpa]],
  ["carreras", ["Carreras y minors", carreras]],
]);
const archivos = "https://www.usfq.edu.ec/sites/default/files/";
const manual = pagina => `<a href="${archivos}2024-04/manual-del-estudiante-de-grado-23042024.pdf#page=${pagina}"
  rel="noopener noreferrer" target="_blank">Manual de grado USFQ · abril 2024, pág. ${pagina}</a>`;
const enlace = (k, nombre, actual) => `<a href="#/plan${k === "proyeccion" ? "" : "?ver=" + k}"
  ${actual === k ? 'aria-current="page"' : ""}>${nombre}</a>`;
export const menuPlan = actual => `<nav aria-label="Mi plan de carrera" class="estudios-menu">${[...VISTAS]
  .map(([k, [nombre]]) => enlace(k, nombre, actual)).join("")}</nav>`;

function fuente(m) {
  const url = /^https:\/\/wsexternal\.usfq\.edu\.ec\/MallaCurricular-USFQ\//.test(m.fuente) ?
    `<a target="_blank" rel="noopener noreferrer" href="${esc(m.fuente)}">Malla digital USFQ</a>` : "Malla del catálogo";
  return `<p class="small muted">${url} · ${esc(m.carrera)} · ${esc(m.consultado?.slice(0,10) || m.version)}
    · ${m.verificacion === "verificada_manualmente" ? "Revisión manual del proyecto" : "Extracción automática por verificar"}.</p>`;
}

export function mostrarEstudios(app, contexto, vista) {
  const render = VISTAS.get(vista)?.[1];
  if (!render) return false;
  const elegibles = new Map(contexto.eleg.materias.map(m => [m.codigo, m]));
  const materias = contexto.malla.materias.map(m => ({...m, ...elegibles.get(m.codigo)}));
  app.innerHTML = menuPlan(vista) + '<section class="card estudios"></section>';
  render(app.querySelector(".estudios"), {...contexto, materias});
  return true;
}

function estado(m) {
  if (m.marcador) return "Casilla por confirmar";
  if (m.estado === "aprobada") return m.origen === "equivalencia" ? "Equivalencia declarada" : "Aprobada";
  if (m.estado === "exonerada") return "Exonerada";
  if (incierta(m)) return "Por verificar";
  return m.estado === "habilitada" ? "Disponible" : m.estado === "bloqueada" ? "Bloqueada" : "Pendiente";
}

const opciones = ms => ms.map(m =>
  `<option value="${esc(m.codigo)}">${esc(m.codigo)} · ${esc(m.nombre)}</option>`).join("");
const semestre = s => s === "V" ? "Verano" : "Semestre " + esc(s);

function grafo(box, {malla, materias}) {
  const mapa = new Map(materias.map(m => [m.codigo, m]));
  const ruta = rutaCritica(materias);
  const niveles = [...new Set(materias.map(m => m.semestre))];
  box.innerHTML = `<h1>Mapa de prerrequisitos</h1>
    <p class="muted">Sigue las flechas para ver qué necesitas y qué materias dependen de la que selecciones.</p>
    <label class="field">Explorar materia<select id="grafo-materia">${opciones(materias)}</select></label>
    <div class="ac-herramientas">
      <div role="group" aria-label="Tamaño del mapa">
        <button type="button" data-zoom-mapa="-20" aria-label="Alejar mapa" title="Alejar mapa">−</button>
        <output id="grafo-escala" aria-label="Escala del mapa">100 %</output>
        <button type="button" data-zoom-mapa="20" aria-label="Acercar mapa" title="Acercar mapa">+</button>
        <button type="button" data-zoom-mapa="0" aria-label="Restaurar tamaño">Restaurar</button>
      </div>
      <div role="group" aria-label="Explorar conexiones">
        <button type="button" data-ir="requisitos" aria-label="Ir a requisitos">Requisitos</button>
        <button type="button" data-ir="centro" aria-label="Ir al centro del mapa">Centro</button>
        <button type="button" data-ir="dependientes" aria-label="Ir a dependientes">Dependientes</button>
      </div>
    </div>
    <p class="small muted ac-ayuda" id="grafo-ayuda">Usa ← y → para cambiar de grupo, ↑ y ↓ para recorrer las materias
      y Enter para abrir una.</p>
    <div id="grafo" data-zoom="100" role="group" aria-label="Relaciones entre materias"
      aria-describedby="grafo-ayuda"></div>
    <h2>Ruta crítica pendiente</h2>
    ${ruta.length ? `<p class="small muted">Una cadena larga de requisitos obligatorios conocidos, sin contar alternativas.
      Puede cambiar al actualizar tu progreso.</p><div class="ac-ruta">${ruta.map(c =>
      `<button class="ac-codigo" data-nodo="${esc(c)}">${esc(c)}</button>`).join('<span aria-hidden="true">→</span>')}</div>`
    : '<p>No quedan cadenas obligatorias comprobables con estos datos.</p>'}
    <h2>Créditos por semestre de la malla</h2>
    <div class="ac-semestres">${niveles.map(s => {
      const cursos = materias.filter(m => m.semestre === s);
      const total = suma(cursos), aprobados = suma(cursos.filter(completa));
      return `<details><summary>${semestre(s)} · ${aprobados}/${total} cr</summary>
        ${cursos.map(m => `<button class="ac-nodo" data-nodo="${esc(m.codigo)}"
          aria-label="${esc(m.codigo)} · ${m.creditos} cr · ${estado(m)} · ${esc(m.nombre)}">${esc(m.codigo)} · ${m.creditos} cr
          <small>${estado(m)}</small></button>`).join("")}</details>`;
    }).join("")}</div>${fuente(malla)}`;
  const selector = box.querySelector("#grafo-materia");
  const escena = box.querySelector("#grafo");
  const escala = box.querySelector("#grafo-escala");
  const saltos = box.querySelectorAll("[data-ir]");
  const zoom = box.querySelectorAll("[data-zoom-mapa]");
  function ajustar(paso) {
    const valor = paso ? Math.max(80, Math.min(160, Number(escena.dataset.zoom) + paso)) : 100;
    escena.dataset.zoom = String(valor);
    escala.textContent = valor + " %";
    for (const b of zoom) {
      const delta = Number(b.dataset.zoomMapa);
      const limite = (delta < 0 && valor === 80) || (delta > 0 && valor === 160);
      if (limite && b === document.activeElement) box.querySelector('[data-zoom-mapa="0"]').focus();
      b.disabled = limite;
    }
  }
  for (const b of zoom) b.addEventListener("click", () => ajustar(Number(b.dataset.zoomMapa)));
  const grupo = lado => [...escena.querySelectorAll('[data-lado="' + lado + '"] :is(button, #nodo-actual)')];
  for (const b of saltos) b.addEventListener("click", () => grupo(b.dataset.ir)[0]?.focus());
  escena.addEventListener("keydown", ev => {
    if (ev.altKey || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    const lado = ev.target.closest("[data-lado]")?.dataset.lado;
    if (!lado) return;
    const grupos = ["requisitos", "centro", "dependientes"].map(grupo).filter(g => g.length);
    const i = grupos.findIndex(g => g.includes(ev.target));
    if (i < 0) return;
    const lista = grupos[i], j = lista.indexOf(ev.target);
    const siguiente = {
      ArrowLeft: grupos[i - 1]?.[0], ArrowRight: grupos[i + 1]?.[0],
      ArrowUp: lista[j - 1], ArrowDown: lista[j + 1], Home: lista[0], End: lista.at(-1),
    }[ev.key];
    if (siguiente) {
      ev.preventDefault();
      siguiente.focus();
    }
  });
  const nodo = c => {
    const m = mapa.get(c);
    if (!m) return `<div class="ac-nodo">${esc(c)}<small>${c.includes(">=") ? "Condición" : "Fuera de la malla"}</small></div>`;
    return `<button class="ac-nodo" data-nodo="${esc(c)}" data-hecha="${completa(m)}">
      <b>${esc(c)}</b> · ${esc(m.nombre)}<small>${estado(m)} · ${m.creditos} cr</small></button>`;
  };
  function mostrar(codigo) {
    const m = mapa.get(codigo);
    if (!m) { escena.innerHTML = "<p>No hay información para esta materia.</p>"; return; }
    selector.value = codigo;
    const dependientes = materias.filter(x => x.grupos?.some(g => g.includes(codigo)));
    const previas = m.grupos?.map(g => g.map(nodo).join("<strong>o</strong>")).join("<strong>y</strong>");
    const minimas = Object.entries(m.notas_minimas || {}).map(([c, nota]) => esc(c) + " · " + esc(nota));
    escena.innerHTML = `<div class="ac-grafo">
      <section data-lado="requisitos"><h2>Requiere</h2>${previas || `<p class="muted">${incierta(m) || m.marcador ?
        "Confirma los requisitos con tu coordinación." : "Sin prerrequisitos publicados."}</p>`}</section>
      <article class="ac-centro" data-lado="centro"><h2 tabindex="0" id="nodo-actual">${esc(codigo)}</h2>${esc(m.nombre)}
        <p>${semestre(m.semestre)} · ${m.creditos} cr</p><b>${estado(m)}</b></article>
      <section data-lado="dependientes"><h2>Es requisito u opción para</h2>${dependientes.map(x => nodo(x.codigo)).join("") ||
        '<p class="muted">Sin dependientes conocidos.</p>'}</section>
    </div>
    ${m.ajuste_regla || m.motivo ? `<p class="notice">${esc(m.ajuste_regla || m.motivo)}</p>` : ""}
    ${minimas.length ? `<p class="small">Notas mínimas publicadas por verificar · ${minimas.join(", ")}</p>` : ""}
    <p class="small muted">Disponibilidad académica según lo declarado, sin comprobar cupos.
      <a href="#/malla">Editar el progreso</a></p>`;
    for (const b of saltos) b.disabled = !grupo(b.dataset.ir).length;
  }
  selector.addEventListener("change", () => mostrar(selector.value));
  box.addEventListener("click", ev => {
    const b = ev.target.closest("[data-nodo]");
    if (b) { mostrar(b.dataset.nodo); escena.querySelector("#nodo-actual")?.focus(); }
  });
  mostrar(ruta[1] || selector.value);
}

function auditoria(box, {malla, materias, progreso}) {
  box.id = "auditoria";
  const r = auditar(materias);
  const total = suma(materias), publicado = malla.creditos_totales_publicados;
  const guia = [...(malla.guia_especializacion || []), ...(malla.avisos || [])];
  const anteriores = [...(progreso?.historial?.aprobadas || []), ...Object.keys(progreso?.historial?.equivalencias || {})];
  box.innerHTML = `<h1>Auditoría de graduación</h1><p class="muted">${esc(malla.titulo)} · Avance declarado</p>
    <div class="ac-resumen"><div><b>${r.cubiertos}</b> créditos cubiertos</div>
      <div><b>${r.pendientes}</b> pendientes</div><div><b>${total}</b> en la malla</div></div>
    <p role="note">Esta estimación incluye tus equivalencias declaradas. No acredita una graduación.
      Compara las categorías orientativas con tu reporte oficial de progreso.</p>
    ${publicado != null && Number(publicado) !== total ? `<p class="notice">La fuente indica ${esc(publicado)} créditos
      y las filas suman ${total}. Revisa esta diferencia con tu coordinación.</p>` : ""}
    ${Object.entries(r.grupos).map(([grupo, ms]) => {
      if (!ms.length) return "";
      const n = ms.filter(completa).length;
      return `<details class="ac-area"><summary>${grupo} · ${n}/${ms.length} materias
        <progress aria-label="${grupo}: ${n} de ${ms.length}" value="${n}" max="${ms.length}"></progress>
        <small>${suma(ms.filter(completa))} de ${suma(ms)} cr</small></summary>
        <ul>${ms.map(m => `<li><b>${esc(m.codigo)}</b> ${esc(m.nombre)} · ${m.creditos} cr · ${estado(m)}</li>`).join("")}</ul>
      </details>`;
    }).join("")}
    <h2>Lo que falta confirmar</h2>
    <p>Revisa inglés, Writing Intensive, mínimos de nota y GPA, electivas, prácticas y titulación.
      Un curso puede cubrir varias áreas. Aquí se cuenta una vez, y las casillas no certifican el curso concreto.</p>
    ${r.revisar.length ? `<p class="notice">Reglas pendientes de verificación · ${r.revisar.map(m => esc(m.codigo)).join(", ")}</p>` : ""}
    ${anteriores.length ? `<p>En tu historial, fuera de esta malla · ${anteriores.map(esc).join(", ")}.</p>` : ""}
    <h3>Guía de especialización</h3>
    ${guia.length ? `<ul>${guia.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` :
      "<p>Sin instrucciones adicionales verificadas. Consulta a tu coordinación.</p>"}
    ${fuente(malla)}<p class="small">${manual(34)}</p>
    <h2>Proyección orientativa</h2><div id="horizonte" role="status">Calculando…</div>
    <a href="#/plan">Ajustar la carga y revisar semestres</a>`;
  const horizonte = box.querySelector("#horizonte");
  api.proyectarPlan({}).then(r => {
    horizonte.textContent = r.sin_ubicar.length ?
      `Quedan ${r.sin_ubicar.length} materias sin ubicar. No se puede estimar un semestre de cierre.` :
      `${r.semestres_restantes} semestres con una carga de hasta ${r.parametros.creditos_max} créditos.
       Sujeto a la oferta y a la validación de requisitos.` +
      (r.materias.requisito_por_verificar ? ` Hay ${r.materias.requisito_por_verificar} materias ubicadas
        provisionalmente con requisitos sin confirmar.` : "");
  }).catch(() => { horizonte.textContent = "No se pudo calcular la proyección."; });
}

function historial(box, {malla, materias, recargar, visitante}) {
  const opcionesCursos = opciones(materias.filter(m => !m.marcador));
  const previas = new Set(materias.filter(completa).map(m => m.codigo));
  box.innerHTML = `<h1>Importar materias aprobadas</h1>
    <p>Usa un CSV de una columna con la cabecera <code>codigo</code> y un código por fila. Incluye solo cursos
      que ya aprobaste. Omite nombres, credenciales y calificaciones.</p>
    <p class="muted small">Archivo UTF-8 · hasta 64 KiB y 300 filas · La lectura ocurre en tu navegador.
      ${visitante ? "Durante la visita, el progreso es temporal. El motor recibe los códigos y el perfil académico para simular."
        : "Al confirmar solo se envían la carrera y los nuevos códigos elegidos."}</p>
    <details><summary>Ver ejemplo de formato</summary><pre>codigo\n${materias.filter(m => !m.marcador).slice(0,2)
      .map(m => esc(m.codigo)).join("\n")}</pre></details>
    <label class="field">Elegir CSV<input type="file" id="archivo-historial" accept=".csv,text/csv"></label>
    <div id="previa"></div><p role="status" id="resultado-historial"></p>`;
  const archivo = box.querySelector("#archivo-historial");
  const previa = box.querySelector("#previa");
  const resultado = box.querySelector("#resultado-historial");
  let revision = 0;
  function pintar(filas) {
    previa.innerHTML = `<h2>Vista previa · ${esc(malla.carrera)}</h2>
      <p>Corrige las filas desconocidas o déjalas fuera. Se conservan las materias y equivalencias registradas.</p>
      <div class="ac-filas">${filas.map((c, i) => `<div><label>Fila ${i + 2}
        <select data-fila><option value="">${c ? "Omitir" : "Sin coincidencia · omitir"}</option>${opcionesCursos}</select>
        </label><span class="small"></span></div>`).join("")}</div>
      <div class="row"><button class="btn btn-red" id="agregar-historial">Agregar</button>
        <button class="btn btn-ghost" id="descartar">Descartar</button></div>`;
    const controles = [...previa.querySelectorAll("select")];
    const boton = previa.querySelector("#agregar-historial");
    controles.forEach((sel,i) => { sel.value = filas[i]; });
    function seleccion() {
      const elegidas = new Set();
      for (const sel of controles) {
        const c = sel.value;
        sel.parentNode.nextElementSibling.textContent = !c ? "Omitida" : previas.has(c) ? "Ya cubierta" :
          elegidas.has(c) ? "Repetida" : "Nueva";
        if (c && !previas.has(c)) elegidas.add(c);
      }
      boton.disabled = !elegidas.size;
      boton.textContent = `Agregar ${elegidas.size} aprobadas`;
      return [...elegidas];
    }
    seleccion();
    controles.forEach(sel => sel.addEventListener("change", seleccion));
    previa.querySelector("#descartar").addEventListener("click", () => {
      previa.replaceChildren();
      resultado.textContent = "";
      archivo.focus();
    });
    boton.addEventListener("click", async () => {
      const nuevas = seleccion();
      if (!nuevas.length || !await confirmar(`¿Agregar ${nuevas.length} materias aprobadas a ${malla.carrera}?`, "Agregar")
          || !boton.isConnected) return;
      boton.disabled = true;
      archivo.disabled = true;
      controles.forEach(s => { s.disabled = true; });
      previa.querySelector("#descartar").disabled = true;
      try {
        const {agregadas} = await api.agregarAprobadas(malla.carrera, nuevas);
        previa.replaceChildren();
        nuevas.forEach(c => previas.add(c));
        let mensaje = `Se agregaron ${agregadas} materias. Revisa el avance en Graduación.`;
        if (box.isConnected) {
          try { await recargar(); } catch { mensaje += " Vuelve a cargar para ver el progreso."; }
        }
        resultado.textContent = mensaje;
      } catch (e) {
        resultado.textContent = e.message;
        controles.forEach(s => { s.disabled = false; });
        previa.querySelector("#descartar").disabled = false;
        boton.disabled = false;
      } finally { archivo.disabled = false; }
    });
  }
  archivo.addEventListener("change", async () => {
    const id = ++revision;
    const fichero = archivo.files[0];
    archivo.value = "";
    previa.replaceChildren();
    resultado.textContent = "";
    if (!fichero) return;
    if (fichero.size > MAX_BYTES || !/\.csv$/i.test(fichero.name)) {
      resultado.textContent = "Elige un archivo .csv de hasta 64 KiB.";
      return;
    }
    try {
      const datos = new TextDecoder("utf-8", {fatal:true}).decode(await fichero.arrayBuffer());
      if (revision === id && box.isConnected) pintar(leerHistorial(datos, materias));
    } catch (e) {
      if (revision === id) resultado.textContent = e instanceof TypeError ? "Guarda el CSV en UTF-8." : e.message;
    }
  });
}

function gpa(box) {
  const grupos = [["anterior", "Períodos anteriores"], ["actual", "Período actual"], ["futuro", "Notas futuras"]];
  box.innerHTML = `<h1>Simulador de GPA</h1>
    <p>Ingresa los créditos y la nota de cada curso. Puedes agrupar los créditos que tengan la misma nota.
      Estos datos se borran al salir de la vista.</p>
    <form id="gpa-form" autocomplete="off">
      <div id="resumen-gpa" class="ac-resumen" role="status"></div>
      <div class="ac-periodos">${grupos.map(([k,t]) => `<fieldset><legend>${t}</legend>
        <div id="gpa-${k}"></div><button type="button" class="btn btn-sm btn-ghost" data-agregar="${k}"
          aria-label="Agregar nota · ${t}">+ Agregar nota</button></fieldset>`).join("")}</div>
      <div class="row"><label class="field">Meta acumulada sobre 4
        <input type="number" step="0.01" min="0" max="4" id="meta-gpa" placeholder="Opcional"></label>
        <button class="btn btn-ghost" type="button" id="limpiar-notas">Borrar notas</button></div>
      <p role="status" id="meta-resultado"></p>
    </form>
    <h2>Cómo se calcula</h2>
    <p>Se suman los puntos de cada nota por sus créditos y se divide por los créditos que afectan el promedio.
      A = 4, B = 3, C = 2, D = 1 y F o N = 0. Las demás opciones y los cursos de cero créditos quedan fuera.
      Redondeo visual a dos decimales.</p>
    <p class="small muted">Simulación orientativa. Usa solo intentos computables según tu kárdex. No se infiere
      aprobación ni se aplican excepciones por repeticiones, retiros u homologaciones. Verifica las reglas
      vigentes con Registro. ${manual(48)}</p>`;
  const form = box.querySelector("form");
  const resumen = box.querySelector("#resumen-gpa"), resultado = box.querySelector("#meta-resultado");
  const meta = box.querySelector("#meta-gpa");
  const formato = n => n === null ? "—" : n.toFixed(2).replace(".", ",");
  const cr = n => Number(n.toFixed(2)).toString().replace(".", ",");
  function actualizar() {
    const filas = [];
    resultado.textContent = "";
    for (const fila of form.querySelectorAll("[data-periodo]")) {
      const creditos = fila.querySelector("input"), nota = fila.querySelector("select").value;
      if (!creditos.validity.valid || (!!creditos.value !== !!nota)) {
        resumen.textContent = "Completa los créditos y la nota de cada fila que uses.";
        return;
      }
      if (nota) filas.push({periodo: fila.dataset.periodo, creditos: Number(creditos.value), nota});
    }
    if (!meta.validity.valid) {
      resumen.textContent = "Revisa la meta. Usa un valor de 0 a 4 con hasta dos decimales.";
      return;
    }
    const r = calcularGpa(filas, meta.value ? Number(meta.value) : null);
    resumen.innerHTML = `<div><b>${formato(r.actual)}</b>Período actual</div>
      <div><b>${formato(r.acumulado)}</b>Acumulado · ${cr(r.acumulados)} cr</div>
      <div><b>${formato(r.simulado)}</b>Simulado · +${cr(r.futuros)} cr</div>`;
    if (meta.value) {
      const valor = r.necesario;
      resultado.textContent = valor === null ? "Agrega créditos futuros que afecten tu GPA para evaluar la meta." :
        valor > 4 + 1e-10 ? "La meta no es alcanzable con esos créditos futuros, incluso con A en todos." :
        valor <= 0 ? "El acumulado alcanzaría la meta incluso con cero puntos en esos créditos futuros." :
        `Necesitas un promedio futuro de al menos ${formato(Math.ceil(valor * 100 - 1e-8) / 100)} en ${cr(r.futuros)} créditos.
          Con estas notas ${r.simulado + 1e-10 >= Number(meta.value) ? "alcanzas" : "no alcanzas"} la meta.`;
    }
  }
  function agregar(k, enfocar) {
    const lista = form.querySelector("#gpa-" + k);
    if (lista.children.length >= 100) return;
    const fila = document.createElement("div");
    fila.dataset.periodo = k;
    const opciones = Object.keys(NOTAS).map(n => `<option>${n}</option>`).join("");
    fila.innerHTML = `<label>Créditos<input type="number" min="0" max="999" step="0.01" inputmode="decimal"></label>
      <label>Nota<select><option value="">—</option>${opciones}</select></label>
      <button type="button" class="ac-codigo" aria-label="Eliminar fila">×</button>`;
    fila.querySelector("button").addEventListener("click", () => {
      fila.remove();
      form.querySelector(`[data-agregar="${k}"]`).focus();
      actualizar();
    });
    lista.append(fila);
    if (enfocar) fila.querySelector("input").focus();
  }
  form.addEventListener("submit", e => e.preventDefault());
  form.addEventListener("input", actualizar);
  form.querySelectorAll("[data-agregar]").forEach(b =>
    b.addEventListener("click", () => agregar(b.dataset.agregar, true)));
  function vaciar() {
    meta.value = "";
    for (const [k] of grupos) { form.querySelector("#gpa-" + k).replaceChildren(); agregar(k); }
    actualizar();
  }
  box.querySelector("#limpiar-notas").addEventListener("click", vaciar);
  vaciar();
}

function listaMaterias(titulo, materias) {
  if (!materias.length) return "";
  return `<details class="ac-area"><summary>${esc(titulo)} · ${materias.length} · ${suma(materias)} cr</summary>
    <ul>${materias.map(m => {
      const grupos = (m.grupos || []).map(g => "(" + g.map(esc).join(" o ") + ")").join(" y ");
      return `<li><b>${esc(m.codigo)}</b> ${esc(m.nombre)} · ${m.creditos} cr
        ${m.motivo ? " · " + esc(m.motivo) : ""}${incierta(m) ? " · Requisito por verificar" :
          grupos ? `<br><small>Requiere ${grupos}</small>` : ""}</li>`;
    }).join("")}</ul></details>`;
}

function escenarios(calcular, carga) {
  const cargas = [carga, carga === 3 ? 6 : Math.max(3, carga - 3)];
  return `<h2>Dos escenarios de carga</h2>
    <p class="small muted">Estimaciones por orden de malla y grupos de prerrequisitos, con hasta ocho cursos por semestre.
      Las casillas reservan créditos. No se verifican notas, coincidencias horarias, oferta, cupos ni la carga autorizada.</p>
    <div class="ac-comparar">${cargas.map(tope => {
      const r = calcular(tope);
      return `<article><h3>Hasta ${tope} créditos</h3>
        <p>${r.sinUbicar.length ? "Estimación incompleta" : `${r.semestres.length} semestres estimados`}</p>
        <details><summary>Ver distribución</summary><ol>${r.semestres.map((ms, i) =>
          `<li>${i === r.finPrimera ? "<b>Segunda carrera</b> · " : ""}${suma(ms)} cr · ${ms.map(m=>esc(m.codigo)).join(", ")}</li>`
        ).join("")}</ol></details>
        ${listaMaterias("Sin ubicar por requisitos o carga", r.sinUbicar)}</article>`;
    }).join("")}</div>`;
}

function compararCarreras(origen, destino, materias, doble, carga) {
  const conflicto = doble && incompatibilidadDoble(origen, destino);
  const encabezado = `<h2>${esc(destino.titulo)} · ${esc(destino.carrera)}</h2>${fuente(destino)}`;
  if (conflicto) return encabezado + `<div class="notice">${esc(conflicto)} ${manual(43)}</div>`;
  const r = comparar(materias, destino.materias);
  const cursos = doble ? r.doble : r.cambio;
  const simular = doble ? tope => segundaCarrera(materias, r, tope) :
    tope => proyectar(cursos, tope, r.reutilizadas.map(m => m.codigo));
  return `${encabezado}
    <div class="ac-resumen"><div><b>${r.reutilizables}</b>cr aprobados por validar</div>
      <div><b>${suma(r.compartidas)}</b>cr comunes potenciales</div>
      <div><b>${suma(cursos)}</b>cr ${doble ? "adicionales" : "por cursar"}</div></div>
    <p class="notice">Cada coincidencia es una hipótesis pendiente de confirmación oficial.
      Se exige el mismo código, nombre, créditos y reglas. Las casillas se cuentan por separado.</p>
    ${doble ? `<a id="generar-doble-plan" class="btn btn-red" href="#/generar?segunda=${encodeURIComponent(destino.carrera)}">Generar horario de ambas carreras</a>` : ""}
    ${listaMaterias("Aprobadas candidatas",r.reutilizadas)}
    ${listaMaterias("Coincidencias entre las dos mallas",r.compartidas)}
    ${listaMaterias("Conflictos · sin descontar créditos",r.conflictos)}
    ${listaMaterias(doble ? "Materias adicionales" : "Materias por cursar",cursos)}
    ${doble ? `<h2>Antes de solicitar la segunda carrera</h2>
      <p>El escenario prioriza terminar tu primera malla y luego las materias adicionales.
        Separa PASEM y el curso final. Deja al menos un semestre ordinario entre títulos.
        Confirma jornada, autorización, GPA y plazos. ${manual(42)}</p>
      <details class="ac-area"><summary>Condiciones para consultar con Registro</summary>
        <p>El manual de 2024 exige dos semestres regulares previos y declarar la segunda carrera hasta el fin del
          tercer año. Indica un GPA de 2,80 para solicitarla, o 3,00 en Derecho. Verifica las autorizaciones, la carga
          de la primera malla y las restricciones por tercera matrícula o bajo rendimiento. ${manual(44)}</p>
      </details>` : ""}
    ${escenarios(simular, carga)}`;
}

function minorEmprendimiento(materias, cade, carga) {
  const cursos = emprendimiento(cade, materias);
  const r = comparar(materias, cursos);
  return `<h2>Emprendimiento · 15 créditos</h2>
    <p>Cinco materias. La opción de Finanzas depende del colegio. CADE cursa FIN 2001 y los demás, FIN 3084.
      Confirma la opción y el uso compartido de cursos antes de inscribirte.</p>
    <p class="small"><a href="${archivos}2026-04/usfq-subespecializacion-cade-emprendimiento_2026.pdf"
      target="_blank" rel="noopener noreferrer">Malla USFQ · Emprendimiento 2026</a></p>
    <p>Finanzas seleccionada · <b>${cade ? "FIN 2001" : "FIN 3084"}</b></p>
    ${listaMaterias("Obligatorias", cursos)}
    ${listaMaterias("Posibles coincidencias", r.compartidas)}
    ${listaMaterias("Conflictos por revisar", r.conflictos)}
    <p>${r.reutilizables} créditos aprobados podrían coincidir. La proyección reserva cada curso del minor,
      sin asumir que te validarán créditos. Revisa los requisitos de FIN 2001 si te aplica.</p>
    ${escenarios(tope => proyectar(cursos, tope), carga)}`;
}

function minorComputacion(materias, referencia, carga) {
  const r = computacion(materias, referencia.materias);
  const previas = materias.filter(m => completa(m) && m.origen !== "equivalencia").map(m => m.codigo);
  return `<h2>Computación · 18 créditos</h2>
    <p>Seis cursos CMP de 3 créditos. Dos de nivel 1000 o superior, dos de 2000 o superior y dos de 3000 o superior.
      Se excluyen las materias de tu malla. No se comparten créditos.</p>
    <p class="small"><a href="${archivos}2022-03/malla-subespecializacion-poli-ingenieria-en-ciencias-de-las-computacion.pdf"
      target="_blank" rel="noopener noreferrer">Malla USFQ · Computación 2022</a></p>
    <p>Candidatas en la malla de ${esc(referencia.titulo)}. Revisa con coordinación la vigencia de estos requisitos,
      los prerrequisitos externos y la admisión al minor.</p>
    ${fuente(referencia)}
    ${listaMaterias("Excluidas por estar en tu malla", r.conflictos)}
    ${listaMaterias("Selección orientativa por nivel", r.seleccion)}
    ${listaMaterias("Alternativas para consultar", r.candidatos)}
    ${r.faltantes.length ? `<p class="notice">No hay suficientes candidatas en esta malla para simular el minor.
      Faltan cursos de nivel mínimo ${r.faltantes.join(", ")}.</p>` :
      escenarios(tope => proyectar(r.seleccion, tope, previas), carga)}`;
}

function carreras(box, {malla, materias, carreras}) {
  const otras = carreras.filter(c => c.id !== malla.carrera);
  const computacion = carreras.find(c => /^Ingeniería en Ciencias de la Computación$/i.test(c.titulo));
  box.innerHTML = `<h1>Carreras y minors</h1>
    <p>Simula desde ${esc(malla.titulo)} sin cambiar tu perfil. Consulta siempre la malla que te corresponde.</p>
    <div class="ac-controles">
      <label class="field">Quiero explorar<select id="tipo-estudio">
        <option value="cambio">Cambio de carrera</option><option value="doble">Doble carrera</option>
        <option value="emprendimiento">Minor en Emprendimiento</option>
        <option value="computacion">Minor en Computación</option></select></label>
      <label class="field" id="destino-carrera">Otra carrera<select id="otra-carrera">
        <option value="">Selecciona una malla</option>
        ${otras.map(c => `<option value="${esc(c.id)}">${esc(c.titulo)} · ${esc(c.id)}</option>`).join("")}
      </select></label>
      <label class="field" id="es-cade" hidden>Tu colegio<select id="cade">
        <option value="otro">Fuera de CADE</option><option value="cade">CADE</option>
      </select></label>
      <label class="field">Créditos por semestre<input type="number" id="carga-otra" min="3" max="24" value="15"></label>
    </div><div id="simulacion" aria-live="polite"></div>`;
  const tipo = box.querySelector("#tipo-estudio"), destino = box.querySelector("#otra-carrera");
  const carga = box.querySelector("#carga-otra");
  const vista = box.querySelector("#simulacion"), colegio = box.querySelector("#cade");
  colegio.value = /administración|economía/i.test(malla.colegio) ? "cade" : "otro";
  const parametros = new URLSearchParams(location.hash.split("?")[1]);
  const elegido = parametros.get("tipo"), propuesto = parametros.get("destino");
  if (otras.some(c => c.id === propuesto)) destino.value = propuesto;
  if (["doble", "emprendimiento", "computacion"].includes(elegido)) tipo.value = elegido;
  let revision = 0, ultima;
  async function calcular() {
    const id = ++revision;
    const modo = tipo.value, tope = Number(carga.value);
    box.querySelector("#destino-carrera").hidden = !["doble", "cambio"].includes(modo);
    box.querySelector("#es-cade").hidden = modo !== "emprendimiento";
    if (!carga.value || !carga.validity.valid) {
      vista.textContent = "Ingresa una carga entera entre 3 y 24 créditos.";
      return;
    }
    if (modo === "emprendimiento") {
      vista.innerHTML = minorEmprendimiento(materias, colegio.value === "cade", tope);
      return;
    }
    const codigo = modo === "computacion" ? computacion?.id : destino.value;
    if (!codigo) {
      vista.textContent = modo === "computacion" ? "No hay una malla de referencia disponible." :
        "Elige una carrera para comparar créditos, requisitos y duración.";
      return;
    }
    vista.innerHTML = cargando("Consultando la malla…");
    try {
      const otra = ultima?.carrera === codigo ? ultima : await api.malla(codigo);
      if (revision !== id || !box.isConnected) return;
      ultima = otra;
      vista.innerHTML = modo === "computacion" ? minorComputacion(materias, otra, tope) :
        compararCarreras(malla, otra, materias, modo === "doble", tope);
    } catch (e) {
      if (revision !== id) return;
      vista.innerHTML = errorHtml(e, {reintentar:true});
      vista.querySelector("[data-reintentar]")?.addEventListener("click", calcular);
    }
  }
  box.addEventListener("change", calcular);
  calcular();
}
