// Agenda privada por período. Solo la API de la sesión conserva el documento.
import {errorHtml, esc, toast} from "./ui.js";
import {descargar} from "./ics.js";
import {
  agendaIcs, asistencia, balance, estadoEvento, fechaQuito, mes, moverMes, porFecha, semana, semanaActual,
} from "./semestre-calculos.js";

const tipos = {tarea:"Tarea", examen:"Examen", entrega:"Entrega", evento:"Evento"};
const estados = {presente:"Presente", falta:"Falta", justificada:"Justificada"};
const fecha = (d, opciones = {day:"numeric", month:"short"}) =>
  new Date(d + "T12:00:00Z").toLocaleDateString("es-EC", {...opciones, timeZone:"UTC"});
const diaLargo = d => fecha(d, {day:"numeric", weekday:"long", month:"long", year:"numeric"});
const num = n => n == null ? "—" : n.toLocaleString("es-EC", {maximumFractionDigits:2});
const plural = (n, nombre) => n + " " + nombre + (n === 1 ? "" : "s");
const numero = 'type="number" min="0" max="100" step="0.01"';
const campoFecha = 'type="date" min="2000-01-01" max="2100-12-31" name="fecha" required';
const elegir = (valores, actual) => Object.entries(valores).map(([k,v]) =>
  `<option value="${esc(k)}"${actual === k ? " selected" : ""}>${esc(v)}</option>`).join("");
function normalizar(texto) {
  const limpio = String(texto).trim().replace(/\s+/gu, " ");
  if (/[\p{C}\p{Z}]/u.test(limpio.replace(/[ \u200c\u200d]/gu, "")))
    throw new Error("Revisa el texto. Hay caracteres invisibles que no se pueden guardar.");
  return limpio;
}
const materia = m => normalizar(m).toLocaleUpperCase("es-EC");
const misMaterias = datos => [...new Set([...datos.eventos, ...datos.asistencias, ...datos.metas]
  .map(e => e.materia).filter(Boolean))].sort((a,b) => a.localeCompare(b));
const barra = (hechas, total) => `<progress max="${total || 1}" value="${hechas}"
  aria-label="Actividades completadas esta semana, ${hechas} de ${total}"></progress>`;

export function resumenSemestre(datos) {
  const r = semanaActual(datos.eventos);
  return `<section class="card sm-resumen" aria-labelledby="sm-resumen-t">
    <div class="row between"><h2 id="sm-resumen-t">Mi semestre</h2><a href="#/semestre">Abrir agenda →</a></div>
    <div class="sm-ritmo"><strong>${r.hechas} de ${r.total} completadas esta semana</strong>
      ${barra(r.hechas, r.total)}<span>${plural(r.pendientes.length, "pendiente")} · ${plural(r.atrasadas, "atrasada")}</span></div>
    ${r.pendientes.length ? `<ul>${r.pendientes.slice(0,3).map(e =>
      `<li><time datetime="${esc(e.fecha)}T${esc(e.hora)}-05:00">${fecha(e.fecha)} · ${esc(e.hora)}</time>
        <span>${esc(e.materia)} ${esc(e.titulo)}</span></li>`).join("")}</ul>` :
      '<p class="muted small">Agenda al día. Puedes añadir tareas, exámenes y recordatorios.</p>'}
  </section>`;
}

function progreso(eventos, hoy) {
  const r = semanaActual(eventos);
  const dias = semana(hoy);
  return `<section class="sm-semana"><div>
      <h2>Esta semana</h2><p>${fecha(dias[0])} – ${fecha(dias[6])}</p>
      <div><strong>${r.hechas} / ${r.total}</strong> completadas</div> ${barra(r.hechas,r.total)}</div>
    <div class="sm-dias">${dias.map((dia, i) => {
      const actividades = eventos.filter(e => e.fecha === dia);
      const n = actividades.filter(e => !e.hecho).length;
      return `<button type="button" data-dia="${dia}" ${dia === hoy ? 'aria-current="date"' : ""}
        ><span>${["L","M","X","J","V","S","D"][i]}</span>
        <b>${Number(dia.slice(-2))}</b><small>${n || (actividades.length ? "✓" : "·")}</small>
        <span class="sr-only">${diaLargo(dia)}, ${n} pendientes</span></button>`;
    }).join("")}</div></section>`;
}

function fila(e) {
  const estado = estadoEvento(e);
  const cambio = e.hecho ? "Reabrir" : "Completar";
  return `<li class="sm-fila" data-estado="${estado}">
    <button class="sm-check" data-hecho="${esc(e.id)}" aria-label="${cambio} ${esc(e.titulo)}" title="${cambio}">
      <span aria-hidden="true">${e.hecho ? "✓" : ""}</span></button>
    <div class="sm-actividad">
      <div class="sm-linea"><time datetime="${esc(e.fecha)}T${esc(e.hora)}-05:00">${esc(e.hora)}</time>
        <span>${esc(tipos[e.tipo])}</span> <span>${esc(e.materia)}</span></div>
      <strong>${esc(e.titulo)}</strong>
      <div class="sm-linea"><span class="sm-estado">${e.hecho ? "Completada" : estado === "atrasada" ? "Atrasada" : "Pendiente"}</span>
        ${e.aviso ? `<span>Aviso ${e.aviso} min antes</span>` : ""}
        ${e.peso ? `<span>Peso ${num(e.peso)} %</span>` : ""}
        ${e.nota != null ? `<span>Nota ${num(e.nota)}/100</span>` : ""}</div>
    </div>
    <button class="btn btn-sm btn-ghost" data-editar="${esc(e.id)}" aria-label="Editar ${esc(e.titulo)}">Editar</button>
  </li>`;
}

function calendario(dia, eventos, hoy) {
  const conteo = new Map();
  for (const e of eventos) conteo.set(e.fecha, 1 + (conteo.get(e.fecha) || 0));
  return `<section class="sm-cal card"><div class="sm-mes">
    <button class="btn btn-ghost" data-mes="-1" aria-label="Mes anterior" ${dia < "2000-02" ? "disabled" : ""}>‹</button>
    <h2 aria-live="polite">${fecha(dia, {month:"long",year:"numeric"})}</h2>
    <button class="btn btn-ghost" data-mes="1" aria-label="Mes siguiente" ${dia >= "2100-12" ? "disabled" : ""}>›</button>
    </div>
    <div class="sm-cuadricula">${[..."LMXJVSD"].map(l => `<span aria-hidden="true">${l}</span>`).join("")}
      ${mes(dia).map(d => d.slice(0,7) === dia.slice(0,7) ?
        `<button data-dia="${d}" aria-pressed="${d === dia}" ${d === hoy ? 'aria-current="date"' : ""}
          >${Number(d.slice(-2))}${conteo.has(d) ? `<small>${conteo.get(d)}</small>` : ""}
          <span class="sr-only">${diaLargo(d)}, ${conteo.get(d) || 0} actividades</span></button>` :
        "<span></span>").join("")}</div>
    <div class="row between"><span class="small muted">El contador indica actividades.</span>
      <button class="btn btn-sm btn-ghost" data-hoy>Hoy</button></div></section>`;
}

function agenda(eventos, estado, dia, hoy) {
  const visibles = eventos.filter(e => estado === "todas" || (estado === "pendientes" ? !e.hecho :
    estadoEvento(e) === estado)).sort(porFecha);
  const lista = dia ? visibles.filter(e => e.fecha === dia) : visibles;
  const grupos = new Map();
  for (const e of lista) {
    if (!grupos.has(e.fecha)) grupos.set(e.fecha, []);
    grupos.get(e.fecha).push(e);
  }
  return `<div class="${dia ? "sm-mensual" : ""}">${dia ? calendario(dia, visibles, hoy) : progreso(eventos, hoy)}
    <section class="card sm-lista">
      <div class="row between"><h2>${dia ? diaLargo(dia) : "Actividades"} · ${lista.length}</h2>
      <label class="field">Estado<select id="sm-estado">${elegir({todas:"Todas",pendientes:"Pendientes",
        atrasada:"Atrasadas",hecha:"Completadas"}, estado)}</select></label></div>
      ${lista.length ? [...grupos].map(([d, filas]) => `
        ${dia ? "" : `<h3>${d === hoy ? "Hoy · " : ""}${diaLargo(d)}</h3>`}
        <ul>${filas.map(fila).join("")}</ul>`).join("") :
        `<p class="sm-vacio">${dia ? "No hay actividades para este día con el filtro actual." :
          eventos.length ? "No hay actividades con este estado." : "Comienza con una tarea, un examen o una fecha que quieras recordar."}</p>`}
      ${dia || !eventos.length ? `<button class="btn btn-ghost" data-nuevo>+ Añadir actividad</button>` : ""}
    </section></div>`;
}

function detalleNota(r, meta) {
  if (!meta) return "Fija una meta para calcular qué promedio necesitas en lo que falta.";
  if (r.puntos >= meta.objetivo) return "Ya sumas los puntos de tu meta.";
  if (r.necesaria == null) return "Ya se calificó el 100 %. El resultado queda por debajo de tu meta.";
  if (r.necesaria > 100) return "No alcanzas tu meta ni con 100 en lo que falta.";
  return `Necesitas un promedio de <strong>${num(r.necesaria)}/100</strong> en el ${num(100-r.evaluado)} % restante.`;
}

function rendimiento(datos, codigo) {
  const eventos = codigo ? datos.eventos.filter(e => e.materia === codigo).sort(porFecha) : [];
  const clases = datos.asistencias.filter(a => a.materia === codigo).sort((a,b) => b.fecha.localeCompare(a.fecha));
  const meta = datos.metas.find(m => m.materia === codigo);
  const nota = balance(eventos, meta?.objetivo);
  const r = asistencia(clases);
  return `<section class="card sm-meta"><div class="row between">
    <h2>${esc(codigo) || "Elige tu primera materia"}</h2>
    <button data-meta class="btn btn-sm btn-ghost">${meta ? "Editar metas" : "Fijar metas"}</button></div>
    <p class="muted small">Cálculos personales. Usa las ponderaciones y criterios de tu curso.</p></section>
    <div class="sm-medidas">
      <section class="card"><h2>Nota ponderada</h2>
        <div class="sm-cifra"><b>${num(nota.promedio)}</b> / 100 · promedio calificado</div>
        <p>${num(nota.puntos)} puntos acumulados sobre 100 · ${num(nota.evaluado)} % calificado.</p>
        <progress aria-label="Peso calificado" max="100" value="${nota.evaluado}"></progress>
        <div class="sm-objetivo">${meta ? `<h3>Meta de nota · ${num(meta.objetivo)}/100</h3>` : ""}
          ${detalleNota(nota, meta)}</div>
        ${nota.sinAsignar ? `<p class="small">Falta repartir un ${num(nota.sinAsignar)} % del peso.
          La estimación supone que completarás el 100 %.</p>` : ""}
        <p class="muted small">Solo cuentan las actividades con nota y peso. Completar una actividad no le asigna nota.</p>
        <button class="btn btn-ghost" data-nuevo>+ Añadir evaluación</button>
        <ul>${eventos.map(e => `<li class="sm-registro"><div><b>${esc(e.titulo)}</b>
          <span>${num(e.peso)} % · Nota ${num(e.nota)}</span></div>
          <button class="btn btn-sm btn-ghost" data-editar="${esc(e.id)}" aria-label="Editar ${esc(e.titulo)}">Editar</button></li>`).join("")}</ul>
      </section>
      <section class="card"><h2>Asistencia</h2>
        <div class="sm-cifra"><b>${num(r.porcentaje)}</b> % · asistencia registrada</div>
        <p>${plural(r.presentes,"presente")} · ${plural(r.faltas,"falta")} · ${plural(r.justificadas,"justificada")}</p>
        <progress aria-label="Porcentaje de asistencia" max="100" value="${r.porcentaje || 0}"></progress>
        <div class="sm-objetivo">${meta ? `<h3>Meta de asistencia · ${num(meta.asistencia)} %</h3>` : ""}
        ${r.porcentaje == null ? "Aún no hay clases computables." : !meta ? "Fija tu meta de asistencia." :
          r.porcentaje < meta.asistencia ? "Estás por debajo de tu meta." : "Estás cumpliendo tu meta."}</div>
        <p class="muted small">Dividimos presentes entre presentes y faltas. Las justificadas se cuentan aparte.
          Verifica el criterio de tu profesor.</p>
        <button class="btn btn-ghost" data-asistencia>+ Registrar asistencia</button>
        <ul>${clases.map(a => `<li class="sm-registro"><div><b>${esc(estados[a.estado])}</b>
          <span>${fecha(a.fecha, {dateStyle:"medium"})}</span></div>
          <button class="btn btn-sm btn-ghost" data-clase="${esc(a.id)}" aria-label="Editar asistencia del ${diaLargo(a.fecha)}">Editar</button></li>`).join("")}</ul>
      </section></div>`;
}

function campos(tipo, previo, codigo, dia, materias) {
  const comun = `<label class="field">Materia${tipo === "eventos" ? " (opcional)" : ""}
    <input list="sm-opciones" name="materia" maxlength="40" placeholder="Código o nombre"
      ${tipo === "eventos" ? "" : "required"} ${tipo === "metas" && previo ? "readonly" : ""}
      value="${esc(previo?.materia ?? codigo)}"></label>
    <datalist id="sm-opciones">${materias.map(([c,n]) => `<option value="${esc(c)}">${esc(n)}</option>`).join("")}</datalist>`;
  const fechaCampo = `<label class="field">Fecha<input ${campoFecha} value="${esc(previo?.fecha || dia)}"></label>`;
  if (tipo === "metas") return comun + `<div class="sm-par">
    <label class="field">Meta de nota / 100<input name="objetivo" ${numero} required value="${esc(previo?.objetivo ?? "")}"></label>
    <label class="field">Meta de asistencia (%)<input name="asistencia" ${numero} required value="${esc(previo?.asistencia ?? "")}"></label>
    </div><output id="sm-calculo"></output>
    <p class="small muted">Define tus propias metas con ayuda del programa de la materia.</p>`;
  if (tipo === "asistencias") return comun + `<div class="sm-par">${fechaCampo}
    <label class="field">Registro<select name="estado">${elegir(estados, previo?.estado)}</select></label></div>`;
  return `<label class="field">Actividad<input name="titulo" required maxlength="100" value="${esc(previo?.titulo)}"
    placeholder="Ej. Presentar informe" autofocus></label>
    <div class="sm-par"><label class="field">Tipo<select name="tipo">${elegir(tipos, previo?.tipo)}</select></label>${comun}</div>
    <div class="sm-par">${fechaCampo}
      <label class="field">Hora de Quito<input name="hora" type="time" required value="${esc(previo?.hora)}"></label></div>
    <label class="field">Aviso en el calendario (minutos antes)
      <input name="aviso" type="number" min="0" max="10080" step="1" required value="${esc(previo?.aviso ?? 0)}"></label>
    <p class="muted small">0 desactiva la alarma. Importa el archivo .ics en tu calendario para recibirla.</p>
    <div class="sm-par">
      <label class="field">Peso en la materia (%)<input name="peso" ${numero} required value="${esc(previo?.peso ?? 0)}"></label>
      <label class="field">Nota / 100<input name="nota" ${numero} placeholder="Sin calificar" value="${esc(previo?.nota ?? "")}"></label>
    </div>
    <label class="check"><input type="checkbox" name="hecho" ${previo?.hecho ? "checked" : ""}> Completada</label>`;
}

function leer(tipo, form, previo) {
  const f = new FormData(form);
  const m = materia(f.get("materia"));
  if (!m && tipo !== "eventos") throw new Error("Indica la materia.");
  if (m.length > 40) throw new Error("La materia admite hasta 40 caracteres.");
  if (tipo === "metas") return {materia:m, objetivo:Number(f.get("objetivo")), asistencia:Number(f.get("asistencia"))};
  const base = {id:previo?.id ?? crypto.randomUUID(), materia:m, fecha:f.get("fecha")};
  if (tipo === "asistencias") return {...base, estado:f.get("estado")};
  const titulo = normalizar(f.get("titulo"));
  if (!titulo) throw new Error("Escribe el nombre de la actividad.");
  const peso = Number(f.get("peso"));
  const nota = f.get("nota") === "" ? null : Number(f.get("nota"));
  if (!m && (peso || nota !== null)) throw new Error("Elige una materia para añadir peso o nota.");
  return {...base, titulo, tipo:f.get("tipo"), hora:f.get("hora"), aviso:Number(f.get("aviso")),
    hecho:f.has("hecho"), peso, nota};
}

export async function vistaSemestre(app, {periodo, eleg, visitante, api}) {
  const host = document.createElement("div");
  host.className = "semestre";
  app.replaceChildren(host);
  let datos, guardando = false;
  let vista = "agenda", codigo = "", estado = "todas", dia = fechaQuito();
  const $ = sel => host.querySelector(sel);
  const filtrados = () => datos.eventos.filter(e => !codigo || e.materia === codigo);
  const anotar = (texto, zona = $("#sm-error")) => {
    zona.textContent = texto;
    zona.focus();
  };

  function pintar(foco) {
    const cursos = misMaterias(datos);
    const notas = vista === "notas";
    if (!cursos.includes(codigo)) codigo = notas ? cursos[0] || "" : "";
    const pendientes = filtrados().filter(e => !e.hecho).length;
    host.innerHTML = `<header class="sm-cab">
      <div><p class="sm-ceja">Período ${esc(periodo)} · Quito</p>
        <h1 tabindex="-1" id="sm-titulo">Mi semestre</h1></div>
      <div class="row"><button id="sm-exportar" class="btn btn-ghost" ${pendientes ? "" : "disabled"}>
        Exportar pendientes (.ics) · ${pendientes}</button>
        <button class="btn btn-red" id="sm-agregar" data-nuevo>+ Nueva actividad</button></div></header>
      <p class="sm-privacidad muted small">${visitante ?
        "Visita temporal. Estos registros privados se borran al salir o recargar." :
        "Registros privados de tu cuenta."} No afectan al GPA ni al expediente.</p>
      <div id="sm-error" role="alert" tabindex="-1"></div>
      <div class="sm-herramientas">
        <div class="sm-vistas" role="group" aria-label="Vista del semestre">${Object.entries({
          agenda:"Agenda", calendario:"Calendario", notas:"Notas y asistencia",
        }).map(([k,v]) => `<button data-vista="${k}" aria-pressed="${k === vista}">${v}</button>`).join("")}</div>
        <label class="field">Materia<select id="sm-materia">
          ${!notas ? '<option value="">Todas las materias</option>' : '<option value="">Nueva materia</option>'}
          ${cursos.map(c => `<option value="${esc(c)}" ${codigo === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
        </select></label>
      </div>
      ${notas ? rendimiento(datos, codigo) : agenda(filtrados(), estado, vista === "calendario" ? dia : null, fechaQuito())}
      <p class="sm-pie small muted">El archivo .ics incluye todas las actividades pendientes de la materia seleccionada,
        incluso las atrasadas. Sin filtro de materia incluye toda tu agenda. Las alarmas las envía tu calendario.
        Si editas una actividad, actualiza también la copia importada.</p>
      <dialog aria-labelledby="sm-editor-t" class="sm-editor"></dialog>`;
    if (foco) ($(foco) || $("#sm-titulo")).focus({preventScroll:true});
  }

  async function cargar() {
    host.setAttribute("aria-busy", "true");
    try {
      datos = await api.semestre(periodo);
      if (host.isConnected) pintar();
    } catch (e) {
      host.innerHTML = errorHtml(e, {reintentar:true});
    } finally { host.removeAttribute("aria-busy"); }
  }

  async function guardar(propuesta, alGuardar, zona = $("#sm-error")) {
    if (guardando) return;
    guardando = true;
    host.setAttribute("aria-busy", "true");
    const dialogo = $("dialog");
    if (dialogo.open) dialogo.querySelector("fieldset").disabled = true;
    zona.replaceChildren();
    try {
      const actualizado = await api.guardarSemestre(periodo, propuesta);
      if (!host.isConnected) return;
      datos = actualizado;
      dialogo.close();
      alGuardar();
      toast("Semestre actualizado");
    } catch (e) {
      if (!host.isConnected) return;
      if (e.estado === 409) {
        zona.innerHTML = `<p>Hay cambios en otra pestaña. Tu edición no se guardó. Copia lo que necesites antes de recargar.</p>
          <button type="button" class="btn btn-ghost" data-recargar>Descartar mi edición y recargar</button>`;
        zona.focus();
      } else anotar(e.message || "No se pudo guardar. Revisa la conexión.", zona);
    } finally {
      guardando = false;
      host.removeAttribute("aria-busy");
      if (dialogo.open) dialogo.querySelector("fieldset").disabled = false;
    }
  }

  function editar(tipo, previo, inicial = codigo) {
    const dialogo = $("dialog");
    const nombre = {eventos:"actividad", metas:"metas", asistencias:"asistencia"}[tipo];
    const materias = new Map(misMaterias(datos).map(c => [c, ""]));
    for (const m of eleg?.materias ?? []) if (!m.marcador) materias.set(m.codigo, m.nombre);
    const diaInicial = vista === "calendario" ? dia : fechaQuito();
    dialogo.innerHTML = `<form id="sm-form" autocomplete="off">
      <div class="row between"><h2 id="sm-editor-t">${previo ? "Editar" : "Registrar"} ${nombre}</h2>
        <button type="button" class="btn btn-ghost btn-sm" data-cerrar-editor>Cerrar</button></div>
      <fieldset>${campos(tipo, previo, inicial, diaInicial, [...materias])}
        <div class="sm-acciones">${previo ? '<button type="button" data-borrar class="btn btn-ghost">Eliminar</button>' : ""}
          <button type="button" class="btn btn-ghost" data-cancelar>Cancelar</button>
          <button type="submit" class="btn btn-red">Guardar</button></div>
      </fieldset><div role="alert" tabindex="-1" id="sm-form-error"></div></form>`;
    const form = $("#sm-form");
    const zona = $("#sm-form-error");
    dialogo.oncancel = ev => { if (guardando) ev.preventDefault(); };
    dialogo.showModal();
    for (const b of form.querySelectorAll("[data-cancelar], [data-cerrar-editor]"))
      b.onclick = () => { if (!guardando) dialogo.close(); };
    if (tipo === "metas") {
      const salida = $("#sm-calculo");
      const meta = form.elements.objetivo;
      const calcular = () => {
        let codigoActual;
        try { codigoActual = materia(form.elements.materia.value); }
        catch (e) { salida.textContent = e.message; return; }
        if (!codigoActual || !meta.validity.valid) { salida.replaceChildren(); return; }
        const r = balance(datos.eventos.filter(e => e.materia === codigoActual), meta.valueAsNumber);
        salida.innerHTML = detalleNota(r, {objetivo:meta.valueAsNumber});
      };
      form.oninput = calcular;
      calcular();
    }
    if (previo) form.querySelector("[data-borrar]").onclick = () => {
      const anterior = form.querySelector("fieldset");
      anterior.hidden = true;
      zona.innerHTML = `<p>¿Eliminar ${tipo === "metas" ? "las metas" : "este registro"} de tu semestre?</p>
        <div class="row"><button type="button" class="btn btn-ghost" data-volver>Volver</button>
        <button type="button" class="btn btn-red" data-confirmar>Eliminar ahora</button></div>`;
      const volver = zona.querySelector("[data-volver]");
      volver.focus();
      volver.onclick = () => {
        anterior.hidden = false;
        zona.replaceChildren();
        form.querySelector("[data-borrar]").focus();
      };
      zona.querySelector("[data-confirmar]").onclick = () => {
        anterior.hidden = false;
        guardar({...datos, [tipo]:datos[tipo].filter(x => x !== previo)}, () => pintar("#sm-titulo"), zona);
      };
    };
    form.onsubmit = ev => {
      ev.preventDefault();
      if (guardando || form.querySelector("fieldset").hidden) return;
      try {
        const nuevo = leer(tipo, form, previo);
        const lista = [...datos[tipo]];
        if (previo) lista[lista.indexOf(previo)] = nuevo;
        else lista.push(nuevo);
        if (tipo === "eventos") balance(lista.filter(x => x.materia === nuevo.materia), null);
        if (tipo === "metas" && lista.some(m => m !== nuevo && m.materia === nuevo.materia))
          throw new Error("Ya hay metas para esta materia. Selecciónala para editarlas.");
        const limite = {eventos:250, asistencias:500, metas:30}[tipo];
        if (lista.length > limite) throw new Error(`Llegaste al límite de ${limite} registros de este tipo.`);
        guardar({...datos, [tipo]:lista}, () => {
          if (codigo || vista === "notas") codigo = nuevo.materia;
          if (vista === "calendario" && nuevo.fecha) dia = nuevo.fecha;
          estado = "todas";
          pintar("#sm-titulo");
        }, zona);
      } catch (e) { anotar(e.message, zona); }
    };
  }

  host.addEventListener("change", ev => {
    if (guardando) return;
    const campo = ev.target;
    if (campo.id === "sm-materia") {
      if (vista === "notas" && !campo.value) {
        campo.value = codigo;
        editar("metas", null, "");
        return;
      }
      codigo = campo.value;
    } else if (campo.id === "sm-estado") estado = campo.value;
    else return;
    pintar("#" + campo.id);
  });
  host.addEventListener("click", ev => {
    const b = ev.target.closest("button");
    if (!b || guardando) return;
    const d = b.dataset;
    if ("recargar" in d || "reintentar" in d) {
      $("dialog")?.close();
      return cargar();
    }
    if (d.vista) {
      vista = d.vista;
      if (vista === "notas" && !codigo) codigo = misMaterias(datos)[0] || "";
      return pintar(`[data-vista="${vista}"]`);
    }
    if (d.dia || d.mes || "hoy" in d) {
      vista = "calendario";
      dia = d.dia || (d.mes ? moverMes(dia, Number(d.mes)) : fechaQuito());
      return pintar(d.mes ? `[data-mes="${d.mes}"]` : `[data-dia="${dia}"]`);
    }
    if ("nuevo" in d) return editar("eventos");
    if ("meta" in d) return editar("metas", datos.metas.find(m => m.materia === codigo));
    if ("asistencia" in d) return editar("asistencias");
    if (d.clase) return editar("asistencias", datos.asistencias.find(a => a.id === d.clase));
    if (d.editar) return editar("eventos", datos.eventos.find(e => e.id === d.editar));
    if (d.hecho) {
      const eventos = datos.eventos.map(e => e.id === d.hecho ? {...e, hecho:!e.hecho} : e);
      return guardar({...datos, eventos}, () => pintar(`[data-hecho="${d.hecho}"]`));
    }
    if (b.id === "sm-exportar") {
      try { descargar("agenda.ics", agendaIcs(filtrados(), new Date(), visitante ? 0 : datos.revision)); }
      catch (e) { anotar(e.message); }
    }
  });
  await cargar();
}
