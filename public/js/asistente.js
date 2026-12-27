import {deslizarPanel} from "./deslizar.js";
import { instalarEstilos } from "./estilos-gaston.js";
// Gastón, tu compañero académico: mascota flotante + ventana de conversación.
// Las respuestas las calcula la API (base de conocimiento verificada + motor Python); aquí solo se
// muestran como TEXTO (nunca HTML) y toda acción requiere un clic del usuario (guardar, además, confirmación).
//
// Máquina de estados de la mascota (atributo data-estado de #asis):
//   reposo (IDLE) · hover (HOVER) · saludo (GREETING) · pensando (THINKING) · hablando (TALKING)
//   · exito (SUCCESS) · error (ERROR)
// Solo «hablando» y «saludo» reproducen la animación original (los 3 fotogramas del GIF, ahora con fondo
// transparente); el resto son el fotograma de reposo con transformaciones CSS discretas. Con
// prefers-reduced-motion nunca se carga la animación ni se mueve la mascota.
import { api, configurada } from "./api.js";
import { confirmar, toast } from "./ui.js";

const MAX = 500;
const IMG = {
  reposo: "assets/asistente/gaston-reposo.webp",
  reposoPng: "assets/asistente/gaston-reposo.png",
  habla: "assets/asistente/gaston-habla.webp",
};
// Fuentes enlazables: sitio de la USFQ, catálogo de cursos y la malla digital pública (bloque 4: 66 carreras).
const DOMINIOS = ["https://www.usfq.edu.ec/", "https://catalogodecursos.usfq.edu.ec/",
  "https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/"];
const BIENVENIDA = {
  anonimo: "¡Hola! Soy Gastón, tu compañero académico. Puedo explicarte NRC, requisitos, profesores y las mallas de las carreras; si inicias sesión, también reviso tus materias y armo tu horario contigo.",
  sesion: "¡Hola! Soy Gastón, tu compañero académico. ¿En qué te ayudo hoy?",
};
const SUGERENCIAS = {
  anonimo: ["¿Qué es un NRC?", "¿Qué carreras hay?", "¿Cuáles son los prerrequisitos de MAT 1202?", "¿Quién eres?"],
  sesion: ["¿Qué materias puedo tomar?", "¿Cuántos semestres me faltan?", "Hazme un horario sin viernes que termine antes de las 17:00",
    "¿Cuántos créditos me faltan y qué materias debo priorizar?", "Compara mis horarios",
    "Organízame los próximos cinco semestres", "Compara 12 y 15 créditos"],
};
const FAQ_RESPALDO = ["¿Qué materias puedo tomar?", "¿Por qué está bloqueada esta materia?", "¿Qué prerrequisitos me faltan?",
  "¿Qué nivel de inglés me corresponde?", "¿Cuántos créditos puedo tomar?", "¿Cómo funciona un NRC?",
  "¿Qué significa «Agrupado con»?", "¿Cómo funcionan los ejercicios y laboratorios?", "¿Cómo genero mi horario?",
  "¿Cómo evito cruces entre materias?", "¿Cómo guardo mi horario?", "¿Cómo actualizo mis materias aprobadas?",
  "¿Cómo funcionan las exoneraciones?", "¿Cómo puedo seleccionar profesores?", "¿Por qué no encuentro una materia?",
  "¿Qué significa que un horario sea óptimo o parcial?"];
// Sugerencias públicas que el asistente ya sabe resolver. No iniciar una consulta
// hasta que el estudiante pulse una opción. No enviar el estado de la vista.
const preguntas = {
  malla: ["¿Qué prerrequisitos me faltan?", "¿Cómo actualizo mis materias aprobadas?"],
  generar: ["¿Cómo genero mi horario?", "¿Cómo evito cruces entre materias?"],
  clases: ["¿Qué significa «Agrupado con»?", "¿Cómo funcionan los ejercicios y laboratorios?"],
  horarios: ["¿Cómo guardo mi horario?", "¿Cómo funciona un NRC?"],
  oferta: ["¿Cómo puedo seleccionar profesores?", "¿Cómo funciona un NRC?"],
  perfil: ["¿Cómo actualizo mis materias aprobadas?", "¿Cómo funcionan las exoneraciones?"],
  onboarding: ["¿Qué nivel de inglés me corresponde?", "¿Cómo funcionan las exoneraciones?"],
};

function ayudaEnPantalla(predeterminadas) {
  return preguntas[location.hash.slice(2).split("?")[0]] || predeterminadas.slice(0, 2);
}

const GLOBOS = {
  hola: "¡Hola!",
  invitar: "¿Armamos tu horario?",
  aqui: "Estoy por aquí si necesitas ayuda",
  listo: "¡Listo!",
  opciones: "Encontré algunas opciones",
  revisando: "Un momento, estoy revisando",
};
const ESPONTANEO_MS = 25000;    // un único globo espontáneo por sesión del navegador, si nadie abrió a Gastón
const GLOBO_MS = 4500;

const movimientoReducido = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const guardado = {          // preferencias ligeras por navegador; el almacenamiento puede fallar (modo privado)
  leer(k) { try { return window.localStorage.getItem("gaston:" + k); } catch { return null; } },
  escribir(k, v) { try { if (v === null) window.localStorage.removeItem("gaston:" + k); else window.localStorage.setItem("gaston:" + k, v); } catch { /* sin almacenamiento */ } },
  sesion(k, v) { try { if (v === undefined) return window.sessionStorage.getItem("gaston:" + k); window.sessionStorage.setItem("gaston:" + k, v); } catch { return null; } return null; },
};

function crear(tag, attrs = {}, texto) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") el.className = v;
    else if (v !== false && v !== null && v !== undefined) el.setAttribute(k, v === true ? "" : v);
  }
  if (texto !== undefined) el.textContent = texto;
  return el;
}

function imagenGaston(clase, tam, alt = "") {
  const pic = crear("picture", { class: clase });
  if (clase === "gaston-figura") {
    pic.appendChild(crear("source", { media: "(max-width: 720px)", type: "image/png",
      srcset: "assets/icons/gaston-96.png 2x, assets/icons/gaston-180.png 3x" }));
  }
  pic.appendChild(crear("source", { srcset: IMG.reposo, type: "image/webp" }));
  pic.appendChild(crear("img", { src: IMG.reposoPng, alt, width: tam, height: tam, decoding: "async", draggable: "false" }));
  return pic;
}

export function montarAsistente() {
  if (document.getElementById("asis")) return;
  const raiz = crear("div", { id: "asis", class: "asis", "data-estado": "reposo", "data-panel": "cerrado" });
  if (guardado.leer("oculto") === "1") raiz.classList.add("oculto");

  // ---- mascota flotante (estado cerrado): sin círculo ni recuadro, solo el personaje con sombra suave
  const mascota = crear("div", { class: "gaston" });
  const boton = crear("button", { class: "gaston-boton", id: "asis-boton", type: "button", "aria-expanded": "false",
    "aria-controls": "asis-panel", "aria-label": "Abrir a Gastón, tu compañero académico" });
  const figura = imagenGaston("gaston-figura", 112);
  boton.appendChild(figura);
  boton.appendChild(crear("span", { class: "gaston-aviso", "aria-hidden": "true" }));
  const globo = crear("div", { class: "gaston-globo", id: "gaston-globo", "aria-hidden": "true", hidden: true });
  const ocultar = crear("button", { class: "gaston-ocultar", id: "gaston-ocultar", type: "button",
    "aria-label": "Ocultar a Gastón", title: "Ocultar a Gastón" }, "×");
  mascota.append(globo, boton, ocultar);
  const mostrar = crear("button", { class: "gaston-mostrar", id: "gaston-mostrar", type: "button",
    "aria-label": "Mostrar a Gastón, tu compañero académico" }, "Gastón");

  // ---- ventana de conversación
  const panel = crear("section", { class: "asis-panel", id: "asis-panel", role: "dialog", "aria-modal": "false",
    "aria-labelledby": "asis-titulo", "aria-describedby": "asis-estado", hidden: true });
  panel.innerHTML = `
    <header class="asis-cab">
      <div class="asis-tit"><strong id="asis-titulo">Gastón</strong><span class="asis-sub">Tu compañero académico</span>
        <span id="asis-estado" class="asis-conexion" data-conexion="ok">Listo para ayudarte</span></div>
      <button class="asis-icono" id="asis-limpiar" type="button" aria-label="Empezar una conversación nueva" title="Conversación nueva">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
      <button class="asis-avatar-caja" id="personalizar-gaston" type="button" aria-label="Personalizar a Gastón" title="Personalizar a Gastón">
        <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="white" stroke-width="2"><path d="m4 16 13-13 4 4-13 13-5 1zM14 6l4 4"/></svg>
      </button>
      <button class="asis-icono" id="asis-min" type="button" aria-label="Minimizar la conversación" title="Minimizar">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></button>
      <button class="asis-icono" id="asis-cerrar" type="button" aria-label="Cerrar a Gastón" title="Cerrar">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></button>
    </header>
    <div class="asis-msgs" id="asis-msgs" role="log" aria-live="polite" aria-relevant="additions" aria-label="Conversación con Gastón"></div>
    <div class="asis-sugerencias" id="asis-sugerencias" role="group" aria-label="Preguntas sugeridas"></div>
    <details class="asis-faq" id="asis-faq"><summary>Preguntas frecuentes</summary><div class="asis-chips" id="asis-chips"></div></details>
    <form class="asis-form" id="asis-form" autocomplete="off">
      <label class="sr-only" for="asis-input">Escribe tu pregunta para Gastón</label>
      <textarea id="asis-input" rows="1" maxlength="${MAX}" placeholder="Pregúntale a Gastón…" required aria-describedby="asis-cont"></textarea>
      <button class="asis-enviar" type="submit" id="asis-enviar" aria-label="Enviar">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12l16-8-6 16-2.5-6.5z" fill="currentColor"/></svg></button>
      <span class="asis-cont" id="asis-cont">0/${MAX} · Enter envía, Mayús+Enter salta de línea</span>
    </form>`;
  panel.querySelector(".asis-avatar-caja").appendChild(imagenGaston("asis-avatar", 44));
  raiz.append(panel, mascota, mostrar);
  instalarEstilos(raiz, guardado);
  document.body.appendChild(raiz);

  const $ = (sel) => panel.querySelector(sel);
  const msgs = $("#asis-msgs");
  const input = $("#asis-input");
  const estadoTxt = $("#asis-estado");
  const imgs = () => raiz.querySelectorAll(".gaston-figura img, .asis-avatar img");
  let abierto = false, ocupado = false, saludado = false, conSesion = false;
  let conversacion = null, sinContexto = false;   // sinContexto: el backend aún no acepta «conversacion»
  let temporizadorEstado = null, temporizadorGlobo = null, temporizadorEspontaneo = null;

  // ---------------------------------------------------------------- máquina de estados
  const ANIMADOS = new Set(["hablando", "saludo"]);
  function estado(nuevo, { duracion = 0, luego = "reposo" } = {}) {
    clearTimeout(temporizadorEstado);
    raiz.dataset.estado = nuevo;
    const animar = raiz.dataset.estilo === "clasico" && ANIMADOS.has(nuevo) && !movimientoReducido();
    for (const img of imgs()) {
      const fuente = img.parentElement.querySelector('source[type="image/webp"]');
      if (animar) { fuente.srcset = IMG.habla; img.src = IMG.habla; }
      else if (img.src.indexOf(IMG.reposoPng) === -1) { fuente.srcset = IMG.reposo; img.src = IMG.reposoPng; }
    }
    if (duracion) temporizadorEstado = setTimeout(() => estado(luego), duracion);
  }
  const conexion = (tipo, texto) => { estadoTxt.dataset.conexion = tipo; estadoTxt.textContent = texto; };

  // ---------------------------------------------------------------- globos de texto
  function decir(texto, ms = GLOBO_MS) {
    if (raiz.classList.contains("oculto") || abierto) return;
    clearTimeout(temporizadorGlobo);
    globo.textContent = texto;
    globo.hidden = false;
    temporizadorGlobo = setTimeout(() => { globo.hidden = true; }, ms);
  }
  globo.addEventListener("click", () => { globo.hidden = true; abrir(); });
  function programarEspontaneo() {
    clearTimeout(temporizadorEspontaneo);
    if (guardado.sesion("espontaneo") === "1") return;
    temporizadorEspontaneo = setTimeout(() => {
      if (abierto || saludado || document.hidden) return;
      guardado.sesion("espontaneo", "1");
      decir(conSesion ? GLOBOS.invitar : GLOBOS.aqui);
    }, ESPONTANEO_MS);
  }

  // ---------------------------------------------------------------- interacción con la mascota
  boton.addEventListener("pointerenter", () => { if (raiz.dataset.estado === "reposo") estado("hover"); });
  boton.addEventListener("pointerleave", () => { if (raiz.dataset.estado === "hover") estado("reposo"); });
  boton.addEventListener("focus", () => { if (!abierto && raiz.dataset.estado === "reposo") estado("hover"); });
  boton.addEventListener("blur", () => { if (raiz.dataset.estado === "hover") estado("reposo"); });
  boton.addEventListener("click", e => abierto ? cerrar() : abrir(e.detail > 0));
  ocultar.addEventListener("click", () => {
    raiz.classList.add("oculto"); globo.hidden = true; guardado.escribir("oculto", "1"); mostrar.focus();
  });
  mostrar.addEventListener("click", () => {
    raiz.classList.remove("oculto"); guardado.escribir("oculto", null); boton.focus();
  });

  // En el teléfono el diálogo ocupa la pantalla. El escritorio permite usar la página en paralelo.
  const movil = window.matchMedia("(max-width: 720px), (max-height: 520px) and (pointer: coarse)");
  const detenerGesto = deslizarPanel(panel, $(".asis-cab"), movil, () => cerrar(true));
  movil.addEventListener("change", detenerGesto);
  function ajustarDialogo() {
    const modal = abierto && movil.matches;
    panel.setAttribute("aria-modal", String(modal));
    if (modal && !panel.contains(document.activeElement)) input.focus({ preventScroll: true });
  }
  movil.addEventListener("change", ajustarDialogo);
  panel.addEventListener("keydown", (e) => {
    if (e.key !== "Tab" || !movil.matches) return;
    const primero = $("#asis-limpiar");
    const ultimo = $("#asis-enviar").disabled ? input : $("#asis-enviar");
    if (e.target === (e.shiftKey ? primero : ultimo)) {
      e.preventDefault();
      (e.shiftKey ? ultimo : primero).focus();
    }
  });
  function abrir(tactil = false) {
    abierto = true;
    clearTimeout(temporizadorEspontaneo);
    globo.hidden = true;
    panel.hidden = false;
    raiz.classList.remove("minimizado", "oculto");
    raiz.dataset.panel = "abierto";
    boton.setAttribute("aria-expanded", "true");
    boton.setAttribute("aria-label", "Gastón está abierto");
    if (!saludado) {
      saludado = true;
      estado("saludo");
      agregar("asistente", { texto: conSesion ? BIENVENIDA.sesion : BIENVENIDA.anonimo, fuentes: [], acciones: [] },
        () => estado("reposo"));
      cargarFaq();
    }
    if (!ocupado && !msgs.querySelector(".asis-usuario")) {
      const sugerencias = conSesion ? SUGERENCIAS.sesion : SUGERENCIAS.anonimo;
      sugerir(movil.matches ? ayudaEnPantalla(sugerencias) : sugerencias);
    }
    // Al tocar la mascota se ven primero las sugerencias, sin abrir el teclado virtual.
    if (movil.matches && tactil) $("#asis-cerrar").focus({preventScroll:true});
    ajustarDialogo();
    if (!movil.matches) setTimeout(() => { if (abierto) input.focus(); }, 0);
  }
  function cerrar(minimizar = false) {
    detenerGesto();
    abierto = false;
    ajustarDialogo();
    panel.hidden = true;
    raiz.classList.toggle("minimizado", minimizar);
    raiz.dataset.panel = minimizar ? "minimizado" : "cerrado";
    boton.setAttribute("aria-expanded", "false");
    boton.setAttribute("aria-label", minimizar ? "Volver a la conversación con Gastón (minimizada)"
      : "Abrir a Gastón, tu compañero académico");
    if (!ocupado) estado("reposo");
    boton.focus();
  }
  $("#asis-cerrar").addEventListener("click", () => cerrar(false));
  $("#asis-min").addEventListener("click", () => cerrar(true));
  $("#asis-limpiar").addEventListener("click", () => { limpiar(); abrir(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && abierto && !document.querySelector(".modal-fondo, dialog[open]")) cerrar(false);
  });

  // ---------------------------------------------------------------- entrada
  const contador = () => { $("#asis-cont").textContent = `${input.value.length}/${MAX} · Enter envía, Mayús+Enter salta de línea`; };
  input.addEventListener("input", () => {
    contador();
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 96) + "px";
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#asis-form").requestSubmit(); }
  });
  $("#asis-form").addEventListener("submit", (e) => { e.preventDefault(); preguntar(input.value); });

  function sugerir(lista) {
    const caja = $("#asis-sugerencias");
    caja.replaceChildren(...lista.slice(0, 4).map((p) => {
      const b = crear("button", { type: "button", class: "asis-sug" }, p);
      b.addEventListener("click", () => preguntar(p));
      return b;
    }));
    caja.hidden = !lista.length;
  }

  async function cargarFaq() {
    let preguntas = FAQ_RESPALDO;
    try {
      if (configurada()) preguntas = (await api.preguntasAsistente()).preguntas.map((p) => p.pregunta);
    } catch { /* sin backend: preguntas de respaldo; el error aparece al preguntar */ }
    $("#asis-chips").replaceChildren(...preguntas.map((p) => {
      const b = crear("button", { type: "button", class: "chip" }, p);
      b.addEventListener("click", () => preguntar(p));
      return b;
    }));
  }

  // El simulador nunca envía notas. Solo se leen los tres promedios visibles ante una consulta directa.
  function gpaLocal(texto) {
    const n = texto.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, " ").trim();
    if (!/\b(gpa|mi promedio|promedio acumulado|promedio semestral)\b/.test(n)) return null;
    const accion = { tipo: "abrir", ruta: "#/plan?ver=gpa", texto: "Simular GPA" };
    const propia = /^(?:(?:cual es|dime|muestra|muestrame|consulta|ver) )?(?:mi )?(?:gpa|promedio)(?: actual| acumulado| simulado| semestral)?$/.test(n);
    const promedios = propia ? [...document.querySelectorAll("#gpa-form #resumen-gpa b")].map((b) => b.textContent) : [];
    const valido = promedios.length === 3 && promedios.every((v) => /^(?:[0-3],\d{2}|4,00|—)$/.test(v))
      && promedios.some((v) => v !== "—");
    const respuesta = valido
      ? `Según tu simulación de GPA en esta pestaña · Actual ${promedios[0]} · Acumulado ${promedios[1]} · Proyectado ${promedios[2]}. Confirma el promedio oficial con Registro.`
      : "Puedes simular el GPA en «Mi plan». Ingresa las calificaciones solo en el simulador y pregúntame «¿Cuál es mi GPA?» desde esa vista. Esta consulta se queda en tu navegador.";
    return { texto: respuesta, tipo: "motor", local: true, acciones: [accion] };
  }
  function borrarGpa() {
    msgs.querySelectorAll("[data-local]").forEach((fila) => fila.remove());
  }
  window.addEventListener("hashchange", borrarGpa);
  document.addEventListener("click", (e) => { if (e.target.id === "limpiar-notas") borrarGpa(); });

  async function enviar(texto) {
    const conv = sinContexto ? null : conversacion;
    try {
      return (await api.preguntarAsistente(texto, conv)).respuesta;
    } catch (e) {
      // Un backend anterior al contrato con «conversacion» responde 422: se reintenta sin contexto.
      if (conv && e.estado === 422 && e.codigo === "INVALID_INPUT") {
        sinContexto = true;
        return (await api.preguntarAsistente(texto)).respuesta;
      }
      throw e;
    }
  }

  async function preguntar(texto) {
    texto = String(texto || "").trim().slice(0, MAX);
    if (!texto || ocupado) return;
    ocupado = true;
    $("#asis-faq").open = false;
    input.value = "";
    input.style.height = "auto";
    contador();
    sugerir([]);
    const local = gpaLocal(texto);
    agregar("usuario", { texto, local: Boolean(local) });
    const pensando = crear("div", { class: "asis-msg asis-pensando", role: "status" });
    pensando.append(crear("span", { class: "sr-only" }, "Gastón está revisando tu pregunta"),
      crear("i"), crear("i"), crear("i"));
    msgs.appendChild(pensando);
    desplazar();
    estado("pensando");
    conexion("ok", GLOBOS.revisando + "…");
    if (!abierto) decir(GLOBOS.revisando);
    $("#asis-enviar").disabled = true;
    let r;
    try {
      r = local || await enviar(texto);
      if (!pensando.isConnected) return;
      conexion("ok", "Listo para ayudarte");
    } catch (e) {
      if (!pensando.isConnected) return;
      const sinRed = e.codigo === "NO_BACKEND" || e.codigo === "NETWORK";
      conexion("error", sinRed ? "Sin conexión con el servidor" : "No pude responder");
      r = { texto: sinRed
        ? "No pude conectar con el servidor (backend no disponible). Revisa tu conexión e inténtalo de nuevo en unos minutos."
        : `No pude responder: ${e.message}`, tipo: "error", fuentes: [], acciones: [], animo: "error" };
    }
    pensando.remove();
    if (r.conversacion && typeof r.conversacion === "object") conversacion = r.conversacion;
    estado(r.tipo === "error" ? "error" : "hablando");
    agregar("asistente", r, () => {
      ocupado = false;
      $("#asis-enviar").disabled = false;
      const sugeridas = (r.acciones || []).filter((a) => a.tipo === "preguntar").map((a) => a.consulta);
      if (r.tipo === "error") {
        estado("error", { duracion: 1600 });
      } else if (r.animo === "exito") {
        estado("exito", { duracion: 1200 });
        if (!abierto) decir(r.datos?.generacion ? GLOBOS.opciones : GLOBOS.listo);
      } else {
        estado("reposo");
      }
      if (!sugeridas.length && r.tipo === "desconocido") sugerir(conSesion ? SUGERENCIAS.sesion : SUGERENCIAS.anonimo);
      if (abierto && document.activeElement === document.body) input.focus();
    });
  }

  function desplazar() { msgs.scrollTop = msgs.scrollHeight; }

  function agregar(quien, r, alTerminar) {
    const fila = crear("div", { class: `asis-fila asis-fila-${quien}` });
    if (r.local) fila.dataset.local = "true";
    const burbuja = crear("div", { class: `asis-msg asis-${quien} ${r.tipo ? "asis-" + r.tipo : ""}` });
    if (quien === "asistente") burbuja.appendChild(crear("span", { class: "sr-only" }, "Gastón: "));
    const cuerpo = crear("p", { class: "asis-texto" });
    burbuja.appendChild(cuerpo);
    fila.appendChild(burbuja);
    msgs.appendChild(fila);
    const terminar = () => {
      cuerpo.textContent = r.texto; // siempre texto plano: sin inyección de HTML
      for (const ruta of r.datos?.rutas || []) burbuja.appendChild(rutaHtml(ruta));
      if (r.fuentes?.length) burbuja.appendChild(fuentesHtml(r.fuentes));
      if (r.acciones?.length) burbuja.appendChild(accionesHtml(r));
      desplazar();
      alTerminar?.();
    };
    if (quien === "usuario" || r.local || movimientoReducido()) return terminar();
    // Presenta el texto en tramos mientras Gastón «habla» (≤ 2,5 s).
    const total = r.texto.length;
    const pasos = Math.min(25, Math.max(1, Math.ceil(total / 12)));
    let i = 0;
    const t = setInterval(() => {
      if (!fila.isConnected) {
        clearInterval(t);
        return;
      }
      i++;
      cuerpo.textContent = r.texto.slice(0, Math.ceil((total * i) / pasos));
      desplazar();
      if (i >= pasos) { clearInterval(t); terminar(); }
    }, 100);
  }

  function rutaHtml(ruta) {
    const detalle = crear("details", { class: "asis-fuentes asis-ruta" });
    const n = ruta.semestres.length;
    const tramo = n < ruta.duracion ? "Ver " + n + " de " + ruta.duracion + " semestres" :
      n === 1 ? "1 semestre" : n + " semestres";
    detalle.appendChild(crear("summary", {}, ruta.titulo + " · " + tramo));
    const lista = crear("ul");
    for (const s of ruta.semestres) {
      const fila = crear("li");
      fila.appendChild(crear("strong", {}, "Semestre " + s.numero + " · " + s.creditos + " créditos"));
      const codigos = s.codigos.map(c => c.replaceAll(" ", "\u00a0") + (s.verificar.includes(c) ? "*" : ""));
      fila.appendChild(crear("div", {}, codigos.join(" · ") || "Sin materias aprobadas"));
      if (s.sin_aprobar) fila.appendChild(crear("div", {}, "Sin aprobar · " + s.sin_aprobar));
      lista.appendChild(fila);
    }
    detalle.appendChild(lista);
    if (ruta.pico) {
      const pico = ruta.pico;
      detalle.appendChild(crear("div", {}, "Mayor carga · " + pico.creditos + " créditos en " + pico.materias + " materias"));
    }
    if (ruta.semestres.some(s => s.verificar.length)) {
      detalle.appendChild(crear("div", {}, "* Requisito por verificar con tu coordinación."));
    }
    if (ruta.sin_ubicar.length) detalle.appendChild(crear("div", {}, "Sin ubicar · " + ruta.sin_ubicar.join(", ")));
    return detalle;
  }

  function fuentesHtml(fuentes) {
    const det = crear("details", { class: "asis-fuentes" });
    det.appendChild(crear("summary", {}, `Fuentes (${fuentes.length})`));
    const ul = crear("ul");
    for (const f of fuentes) {
      const li = crear("li");
      if (f.url && DOMINIOS.some((d) => f.url.startsWith(d))) {
        li.appendChild(crear("a", { href: f.url, target: "_blank", rel: "noopener noreferrer" }, f.titulo));
      } else {
        li.appendChild(crear("span", {}, f.titulo));
      }
      li.appendChild(crear("span", { class: "small muted" }, ` · ${f.tipo === "app" ? "función de USFQ Schedule" : "fuente oficial"}${f.aplica ? " · " + f.aplica : ""}${f.consultado ? " · consultado " + f.consultado : ""}`));
      ul.appendChild(li);
    }
    det.appendChild(ul);
    return det;
  }

  function accionesHtml(r) {
    const fila = crear("div", { class: "asis-acciones" });
    for (const a of r.acciones) {
      if (a.tipo === "abrir" && (/^#\/[a-z]+$/.test(a.ruta) ||
        /^#\/plan\?ver=carreras&tipo=(?:doble|cambio)&destino=[0-9][A-Z0-9]{2,5}$/.test(a.ruta) ||
        /^#\/plan\?ver=(?:gpa|grafo|historial|auditoria|carreras(?:&tipo=(?:computacion|emprendimiento))?)$/.test(a.ruta))) {
        const b = crear("button", { type: "button", class: "btn btn-sm btn-ghost" }, a.texto);
        b.addEventListener("click", () => {
          location.hash = a.ruta;
          if (movil.matches) cerrar(true); // en móvil, deja ver la pantalla
        });
        fila.appendChild(b);
      } else if (a.tipo === "preguntar" && typeof a.consulta === "string" && a.consulta.length <= MAX) {
        const b = crear("button", { type: "button", class: "asis-sug" }, a.texto);
        b.addEventListener("click", () => preguntar(a.consulta));
        fila.appendChild(b);
      } else if (a.tipo === "guardar_horario" && r.datos?.generacion) {
        const h = r.datos.generacion.horarios.find((x) => x.posicion === a.posicion);
        if (!h) continue;
        const b = crear("button", { type: "button", class: "btn btn-sm btn-red" }, a.texto);
        b.addEventListener("click", async () => {
          const simulacion = h.materias?.some((m) => m.secciones.some((s) => s.llena)) ?? false;
          const mensaje = simulacion
            ? `Hay secciones sin cupo en el corte histórico. ¿Guardar el horario #${h.posicion} como simulación privada?`
            : `¿Guardar el horario #${h.posicion} (${h.creditos} créditos) en «Mis horarios»?`;
          if (!(await confirmar(mensaje, simulacion ? "Guardar simulación" : "Guardar"))) return;
          try {
            await api.guardarHorario({ simulacion, nombre: `Asistente #${h.posicion}`, periodo: r.datos.generacion.periodo,
              nrcs: h.nrcs, origen: "generado", puntaje: h.puntaje, comprobante_puntaje: h.comprobante_puntaje });
            b.disabled = true; b.textContent = "Guardado";
            toast("Horario guardado");
          } catch (e) { toast(e.message, "error"); }
        });
        fila.appendChild(b);
      }
    }
    return fila;
  }

  function limpiar() {
    msgs.replaceChildren();
    conversacion = null;
    saludado = false;
    ocupado = false;
    input.value = "";
    input.style.height = "auto";
    contador();
    $("#asis-enviar").disabled = false;
    sugerir([]);
    estado("reposo");
    conexion("ok", "Listo para ayudarte");
  }

  // Al cerrar sesión se borra la conversación y su contexto: no queda nada del usuario anterior.
  window.addEventListener("usfq:salir", () => {
    limpiar();
    conSesion = false;
    if (abierto) abrir();
  });
  // app.js avisa cuando hay sesión para adaptar la bienvenida y las sugerencias.
  window.addEventListener("usfq:sesion", (e) => { conSesion = Boolean(e.detail?.activa); });

  // Saludo breve al cargar (una vez por sesión del navegador) y un único globo espontáneo más tarde.
  if (!movil.matches && guardado.sesion("saludo") !== "1") {
    guardado.sesion("saludo", "1");
    setTimeout(() => { if (!abierto) { estado("saludo", { duracion: 1600 }); decir(GLOBOS.hola, 3000); } }, 1200);
  }
  if (!movil.matches) programarEspontaneo();

  return { abrir, cerrar, preguntar, limpiar };
}
