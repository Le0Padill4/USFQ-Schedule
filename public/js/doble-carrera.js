import {incompatibilidadDoble} from "./academico.js";
import {coincide, esc, vacio} from "./ui.js";

import {contextoDoble} from "./visitante.js";

export function mismoContexto(a, b) {
  const clave = datos => {
    const contexto = contextoDoble(datos);
    contexto.aprobadas_segunda?.sort();
    return JSON.stringify(contexto);
  };
  return clave(a) === clave(b);
}

export function opcionesCarrera(principal, carreras, consulta) {
  return carreras.filter(c => coincide(`${c.id} ${c.titulo}`, consulta)).map(c => ({
    ...c, motivo: c.id === principal.carrera ? "Es tu carrera principal." : incompatibilidadDoble(principal, c),
  }));
}

export function materiasGenerador(eleg, oferta) {
  const disponibles = [], sinOferta = [], exclusivas = [];
  for (const m of eleg.materias) {
    if (m.marcador) continue;
    // La API ya unifica los códigos y evalúa los prerrequisitos de ambas mallas.
    const segunda = eleg.segunda_carrera && m.carreras?.includes(eleg.segunda_carrera);
    const origen = segunda ? (m.carreras.includes(eleg.carrera) ? "ambas" : "segunda") : "principal";
    if (origen === "segunda") exclusivas.push(m);
    if (m.estado !== "habilitada") continue;
    const conNrc = eleg.segunda_carrera ? m.secciones_en_periodo > 0 : oferta.has(m.codigo);
    (conNrc ? disponibles : sinOferta).push({...m, origen});
  }
  return {disponibles, sinOferta, exclusivas};
}

export function resumenSeleccion(materias, usos) {
  let n = 0, fijos = 0, extras = 0;
  for (const m of materias) {
    const uso = usos.get(m.codigo);
    if (!uso) continue;
    n++;
    if (uso === "req") fijos += m.creditos;
    else extras += m.creditos;
  }
  const cantidad = n === 1 ? "1 materia" : n + " materias";
  return n ? cantidad + " · " + fijos + (extras ? ` cr. fijos · hasta ${fijos + extras} cr.` : " cr.")
    : "Selección automática";
}

function mostrarMaterias(caja, notas, eleg, {disponibles, sinOferta}, usos, filtros) {
  const segunda = eleg.segunda_carrera;
  const etiquetas = {principal: eleg.carrera, segunda, ambas: "Ambas"};
  const avisos = segunda ? eleg.avisos || [] : [];
  const sinNrc = segunda && sinOferta.length ? `<details class="gen-info small">
    <summary>Habilitadas sin NRC en este período (${sinOferta.length})</summary>
    <ul tabindex="0">${sinOferta.map(m => `<li>${esc(m.codigo)} · ${esc(m.nombre)} (${esc(etiquetas[m.origen])})</li>`).join("")}</ul>
    </details>` : "";
  notas.innerHTML = sinNrc + (avisos.length ? `<details class="gen-info small">
    <summary>Revisar con coordinación (${avisos.length})</summary>
    <ul tabindex="0">${avisos.map(a => `<li>${a.codigo ? esc(a.codigo) + " · " : ""}${esc(a.mensaje)}</li>`).join("")}</ul>
    </details>` : "");
  if (!disponibles.length) {
    caja.insertAdjacentHTML("beforeend", vacio("No tienes materias disponibles con NRC en este período."));
    return;
  }
  caja.insertAdjacentHTML("beforeend", `<div class="filtros-materias">
      <label class="field busqueda-gen"><span class="sr-only">Buscar materias disponibles</span>
      <input type="search" autocomplete="off" id="buscar-generador" placeholder="${segunda ? "Buscar" : "Buscar por código o nombre"}"></label>
      ${segunda ? `<label class="field"><span class="sr-only">Filtrar por carrera</span>
        <select id="origen-materias"><option value="todas">Todas</option>
        <option value="principal">${esc(eleg.carrera)}</option><option value="segunda">${esc(segunda)}</option>
        <option value="ambas">Ambas</option></select></label>` : ""}
    </div>
    <p class="muted small" id="sin-materias-gen" role="status" hidden>No hay coincidencias. Prueba otro filtro.</p>
    <output id="cuenta-gen" aria-live="polite"><span id="contador-materias"></span></output>
    <div class="tabla-materias">${disponibles.map(m => `<div class="check" data-origen="${m.origen}">
      <select name="m:${esc(m.codigo)}" aria-label="Uso de ${esc(m.codigo)}"><option value="">—</option>
        <option value="req">Obligatoria</option><option value="opt">Opcional</option><option value="alta">Prioritaria</option></select>
      <button type="button" data-elegir-materia="${esc(m.codigo)}"><span class="sr-only">Incluir </span>
      <span class="code">${esc(m.codigo)}</span><span>${esc(m.nombre)}
      ${segunda ? `<small class="origen-materia">${esc(etiquetas[m.origen])}</small>` : ""}</span>
      <span class="cr">${esc(m.creditos)} cr. · sem. ${esc(m.semestre)}</span></button></div>`).join("")}</div>`);
  const filas = [...caja.querySelectorAll(".tabla-materias .check")];
  const buscador = caja.querySelector("#buscar-generador");
  const origen = caja.querySelector("#origen-materias");
  buscador.value = filtros.consulta;
  if (origen) origen.value = filtros.origen;
  const filtrar = () => {
    filtros.consulta = buscador.value;
    filtros.origen = origen?.value || "todas";
    filas.forEach((fila, i) => {
      const m = disponibles[i];
      fila.hidden = (filtros.origen !== "todas" && m.origen !== filtros.origen) ||
        !coincide(m.codigo + " " + m.nombre, filtros.consulta);
    });
    caja.querySelector("#sin-materias-gen").hidden = filas.some(fila => !fila.hidden);
  };
  buscador.oninput = filtrar;
  if (origen) origen.onchange = filtrar;
  buscador.onkeydown = e => {
    if (e.key === "Enter") {
      e.preventDefault();
      caja.querySelector(".tabla-materias .check:not([hidden]) select")?.focus();
    }
  };
  const selects = filas.map(fila => fila.querySelector("select"));
  selects.forEach((s, i) => {
    s.value = usos.get(disponibles[i].codigo) || "";
    filas[i].querySelector("button").onclick = () => {
      s.value = s.value ? "" : "req";
      s.dispatchEvent(new Event("change", {bubbles:true}));
    };
  });
  const contar = () => {
    selects.forEach((s, i) => {
      usos.set(disponibles[i].codigo, s.value);
      filas[i].querySelector("button").setAttribute("aria-pressed", String(!!s.value));
    });
    caja.querySelector("#contador-materias").textContent = resumenSeleccion(disponibles, usos);
  };
  caja.querySelector(".tabla-materias").addEventListener("change", contar);
  filtrar();
  contar();
}

function mostrarAprobadas(detalle, exclusivas, aprobadas, actualizar) {
  detalle.hidden = !exclusivas.length;
  if (!exclusivas.length) return;
  detalle.innerHTML = `<summary>Aprobadas adicionales <span></span></summary>
    <p class="small muted">Marca solo lo que ya aprobaste en la segunda carrera. Estas materias se guardarán con el horario, sin modificar tu perfil.</p>
    <label class="field"><span class="sr-only">Buscar aprobadas de la segunda carrera</span>
      <input type="search" id="buscar-aprobada-segunda" autocomplete="off" placeholder="Buscar por código o nombre"></label>
    <div class="gen-adicionales">${exclusivas.map(m => `<label><input type="checkbox" name="aprobada-segunda"
      value="${esc(m.codigo)}" ${aprobadas.has(m.codigo) ? "checked" : ""}>
      <span><b>${esc(m.codigo)}</b> · ${esc(m.nombre)}</span></label>`).join("")}</div>
    <p class="small muted" hidden role="status">No hay coincidencias entre las materias exclusivas.</p>`;
  const buscar = detalle.querySelector("input[type=search]");
  const filas = [...detalle.querySelectorAll(".gen-adicionales label")];
  buscar.oninput = () => {
    filas.forEach((fila, i) => {
      fila.hidden = !coincide(exclusivas[i].codigo + " " + exclusivas[i].nombre, buscar.value);
    });
    detalle.querySelector("p:last-child").hidden = filas.some(f => !f.hidden);
  };
  const contar = () => { detalle.querySelector("summary span").textContent = `(${aprobadas.size})`; };
  detalle.onchange = e => {
    if (e.target.name !== "aprobada-segunda") return;
    if (e.target.checked) aprobadas.add(e.target.value);
    else aprobadas.delete(e.target.value);
    contar();
    actualizar();
  };
  contar();
}

// Cada montaje conserva sus propios controles y solicitudes. Un cambio de malla o de
// aprobadas retira los resultados inmediatamente, incluso si aún hay una petición en vuelo.
export function montarGenerador(f, {api, malla, eleg, carreras, oferta, periodo, inicial, pareja, invalidar}) {
  const cabecera = f.parentElement.querySelector("#gen-carreras");
  const caja = f.querySelector("#gen-materias");
  const boton = f.querySelector("#btn-generar");
  cabecera.innerHTML = `<div class="gen-modalidad">
    <p><span class="small muted">Carrera principal</span><strong>${esc(malla.carrera)} · ${esc(malla.titulo)}</strong></p>
    <div class="gen-modos" role="group" aria-label="Carreras para este horario">
      <button type="button" id="gen-una">Una carrera</button>
      <button type="button" id="gen-doble">Doble carrera</button>
    </div></div>
    <div id="opciones-doble" hidden>
      <div id="gen-resumen-pareja" hidden>
        <span id="gen-codigos"></span>
        <button type="button" id="gen-revisar" aria-controls="gen-editar-pareja" aria-expanded="false">Cambiar</button>
      </div>
      <div id="gen-editar-pareja">
      <div class="gen-selector">
        <label class="field">Buscar entre ${carreras.length} carreras
          <input type="search" autocomplete="off" id="buscar-segunda" placeholder="Nombre o código"></label>
        <label class="field">Segunda carrera<select id="segunda-carrera" aria-describedby="ayuda-segunda"></select></label>
      </div>
      <p class="small muted" id="ayuda-segunda" role="status"></p>
      <a id="gen-ir-perfil" class="small" href="#/perfil?ver=segunda">Gestionar segunda carrera en Perfil</a>
      </div>
      <p class="small" id="estado-doble" role="status"></p>
      <button type="button" class="btn btn-ghost" id="reintentar-doble" hidden>Reintentar consulta</button>
      <details id="aprobadas-segunda" hidden></details>
      <details id="gen-notas"><summary>Información y avisos</summary>
        <p class="small muted">Cada código suma una vez. Para incluir las dos carreras, marca una obligatoria exclusiva de cada una.
          Los cambios de esta búsqueda no modifican tu perfil. Confirma equivalencias y autorización con coordinación.</p>
        <div id="avisos-doble"></div>
      </details>
    </div>`;
  const ver = id => cabecera.querySelector("#" + id);
  const elegir = ver("segunda-carrera"), buscar = ver("buscar-segunda"), estado = ver("estado-doble");
  const detalle = ver("aprobadas-segunda"), reintentar = ver("reintentar-doble");
  let segunda = inicial?.segunda_carrera || "";
  let doble = !!segunda || !!inicial?.doble, revision = 0, contexto = null, firma = null;
  const aprobadas = new Set(inicial?.aprobadas_segunda);
  const filtros = {consulta:"", origen:"todas", ...inicial?.filtros};
  const usos = new Map(inicial?.usos);
  const propios = new Set(eleg.materias.map(m => m.codigo));
  const opciones = opcionesCarrera(malla, carreras, "");
  const apta = id => opciones.some(c => c.id === id && !c.motivo);
  const listar = () => {
    const coincidencias = opcionesCarrera(malla, carreras, buscar.value);
    const ids = new Set(coincidencias.map(c => c.id));
    const visibles = opciones.filter(c => c.id === segunda || ids.has(c.id));
    const grupo = (titulo, lista) => lista.length ? `<optgroup label="${titulo}">
      ${lista.map(c => `<option value="${esc(c.id)}" ${c.motivo ? "disabled" : ""}>${esc(c.id)} · ${esc(c.titulo)}</option>`).join("")}
      </optgroup>` : "";
    elegir.innerHTML = `<option value="">Elige una carrera</option>` +
      grupo("Compatibles", visibles.filter(c => !c.motivo)) + grupo("No compatibles", visibles.filter(c => c.motivo));
    elegir.value = apta(segunda) ? segunda : "";
    const compatibles = coincidencias.filter(c => !c.motivo).length;
    const motivos = [...new Set(coincidencias.map(c => c.motivo).filter(Boolean))];
    ver("ayuda-segunda").textContent = !coincidencias.length ? "No hay coincidencias. Prueba otro nombre o código."
      : compatibles ? `${compatibles === 1 ? "1 opción compatible" : compatibles + " opciones compatibles"}. Solo se pueden combinar carreras presenciales distintas.`
        : motivos.join(" ");
  };
  buscar.oninput = listar;
  buscar.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); elegir.focus(); } };
  buscar.value = inicial?.busqueda || "";
  listar();

  const desplegar = abierto => {
    ver("gen-editar-pareja").hidden = !abierto;
    ver("gen-revisar").setAttribute("aria-expanded", String(abierto));
    ver("gen-revisar").textContent = abierto ? "Cerrar" : "Cambiar";
  };
  ver("gen-revisar").onclick = () => {
    desplegar(ver("gen-editar-pareja").hidden);
    if (!ver("gen-editar-pareja").hidden) buscar.focus();
  };
  async function actualizar() {
    const turno = ++revision;
    const vigente = () => revision === turno && f.isConnected;
    invalidar();
    boton.disabled = true;
    contexto = firma = null;
    caja.replaceChildren();
    ver("avisos-doble").replaceChildren();
    reintentar.hidden = true;
    ver("gen-una").setAttribute("aria-pressed", String(!doble));
    ver("gen-doble").setAttribute("aria-pressed", String(doble));
    ver("opciones-doble").hidden = !doble;
    ver("gen-resumen-pareja").hidden = !apta(segunda);
    ver("gen-codigos").textContent = malla.carrera + " + " + segunda;
    ver("gen-notas").hidden = !apta(segunda);
    desplegar(!apta(segunda));
    if (doble && !apta(segunda)) {
      estado.textContent = segunda ? "No puedes combinar esta carrera con tu malla. Elige otra."
        : "Elige una segunda carrera para consultar las dos mallas.";
      return;
    }
    let datos = eleg;
    if (doble) {
      const esperado = {segunda_carrera:segunda, aprobadas_segunda:[...aprobadas]};
      estado.textContent = "Consultando las dos mallas…";
      try {
        datos = await api.elegibilidadDoble(periodo, segunda, esperado.aprobadas_segunda);
        if (!vigente()) return;
        if (datos.carrera !== malla.carrera || !mismoContexto(datos, esperado) ||
            (datos.version && datos.version !== eleg.version)) {
          throw new Error("Cambió la carrera o su malla. Vuelve a abrir el generador.");
        }
        firma = JSON.stringify(datos);
      } catch (error) {
        if (!vigente()) return;
        estado.textContent = error.message || "No se pudieron consultar las dos mallas.";
        reintentar.hidden = false;
        return;
      }
    }
    const listas = materiasGenerador(datos, oferta);
    if (doble) {
      if (detalle.hidden) mostrarAprobadas(detalle, listas.exclusivas, aprobadas, actualizar);
      const {disponibles} = listas;
      const comunes = disponibles.filter(m => m.origen === "ambas").length;
      const n = disponibles.filter(m => m.origen === "segunda").length;
      const titulo = opciones.find(c => c.id === segunda).titulo;
      const resumen = `${disponibles.length} disponibles · ${comunes} compartidas`;
      ver("gen-notas").querySelector("summary").textContent = datos.avisos?.length || listas.sinOferta.length
        ? "Ver avisos" : "Cómo funciona";
      ver("gen-codigos").title = malla.titulo + " + " + titulo;
      estado.textContent = resumen + (n ? "" : `. Sin materias exclusivas de ${segunda} disponibles con NRC en el período.`);
    }
    mostrarMaterias(caja, ver("avisos-doble"), datos, listas, usos, filtros);
    const omitidas = [...usos].filter(([codigo, valor]) => valor && !listas.disponibles.some(m => m.codigo === codigo));
    if (omitidas.length) {
      const aviso = document.createElement("p");
      aviso.className = "notice small";
      aviso.setAttribute("role", "status");
      aviso.textContent = "Fuera de esta selección por requisitos, aprobaciones u oferta: " + omitidas.map(([c]) => c).join(", ") + ".";
      caja.prepend(aviso);
    }
    contexto = contextoDoble(datos);
    boton.disabled = !listas.disponibles.length;
  }

  const cambiar = (modo, id) => {
    if (modo === doble && id === segunda) return;
    if (id !== segunda) {
      aprobadas.clear();
      if (id && id === pareja?.segunda_carrera) pareja.aprobadas_segunda.forEach(c => aprobadas.add(c));
      ver("gen-notas").open = false;
      detalle.hidden = true;
      detalle.open = false;
      detalle.replaceChildren();
      for (const codigo of usos.keys()) if (!propios.has(codigo)) usos.delete(codigo);
    }
    doble = modo;
    segunda = id;
    f.parentElement.querySelector("#contexto-regeneracion")?.remove();
    filtros.consulta = "";
    filtros.origen = "todas";
    buscar.value = "";
    listar();
    actualizar();
  };
  elegir.onchange = () => cambiar(true, elegir.value);
  reintentar.onclick = actualizar;
  ver("gen-una").onclick = () => cambiar(false, "");
  ver("gen-doble").onclick = () => cambiar(true, segunda || pareja?.segunda_carrera || "");

  return {
    listo: actualizar(), contexto: () => contexto, firma: () => firma,
    usos: () => [...usos].filter(([, valor]) => valor),
    seleccion: () => ({
      doble, segunda_carrera:segunda, aprobadas_segunda:[...aprobadas],
      filtros:{...filtros}, usos:[...usos].filter(([, valor]) => valor), busqueda:buscar.value,
    }),
  };
}
