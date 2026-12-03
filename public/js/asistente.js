// Asistente académico con la mascota (cerdito). Las respuestas las calcula la API
// (base de conocimiento verificada + motor Python); aquí solo se muestran como TEXTO
// (nunca HTML) y las acciones requieren un clic del usuario.
import { api, configurada } from "./api.js";
import { confirmar, toast } from "./ui.js";

const MAX = 500;
const IMG = {
  reposo: "assets/asistente/cerdito-reposo.webp",
  reposoPng: "assets/asistente/cerdito-reposo.png",
  habla: "assets/asistente/cerdito-habla.gif",
};
const DOMINIOS = ["https://www.usfq.edu.ec/", "https://catalogodecursos.usfq.edu.ec/"];
const BIENVENIDA = "¡Hola! Soy tu asistente académico de USFQ Schedule. Puedo ayudarte a elegir materias, entender tus prerrequisitos y organizar tu próximo semestre.";
const FAQ_RESPALDO = ["¿Qué materias puedo tomar?", "¿Por qué está bloqueada esta materia?", "¿Qué prerrequisitos me faltan?",
  "¿Qué nivel de inglés me corresponde?", "¿Cuántos créditos puedo tomar?", "¿Cómo funciona un NRC?",
  "¿Qué significa «Agrupado con»?", "¿Cómo funcionan los ejercicios y laboratorios?", "¿Cómo genero mi horario?",
  "¿Cómo evito cruces entre materias?", "¿Cómo guardo mi horario?", "¿Cómo actualizo mis materias aprobadas?",
  "¿Cómo funcionan las exoneraciones?", "¿Cómo puedo seleccionar profesores?", "¿Por qué no encuentro una materia?",
  "¿Qué significa que un horario sea óptimo o parcial?"];

const movimientoReducido = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
let habla = null; // el GIF se descarga solo cuando hace falta

function crear(tag, attrs = {}, texto) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") el.className = v;
    else if (v !== false && v !== null && v !== undefined) el.setAttribute(k, v === true ? "" : v);
  }
  if (texto !== undefined) el.textContent = texto;
  return el;
}

export function montarAsistente() {
  if (document.getElementById("asis")) return;
  const raiz = crear("div", { id: "asis", class: "asis", "data-estado": "cerrado" });
  const boton = crear("button", { class: "asis-boton", id: "asis-boton", "aria-label": "Abrir el asistente académico",
    "aria-expanded": "false", "aria-controls": "asis-panel", type: "button" });
  boton.innerHTML = `<picture><source srcset="${IMG.reposo}" type="image/webp"><img src="${IMG.reposoPng}" alt="" width="64" height="64" decoding="async"></picture>`;
  const panel = crear("section", { class: "asis-panel", id: "asis-panel", role: "dialog", "aria-modal": "false",
    "aria-labelledby": "asis-titulo", hidden: true });
  panel.innerHTML = `
    <header class="asis-cab">
      <img class="asis-avatar" id="asis-avatar" src="${IMG.reposoPng}" alt="Cerdito, mascota del asistente" width="48" height="48">
      <div class="asis-tit"><strong id="asis-titulo">Asistente académico</strong><span id="asis-estado" class="small">Listo para ayudarte</span></div>
      <button class="asis-icono" id="asis-min" type="button" aria-label="Minimizar el asistente" title="Minimizar">–</button>
      <button class="asis-icono" id="asis-cerrar" type="button" aria-label="Cerrar el asistente" title="Cerrar">✕</button>
    </header>
    <div class="asis-msgs" id="asis-msgs" role="log" aria-live="polite" aria-relevant="additions"></div>
    <details class="asis-faq" open><summary>Preguntas frecuentes</summary><div class="asis-chips" id="asis-chips"></div></details>
    <form class="asis-form" id="asis-form" autocomplete="off">
      <label class="sr-only" for="asis-input">Escribe tu pregunta</label>
      <textarea id="asis-input" rows="1" maxlength="${MAX}" placeholder="Escribe tu pregunta…" required></textarea>
      <button class="btn btn-red btn-sm" type="submit" id="asis-enviar">Enviar</button>
      <span class="asis-cont small muted" id="asis-cont">0/${MAX}</span>
    </form>`;
  raiz.append(panel, boton);
  document.body.appendChild(raiz);

  const msgs = panel.querySelector("#asis-msgs");
  const input = panel.querySelector("#asis-input");
  const avatar = panel.querySelector("#asis-avatar");
  const estadoTxt = panel.querySelector("#asis-estado");
  let abierto = false, ocupado = false, saludado = false;

  const fijarEstado = (estado, texto) => {
    raiz.dataset.estado = estado;
    estadoTxt.textContent = texto;
    const animar = (estado === "respuesta" || estado === "apertura") && !movimientoReducido();
    if (animar) {
      habla ??= Object.assign(new Image(), { src: IMG.habla });
      avatar.src = IMG.habla;
    } else {
      avatar.src = IMG.reposoPng;
    }
  };

  const abrir = () => {
    abierto = true;
    panel.hidden = false;
    raiz.classList.remove("minimizado");
    boton.setAttribute("aria-expanded", "true");
    boton.setAttribute("aria-label", "Asistente académico abierto");
    if (!saludado) {
      saludado = true;
      fijarEstado("apertura", "¡Hola!");
      agregar("asistente", { texto: BIENVENIDA, fuentes: [], acciones: [] }, () => fijarEstado("reposo", "Listo para ayudarte"));
      cargarFaq();
    }
    setTimeout(() => input.focus(), 0);
  };
  const cerrar = (minimizar = false) => {
    abierto = false;
    panel.hidden = true;
    raiz.classList.toggle("minimizado", minimizar);
    boton.setAttribute("aria-expanded", "false");
    boton.setAttribute("aria-label", minimizar ? "Restaurar el asistente académico (minimizado)" : "Abrir el asistente académico");
    fijarEstado("reposo", "Listo para ayudarte");
    boton.focus();
  };
  boton.addEventListener("click", () => (abierto ? cerrar() : abrir()));
  panel.querySelector("#asis-cerrar").addEventListener("click", () => cerrar(false));
  panel.querySelector("#asis-min").addEventListener("click", () => cerrar(true));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && abierto && !document.querySelector(".modal-fondo")) cerrar(false);
  });
  input.addEventListener("input", () => { panel.querySelector("#asis-cont").textContent = `${input.value.length}/${MAX}`; });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); panel.querySelector("#asis-form").requestSubmit(); }
  });
  panel.querySelector("#asis-form").addEventListener("submit", (e) => {
    e.preventDefault();
    preguntar(input.value);
  });

  async function cargarFaq() {
    let preguntas = FAQ_RESPALDO;
    try {
      if (configurada()) preguntas = (await api.preguntasAsistente()).preguntas.map((p) => p.pregunta);
    } catch { /* sin backend: se muestran las preguntas de respaldo y el error aparece al preguntar */ }
    const caja = panel.querySelector("#asis-chips");
    caja.replaceChildren(...preguntas.map((p) => {
      const b = crear("button", { type: "button", class: "chip" }, p);
      b.addEventListener("click", () => preguntar(p));
      return b;
    }));
  }

  async function preguntar(texto) {
    texto = String(texto || "").trim().slice(0, MAX);
    if (!texto || ocupado) return;
    ocupado = true;
    panel.querySelector(".asis-faq").open = false; // más espacio para la conversación
    input.value = "";
    panel.querySelector("#asis-cont").textContent = `0/${MAX}`;
    agregar("usuario", { texto });
    const pensando = crear("div", { class: "asis-msg asis-pensando", "aria-label": "El asistente está preparando la respuesta" });
    pensando.innerHTML = "<span></span><span></span><span></span>";
    msgs.appendChild(pensando);
    msgs.scrollTop = msgs.scrollHeight;
    fijarEstado("procesando", "Preparando la respuesta…");
    panel.querySelector("#asis-enviar").disabled = true;
    let r;
    try {
      r = (await api.preguntarAsistente(texto)).respuesta;
    } catch (e) {
      r = { texto: e.codigo === "NO_BACKEND" || e.codigo === "NETWORK"
        ? "No pude conectar con el asistente (backend no disponible). Inténtalo de nuevo en unos minutos."
        : `No pude responder: ${e.message}`, tipo: "error", fuentes: [], acciones: [] };
    }
    pensando.remove();
    fijarEstado(r.tipo === "error" ? "reposo" : "respuesta", "Respondiendo…");
    agregar("asistente", r, () => {
      fijarEstado("reposo", "Listo para ayudarte");
      ocupado = false;
      panel.querySelector("#asis-enviar").disabled = false;
    });
  }

  function agregar(quien, r, alTerminar) {
    const burbuja = crear("div", { class: `asis-msg asis-${quien} ${r.tipo ? "asis-" + r.tipo : ""}` });
    const cuerpo = crear("p", { class: "asis-texto" });
    burbuja.appendChild(cuerpo);
    msgs.appendChild(burbuja);
    const terminar = () => {
      cuerpo.textContent = r.texto; // siempre texto plano: sin inyección de HTML
      if (r.fuentes?.length) burbuja.appendChild(fuentesHtml(r.fuentes));
      if (r.acciones?.length) burbuja.appendChild(accionesHtml(r));
      msgs.scrollTop = msgs.scrollHeight;
      alTerminar?.();
    };
    if (quien === "usuario" || movimientoReducido()) return terminar();
    // Presenta el mensaje en tramos mientras el cerdito "habla" (≤ 2,5 s).
    const total = r.texto.length;
    const pasos = Math.min(25, Math.max(1, Math.ceil(total / 12)));
    let i = 0;
    const t = setInterval(() => {
      i++;
      cuerpo.textContent = r.texto.slice(0, Math.ceil((total * i) / pasos));
      msgs.scrollTop = msgs.scrollHeight;
      if (i >= pasos) { clearInterval(t); terminar(); }
    }, 100);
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
      li.appendChild(crear("span", { class: "small muted" }, ` · ${f.tipo === "app" ? "función de USFQ Schedule" : "fuente oficial"} · ${f.aplica || ""} · consultado ${f.consultado || ""}`));
      ul.appendChild(li);
    }
    det.appendChild(ul);
    return det;
  }

  function accionesHtml(r) {
    const fila = crear("div", { class: "asis-acciones" });
    for (const a of r.acciones) {
      if (a.tipo === "abrir" && /^#\/[a-z]+$/.test(a.ruta)) {
        const b = crear("button", { type: "button", class: "btn btn-sm btn-ghost" }, a.texto);
        b.addEventListener("click", () => { location.hash = a.ruta; });
        fila.appendChild(b);
      } else if (a.tipo === "guardar_horario" && r.datos?.generacion) {
        const h = r.datos.generacion.horarios.find((x) => x.posicion === a.posicion);
        if (!h) continue;
        const b = crear("button", { type: "button", class: "btn btn-sm btn-red" }, a.texto);
        b.addEventListener("click", async () => {
          if (!(await confirmar(`¿Guardar el horario #${h.posicion} (${h.creditos} créditos) en «Mis horarios»?`, "Guardar"))) return;
          try {
            await api.guardarHorario({ nombre: `Asistente #${h.posicion}`, periodo: r.datos.generacion.periodo,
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

  // Al cerrar sesión se borra la conversación: no queda nada del usuario anterior en pantalla.
  window.addEventListener("usfq:salir", () => {
    msgs.replaceChildren();
    saludado = false;
    if (abierto) cerrar(false);
  });

  return { abrir, cerrar, preguntar };
}
