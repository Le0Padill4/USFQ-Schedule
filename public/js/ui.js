// Utilidades de presentación. Sin reglas académicas: todo dato llega calculado por la API.

export const DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
export const DIAS_CORTOS = ["L", "M", "X", "J", "V", "S", "D"];

export function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

/** Texto para buscar: minúsculas y sin tildes («Psicología» encuentra «psicologia»). */
export const normalizar = (t) => String(t ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/** ¿Contiene `texto` todas las palabras de `consulta`? (orden libre, sin tildes). */
export function coincide(texto, consulta) {
  const t = normalizar(texto);
  return normalizar(consulta).split(/\s+/).filter(Boolean).every((p) => t.includes(p));
}

/** Pospone `fn` hasta que el usuario deja de escribir. */
export function retrasar(fn, ms = 250) {
  let t = null;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

export function toast(mensaje, tipo = "ok") {
  let zona = document.getElementById("toasts");
  if (!zona) {
    zona = document.createElement("div");
    zona.id = "toasts";
    zona.setAttribute("role", "status");
    zona.setAttribute("aria-live", "polite");
    document.body.appendChild(zona);
  }
  const t = document.createElement("div");
  t.className = `toast toast-${tipo}`;
  t.textContent = mensaje;
  zona.appendChild(t);
  setTimeout(() => t.remove(), 4200);
}

export const cargando = (texto = "Cargando…") =>
  `<div class="card estado-carga" aria-busy="true"><span class="spinner" aria-hidden="true"></span>${esc(texto)}</div>`;

export const vacio = (titulo, texto = "") =>
  `<div class="card estado-vacio"><strong>${esc(titulo)}</strong>${texto ? `<p class="muted">${esc(texto)}</p>` : ""}</div>`;

const TITULOS_ERROR = { NO_BACKEND: "Backend no disponible", NETWORK: "Sin conexión con el servidor",
  HTTP_429: "Demasiadas solicitudes", HTTP_500: "Error del servidor", HTTP_503: "Servicio no disponible" };

/** Estado de error. Con `reintentar`, incluye un botón [data-reintentar] que la vista conecta. */
export const errorHtml = (e, { reintentar = false } = {}) =>
  `<div class="notice estado-error" role="alert"><strong>${esc(TITULOS_ERROR[e.codigo] || "No se pudo completar la acción")}</strong><br>${esc(e.message || e)}
  ${reintentar && e.codigo !== "NO_BACKEND" ? `<div class="row" style="margin-top:8px"><button class="btn btn-sm" type="button" data-reintentar>Reintentar</button></div>` : ""}</div>`;

export function horarioTexto(reuniones) {
  if (!reuniones?.length) return "Sin horario publicado";
  const grupos = new Map();
  for (const r of reuniones) {
    const k = `${r.inicio}–${r.fin}`;
    grupos.set(k, (grupos.get(k) || "") + r.dia_letra);
  }
  return [...grupos].map(([h, d]) => `${d} ${h}`).join(" · ");
}

export function horarioSeccion(sec) {
  if (sec.bloques_publicados?.length) {
    const fecha = (iso) => (iso || "").split("-").reverse().join("/");
    const bloques = sec.bloques_publicados.map((r) => {
      const hora = r.dias ? `${r.dias} ${r.inicio}–${r.fin}` : "Sin horario publicado";
      const lugar = [r.campus, r.edificio, r.aula && `Aula ${r.aula}`].filter(Boolean).join(" · ") || "Lugar no disponible";
      const fechas = [fecha(r.fecha_inicio), fecha(r.fecha_fin)].filter(Boolean).join(" – ");
      return `<div>${esc(hora)}<span class="reason info">${esc(lugar)}</span>${fechas ? `<span class="small muted">${esc(fechas)}</span>` : ""}</div>`;
    });
    return bloques.join("") + (sec.sesion || sec.modalidad ? `<span class="small muted">${esc(sec.sesion || sec.modalidad)}</span>` : "");
  }
  const lugares = [...new Set(sec.reuniones.map((r) => [r.campus, r.edificio, r.aula].filter(Boolean).join(" ")).filter(Boolean))];
  const bloques = lugares.length > 1
    ? sec.reuniones.map((r) => `${r.dia_letra} ${r.inicio}–${r.fin} · ${[r.campus, r.edificio, r.aula].filter(Boolean).join(" ") || "Lugar no disponible"}`).join(" · ")
    : horarioTexto(sec.reuniones);
  const lugar = lugares.length > 1 ? "" : lugares[0] || sec.lugar || "Lugar no disponible";
  return `${esc(bloques)}${lugar ? `<span class="reason info">${esc(lugar)}</span>` : ""}${sec.modalidad ? `<span class="small muted">${esc(sec.modalidad)}</span>` : ""}`;
}

export function cuposTexto(sec) {
  if (sec.disponibles == null) return "No disponible";
  if (sec.cupos_desglose) return `${sec.disponibles} al corte / ${sec.cupos} totales (históricos)`;
  return `${sec.disponibles}/${sec.cupos} históricos`;
}

export function docentesTexto(sec) {
  return sec.docentes?.length ? sec.docentes.join(" / ") : "Sin docente asignado";
}

const minutos = (hhmm) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5));

/** Calendario semanal. `bloques`: [{titulo, detalle, reuniones:[{dia,inicio,fin}], marca?}] */
export function calendario(bloques, { compacto = false } = {}) {
  const todas = bloques.flatMap((b) => b.reuniones.map((r) => ({ ...r, b })));
  if (!todas.length) return `<p class="muted small">Todavía no hay clases en el calendario.</p>`;
  const dias = Math.max(5, ...todas.map((r) => r.dia + 1));
  let ini = Math.min(...todas.map((r) => minutos(r.inicio)));
  let fin = Math.max(...todas.map((r) => minutos(r.fin)));
  ini = Math.floor(ini / 60) * 60;
  fin = Math.ceil(fin / 60) * 60;
  const alto = compacto ? 0.6 : 0.9; // px por minuto
  const total = (fin - ini) * alto;
  // El dibujo es para la vista; los lectores de pantalla reciben la misma información como lista.
  const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
  const ordenadas = [...todas].sort((a, b) => a.dia - b.dia || minutos(a.inicio) - minutos(b.inicio));
  const resumen = `Calendario semanal: ${ordenadas.length} clases, de ${hhmm(ini)} a ${hhmm(fin)}.`;
  let html = `<figure class="cal" tabindex="0"><figcaption class="sr-only">${esc(resumen)}</figcaption>
    <ul class="sr-only">${ordenadas.map((r) => `<li>${esc(DIAS[r.dia])} de ${esc(r.inicio)} a ${esc(r.fin)}: ${esc(r.b.titulo)}${r.b.detalle ? ` (${esc(r.b.detalle)})` : ""}</li>`).join("")}</ul>`;
  html += `<div class="week ${compacto ? "compact" : ""}" style="--days:${dias}" aria-hidden="true">`;
  html += `<div class="hdr"></div>` + DIAS.slice(0, dias).map((d) => `<div class="hdr">${esc(compacto ? d.slice(0, 3) : d)}</div>`).join("");
  html += `<div class="hours" style="height:${total}px">`;
  for (let m = ini; m <= fin; m += 60) html += `<span style="top:${(m - ini) * alto}px">${String(m / 60).padStart(2, "0")}:00</span>`;
  html += `</div>`;
  for (let d = 0; d < dias; d++) {
    html += `<div class="col" style="height:${total}px;background-size:100% ${60 * alto}px">`;
    for (const r of todas.filter((x) => x.dia === d)) {
      const top = (minutos(r.inicio) - ini) * alto;
      const h = (minutos(r.fin) - minutos(r.inicio)) * alto;
      html += `<div class="block ${r.b.marca || ""}" style="top:${top}px;height:${h}px" title="${esc(r.b.titulo)} ${esc(r.inicio)}–${esc(r.fin)}">
        <b>${esc(r.b.titulo)}</b><span>${esc(r.b.detalle || "")}</span></div>`;
    }
    html += `</div>`;
  }
  return html + `</div></figure>`;
}

export function bloquesDeSecciones(secciones) {
  return secciones.map((s) => ({
    titulo: `${s.codigo} · ${s.nrc}`,
    detalle: [s.componente, docentesTexto(s), s.lugar, cuposTexto(s)].filter(Boolean).join(" · "),
    reuniones: s.reuniones,
    marca: ["Ejercicios", "Laboratorio", "Práctica"].includes(s.componente) ? "block-comp" : "",
  }));
}

/** Confirmación dentro de la página (sin diálogos nativos). Devuelve una promesa booleana. */
export function confirmar(texto, aceptar = "Sí, continuar") {
  return new Promise((resolver) => {
    const fondo = document.createElement("div");
    fondo.className = "modal-fondo";
    fondo.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-t">
      <p id="modal-t">${esc(texto)}</p>
      <div class="row" style="justify-content:flex-end">
        <button class="btn btn-ghost" data-no>Cancelar</button>
        <button class="btn btn-red" data-si>${esc(aceptar)}</button>
      </div></div>`;
    const previo = document.activeElement;
    const cerrar = (v) => {
      fondo.remove();
      document.removeEventListener("keydown", teclas, true);
      if (previo?.isConnected) previo.focus({ preventScroll: true }); // el foco vuelve a donde estaba
      resolver(v);
    };
    // Escape cancela; Tab no sale del diálogo mientras está abierto.
    const teclas = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cerrar(false); return; }
      if (e.key !== "Tab") return;
      const botones = [...fondo.querySelectorAll("button")];
      const i = botones.indexOf(document.activeElement);
      const siguiente = e.shiftKey ? (i <= 0 ? botones.length - 1 : i - 1) : (i + 1) % botones.length;
      e.preventDefault();
      botones[siguiente].focus();
    };
    fondo.addEventListener("click", (e) => {
      if (e.target === fondo || e.target.closest("[data-no]")) cerrar(false);
      if (e.target.closest("[data-si]")) cerrar(true);
    });
    document.addEventListener("keydown", teclas, true);
    document.body.appendChild(fondo);
    fondo.querySelector("[data-si]").focus();
  });
}
