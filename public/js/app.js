// USFQ Schedule — interfaz. Toda regla académica (elegibilidad, vinculaciones, cruces,
// generación) la calcula la API con el motor Python; aquí solo se muestra y se edita.
import { api, configurada, modo } from "./api.js";
import { montarAsistente } from "./asistente.js";
import {
  DIAS, DIAS_CORTOS, bloquesDeSecciones, calendario, cargando, confirmar, docentesTexto, errorHtml, esc,
  horarioSeccion, horarioTexto, cuposTexto, toast, vacio,
} from "./ui.js";

const app = document.getElementById("app");

// Logo con respaldo de texto, sin manejadores en línea (la CSP solo permite scripts del mismo origen).
const logo = document.getElementById("logo");
const mostrarMarca = () => { logo.hidden = true; document.getElementById("wordmark").hidden = false; };
if (logo) {
  logo.addEventListener("error", mostrarMarca);
  if (logo.complete && logo.naturalWidth === 0) mostrarMarca();
}
const nav = document.getElementById("nav");
const chip = document.getElementById("user-chip");

const NIVELES = ["Primer Año, Semestre 1", "Primer Año, Semestre 2", "Segundo Año, Semestre 3",
  "Segundo Año, Semestre 4", "Tercer Año, Semestre 5", "Tercer Año, Semestre 6", "Cuarto Año, Semestre 7",
  "Cuarto Año, Semestre 8", "Quinto Año, Semestre 9", "Quinto Año, Semestre 10"];
const TERMINOS = {
  free_day: "Día libre", days_used: "Días de clase", gap_minutes: "Minutos de huecos",
  preferred_minutes: "Minutos en horario preferido", avoided_minutes: "Minutos en horario a evitar",
  optional_priority: "Prioridad de opcionales",
  preferred_teacher: "Materias con profesor preferido", avoided_teacher: "Materias con profesor a evitar",
};
const MODOS = `<option value="obligatorio">Obligatorio</option><option value="preferencia">Preferencia</option>`;
const FRANJAS = { manana: ["07:00", "12:00", "Mañana (07:00–12:00)"], tarde: ["12:00", "17:00", "Tarde (12:00–17:00)"],
  noche: ["17:00", "21:30", "Noche (17:00–21:30)"] };

const E = {
  sesion: null, perfil: null, carreras: null, periodo: null, periodoNombre: "", malla: null, eleg: null,
  progreso: null, oferta: null, seleccion: [], ultimaValidacion: null, generados: null,
};

// ------------------------------------------------------------------ datos
async function cargarBase() {
  E.carreras ??= await api.carreras();
  const p = E.carreras.periodos?.[0];
  E.periodo = p?.id ?? null;
  E.periodoNombre = p?.nombre ?? "";
  E.consultado = p?.consultado ?? "";
}
async function cargarPerfil() {
  E.perfil = await api.perfil();
  if (E.perfil.carrera && (!E.malla || E.malla.carrera !== E.perfil.carrera)) {
    E.malla = await api.malla(E.perfil.carrera);
    E.oferta = null;
  }
}
async function recargarElegibilidad() {
  E.progreso = await api.aprobadas();
  E.eleg = await api.elegibilidad(E.periodo);
}
async function cargarOferta() {
  if (!E.oferta) E.oferta = (await api.oferta(E.periodo, { career: E.perfil.carrera })).secciones;
}
const materiaEleg = (c) => E.eleg?.materias.find((m) => m.codigo === c);
const creditosDe = (c) => materiaEleg(c)?.creditos ?? 0;

// ------------------------------------------------------------------ navegación
const RUTAS = {
  "/entrar": vistaEntrar, "/registro": vistaRegistro, "/onboarding": vistaOnboarding, "/panel": vistaPanel,
  "/malla": vistaMalla, "/clases": vistaClases, "/generar": vistaGenerar, "/horarios": vistaHorarios,
  "/perfil": vistaPerfil,
};
const PUBLICAS = new Set(["/entrar", "/registro"]);

function ir(ruta) {
  if (location.hash !== "#" + ruta) location.hash = ruta;
  else {
    montarAsistente();
    enrutar();
  }
}

let revisionRuta = 0;
let vistaPintada = null; // ruta cuya vista está completa en pantalla (null: cargando o error)
async function enrutar() {
  const revision = ++revisionRuta;
  const ruta = location.hash.replace(/^#/, "") || "/panel";
  const vista = RUTAS[ruta.split("?")[0]] || vistaPanel;
  const vigente = () => revision === revisionRuta && (location.hash.replace(/^#/, "") || "/panel") === ruta;
  if (!E.sesion && ((ruta === "/registro" && app.querySelector("#f-reg")) ||
      (ruta === "/entrar" && app.querySelector("#f-entrar")))) return;
  if (!configurada()) return pintarSinBackend();
  // Si la ruta cambió, la vista anterior se retira YA: mientras se espera a la red no debe aceptar datos que
  // luego se perderían al pintar la nueva (causa del fallo de U4: el usuario se escribía en el login viejo).
  if (vistaPintada !== ruta) {
    vistaPintada = null;
    app.innerHTML = cargando();
  }
  try {
    await cargarBase();
    if (!vigente()) return;
    if (!E.sesion) {
      const sesion = await api.sesion();
      if (!vigente()) return;
      E.sesion = sesion;
    }
    if (!E.sesion && !PUBLICAS.has(ruta)) return ir("/entrar");
    if (E.sesion && PUBLICAS.has(ruta)) return ir("/panel");
    if (E.sesion) {
      if (!E.perfil) await cargarPerfil();
      if (!vigente()) return;
      if (!E.perfil.onboarding_completo && ruta !== "/onboarding") return ir("/onboarding");
    }
    pintarCabecera(ruta);
    app.innerHTML = cargando();
    await vista();
    if (!vigente()) return;
    vistaPintada = ruta;
    app.focus({ preventScroll: true });
  } catch (e) {
    if (!vigente()) return;
    console.warn(e);
    if (e.estado === 401) { E.sesion = null; E.perfil = null; return ir("/entrar"); }
    app.innerHTML = errorHtml(e);
  }
}
window.addEventListener("hashchange", enrutar);

function pintarCabecera(ruta) {
  const dentro = E.sesion && E.perfil?.onboarding_completo;
  const enlaces = [["/panel", "Panel"], ["/malla", "Malla"], ["/clases", "Clases y NRC"], ["/generar", "Generar"],
    ["/horarios", "Mis horarios"], ["/perfil", "Perfil"]];
  nav.innerHTML = dentro ? enlaces.map(([r, t]) =>
    `<a href="#${r}" ${ruta === r ? 'aria-current="page"' : ""}>${t}</a>`).join("") : "";
  chip.innerHTML = E.sesion
    ? `<span class="chip-nombre">${esc(E.sesion.nickname)}</span><button class="btn btn-sm btn-ghost" id="btn-salir">Salir</button>`
    : "";
  chip.querySelector("#btn-salir")?.addEventListener("click", salir);
  const banda = document.getElementById("banda-modo");
  banda.hidden = modo() !== "desarrollo";
  // Gastón adapta su bienvenida y sugerencias (no recibe datos del perfil por aquí).
  window.dispatchEvent(new CustomEvent("usfq:sesion", { detail: { activa: Boolean(E.sesion) } }));
}

async function salir() {
  await api.salir();
  window.dispatchEvent(new Event("usfq:salir"));
  Object.assign(E, { sesion: null, perfil: null, malla: null, eleg: null, progreso: null, oferta: null,
    seleccion: [], generados: null });
  toast("Sesión cerrada");
  ir("/entrar");
}

function pintarSinBackend() {
  nav.innerHTML = "";
  chip.innerHTML = "";
  app.innerHTML = `<section class="card hero"><img class="hero-logo" src="assets/logo-usfq.png" alt="USFQ">
    <h1>Planificador de horarios</h1>
    <div class="notice" role="alert"><strong>El backend todavía no está configurado.</strong><br>
    Las cuentas, el progreso y las reglas académicas viven en la API (FastAPI + PostgreSQL) que está preparando el equipo.
    Define <code>apiBase</code> en <code>config.js</code> cuando esté disponible.</div></section>`;
}

// ------------------------------------------------------------------ cuentas
function vistaEntrar() {
  app.innerHTML = `<section class="auth card hero">
    <img class="hero-logo" src="assets/logo-usfq.png" alt="USFQ">
    <h1>Inicia sesión</h1>
    <p class="muted">Usa tu cuenta del planificador. <strong>No uses tu usuario ni tu contraseña institucional de la USFQ.</strong></p>
    <form id="f-entrar" class="form" novalidate>
      <label class="field">Usuario<input name="usuario" autocomplete="username" required></label>
      <label class="field">Contraseña<input name="password" type="password" autocomplete="current-password" required></label>
      <div class="form-error" role="alert"></div>
      <button class="btn btn-red" type="submit">Entrar</button>
    </form>
    <p class="small">¿No tienes cuenta? <a href="#/registro">Crea una</a></p>
  </section>`;
  const f = app.querySelector("#f-entrar");
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(f);
    const err = f.querySelector(".form-error");
    err.textContent = "";
    f.querySelector("button").disabled = true;
    try {
      E.sesion = await api.entrar(String(d.get("usuario")).trim().toLowerCase(), String(d.get("password")));
      E.perfil = null;
      toast(`Hola, ${E.sesion.nickname}`);
      ir("/panel");
    } catch (e) {
      err.textContent = e.message;
      f.querySelector("button").disabled = false;
    }
  });
}

function vistaRegistro() {
  app.innerHTML = `<section class="auth card hero">
    <img class="hero-logo" src="assets/logo-usfq.png" alt="USFQ">
    <h1>Crea tu cuenta</h1>
    <p class="muted">Crea una cuenta propia del planificador.
      No uses tu contraseña institucional.</p>
    <form id="f-reg" class="form" novalidate>
      <label class="field">Usuario<input name="usuario" autocomplete="username" required pattern="[a-z0-9._-]{3,40}">
        <span class="small muted">3 a 40 caracteres: letras minúsculas, números, punto, guion o guion bajo.</span></label>
      <label class="field">Nickname<input name="nickname" required minlength="3" maxlength="20"></label>
      <label class="field">Contraseña<input name="password" type="password" autocomplete="new-password" required minlength="10">
        <span class="small muted">Al menos 10 caracteres.</span></label>
      <label class="field">Repite la contraseña<input name="password2" type="password" autocomplete="new-password" required></label>
      <div class="form-error" role="alert"></div>
      <button class="btn btn-red" type="submit">Crear cuenta</button>
    </form>
    <p class="small">¿Ya tienes cuenta? <a href="#/entrar">Inicia sesión</a></p>
  </section>`;
  const f = app.querySelector("#f-reg");
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(f);
    const err = f.querySelector(".form-error");
    err.textContent = "";
    if (d.get("password") !== d.get("password2")) { err.textContent = "Las contraseñas no coinciden."; return; }
    f.querySelector("button").disabled = true;
    try {
      E.sesion = await api.registrar(String(d.get("usuario")).trim().toLowerCase(), String(d.get("password")),
        String(d.get("nickname")).trim());
      E.perfil = null;
      toast("Cuenta creada");
      ir("/onboarding");
    } catch (e) {
      err.textContent = e.message;
      f.querySelector("button").disabled = false;
    }
  });
}

// ------------------------------------------------------------------ onboarding
async function vistaOnboarding() {
  if (!E.perfil.carrera) return pasoCarrera();
  E.progreso = await api.aprobadas();
  return pasoAprobadas();
}

function pasoCarrera() {
  app.innerHTML = `<section class="card hero">
    <p class="tag tag-red">Paso 1 de 2</p>
    <h1>¿Cuál es tu carrera?</h1>
    <p class="muted">Usaremos su malla para saber qué materias tienes disponibles.</p>
    <div class="choice-grid">${E.carreras.carreras.map((c) => `
      <button class="choice" data-carrera="${esc(c.id)}"><strong>${esc(c.titulo)}</strong>
      <span class="muted small">${esc(c.id)} · ${esc(c.modalidad)} · ${c.materias} materias</span></button>`).join("")}
    </div></section>`;
  app.querySelectorAll("[data-carrera]").forEach((b) => b.addEventListener("click", async () => {
    b.disabled = true;
    await api.guardarPerfil({ carrera: b.dataset.carrera });
    await cargarPerfil();
    E.progreso = await api.aprobadas();
    pasoAprobadas();
  }));
}

function semestres(materias) {
  const g = new Map();
  for (const m of materias) {
    if (!g.has(m.semestre)) g.set(m.semestre, []);
    g.get(m.semestre).push(m);
  }
  return [...g].sort((a, b) => orden(a[0]) - orden(b[0]));
}
const versionMalla = (v) => {
  const m = /^malla-publica@(\d{4}-\d{2}-\d{2})/.exec(v || "");
  return m ? `malla pública del ${m[1]}` : v || "";
};
const orden = (s) => (/^\d+$/.test(s) ? Number(s) : 99);
const nombreSemestre = (s) => (/^\d+$/.test(s) ? `Semestre ${s}` : s === "V" ? "Verano" : s);

function pasoAprobadas() {
  const marcadas = new Set(E.progreso.aprobadas);
  app.innerHTML = `<section class="card hero">
    <p class="tag tag-red">Paso 2 de 2</p>
    <h1>¿Qué materias ya aprobaste?</h1>
    <p class="muted">Marca las de tu malla. Podrás editarlas después en «Malla».</p>
    <form id="f-apr">
      <div class="row">
        <label class="field">Inglés exonerado hasta el nivel
          <select name="ingles">${[0, 1, 2, 3, 4, 5, 6].map((n) =>
            `<option value="${n}" ${E.perfil.ingles_exonerado === n ? "selected" : ""}>${n === 0 ? "Ninguno" : "Nivel " + n}</option>`).join("")}</select></label>
        <label class="field">Tu nivel en Banner (opcional)
          <select name="nivel"><option value="">No lo sé</option>${NIVELES.map((n) =>
            `<option ${E.perfil.nivel === n ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label>
        <label class="check"><input type="checkbox" name="posgrado" ${E.perfil.exoneracion_posgrado ? "checked" : ""}>
          Tengo exoneración de prerrequisito por posgrado</label>
      </div>
      ${semestres(E.malla.materias.filter((m) => !m.marcador)).map(([s, ms]) => `
        <fieldset class="sem"><legend>${esc(nombreSemestre(s))}</legend>
        <div class="check-list">${ms.map((m) => `
          <label class="check"><input type="checkbox" name="apr" value="${esc(m.codigo)}" ${marcadas.has(m.codigo) ? "checked" : ""}>
          <span class="code">${esc(m.codigo)}</span><span>${esc(m.nombre)}</span><span class="cr">${m.creditos} cr.</span></label>`).join("")}
        </div></fieldset>`).join("")}
      <div class="form-error" role="alert"></div>
      <div class="row between sticky-bottom">
        <button class="btn btn-ghost" type="button" id="cambiar-carrera">Cambiar carrera</button>
        <button class="btn btn-red" type="submit">Guardar y continuar</button>
      </div>
    </form></section>`;
  app.querySelector("#cambiar-carrera").addEventListener("click", async () => {
    await api.guardarPerfil({ carrera: null });
    E.perfil.carrera = null;
    pasoCarrera();
  });
  const f = app.querySelector("#f-apr");
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(f);
    f.querySelector("[type=submit]").disabled = true;
    try {
      await api.guardarAprobadas(d.getAll("apr"), E.progreso.equivalencias || {});
      await api.guardarPerfil({ ingles_exonerado: Number(d.get("ingles")), nivel: d.get("nivel") || null,
        exoneracion_posgrado: d.get("posgrado") === "on", onboarding_completo: true });
      await cargarPerfil();
      toast("Progreso guardado");
      ir("/panel");
    } catch (e) {
      f.querySelector(".form-error").textContent = e.message;
      f.querySelector("[type=submit]").disabled = false;
    }
  });
}

// ------------------------------------------------------------------ panel
async function vistaPanel() {
  await recargarElegibilidad();
  const horarios = await api.horarios();
  const c = E.eleg.conteo;
  const cr = E.eleg.creditos;
  const pct = cr.total ? Math.round((cr.aprobados / cr.total) * 100) : 0;
  const carrera = E.carreras.carreras.find((x) => x.id === E.perfil.carrera);
  app.innerHTML = `
    <section class="card hero">
      <h1>Hola, ${esc(E.perfil.nickname)}</h1>
      <p class="muted">${esc(carrera?.titulo || E.perfil.carrera)} · ${esc(versionMalla(E.perfil.version_malla))} · ${esc(E.periodoNombre)}</p>
      <div class="progress" aria-label="Avance en créditos"><div style="width:${pct}%"></div></div>
      <p class="small">${cr.aprobados} de ${cr.total} créditos aprobados (${pct} %).</p>
      <div class="stats">
        <a class="stat" href="#/malla?f=aprobada"><b>${c.aprobada}</b>Aprobadas</a>
        <a class="stat stat-red" href="#/clases"><b>${c.habilitada}</b>Disponibles</a>
        <a class="stat" href="#/malla?f=bloqueada"><b>${c.bloqueada}</b>Bloqueadas</a>
      </div>
      <div class="row">
        <a class="btn btn-red" href="#/generar">Generar mis mejores horarios</a>
        <a class="btn btn-ghost" href="#/clases">Armar horario a mano</a>
      </div>
    </section>
    <section class="card"><div class="row between"><h2>Horarios guardados</h2><a href="#/horarios" class="small">Ver todos</a></div>
      ${horarios.length ? `<ul class="lista">${horarios.slice(0, 3).map((h) => `<li><a href="#/horarios?id=${esc(h.id)}">${esc(h.nombre)}</a>
        <span class="muted small">${esc(h.periodo)} · ${h.nrcs.length} NRC${h.historico ? " · Histórico" : ""} · ${h.origen}</span></li>`).join("")}</ul>`
        : `<p class="muted">Todavía no guardaste horarios.</p>`}
    </section>
    ${E.eleg.avisos.length ? `<div class="notice"><strong>Revisa tu progreso</strong><ul>${E.eleg.avisos.map((a) =>
      `<li>${esc(a.codigo)}: ${esc(a.mensaje)}</li>`).join("")}</ul></div>` : ""}
    <details class="card small"><summary>Reglas que no se pueden verificar</summary>
      <ul>${E.eleg.reglas_desconocidas.map((r) => `<li>${esc(r)}</li>`).join("")}</ul></details>`;
}

// ------------------------------------------------------------------ malla
async function vistaMalla() {
  await recargarElegibilidad();
  const filtro = new URLSearchParams(location.hash.split("?")[1] || "").get("f") || "todas";
  const pintar = (f) => {
    const ms = E.eleg.materias.filter((m) => f === "todas" || m.estado === f);
    app.innerHTML = `
      <section class="card"><div class="row between"><div><h1>Malla curricular</h1>
        <p class="muted small">Toca una materia para ver su requisito o editar tu progreso. La elegibilidad la recalcula el motor.</p></div>
        <div class="chips" role="tablist">${[["todas", "Todas"], ["aprobada", "Aprobadas"], ["habilitada", "Disponibles"],
          ["bloqueada", "Bloqueadas"]].map(([k, t]) => `<button role="tab" class="chip ${f === k ? "on" : ""}" data-f="${k}"
          aria-selected="${f === k}">${t} <span>${k === "todas" ? E.eleg.materias.length : E.eleg.conteo[k]}</span></button>`).join("")}</div></div>
        <div class="leyenda small"><span class="lg aprobada"></span>Aprobada <span class="lg habilitada"></span>Disponible
          <span class="lg bloqueada"></span>Bloqueada</div>
      </section>
      <div class="malla">${semestres(ms).map(([s, lista]) => `<div class="semcol"><h3>${esc(nombreSemestre(s))}</h3>
        ${lista.map((m) => `<button class="tile ${m.estado} ${m.marcador ? "marcador" : ""}" data-c="${esc(m.codigo)}">
          <span class="code">${esc(m.codigo)}</span><span class="nom">${esc(m.nombre)}</span>
          <span class="est">${m.estado === "habilitada" ? "Disponible" : m.estado === "aprobada" ? (m.origen === "equivalencia" ? "Equivalencia" : "Aprobada") : m.estado === "bloqueada" ? "Bloqueada" : m.estado === "exonerada" ? "Exonerada" : "Desconocida"}</span></button>`).join("")}
      </div>`).join("") || vacio("No hay materias con este filtro.")}</div>
      <div id="detalle"></div>`;
    app.querySelectorAll("[data-f]").forEach((b) => b.addEventListener("click", () => pintar(b.dataset.f)));
    app.querySelectorAll("[data-c]").forEach((b) => b.addEventListener("click", () => detalleMateria(b.dataset.c, f, pintar)));
  };
  pintar(filtro);
}

function detalleMateria(codigo, filtro, repintar) {
  const m = materiaEleg(codigo);
  const aprobadas = new Set(E.progreso.aprobadas);
  const eq = E.progreso.equivalencias || {};
  const box = app.querySelector("#detalle");
  box.innerHTML = `<div class="drawer card" role="dialog" aria-label="Detalle de ${esc(codigo)}">
    <div class="row between"><h2>${esc(m.codigo)} · ${esc(m.nombre)}</h2><button class="btn btn-sm btn-ghost" data-cerrar>Cerrar</button></div>
    <p><span class="tag ${m.estado === "bloqueada" ? "tag-red" : m.estado === "habilitada" ? "tag-black" : ""}">${esc(m.estado)}</span>
      ${m.creditos} créditos · ${esc(nombreSemestre(m.semestre))}${m.secciones_en_periodo !== undefined ? ` · ${m.secciones_en_periodo} NRC en ${esc(E.periodoNombre)}` : ""}</p>
    <p><strong>Requisito:</strong> ${m.requisito ? esc(m.requisito) : "ninguno"}</p>
    ${m.motivo ? `<div class="notice"><strong>Motivo:</strong> ${esc(m.motivo)}.</div>` : ""}
    ${m.requisitos_externos ? `<p class="small muted">Requisitos externos a la malla: ${esc(m.requisitos_externos.join(", "))}.</p>` : ""}
    ${m.equivalencia ? `<p class="small">Equivalencia declarada: ${esc(m.equivalencia)}</p>` : ""}
    ${m.marcador ? `<p class="small muted">Casilla genérica de la malla (electiva u optativa): elige la materia concreta al inscribirte.</p>` : `
    <div class="row">
      ${aprobadas.has(codigo) ? `<button class="btn btn-ghost" data-quitar>Quitar de aprobadas</button>`
        : `<button class="btn" data-aprobar>Marcar como aprobada</button>`}
      ${eq[codigo] ? `<button class="btn btn-ghost" data-quitar-eq>Quitar equivalencia</button>` : `
      <form class="row" data-eq><input class="search" name="eq" placeholder="Equivalencia (p. ej. materia de otra universidad)" required>
      <button class="btn btn-ghost">Registrar equivalencia</button></form>`}
    </div>`}</div>`;
  const guardar = async (lista, equivalencias) => {
    await api.guardarAprobadas(lista, equivalencias);
    await recargarElegibilidad();
    toast("Progreso actualizado; elegibilidad recalculada");
    repintar(filtro);
  };
  box.querySelector("[data-cerrar]").addEventListener("click", () => (box.innerHTML = ""));
  box.querySelector("[data-aprobar]")?.addEventListener("click", () => guardar([...aprobadas, codigo], eq));
  box.querySelector("[data-quitar]")?.addEventListener("click", () => guardar([...aprobadas].filter((c) => c !== codigo), eq));
  box.querySelector("[data-quitar-eq]")?.addEventListener("click", () => {
    const n = { ...eq }; delete n[codigo]; guardar([...aprobadas], n);
  });
  box.querySelector("[data-eq]")?.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guardar([...aprobadas].filter((c) => c !== codigo), { ...eq, [codigo]: new FormData(ev.target).get("eq") });
  });
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

// ------------------------------------------------------------------ clases y constructor manual
async function vistaClases() {
  await recargarElegibilidad();
  await cargarOferta();
  let verBloqueadas = false;
  let texto = "";
  let profesor = "";
  const nrcsSel = () => E.seleccion.flatMap((s) => s.nrcs);

  const pintar = () => {
    const porCodigo = new Map();
    for (const s of E.oferta) {
      if (!porCodigo.has(s.codigo)) porCodigo.set(s.codigo, []);
      porCodigo.get(s.codigo).push(s);
    }
    const materias = E.eleg.materias.filter((m) => !m.marcador && (m.estado === "habilitada" || (verBloqueadas && m.estado === "bloqueada")))
      .filter((m) => !texto || (m.codigo + " " + m.nombre).toLowerCase().includes(texto))
      .filter((m) => !profesor || (porCodigo.get(m.codigo) || []).some((s) => s.docentes.some((d) => d.toLowerCase().includes(profesor))));
    app.innerHTML = `<div class="grid-2">
      <section>
        <div class="card"><h1>Clases y NRC · ${esc(E.periodoNombre)}</h1>
          ${E.consultado ? `<p class="muted small">Oferta consultada el ${esc(new Date(E.consultado).toLocaleDateString("es-EC", { timeZone: "America/Guayaquil" }))}. Los cupos pueden cambiar durante la inscripción.</p>` : ""}
          <p class="muted small">Por defecto solo ves las materias que puedes tomar. Al elegir una teoría se añaden sus ejercicios o laboratorios vinculados.</p>
          <div class="row">
            <input class="search" id="buscar" placeholder="Buscar materia" value="${esc(texto)}" aria-label="Buscar materia">
            <input class="search" id="buscar-prof" placeholder="Filtrar por profesor" value="${esc(profesor)}" aria-label="Filtrar por profesor">
            <label class="check"><input type="checkbox" id="ver-bloq" ${verBloqueadas ? "checked" : ""}> Mostrar bloqueadas</label>
          </div></div>
        ${materias.map((m) => cursoHtml(m, porCodigo.get(m.codigo) || [])).join("") || vacio("No hay materias con estos filtros.")}
      </section>
      <aside class="sticky" id="panel-sel">${seleccionHtml()}</aside></div>`;
    const b = app.querySelector("#buscar");
    b.addEventListener("input", () => { texto = b.value.toLowerCase(); pintarConFoco("#buscar"); });
    const bp = app.querySelector("#buscar-prof");
    bp.addEventListener("input", () => { profesor = bp.value.toLowerCase(); pintarConFoco("#buscar-prof"); });
    app.querySelector("#ver-bloq").addEventListener("change", (e) => { verBloqueadas = e.target.checked; pintar(); });
    app.querySelectorAll("[data-elegir]").forEach((x) => x.addEventListener("click", () => elegir(x.dataset.elegir)));
    app.querySelectorAll("[data-quitar]").forEach((x) => x.addEventListener("click", () => quitar(x.dataset.quitar)));
    enlazarSeleccion();
  };
  const pintarConFoco = (sel) => {
    const pos = app.querySelector(sel).selectionStart;
    pintar();
    const i = app.querySelector(sel);
    i.focus(); i.setSelectionRange(pos, pos);
  };

  const cursoHtml = (m, secciones) => {
    const elegido = E.seleccion.find((s) => s.codigo === m.codigo);
    const bloqueada = m.estado !== "habilitada";
    const comps = [...new Set(secciones.map((s) => s.componente))];
    const principal = comps.includes("Teoría") ? "Teoría" : comps[0];
    return `<article class="course ${elegido ? "picked" : ""} ${bloqueada ? "locked" : ""}">
      <div class="course-head"><span class="code">${esc(m.codigo)}</span><span>${esc(m.nombre)}</span>
        <span class="meta">${m.creditos} créditos${comps.length > 1 ? " · " + esc(comps.join(" + ")) : ""}</span></div>
      ${bloqueada ? `<div class="empty"><span class="tag tag-red">Bloqueada</span> ${esc(m.motivo || "")}</div>` :
      !secciones.length ? `<div class="empty">Sin NRC en ${esc(E.periodoNombre)}.</div>` :
      `<table class="nrc"><thead><tr><th>NRC</th><th>Componente</th><th>Horario</th><th>Docente</th><th>Cupos</th><th>Agrupado con</th><th></th></tr></thead><tbody>
      ${secciones.map((s) => {
        const enSel = elegido?.nrcs.includes(s.nrc);
        const esPrincipal = s.componente === principal;
        return `<tr class="${enSel ? "sel" : ""}"><td class="num"><b>${esc(s.nrc)}</b><span class="small muted"> P${esc(s.paralelo)}</span>${s.codigo_catalogo ? `<span class="reason info">${esc(s.codigo_catalogo)}</span>` : ""}</td>
          <td>${esc(s.componente)}</td><td>${horarioSeccion(s)}</td>
          <td class="${s.docentes.length ? "" : "muted"}">${esc(docentesTexto(s))}</td>
          <td>${esc(cuposTexto(s))}</td>
          <td class="small">${s.vinculos.length ? esc(s.vinculos.join(" · ")) : "—"}</td>
          <td>${enSel ? `<span class="tag tag-black">Elegido</span>` : esPrincipal && s.reuniones.length ?
            `<button class="btn btn-sm ${s.disponibles ? "btn-red" : ""}" data-elegir="${esc(s.nrc)}">Elegir</button>` :
            s.reuniones.length ? `<span class="small muted">Se elige con la ${esc(principal.toLowerCase())}</span>` : `<span class="small muted">Sin horario</span>`}</td></tr>`;
      }).join("")}</tbody></table>`}
      ${elegido ? `<div class="empty row between"><span>Elegidos: <b>${esc(elegido.nrcs.join(" + "))}</b></span>
        <button class="btn btn-sm btn-ghost" data-quitar="${esc(m.codigo)}">Quitar materia</button></div>` : ""}
    </article>`;
  };

  async function elegir(nrc) {
    const s = E.oferta.find((x) => x.nrc === nrc);
    const otras = E.seleccion.filter((x) => x.codigo !== s.codigo).flatMap((x) => x.nrcs);
    try {
      const r = await api.componentes(E.periodo, nrc, E.perfil.carrera, otras);
      if (!r.elegida) {
        toast(`No se puede elegir ${nrc}: ${r.motivo}`, "error");
        mostrarRechazo(r);
        return;
      }
      E.seleccion = E.seleccion.filter((x) => x.codigo !== s.codigo);
      E.seleccion.push({ codigo: s.codigo, nrcs: r.elegida.nrcs, alternativas: r.alternativas.map((a) => a.nrcs),
        secciones: r.elegida.secciones });
      if (r.elegida.nrcs.length > 1) toast(`${s.codigo}: se añadieron los componentes vinculados ${r.elegida.nrcs.slice(1).join(", ")}`);
      await validarSeleccion();
      pintar();
    } catch (e) { toast(e.message, "error"); }
  }

  function mostrarRechazo(r) {
    const panel = app.querySelector("#panel-sel");
    panel.insertAdjacentHTML("afterbegin", `<div class="notice" role="alert"><strong>${esc(r.codigo)} · ${esc(r.nrc)}</strong>: ${esc(r.motivo)}
      ${r.rechazadas.length ? `<ul class="small">${r.rechazadas.map((c) => `<li>${esc(c.nrcs.join(" + "))}: ${esc(c.motivos.join("; "))}</li>`).join("")}</ul>` : ""}
      ${r.incompatibles.length ? `<p class="small">No vinculados: ${r.incompatibles.map((i) => esc(i.nrc)).join(", ")}</p>` : ""}</div>`);
  }

  async function quitar(codigo) {
    E.seleccion = E.seleccion.filter((x) => x.codigo !== codigo);
    await validarSeleccion();
    pintar();
  }

  function enlazarSeleccion() {
    const panel = app.querySelector("#panel-sel");
    panel.querySelectorAll("[data-alt]").forEach((sel) => sel.addEventListener("change", async () => {
      const item = E.seleccion.find((x) => x.codigo === sel.dataset.alt);
      const nuevos = sel.value.split("+");
      const r = await api.componentes(E.periodo, nuevos[0], E.perfil.carrera,
        E.seleccion.filter((x) => x !== item).flatMap((x) => x.nrcs));
      const todas = [r.elegida, ...r.alternativas].filter(Boolean);
      const c = todas.find((x) => x.nrcs.join("+") === sel.value);
      if (c) {
        item.alternativas = todas.filter((x) => x !== c).map((x) => x.nrcs);
        item.nrcs = c.nrcs;
        item.secciones = c.secciones;
      }
      await validarSeleccion();
      pintar();
    }));
    panel.querySelectorAll("[data-quitar]").forEach((x) => x.addEventListener("click", () => quitar(x.dataset.quitar)));
    // Alternativas calculadas por el servidor: se aplican solo cuando el usuario elige una.
    panel.querySelectorAll("[data-cambiar]").forEach((b) => b.addEventListener("click", async () => {
      const item = E.seleccion.find((x) => x.codigo === b.dataset.cambiar);
      const alt = (E.ultimaValidacion?.alternativas?.[b.dataset.cambiar] || []).find((a) => a.nrcs.join("+") === b.dataset.nrcs);
      if (!item || !alt) return;
      item.nrcs = alt.nrcs;
      item.secciones = alt.secciones;
      item.alternativas = [];
      await validarSeleccion();
      pintar();
      toast(`${item.codigo}: ahora NRC ${alt.nrcs.join(" + ")}`);
    }));
    panel.querySelector("#guardar-sel")?.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const nombre = new FormData(ev.target).get("nombre");
      try {
        await api.guardarHorario({ nombre, periodo: E.periodo, nrcs: nrcsSel(), origen: "manual" });
        toast("Horario guardado");
      } catch (e) {
        toast(e.message, "error");
        if (e.extra?.problemas) { E.ultimaValidacion = { valido: false, problemas: e.extra.problemas }; pintar(); }
      }
    });
    panel.querySelector("#limpiar-sel")?.addEventListener("click", async () => {
      if (await confirmar("¿Quitar todas las materias de la selección?")) { E.seleccion = []; E.ultimaValidacion = null; pintar(); }
    });
  }

  async function validarSeleccion() {
    E.ultimaValidacion = E.seleccion.length ? await api.validar(E.periodo, nrcsSel()) : null;
  }

  function seleccionHtml() {
    const v = E.ultimaValidacion;
    const creditos = E.seleccion.reduce((t, s) => t + creditosDe(s.codigo), 0);
    const secciones = E.seleccion.flatMap((s) => s.secciones || []);
    return `<div class="card"><h2>Tu selección</h2>
      ${E.seleccion.length ? E.seleccion.map((s) => `<div class="sel-item"><div class="grow"><b>${esc(s.codigo)}</b>
        <span class="small muted">${creditosDe(s.codigo)} cr.</span><br><span class="small">${esc(s.nrcs.join(" + "))}</span>
        <ul class="small">${(s.secciones || []).map((sec) => `<li><b>NRC ${esc(sec.nrc)} · ${esc(sec.componente)}</b>
          ${horarioSeccion(sec)}<br>${esc(docentesTexto(sec))} · Cupos ${esc(cuposTexto(sec))}</li>`).join("")}</ul>
        ${s.alternativas?.length ? `<label class="small field">Cambiar componentes<select data-alt="${esc(s.codigo)}">
          <option value="${esc(s.nrcs.join("+"))}">${esc(s.nrcs.join(" + "))} (actual)</option>
          ${s.alternativas.map((a) => `<option value="${esc(a.join("+"))}">${esc(a.join(" + "))}</option>`).join("")}</select></label>` : ""}</div>
        <button class="btn btn-sm btn-ghost" data-quitar="${esc(s.codigo)}" aria-label="Quitar ${esc(s.codigo)}">✕</button></div>`).join("")
        : `<p class="muted small">Elige una teoría en la lista para empezar.</p>`}
      <div class="total"><span>Créditos</span><span class="${creditos > 16 || (creditos && creditos < 12) ? "seats zero" : ""}">${creditos} / 12–16</span></div>
      ${v ? (v.valido ? `<p class="ok small">✓ Sin cruces y con vinculaciones correctas. ${secciones.some((s) => s.disponibles == null) ? "Cupos por confirmar." : "Cupos según la última consulta."}</p>` :
        `<ul class="problemas small">${v.problemas.map((p) => `<li><b>${esc(p.tipo.replaceAll("_", " "))}:</b> ${esc(p.mensaje)}</li>`).join("")}</ul>
        ${Object.entries(v.alternativas || {}).filter(([, a]) => a.length).map(([c, alts]) => `<div class="small alternativas"><b>${esc(c)}</b>: opciones que encajan con el resto
          ${alts.map((a) => `<button class="btn btn-sm btn-ghost" type="button" data-cambiar="${esc(c)}" data-nrcs="${esc(a.nrcs.join("+"))}">
            Cambiar a NRC ${esc(a.nrcs.join(" + "))}<span class="muted"> · ${esc(a.secciones.map((x) => horarioTexto(x.reuniones)).join(" / "))}</span></button>`).join("")}</div>`).join("")}`) : ""}
      ${v?.resumen?.dias?.length ? `<p class="small muted">${resumenTexto(v.resumen)}</p>` : ""}
      ${v?.restricciones_sin_verificar?.length ? `<p class="small muted">Sin verificar: ${esc(v.restricciones_sin_verificar.join("; "))}</p>` : ""}
      ${calendario(bloquesDeSecciones(secciones), { compacto: true })}
      ${E.seleccion.length ? `<form id="guardar-sel" class="row"><input class="search" name="nombre" placeholder="Nombre del horario" required maxlength="60" value="Mi horario">
        <button class="btn btn-red" ${v && !v.valido ? "disabled" : ""}>Guardar</button></form>
        <button class="btn btn-sm btn-ghost" id="limpiar-sel">Vaciar selección</button>` : ""}
    </div>`;
  }

  if (E.seleccion.length) await validarSeleccion();
  pintar();
}

// ------------------------------------------------------------------ generador
async function vistaGenerar() {
  await recargarElegibilidad();
  await cargarOferta();
  const pref = await api.preferencias();
  const conOferta = new Set(E.oferta.map((s) => s.codigo));
  const disponibles = E.eleg.materias.filter((m) => m.estado === "habilitada" && !m.marcador && conOferta.has(m.codigo));
  const profes = await api.profesores(E.periodo);
  const franjaMarcada = (lista, [ini, fin]) => (lista || []).some((r) => r.inicio === ini && r.fin === fin);
  app.innerHTML = `<section class="card"><h1>Generar mis mejores horarios</h1>
    <p class="muted small">El motor usa el grafo curricular, el índice AVL, backtracking/CSP, branch and bound y Top-K con heap.
      Usa materias disponibles, componentes vinculados y los cupos de la última consulta. Los cupos sin publicar quedan por confirmar.</p>
    <form id="f-gen">
      <h3>Materias</h3>
      ${disponibles.length ? `<div class="tabla-materias">${disponibles.map((m) => `<label class="check">
        <select name="m:${esc(m.codigo)}" aria-label="Uso de ${esc(m.codigo)}"><option value="">—</option><option value="req">Obligatoria</option>
          <option value="opt">Opcional</option></select>
        <span class="code">${esc(m.codigo)}</span><span>${esc(m.nombre)}</span><span class="cr">${m.creditos} cr. · sem. ${esc(m.semestre)}</span></label>`).join("")}</div>`
        : vacio("No tienes materias disponibles con NRC en este período.")}
      <p class="small muted">Las materias de 0 créditos (p. ej. inglés) ocupan su horario pero no suman créditos.</p>
      <p class="small muted">Si no marcas ninguna, el motor propone hasta 5 de los semestres más bajos.</p>
      <div class="grid-form">
        <label class="field">NRC fijados<input name="fijados" placeholder="p. ej. 4348, 4090" class="search"></label>
        <label class="field">Profesores preferidos<input name="pref" list="dl-prof" class="search" value="${esc((pref.profesores_preferidos || []).join("; "))}" placeholder="Separados por ;"></label>
        <label class="field">Profesores preferidos: cómo usarlos<select name="modo_pref">${MODOS}</select>
          <span class="small muted">Preferencia: suman puntos sin descartar otros paralelos. Obligatorio: solo sus paralelos.</span></label>
        <label class="field">Profesores a evitar<input name="evit" list="dl-prof" class="search" value="${esc((pref.profesores_evitar || []).join("; "))}" placeholder="Separados por ;"></label>
        <label class="field">Profesores a evitar: cómo usarlos<select name="modo_evit">${MODOS}</select>
          <span class="small muted">Obligatorio: nunca sus paralelos. Preferencia: restan puntos.</span></label>
        <label class="field">Hora de entrada (desde)<input type="time" name="hora_entrada" step="300"></label>
        <label class="field">Hora de salida (hasta)<input type="time" name="hora_salida" step="300"></label>
        <label class="field">Entrada y salida: cómo usarlas<select name="modo_horario">${MODOS}</select></label>
        <datalist id="dl-prof">${profes.profesores.map((p) => `<option value="${esc(p.nombre)}">`).join("")}</datalist>
        <label class="field">Día libre preferido<select name="free_day"><option value="">Ninguno</option>${DIAS.slice(0, 6).map((d, i) =>
          `<option value="${i}" ${pref.free_day === i ? "selected" : ""}>${d}</option>`).join("")}</select></label>
        <fieldset class="field"><legend>Días sin clases (obligatorio)</legend><div class="row">${DIAS.slice(0, 6).map((d, i) =>
          `<label class="small"><input type="checkbox" name="bloq" value="${i}" ${(pref.dias_bloqueados || []).includes(i) ? "checked" : ""}> ${DIAS_CORTOS[i]}</label>`).join("")}</div></fieldset>
        <fieldset class="field"><legend>Horario preferido</legend>${Object.entries(FRANJAS).map(([k, f]) =>
          `<label class="small"><input type="checkbox" name="prefr" value="${k}" ${franjaMarcada(pref.preferred_ranges, f) ? "checked" : ""}> ${f[2]}</label>`).join("")}</fieldset>
        <fieldset class="field"><legend>Horario a evitar</legend>${Object.entries(FRANJAS).map(([k, f]) =>
          `<label class="small"><input type="checkbox" name="evitr" value="${k}" ${franjaMarcada(pref.avoided_ranges, f) ? "checked" : ""}> ${f[2]}</label>`).join("")}</fieldset>
        <fieldset class="field"><legend>Optimizar</legend>
          <label class="small"><input type="checkbox" name="gaps" ${pref.minimize_gaps ? "checked" : ""}> Menos huecos</label>
          <label class="small"><input type="checkbox" name="days" ${pref.minimize_days ? "checked" : ""}> Menos días de clase</label></fieldset>
        <label class="field">Créditos mínimos<input type="number" name="cmin" min="12" max="16" value="${pref.creditos_min ?? 12}"></label>
        <label class="field">Créditos máximos<input type="number" name="cmax" min="12" max="16" value="${pref.creditos_max ?? 16}"></label>
        <label class="field">Cantidad de horarios<input type="number" name="k" min="1" max="20" value="${pref.k ?? 5}"></label>
        <label class="field">Algoritmo<select name="metodo"><option value="branch_and_bound">Branch and bound</option>
          <option value="backtracking">Backtracking + heap Top-K</option></select></label>
        <fieldset class="field"><legend>Más opciones</legend>
          <label class="small"><input type="checkbox" name="diversidad"> Horarios variados (no solo los de mayor puntaje)</label>
          <label class="small"><input type="checkbox" name="incluir_llenas"> Incluir secciones sin cupo</label></fieldset>
      </div>
      <div class="row"><button class="btn btn-red btn-grande" type="submit" id="btn-generar">Generar los mejores horarios</button>
        <button class="btn btn-ghost" type="button" id="guardar-pref">Guardar como mis preferencias</button></div>
    </form></section>
    <section id="resultados"></section>`;
  const f = app.querySelector("#f-gen");
  const leer = () => {
    const d = new FormData(f);
    const rango = (lista) => lista.flatMap((k) => [0, 1, 2, 3, 4].map((dia) => ({ dia, inicio: FRANJAS[k][0], fin: FRANJAS[k][1] })));
    const nombres = (v) => String(v || "").split(";").map((x) => x.trim()).filter(Boolean);
    const p = {
      free_day: d.get("free_day") === "" ? null : Number(d.get("free_day")),
      dias_bloqueados: d.getAll("bloq").map(Number), minimize_gaps: d.get("gaps") === "on", minimize_days: d.get("days") === "on",
      preferred_ranges: rango(d.getAll("prefr")), avoided_ranges: rango(d.getAll("evitr")),
      profesores_preferidos: nombres(d.get("pref")), profesores_evitar: nombres(d.get("evit")),
      creditos_min: Number(d.get("cmin")), creditos_max: Number(d.get("cmax")), k: Number(d.get("k")),
    };
    // Opciones de esta búsqueda (no se guardan como preferencias).
    const extra = {
      hora_entrada: d.get("hora_entrada") || null, hora_salida: d.get("hora_salida") || null,
      modo_horario: d.get("modo_horario"), diversidad: d.get("diversidad") === "on",
      incluir_llenas: d.get("incluir_llenas") === "on",
      modo_profesores: { preferidos: d.get("modo_pref"), evitar: d.get("modo_evit") },
    };
    const requeridas = [], opcionales = [];
    for (const [k, v] of d.entries()) {
      if (!k.startsWith("m:") || !v) continue;
      (v === "req" ? requeridas : opcionales).push(v === "req" ? k.slice(2) : [k.slice(2), 1]);
    }
    const fijados = String(d.get("fijados") || "").split(/[\s,;]+/).filter(Boolean);
    return { p, solicitud: { periodo: E.periodo, requeridas, opcionales, fijados, metodo: d.get("metodo"), ...p, ...extra } };
  };
  // Lleva al formulario los cambios de una sugerencia que el usuario aceptó (y solo entonces).
  const aplicarCambios = (cambios) => {
    const marcar = (nombre, valores) => f.querySelectorAll(`[name="${nombre}"]`).forEach((x) => { x.checked = valores.includes(Number(x.value)); });
    const poner = (nombre, valor) => { const x = f.querySelector(`[name="${nombre}"]`); if (x) x.value = valor ?? ""; };
    if ("dias_bloqueados" in cambios) marcar("bloq", cambios.dias_bloqueados);
    for (const k of ["hora_entrada", "hora_salida", "modo_horario"]) if (k in cambios) poner(k, cambios[k]);
    if ("creditos_min" in cambios) poner("cmin", cambios.creditos_min);
    if ("creditos_max" in cambios) poner("cmax", cambios.creditos_max);
    if ("incluir_llenas" in cambios) f.querySelector('[name="incluir_llenas"]').checked = !!cambios.incluir_llenas;
    if ("modo_profesores" in cambios) { poner("modo_pref", cambios.modo_profesores.preferidos); poner("modo_evit", cambios.modo_profesores.evitar); }
    if ("fijados" in cambios) poner("fijados", cambios.fijados.join(", "));
    if ("requeridas" in cambios) {
      const opc = new Set((cambios.opcionales || []).map((o) => o[0]));
      f.querySelectorAll('select[name^="m:"]').forEach((sel) => {
        const c = sel.name.slice(2);
        sel.value = cambios.requeridas.includes(c) ? "req" : opc.has(c) ? "opt" : sel.value === "req" ? "opt" : sel.value;
      });
    }
  };
  E.aplicarSugerencia = (sug) => { aplicarCambios(sug.cambios); toast(`Aplicado: ${sug.descripcion}`); f.requestSubmit(); };
  app.querySelector("#guardar-pref").addEventListener("click", async () => {
    try { await api.guardarPreferencias(leer().p); toast("Preferencias guardadas"); } catch (e) { toast(e.message, "error"); }
  });
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const res = app.querySelector("#resultados");
    const btn = app.querySelector("#btn-generar");
    btn.disabled = true;
    const control = new AbortController();
    const solicitud = leer().solicitud;
    const inicio = Date.now();
    // Progreso honesto: tiempo transcurrido, sin porcentaje (no se conoce el tamaño del espacio de búsqueda).
    res.innerHTML = `<div class="card estado-carga" aria-busy="true" role="status"><span class="spinner" aria-hidden="true"></span>
      <span>Buscando horarios… <b id="transcurrido">0 s</b>. La búsqueda tiene un tiempo máximo; si lo alcanza, verás resultados parciales marcados como tales.</span>
      <button class="btn btn-sm btn-ghost" type="button" id="cancelar">Cancelar</button></div>`;
    const reloj = setInterval(() => { const t = res.querySelector("#transcurrido"); if (t) t.textContent = `${Math.round((Date.now() - inicio) / 1000)} s`; }, 500);
    res.querySelector("#cancelar").addEventListener("click", () => control.abort());
    try {
      E.generados = await api.generar(solicitud, control.signal);
      pintarResultados(res);
    } catch (e) {
      res.innerHTML = e.codigo === "CANCELLED"
        ? `<div class="card notice">Búsqueda cancelada. El servidor puede terminar la búsqueda en curso, pero no se mostrará ni se guardará nada.</div>`
        : errorHtml(e);
    } finally { clearInterval(reloj); btn.disabled = false; }
  });
  if (E.generados) pintarResultados(app.querySelector("#resultados"));
}

function resumenTexto(r) {
  if (!r) return "";
  const libres = r.dias_libres.length ? `libre: ${r.dias_libres.map((d) => DIAS[d]).join(", ")}` : "sin días libres entre semana";
  return `${r.dias.length} días de clase (${libres}) · de ${r.primera_hora} a ${r.ultima_hora} · ${r.huecos_minutos} min de huecos`;
}

function pintarResultados(res) {
  const g = E.generados;
  const sinOpc = Object.entries(g.sin_opciones || {});
  res.innerHTML = `<div class="card"><div class="row between"><h2>Resultados</h2>
      <span class="tag ${g.estado === "optimo" ? "tag-black" : "tag-red"}">${g.estado === "optimo" ? "Óptimos verificados" : "Resultados parciales"}</span></div>
    <p class="small muted">${esc(g.estado_descripcion)}${g.sugeridas ? " El motor eligió las materias porque no marcaste ninguna." : ""}</p>
    ${sinOpc.length ? `<div class="notice small"><strong>Materias sin opciones válidas:</strong><ul>${sinOpc.map(([c, m]) =>
      `<li>${esc(c)}: ${m.vinculacion === "desconocida" ? "vinculación de componentes no publicada" :
        `${m.llenas?.length || 0} NRC llenos, ${m.sin_horario?.length || 0} sin horario, ${m.restringidas?.length || 0} restringidos, ${m.profesor_evitado?.length || 0} con profesor evitado`}</li>`).join("")}</ul></div>` : ""}
    ${g.restricciones_sin_verificar?.length ? `<details class="small"><summary>Restricciones sin verificar (${g.restricciones_sin_verificar.length})</summary>
      <ul>${g.restricciones_sin_verificar.map((x) => `<li>${esc(x)}</li>`).join("")}</ul><p>Revisa estas restricciones en la fuente académica antes de inscribirte.</p></details>` : ""}
    ${g.diversidad ? `<p class="small notice">${esc(g.diversidad.descripcion)}</p>` : ""}
    ${g.horarios.length ? "" : `<p>No hay horarios que cumplan todas las condiciones.</p>
      ${g.sugerencias?.length ? `<p class="small">Cada opción cambia <b>una</b> condición y se comprobó que así sí hay horarios. No se aplica nada hasta que elijas.</p>
        <ul class="sugerencias">${g.sugerencias.map((x) => `<li><span>${esc(x.descripcion)}
          <span class="small muted">(${x.vista_previa.creditos} créditos${x.vista_previa.verificada ? "" : ", búsqueda parcial"})</span></span>
          <button class="btn btn-sm btn-red" type="button" data-sugerencia="${esc(x.id)}">Aplicar y buscar</button></li>`).join("")}</ul>`
        : `<p class="small muted">Ningún cambio de una sola condición alcanza${g.sugerencias_completas ? "" : " (se probaron solo algunas por tiempo)"}: prueba con menos materias obligatorias o más días.</p>`}`}
  </div>
  ${g.horarios.map((h) => `<article class="card resultado">
    <div class="row between"><h3>#${h.posicion} · ${h.puntaje} puntos · ${h.creditos} créditos</h3>
      <div class="row"><button class="btn btn-sm btn-red" data-guardar="${h.posicion}">Guardar</button>
      <button class="btn btn-sm btn-ghost" data-abrir="${h.posicion}">Editar a mano</button></div></div>
    <p class="small muted">${resumenTexto(h.resumen)}${h.posicion_por_puntaje && h.posicion_por_puntaje !== h.posicion ? ` · #${h.posicion_por_puntaje} por puntaje` : ""}</p>
    <ul class="explica small">${h.explicacion.filter((t) => t.peso !== 0).map((t) =>
      `<li>${esc(TERMINOS[t.termino] || t.termino)}: ${t.valor} × ${t.peso} = <b>${t.puntos}</b></li>`).join("") || "<li>Sin preferencias activas: todos empatan.</li>"}
      ${h.profesores_preferidos.length ? `<li>Profesores preferidos: ${esc(h.profesores_preferidos.join(", "))}</li>` : ""}</ul>
    <table class="nrc"><thead><tr><th>Materia</th><th>NRC</th><th>Horario</th><th>Docente</th><th>Cupos</th></tr></thead><tbody>
    ${h.materias.flatMap((m) => m.secciones.map((s, i) => `<tr><td>${i === 0 ? `<b>${esc(m.codigo)}</b> ${esc(m.nombre)}` : `<span class="small muted">↳ ${esc(s.componente)}</span>`}</td>
      <td class="num">${esc(s.nrc)}</td><td>${horarioSeccion(s)}</td><td>${esc(docentesTexto(s))}</td><td>${esc(cuposTexto(s))}</td></tr>`)).join("")}
    </tbody></table>
    ${calendario(bloquesDeSecciones(h.materias.flatMap((m) => m.secciones)), { compacto: true })}
  </article>`).join("")}`;
  res.querySelectorAll("[data-sugerencia]").forEach((b) => b.addEventListener("click", () => {
    const sug = (g.sugerencias || []).find((x) => x.id === b.dataset.sugerencia);
    if (sug && E.aplicarSugerencia) E.aplicarSugerencia(sug);
  }));
  res.querySelectorAll("[data-guardar]").forEach((b) => b.addEventListener("click", async () => {
    const h = g.horarios.find((x) => x.posicion === Number(b.dataset.guardar));
    try {
      await api.guardarHorario({ nombre: `Generado #${h.posicion}`, periodo: g.periodo, nrcs: h.nrcs, origen: "generado", puntaje: h.puntaje, comprobante_puntaje: h.comprobante_puntaje });
      b.disabled = true; b.textContent = "Guardado";
      toast("Horario guardado");
    } catch (e) { toast(e.message, "error"); }
  }));
  res.querySelectorAll("[data-abrir]").forEach((b) => b.addEventListener("click", () => {
    const h = g.horarios.find((x) => x.posicion === Number(b.dataset.abrir));
    E.seleccion = h.materias.map((m) => ({ codigo: m.codigo, nrcs: m.secciones.map((s) => s.nrc), secciones: m.secciones,
      alternativas: m.equivalentes }));
    ir("/clases");
  }));
}

// ------------------------------------------------------------------ horarios guardados
async function vistaHorarios() {
  const lista = await api.horarios();
  const id = new URLSearchParams(location.hash.split("?")[1] || "").get("id");
  app.innerHTML = `<div class="grid-2"><section class="card"><h1>Mis horarios</h1>
    ${lista.length ? `<ul class="lista">${lista.map((h) => `<li class="${h.id === id ? "on" : ""}"><a href="#/horarios?id=${esc(h.id)}">${esc(h.nombre)}</a>
      <span class="small muted">${esc(h.periodo)} · ${h.nrcs.length} NRC${h.historico ? " · Histórico" : ""} · ${h.origen}${h.puntaje != null ? " · " + h.puntaje + " pts" : ""} · ${esc(new Date(h.creado).toLocaleString("es-EC"))}</span></li>`).join("")}</ul>`
      : `<p class="muted">Aún no guardaste horarios. Genera uno o ármalo a mano.</p>`}
    </section><section id="det">${id ? cargando() : vacio("Elige un horario para verlo.")}</section></div>`;
  if (!id) return;
  try {
    const h = await api.horario(id);
    const d = h.detalle;
    app.querySelector("#det").innerHTML = `<div class="card"><div class="row between"><h2>${esc(h.nombre)}</h2>
      <button class="btn btn-sm btn-ghost" id="borrar">Eliminar</button></div>
      ${h.historico ? `<p class="notice">Histórico. Sus NRC se guardaron con una versión anterior. Por confirmar en la oferta vigente.</p>
        <p class="small">NRC registrados: ${esc(h.nrcs.join(", "))}</p>` : `
      <p class="small muted">${esc(h.periodo)} · ${d.creditos} créditos · ${d.valido ? (d.restricciones_sin_verificar?.length ? "sigue siendo válido según las reglas verificadas; hay restricciones pendientes" : "sigue siendo válido") : "ya no es válido"}</p>
      ${d.valido ? "" : `<div class="notice small"><strong>Cambios desde que lo guardaste:</strong><ul>${d.problemas.map((p) => `<li>${esc(p.mensaje)}</li>`).join("")}</ul>
        ${Object.entries(d.alternativas || {}).filter(([, a]) => a.length).map(([c, alts]) => `<p><b>${esc(c)}</b>: secciones que hoy encajan con el resto —
          ${alts.map((a) => `NRC ${esc(a.nrcs.join(" + "))} (${esc(a.secciones.map((x) => horarioTexto(x.reuniones)).join(" / "))})`).join("; ")}.</p>`).join("")}
        ${Object.values(d.alternativas || {}).some((a) => a.length) ? `<p>Para cambiarlo, arma la nueva versión en <a href="#/clases">Clases y NRC</a>; el horario guardado no se modifica.</p>` : ""}</div>`}
      ${d.restricciones_sin_verificar?.length ? `<div class="notice small"><strong>Restricciones sin verificar:</strong><ul>${d.restricciones_sin_verificar.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
      <table class="nrc"><thead><tr><th>NRC</th><th>Materia</th><th>Horario</th><th>Docente</th><th>Cupos</th></tr></thead><tbody>
      ${d.secciones.map((s) => `<tr><td class="num">${esc(s.nrc)}</td><td>${esc(s.codigo)} · ${esc(s.componente)}</td><td>${horarioSeccion(s)}</td><td>${esc(docentesTexto(s))}</td><td>${esc(cuposTexto(s))}</td></tr>`).join("")}
      </tbody></table>${calendario(bloquesDeSecciones(d.secciones))}`}</div>`;
    app.querySelector("#borrar").addEventListener("click", async () => {
      if (!(await confirmar(`¿Eliminar «${h.nombre}»?`, "Eliminar"))) return;
      await api.borrarHorario(h.id);
      toast("Horario eliminado");
      ir("/horarios");
    });
  } catch (e) {
    app.querySelector("#det").innerHTML = errorHtml(e);
  }
}

// ------------------------------------------------------------------ perfil
async function vistaPerfil() {
  const p = E.perfil;
  app.innerHTML = `<section class="card"><h1>Perfil</h1>
    <form id="f-perfil" class="form">
      <label class="field">Nickname<input name="nickname" value="${esc(p.nickname)}" minlength="3" maxlength="20" required></label>
      <label class="field">Carrera<select name="carrera">${E.carreras.carreras.map((c) =>
        `<option value="${esc(c.id)}" ${p.carrera === c.id ? "selected" : ""}>${esc(c.titulo)}</option>`).join("")}</select></label>
      <label class="field">Inglés exonerado hasta el nivel<select name="ingles">${[0, 1, 2, 3, 4, 5, 6].map((n) =>
        `<option value="${n}" ${p.ingles_exonerado === n ? "selected" : ""}>${n === 0 ? "Ninguno" : "Nivel " + n}</option>`).join("")}</select></label>
      <label class="field">Nivel en Banner<select name="nivel"><option value="">No lo sé</option>${NIVELES.map((n) =>
        `<option ${p.nivel === n ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
        <span class="small muted">Se usa para las restricciones «CLASES INCLUIDOS/EXCLUIDOS» de cada NRC.</span></label>
      <label class="check"><input type="checkbox" name="posgrado" ${p.exoneracion_posgrado ? "checked" : ""}> Exoneración de prerrequisito por posgrado</label>
      <p class="small muted">Malla: ${esc(versionMalla(p.version_malla))} · Usuario: ${esc(E.sesion.usuario)}</p>
      <div class="form-error" role="alert"></div>
      <div class="row"><button class="btn btn-red">Guardar cambios</button><a class="btn btn-ghost" href="#/onboarding" id="rehacer">Revisar materias aprobadas</a></div>
    </form></section>`;
  app.querySelector("#rehacer").addEventListener("click", async (ev) => {
    ev.preventDefault();
    await api.guardarPerfil({ onboarding_completo: false });
    E.perfil.onboarding_completo = false;
    ir("/onboarding");
  });
  const f = app.querySelector("#f-perfil");
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(f);
    const cambios = { nickname: d.get("nickname").trim(), ingles_exonerado: Number(d.get("ingles")), nivel: d.get("nivel") || null,
      exoneracion_posgrado: d.get("posgrado") === "on" };
    if (d.get("carrera") !== p.carrera) {
      if (!(await confirmar("Cambiar de carrera quita las materias aprobadas que no existen en la nueva malla. ¿Continuar?"))) return;
      cambios.carrera = d.get("carrera");
    }
    try {
      const r = await api.guardarPerfil(cambios);
      E.sesion.nickname = r.nickname;
      E.seleccion = [];
      E.generados = null;
      await cargarPerfil();
      toast(r.ignoradas?.length
        ? `Guardado. ${r.ignoradas.length} materias aprobadas no son de esta malla: se conservan en tu historial.`
        : "Perfil guardado");
      montarAsistente();
enrutar();
    } catch (e) { f.querySelector(".form-error").textContent = e.message; }
  });
}

montarAsistente();
enrutar();
