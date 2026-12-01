import {
  DAYS, DAY_NAMES, normalizeCode, parseReq, classifyCourses, inconsistentPassed,
  parseOffering, canChoose, formatTime, missingComponents,
  totalCredits, creditStatus, MIN_CREDITS, MAX_CREDITS,
} from "./logic.js";

const STORE_KEY = "usfq-schedule-v1";
const OFFER_KEY = "usfq-schedule-oferta-v1";
const app = document.getElementById("app");
const stepsNav = document.getElementById("steps");

let MALLAS = null;          // contenido de data/mallas.json
let OFFER = [];             // secciones (NRC) cargadas
let OFFER_SOURCE = "";      // de dónde salió la oferta

const state = loadState() ?? {
  step: 0, career: null, semIndex: 0, passed: [], englishExo: 0, extra: "", chosen: [],
  onlyWithSeats: false, query: "",
};

// ------------------------------------------------------------------ util

function loadState() {
  try { return JSON.parse(localStorage.getItem(STORE_KEY)); } catch { return null; }
}
function save() {
  try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch { /* sin almacenamiento */ }
}
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function el(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}
function malla() { return MALLAS.careers[state.career]; }
function semesters() {
  const order = [];
  for (const c of malla().courses) if (!order.includes(c.sem)) order.push(c.sem);
  return order;
}
function semLabel(sem) { return sem === "V" ? "Verano" : `Semestre ${sem}`; }
function ctx() {
  const extra = state.extra.split(/[\n,;]+/).map(normalizeCode).filter(Boolean);
  return { passed: new Set([...state.passed, ...extra]), tests: { ESLEXO: Number(state.englishExo) || 0 } };
}
function chosenSections() {
  return state.chosen.map((k) => OFFER.find((s) => s.term === k.term && s.nrc === k.nrc)).filter(Boolean);
}
// Créditos de una materia: los de la malla; si no está en la malla, los de la oferta.
function creditsFor(code, sec) {
  const co = state.career ? malla().courses.find((x) => x.code === code) : null;
  return co?.credits ?? sec?.credits ?? 0;
}
function scheduleReady() {
  return Boolean(state.career) && creditStatus(totalCredits(chosenSections(), creditsFor)).ok;
}
function limits() {
  return { maxCredits: MAX_CREDITS, creditsFor };
}
function sectionsFor(code) {
  return OFFER.filter((s) => s.code === code).sort((a, b) => a.section.localeCompare(b.section, "es", { numeric: true }) || a.nrc.localeCompare(b.nrc));
}
function scheduleText(sec) {
  if (!sec.blocks.length) return "Sin horario";
  const groups = new Map();
  for (const b of sec.blocks) {
    const k = `${formatTime(b.start)}–${formatTime(b.end)}`;
    groups.set(k, (groups.get(k) ?? "") + b.day);
  }
  return [...groups].map(([t, d]) => `${d} ${t}`).join(" · ");
}
function go(step) {
  state.step = step;
  save();
  render();
  app.focus();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// ------------------------------------------------------------------ carga de datos

async function loadOffer() {
  try {
    const cached = localStorage.getItem(OFFER_KEY);
    if (cached) {
      const { name, text } = JSON.parse(cached);
      OFFER = parseOffering(text, name);
      OFFER_SOURCE = `archivo cargado: ${name}`;
      return;
    }
  } catch { /* caché inválida: se ignora */ }
  for (const name of ["data/oferta.json", "data/oferta.csv"]) {
    try {
      const r = await fetch(name, { cache: "no-store" });
      if (!r.ok) continue;
      const text = await r.text();
      OFFER = parseOffering(text, name);
      OFFER_SOURCE = name;
      if (name.endsWith(".json")) {
        const meta = JSON.parse(text);
        if (meta.periodo_nombre) {
          OFFER_SOURCE = `catálogo de cursos USFQ, ${meta.periodo_nombre}` +
            (meta.consultado ? `, consultado el ${new Date(meta.consultado).toLocaleString("es-EC", { dateStyle: "medium", timeStyle: "short" })}` : "");
        }
      }
      return;
    } catch (e) {
      console.warn(`No se pudo leer ${name}:`, e);
    }
  }
}

function attachUpload(container) {
  const node = document.getElementById("tpl-upload").content.firstElementChild.cloneNode(true);
  node.querySelector("input").addEventListener("change", async (ev) => {
    const file = ev.target.files[0];
    if (!file) return;
    const text = await file.text();
    try {
      OFFER = parseOffering(text, file.name);
      OFFER_SOURCE = `archivo cargado: ${file.name}`;
      try { localStorage.setItem(OFFER_KEY, JSON.stringify({ name: file.name, text })); } catch { /* muy grande */ }
      state.chosen = state.chosen.filter((k) => OFFER.some((s) => s.term === k.term && s.nrc === k.nrc));
      save();
      render();
    } catch (e) {
      alertBox(container, `No se pudo leer la oferta: ${e.message}`);
    }
  });
  container.append(node);
}

function alertBox(container, msg) {
  container.querySelector(".upload-error")?.remove();
  container.append(el(`<p class="notice upload-error">${esc(msg)}</p>`));
}

// ------------------------------------------------------------------ paso 0: carrera

function renderCareer() {
  const careers = Object.values(MALLAS.careers);
  const node = el(`
    <section class="card hero">
      <img class="hero-logo" src="assets/logo-usfq.png" alt="USFQ" onerror="this.remove()">
      <h1>Arma tu horario paso a paso</h1>
      <p class="muted">Te preguntamos qué materias ya aprobaste según tu malla, calculamos cuáles tienes habilitadas
      y te dejamos elegir cada clase (NRC) revisando que tenga cupo, que no se cruce con las demás y que tu horario
      tenga entre ${MIN_CREDITS} y ${MAX_CREDITS} créditos.</p>
      <h2 style="margin-top:20px">¿Cuál es tu carrera?</h2>
      <div class="choice-grid">
        ${careers.map((c) => `
          <button class="choice" data-career="${c.career}" aria-pressed="${state.career === c.career}">
            <strong>${esc(c.title)}</strong>
            <span class="muted small">${esc(c.career)} · ${esc(c.modality)} · ${c.courses.length} materias</span>
          </button>`).join("")}
      </div>
    </section>`);
  node.querySelectorAll("[data-career]").forEach((b) => b.addEventListener("click", () => {
    if (state.career !== b.dataset.career) {
      state.career = b.dataset.career;
      state.passed = [];
      state.chosen = [];
      state.semIndex = 0;
    }
    go(1);
  }));
  return node;
}

// ------------------------------------------------------------------ paso 1: aprobadas

function renderHistory() {
  const sems = semesters();
  const extraStep = sems.length; // último sub-paso: inglés y equivalencias
  const i = Math.min(state.semIndex, extraStep);
  const node = el(`<section class="card"></section>`);
  const pct = Math.round((i / (sems.length + 1)) * 100);

  if (i < sems.length) {
    const sem = sems[i];
    const list = malla().courses.filter((c) => c.sem === sem);
    const c = ctx();
    const warn = new Set(inconsistentPassed(malla().courses, c));
    node.innerHTML = `
      <div class="row between">
        <div>
          <span class="tag tag-red">${esc(semLabel(sem))}</span>
          <h2 style="margin-top:8px">¿Qué materias de este ${sem === "V" ? "verano" : "semestre"} ya aprobaste?</h2>
          <p class="muted small">Malla de ${esc(malla().title)}. Marca solo las que aprobaste con la nota mínima que pide la malla.</p>
        </div>
        <div class="row no-print">
          <button class="btn btn-ghost btn-sm" data-all>Aprobé todas</button>
          <button class="btn btn-ghost btn-sm" data-none>Ninguna</button>
        </div>
      </div>
      <div class="progress" aria-hidden="true"><div style="width:${pct}%"></div></div>
      <div class="check-list">
        ${list.map((co) => `
          <label class="check ${warn.has(co.code) ? "warn" : ""}">
            <input type="checkbox" value="${esc(co.code)}" ${state.passed.includes(co.code) ? "checked" : ""}>
            <span class="code">${esc(co.code)}</span>
            <span>${esc(co.name)} ${co.placeholder ? '<span class="tag">categoría</span>' : ""}
              ${warn.has(co.code) ? '<br><span class="small" style="color:var(--red)">Marcaste esta materia, pero no su prerrequisito. Revisa o añade la equivalencia al final.</span>' : ""}
            </span>
            <span class="cr">${co.credits} cr.</span>
          </label>`).join("")}
      </div>
      <div class="row between" style="margin-top:20px">
        <button class="btn btn-ghost" data-prev>${i === 0 ? "Cambiar carrera" : "Anterior"}</button>
        <div class="row">
          <button class="btn btn-ghost" data-skip>Ya no he aprobado más: ir a elegir clases</button>
          <button class="btn btn-red" data-next>Siguiente</button>
        </div>
      </div>`;
    node.querySelectorAll("input[type=checkbox]").forEach((cb) => cb.addEventListener("change", () => {
      const set = new Set(state.passed);
      cb.checked ? set.add(cb.value) : set.delete(cb.value);
      state.passed = [...set];
      state.chosen = [];
      save();
      render();
    }));
    node.querySelector("[data-all]").addEventListener("click", () => {
      state.passed = [...new Set([...state.passed, ...list.map((co) => co.code)])];
      state.chosen = [];
      save(); render();
    });
    node.querySelector("[data-none]").addEventListener("click", () => {
      const codes = new Set(list.map((co) => co.code));
      state.passed = state.passed.filter((x) => !codes.has(x));
      state.chosen = [];
      save(); render();
    });
    node.querySelector("[data-prev]").addEventListener("click", () => {
      if (i === 0) go(0); else { state.semIndex = i - 1; save(); render(); }
    });
    node.querySelector("[data-next]").addEventListener("click", () => { state.semIndex = i + 1; save(); render(); });
    node.querySelector("[data-skip]").addEventListener("click", () => { state.semIndex = extraStep; save(); render(); });
    return node;
  }

  node.innerHTML = `
    <span class="tag tag-red">Último paso del historial</span>
    <h2 style="margin-top:8px">Inglés y materias equivalentes</h2>
    <div class="progress" aria-hidden="true"><div style="width:${pct}%"></div></div>
    <p class="muted">Algunas materias aceptan alternativas que no están en tu malla (por ejemplo <b>MAT 1301</b> en lugar de
    MAT 1201, o un nivel de inglés exonerado). Indícalas aquí para calcular bien tus prerrequisitos.</p>
    <div class="field">
      <label for="exo">Nivel máximo de inglés exonerado</label>
      <select id="exo">
        ${[0, 1, 2, 3, 4, 5, 6].map((n) => `<option value="${n}" ${Number(state.englishExo) === n ? "selected" : ""}>${n === 0 ? "No tengo exoneración" : `Nivel ${n}`}</option>`).join("")}
      </select>
    </div>
    <div class="field">
      <label for="extra">Otras materias aprobadas fuera de la malla (códigos separados por coma)</label>
      <input id="extra" placeholder="Ej.: MAT 1301, CMP 2103" value="${esc(state.extra)}">
    </div>
    <p class="small muted" style="margin-top:12px">Aprobadas: <b>${state.passed.length}</b> materias de la malla.</p>
    <div class="row between" style="margin-top:20px">
      <button class="btn btn-ghost" data-prev>Anterior</button>
      <button class="btn btn-red" data-next>Ver materias habilitadas</button>
    </div>`;
  node.querySelector("#exo").addEventListener("change", (e) => { state.englishExo = Number(e.target.value); state.chosen = []; save(); });
  node.querySelector("#extra").addEventListener("input", (e) => { state.extra = e.target.value; state.chosen = []; save(); });
  node.querySelector("[data-prev]").addEventListener("click", () => { state.semIndex = sems.length - 1; save(); render(); });
  node.querySelector("[data-next]").addEventListener("click", () => go(2));
  return node;
}

// ------------------------------------------------------------------ paso 2: elegir clases

function sectionRow(sec, chosen) {
  const isChosen = chosen.some((c) => c.nrc === sec.nrc && c.term === sec.term);
  const check = isChosen ? { ok: true, reason: "" } : canChoose(sec, chosen, limits());
  const seats = sec.available === null ? "—" : sec.available;
  const capacity = sec.capacity !== null ? `<span class="muted small"> / ${sec.capacity}</span>` : "";
  return `
    <tr>
      <td class="num"><b>${esc(sec.nrc)}</b>${sec.section || sec.kind ? `<br><span class="muted small">${[sec.section ? `Paralelo ${esc(sec.section)}` : "", esc(sec.kind)].filter(Boolean).join(" · ")}</span>` : ""}</td>
      <td>${esc(scheduleText(sec))}${sec.place ? `<br><span class="muted small">${esc(sec.place)}</span>` : ""}</td>
      ${OFFER.some((s) => s.teacher) ? `<td>${esc(sec.teacher || "—")}</td>` : ""}
      <td><span class="seats ${sec.available !== null && sec.available <= 0 ? "zero" : ""}">${seats}</span>${capacity}</td>
      <td>
        ${isChosen
          ? `<button class="btn btn-ghost btn-sm" data-remove="${esc(sec.term)}|${esc(sec.nrc)}">Quitar</button>`
          : `<button class="btn btn-sm ${check.ok ? "btn-red" : ""}" data-pick="${esc(sec.term)}|${esc(sec.nrc)}" ${check.ok ? "" : "disabled"}>Elegir</button>`}
        ${check.reason ? `<span class="reason ${check.ok ? "info" : ""}">${esc(check.reason)}</span>` : ""}
      </td>
    </tr>`;
}

function courseCard(course, chosen) {
  let secs = sectionsFor(course.code);
  if (state.onlyWithSeats) secs = secs.filter((s) => s.available === null || s.available > 0);
  const picked = chosen.some((c) => c.code === course.code);
  const body = !OFFER.length
    ? `<div class="empty">Carga la oferta del período para ver NRC, horarios y cupos.</div>`
    : secs.length
      ? `<table class="nrc"><thead><tr><th>NRC</th><th>Horario</th>${OFFER.some((s) => s.teacher) ? "<th>Docente</th>" : ""}<th>Cupos libres</th><th></th></tr></thead>
         <tbody>${secs.map((s) => sectionRow(s, chosen)).join("")}</tbody></table>`
      : `<div class="empty">${state.onlyWithSeats && sectionsFor(course.code).length ? "Todas las secciones están llenas." : "No hay secciones de esta materia en la oferta cargada."}</div>`;
  return `
    <article class="course ${picked ? "picked" : ""}">
      <div class="course-head">
        <span class="code">${esc(course.code)}</span>
        <span>${esc(course.name)}</span>
        ${picked ? '<span class="tag tag-black">Elegida</span>' : ""}
        <span class="meta">${esc(semLabel(course.sem))} · ${course.credits} cr.</span>
      </div>
      ${body}
    </article>`;
}

function renderPick() {
  const c = ctx();
  const { eligible, blocked } = classifyCourses(malla().courses, c, MALLAS.names);
  const chosen = chosenSections();
  const q = state.query.trim().toLowerCase();
  const match = (co) => !q || co.code.toLowerCase().includes(q) || co.name.toLowerCase().includes(q);
  const real = eligible.filter((co) => !co.placeholder && match(co));
  const categories = eligible.filter((co) => co.placeholder);
  const mallaCodes = new Set(malla().courses.map((co) => co.code));
  const outside = [...new Set(OFFER.filter((s) => !mallaCodes.has(s.code)).map((s) => s.code))];
  const outsideMatches = q.length >= 2 ? outside.filter((code) => {
    const s = OFFER.find((x) => x.code === code);
    return code.toLowerCase().includes(q) || s.name.toLowerCase().includes(q);
  }).slice(0, 15) : [];
  const credits = totalCredits(chosen, creditsFor);
  const range = creditStatus(credits);
  const missing = missingComponents(chosen, OFFER);

  const node = el(`<div class="grid-2"></div>`);
  const left = el(`<div></div>`);
  const offerInfo = el(`<section class="card"></section>`);
  offerInfo.innerHTML = OFFER.length
    ? `<div class="row between"><div><h2>Materias habilitadas para ti</h2>
         <p class="muted small">Oferta: ${esc(OFFER_SOURCE)} · ${OFFER.length} NRC.
         Los cupos cambian a diario: confírmalos en el catálogo antes de inscribirte.</p></div>
         <div class="row no-print" data-upload></div></div>
       <div class="row" style="margin-top:8px">
         <input class="search" type="search" placeholder="Buscar por código o nombre (también electivas)" value="${esc(state.query)}" style="flex:1;min-width:220px">
         <label class="row small"><input type="checkbox" data-seats ${state.onlyWithSeats ? "checked" : ""}> Solo con cupo</label>
       </div>`
    : `<h2>Materias habilitadas para ti</h2>
       <div class="notice">Todavía no hay oferta de NRC cargada. El planificador no inventa NRC ni cupos: carga el archivo
       de la oferta del período (CSV o JSON con columnas <code>nrc, codigo, nombre, paralelo, docente, dias, inicio, fin, cupos, inscritos</code>)
       o colócalo en <code>public/data/oferta.json</code> antes de desplegar.</div>
       <div class="row no-print" data-upload></div>`;
  attachUpload(offerInfo.querySelector("[data-upload]"));
  offerInfo.querySelector(".search")?.addEventListener("input", (e) => {
    state.query = e.target.value; save();
    const pos = e.target.selectionStart;
    render();
    const s = app.querySelector(".search");
    s?.focus(); s?.setSelectionRange(pos, pos);
  });
  offerInfo.querySelector("[data-seats]")?.addEventListener("change", (e) => { state.onlyWithSeats = e.target.checked; save(); render(); });
  left.append(offerInfo);

  const offered = OFFER.length ? real.filter((co) => sectionsFor(co.code).length) : real;
  const notOffered = OFFER.length ? real.filter((co) => !sectionsFor(co.code).length) : [];
  const list = el(`<div></div>`);
  list.innerHTML = offered.length
    ? offered.map((co) => courseCard(co, chosen)).join("")
    : `<p class="card muted">${q ? "Ninguna materia habilitada coincide con la búsqueda." : real.length ? "Ninguna de tus materias habilitadas tiene secciones en la oferta cargada." : "No tienes materias de la malla habilitadas con lo que marcaste."}</p>`;
  left.append(list);
  if (notOffered.length) {
    left.append(el(`<section class="card">
      <h3>Habilitadas, pero sin secciones en la oferta cargada (${notOffered.length})</h3>
      <div class="row">${notOffered.map((co) => `<span class="tag">${esc(co.code)} · ${esc(co.name)}</span>`).join("")}</div>
    </section>`));
  }

  if (categories.length) {
    left.append(el(`<section class="card">
      <h3>Requisitos por categoría</h3>
      <p class="muted small">Tu malla pide estas categorías; no tienen un código fijo. Usa el buscador para encontrar una
      materia de la oferta que cumpla la categoría (verifica sus prerrequisitos en el catálogo).</p>
      <div class="row">${categories.map((co) => `<span class="tag">${esc(co.code)} · ${esc(co.name)}</span>`).join("")}</div>
    </section>`));
  }
  if (outsideMatches.length) {
    const extra = el(`<div><h3 style="margin:8px 0">Otras materias de la oferta</h3>
      <p class="muted small">No están en tu malla: el planificador no puede comprobar sus prerrequisitos.</p></div>`);
    extra.insertAdjacentHTML("beforeend", outsideMatches.map((code) => {
      const s = OFFER.find((x) => x.code === code);
      return courseCard({ code, name: s.name, sem: "—", credits: s.credits ?? "?" }, chosen).replace("Semestre —", "Fuera de malla");
    }).join(""));
    left.append(extra);
  }

  left.append(el(`<details class="card blocked">
    <summary>Materias aún bloqueadas (${blocked.length})</summary>
    <ul>${blocked.map((co) => `<li><b>${esc(co.code)}</b> ${esc(co.name)}<br><span class="muted small">Te falta: ${esc(co.missing)}</span></li>`).join("")}</ul>
  </details>`));

  const right = el(`<aside class="sticky"></aside>`);
  right.append(el(`<section class="card">
    <h3>Tu selección</h3>
    ${chosen.length ? chosen.map((s) => `
      <div class="sel-item">
        <div class="grow"><b>${esc(s.code)}</b> · NRC ${esc(s.nrc)}${s.kind ? ` <span class="tag">${esc(s.kind)}</span>` : ""}<br><span class="muted small">${esc(scheduleText(s))}</span></div>
        <button class="btn btn-ghost btn-sm" data-remove="${esc(s.term)}|${esc(s.nrc)}" aria-label="Quitar ${esc(s.code)}">✕</button>
      </div>`).join("") : '<p class="muted small">Aún no eliges clases.</p>'}
    ${missing.length ? `<p class="notice small" style="margin:12px 0 0">Te falta elegir: ${missing.map((m) => `${esc(m.code)} · ${esc(m.kind)}`).join(", ")}.</p>` : ""}
    <div class="total"><span>Créditos (${MIN_CREDITS}–${MAX_CREDITS})</span><span>${credits}</span></div>
    ${range.ok ? "" : `<p class="small" style="color:var(--red);margin:6px 0 0">${esc(range.reason)}</p>`}
    <div style="margin-top:16px">${weekGrid(chosen, true)}</div>
    <button class="btn btn-red" style="width:100%;margin-top:16px" data-next ${range.ok ? "" : "disabled"}>Ver mi horario</button>
  </section>`));

  node.append(left, right);
  node.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => {
    const [term, nrc] = b.dataset.pick.split("|");
    const sec = OFFER.find((s) => s.term === term && s.nrc === nrc);
    if (!canChoose(sec, chosenSections(), limits()).ok) return; // doble comprobación
    state.chosen.push({ term, nrc });
    save(); render();
  }));
  node.querySelectorAll("[data-remove]").forEach((b) => b.addEventListener("click", () => {
    const [term, nrc] = b.dataset.remove.split("|");
    state.chosen = state.chosen.filter((k) => !(k.term === term && k.nrc === nrc));
    save(); render();
  }));
  node.querySelector("[data-next]").addEventListener("click", () => go(3));
  return node;
}

// ------------------------------------------------------------------ horario semanal

function weekGrid(sections, compact = false) {
  const blocks = sections.flatMap((s) => s.blocks.map((b) => ({ ...b, s })));
  const usedDays = DAYS.filter((d) => d !== "D" && (["L", "M", "X", "J", "V"].includes(d) || blocks.some((b) => b.day === d)));
  const startH = Math.min(7, ...blocks.map((b) => Math.floor(b.start / 60)));
  const endH = Math.max(compact ? 19 : 21, ...blocks.map((b) => Math.ceil(b.end / 60)));
  const pxPerHour = compact ? 22 : 48;
  const height = (endH - startH) * pxPerHour;
  const y = (min) => ((min - startH * 60) / 60) * pxPerHour;
  const hours = [];
  for (let h = startH; h <= endH; h += compact ? 2 : 1) hours.push(`<span style="top:${y(h * 60)}px">${String(h).padStart(2, "0")}:00</span>`);
  return `
    <div class="week ${compact ? "compact" : ""}" style="--days:${usedDays.length}">
      <div class="hdr"></div>
      ${usedDays.map((d) => `<div class="hdr">${compact ? d : DAY_NAMES[d]}</div>`).join("")}
      <div class="hours" style="height:${height}px">${hours.join("")}</div>
      ${usedDays.map((d) => `
        <div class="col" style="height:${height}px;background-size:100% ${pxPerHour}px">
          ${blocks.filter((b) => b.day === d).map((b) => `
            <div class="block" style="top:${y(b.start)}px;height:${Math.max(y(b.end) - y(b.start) - 2, 12)}px"
                 title="${esc(b.s.code)} NRC ${esc(b.s.nrc)} ${formatTime(b.start)}–${formatTime(b.end)}">
              <b>${esc(compact ? (b.s.code.split(" ")[1] ?? b.s.code) : b.s.code)}</b><span>NRC ${esc(b.s.nrc)}<br>${formatTime(b.start)}–${formatTime(b.end)}</span>
            </div>`).join("")}
        </div>`).join("")}
    </div>`;
}

function renderSchedule() {
  const chosen = chosenSections();
  const node = el(`<section class="card">
    <div class="row between">
      <div><h2>Mi horario</h2><p class="muted small">${esc(malla().title)} · ${chosen.length} materias</p></div>
      <div class="row no-print">
        <button class="btn btn-ghost" data-back>Seguir eligiendo</button>
        <button class="btn btn-ghost" data-copy>Copiar NRC</button>
        <button class="btn btn-red" data-print>Imprimir / PDF</button>
      </div>
    </div>
    <div style="margin-top:16px">${weekGrid(chosen)}</div>
    <table class="nrc" style="margin-top:16px">
      <thead><tr><th>Materia</th><th>NRC</th><th>Horario</th>${OFFER.some((s) => s.teacher) ? "<th>Docente</th>" : ""}<th>Cupos libres</th></tr></thead>
      <tbody>${chosen.map((s) => `<tr><td><b>${esc(s.code)}</b> ${esc(malla().courses.find((c) => c.code === s.code)?.name ?? s.name)}${s.kind ? ` <span class="tag">${esc(s.kind)}</span>` : ""}</td>
        <td>${esc(s.nrc)}</td><td>${esc(scheduleText(s))}</td>${OFFER.some((x) => x.teacher) ? `<td>${esc(s.teacher || "—")}</td>` : ""}
        <td>${s.available === null ? "—" : s.available}</td></tr>`).join("")}</tbody>
    </table>
  </section>`);
  node.querySelector("[data-back]").addEventListener("click", () => go(2));
  node.querySelector("[data-print]").addEventListener("click", () => window.print());
  node.querySelector("[data-copy]").addEventListener("click", async (e) => {
    const text = chosen.map((s) => s.nrc).join(", ");
    try { await navigator.clipboard.writeText(text); e.target.textContent = "¡Copiado!"; } catch { e.target.textContent = text; }
  });
  return node;
}

// ------------------------------------------------------------------ render

function render() {
  if (!state.career && state.step > 0) state.step = 0;
  if (state.step === 3 && !scheduleReady()) state.step = 2;
  stepsNav.querySelectorAll("button").forEach((b) => {
    const s = Number(b.dataset.step);
    if (s === state.step) b.setAttribute("aria-current", "step");
    else b.removeAttribute("aria-current");
    b.classList.toggle("done", s < state.step);
    b.disabled = (s > 0 && !state.career) || (s === 3 && !scheduleReady());
  });
  app.replaceChildren(
    [renderCareer, renderHistory, renderPick, renderSchedule][state.step](),
  );
}

stepsNav.addEventListener("click", (e) => {
  const b = e.target.closest("button[data-step]");
  if (b && !b.disabled) go(Number(b.dataset.step));
});

async function main() {
  try {
    MALLAS = await (await fetch("data/mallas.json")).json();
  } catch (e) {
    app.innerHTML = `<p class="notice">No se pudo cargar la malla (data/mallas.json): ${esc(e.message)}</p>`;
    return;
  }
  // Valida todas las expresiones de prerrequisitos al arrancar.
  for (const career of Object.values(MALLAS.careers)) for (const co of career.courses) parseReq(co.req);
  document.getElementById("malla-source").innerHTML =
    ` Malla tomada de la <a href="${esc(MALLAS.source)}?codigoCarrera=1CMP" target="_blank" rel="noopener">página pública de mallas USFQ</a> (${esc(MALLAS.retrieved.slice(0, 10))}).`;
  await loadOffer();
  render();
}

main();
