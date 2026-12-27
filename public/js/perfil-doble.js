import {opcionesCarrera} from "./doble-carrera.js";
import {confirmar, esc, toast} from "./ui.js";
import {icono} from "./navegacion.js";

function enlace(codigo, titulo, tipo) {
  return `<a class="perfil-malla" href="#/malla?carrera=${encodeURIComponent(codigo)}"
      data-perfil-carrera="${esc(codigo)}">
    <span><span class="sr-only">Ver malla de </span><small>${tipo} · ${esc(codigo)}</small><strong>${esc(titulo)}</strong></span>${icono("flecha")}</a>`;
}

// Las dos acciones de guardado son independientes. Este editor nunca envía datos de la principal.
export async function editarCarreras(raiz, {api, malla, carreras, visita, alCambiar, abrir}) {
  let datos;
  const cargar = async () => {
    try {
      datos = await api.segundaCarrera();
      if (!raiz.isConnected) return;
      if (datos.carrera !== malla.carrera) throw new Error("La carrera principal cambió. Vuelve a abrir tu perfil.");
      pintar(abrir);
    } catch (e) {
      if (!raiz.isConnected) return;
      raiz.innerHTML = `<p class="small" role="alert">${esc(e.message || "No se pudo cargar la segunda carrera.")}</p>
        <button type="button" class="btn btn-ghost">Reintentar</button>`;
      raiz.querySelector("button").onclick = cargar;
    }
  };
  const pintar = (mostrar = false) => {
    const actual = carreras.find(c => c.id === datos.segunda_carrera);
    raiz.innerHTML = `<h2>Mis carreras</h2>
      ${enlace(malla.carrera, malla.titulo, "Principal")}
      ${actual ? enlace(actual.id, actual.titulo, "Segunda carrera") : ""}
      <button id="editar-segunda" type="button" aria-controls="editor-segunda" aria-expanded="${mostrar}">
        ${actual ? icono("editar") : '<span aria-hidden="true">+</span>'}
        ${actual ? "Editar segunda carrera" : "Añadir segunda carrera"}</button>
      <form id="editor-segunda" class="form" ${mostrar ? "" : "hidden"}>
        <label class="field">Buscar carrera<input type="search" id="perfil-buscar-segunda" autocomplete="off"
          placeholder="Nombre o código"></label>
        <label class="field">Segunda carrera<select id="perfil-segunda" aria-describedby="perfil-opcion"></select></label>
        <p class="small muted" id="perfil-opcion" role="status"></p>
        <p class="small muted">${visita ? "Se conserva en esta pestaña. Crea una cuenta para guardar tu avance." :
          "Podrás ver las dos mallas y marcar aprobadas en cada una."} Confirma la autorización con coordinación.</p>
        <div class="form-error" role="alert"></div>
        <div class="perfil-botones"><button type="submit" class="btn btn-red" id="guardar-segunda" disabled>Guardar segunda carrera</button>
          <button type="button" class="btn btn-ghost" id="cancelar-segunda">Cancelar</button></div>
        ${actual ? '<button type="button" id="quitar-segunda" class="btn btn-ghost">Quitar segunda carrera</button>' : ""}
      </form>`;
    const ver = sel => raiz.querySelector(sel);
    const editor = ver("#editor-segunda"), boton = ver("#editar-segunda");
    const buscar = ver("#perfil-buscar-segunda"), selector = ver("#perfil-segunda"), guardar = ver("#guardar-segunda");
    const describir = () => {
      const elegida = carreras.find(c => c.id === selector.value);
      guardar.disabled = !elegida || elegida.id === datos.segunda_carrera;
      if (elegida) ver("#perfil-opcion").textContent = elegida.titulo;
    };
    const listar = () => {
      const candidatas = opcionesCarrera(malla, carreras, buscar.value.trim());
      const compatibles = candidatas.filter(c => !c.motivo);
      selector.innerHTML = '<option value="">Elige una carrera</option>' +
        compatibles.map(c => `<option value="${esc(c.id)}">${esc(c.id)} · ${esc(c.titulo)}</option>`).join("");
      selector.disabled = !compatibles.length;
      if (!buscar.value && actual) selector.value = actual.id;
      const motivos = [...new Set(candidatas.map(c => c.motivo).filter(Boolean))];
      ver("#perfil-opcion").textContent = compatibles.length ? "Solo se muestran carreras compatibles." :
        motivos.join(" ") || "No hay coincidencias. Prueba otro nombre o código.";
      describir();
    };
    const mostrarEditor = visible => {
      boton.setAttribute("aria-expanded", String(visible));
      editor.hidden = !visible;
      if (visible) { buscar.value = ""; listar(); buscar.focus(); }
      else boton.focus();
    };
    boton.onclick = () => mostrarEditor(editor.hidden);
    ver("#cancelar-segunda").onclick = () => mostrarEditor(false);
    buscar.oninput = listar;
    buscar.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); selector.focus(); } };
    selector.onchange = () => { if (selector.value) describir(); else listar(); };
    const enviar = async id => {
      if (!raiz.isConnected || editor.hasAttribute("aria-busy")) return;
      const error = ver(".form-error");
      error.textContent = "";
      editor.setAttribute("aria-busy", "true");
      const activos = [boton, ...editor.querySelectorAll(":enabled")];
      activos.forEach(e => { e.disabled = true; });
      try {
        const respuesta = await api.guardarSegunda({carrera:datos.carrera, revision:datos.revision, segunda_carrera:id});
        if (!raiz.isConnected) return;
        datos = respuesta;
        alCambiar();
        pintar();
        ver("#editar-segunda").focus({preventScroll:true});
        toast(id ? "Segunda carrera guardada" : "Segunda carrera retirada");
      } catch (e) {
        if (!raiz.isConnected) return;
        if (e.estado === 409 || e.codigo === "SECOND_CAREER_CHANGED") {
          await cargar();
          toast("Tu perfil cambió. Revisa la versión actual antes de guardar.", "error");
        } else {
          error.textContent = e.message || "No se pudo guardar el cambio. Vuelve a intentarlo.";
          activos.forEach(e => { e.disabled = false; });
          editor.removeAttribute("aria-busy");
        }
      }
    };
    editor.onsubmit = e => { e.preventDefault(); if (!guardar.disabled) enviar(selector.value); };
    if (actual) ver("#quitar-segunda").onclick = async () => {
      if (await confirmar("¿Quitar la segunda carrera? Podrás recuperar su progreso al elegirla otra vez. Tus horarios se conservan.", "Quitar")) {
        await enviar(null);
      }
    };
    listar();
  };
  await cargar();
}
