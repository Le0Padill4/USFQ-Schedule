import {movilMalla, memoriaMalla, estadoInicial, etiquetaMateria, grupoSemestre, aprobacionRapida,
  conectarSemestres, avisoAprobacion, mostrarFicha} from "./malla-movil.js";
import {iniciarPaso, elegirSegunda, prepararGuardado} from "./inicio-carrera.js";
import { editarCarreras } from "./perfil-doble.js";
import { cargarMallas, selectorMallas, contextoMateria } from "./malla-doble.js";
import { mismoContexto, montarGenerador } from "./doble-carrera.js";
import { contextoDoble } from "./visitante.js";
import { montarMapa } from "./mapa.js";
import { accionesHorario, avisosDeOpcion } from "./matricula.js";
import { montarArbol, selectorVista } from "./arbol.js";
import { coberturaMalla, instalarCohortes } from "./cobertura.js";
// USFQ Schedule — interfaz. Toda regla académica (elegibilidad, vinculaciones, cruces,
// generación) la calcula la API con el motor Python; aquí solo se muestra y se edita.
import { leerEnlace, enlacesHorario } from "./enlaces.js";
import { icono, pintarNavegacion } from "./navegacion.js";
import { agenda, conectarAgenda } from "./fechas.js";
import { compararConAmigo } from "./amigos.js";
import { montarProximaClase } from "./proxima-clase.js";
import { vistaSemestre } from "./semestre.js";
import { panelHoy, conectarHoy } from "./hoy.js";
import { miniSemana, prepararSemana } from "./pantalla-horario.js";
import { consultarHorarios, conectarPrincipal, portadaPrincipal } from "./panel-movil.js";
import { hayBorrador, conectarPasos, conectarDetalle, recuperarBorrador } from "./generador-movil.js";
import { api, configurada, modo, enVisita, iniciarVisita, conservarVisita, estadoCopia, datosVisita, volverAVisita } from "./api.js";
import { montarAsistente } from "./asistente.js";
import { crearIcs, descargar } from "./ics.js";
import { seccionSeguridad, vistaPrivacidad, vistaRecuperar, vistaTerminos } from "./cuentas.js";
import { vistaPlan } from "./plan.js";
import { comparacionHtml } from "./comparar.js";
import { vistaAdmin, vistaReportar } from "./admin.js";
import { cambiarIdioma, idioma, t, traducirDocumento } from "./i18n.js";
import { iniciarPwa } from "./pwa.js";
import { iniciarReporteErrores } from "./errores.js";
import {
  DIAS, DIAS_CORTOS, bloquesDeSecciones, calendario, cargando, coincide, confirmar, docentesTexto, errorHtml, esc,
  horarioSeccion, horarioTexto, cuposTexto, retrasar, toast, vacio,
} from "./ui.js";

const app = document.getElementById("app");
iniciarPwa();
traducirDocumento();
iniciarReporteErrores({ conSesion: () => Boolean(E.sesion) && !enVisita(), ir });

// Tema (sistema → claro → oscuro) e idioma: preferencias de interfaz, sin datos de la cuenta.
const btnTema = document.getElementById("btn-tema");
const pintarTema = () => {
  const pref = document.documentElement.dataset.temaPreferido || "sistema";
  btnTema.innerHTML = icono(pref) + '<span class="texto-amplio">' + esc(t("tema." + pref)) + '</span>';
  btnTema.title = t("tema." + pref);
  btnTema.setAttribute("aria-label", t("tema." + pref));
};
btnTema?.addEventListener("click", () => {
  const orden = ["sistema", "claro", "oscuro"];
  const actual = document.documentElement.dataset.temaPreferido || "sistema";
  window.usfqTema?.elegir(orden[(orden.indexOf(actual) + 1) % orden.length]);
  pintarTema();
});
const btnIdioma = document.getElementById("btn-idioma");
const pintarIdioma = () => {
  btnIdioma.textContent = t("idioma.corto");
  btnIdioma.setAttribute("aria-label", t("idioma.corto") + " · " + t("idioma.cambiar"));
  btnIdioma.lang = idioma() === "en" ? "es" : "en";
};
btnIdioma?.addEventListener("click", () => {
  cambiarIdioma(idioma() === "en" ? "es" : "en");
  pintarIdioma();
  pintarTema();
  vistaPintada = null;
  app.innerHTML = ""; // repinta también el acceso (el enrutador conserva un formulario ya pintado)
  enrutar();
});
pintarTema();
pintarIdioma();

// Logo con respaldo de texto, sin manejadores en línea (la CSP solo permite scripts del mismo origen).
const logo = document.getElementById("logo");
const mostrarMarca = () => { logo.hidden = true; document.getElementById("wordmark").hidden = false; };
if (logo) {
  logo.addEventListener("error", mostrarMarca);
  if (logo.complete && logo.naturalWidth === 0) mostrarMarca();
}
// Accesibilidad global (bloque 5): saltar al contenido sin romper el enrutado por hash, y aviso sin conexión.
document.getElementById("saltar")?.addEventListener("click", (ev) => {
  ev.preventDefault();
  app.classList.add("salto-activo");
  app.addEventListener("blur", () => app.classList.remove("salto-activo"), { once: true });
  app.focus();
  app.scrollIntoView({ block: "start" });
});
const bandaRed = document.getElementById("banda-red");
const estadoRed = () => { if (bandaRed) bandaRed.hidden = navigator.onLine !== false; };
window.addEventListener("offline", estadoRed);
window.addEventListener("online", () => { estadoRed(); toast("Conexión restablecida"); });
estadoRed();

const nav = document.getElementById("nav");
const chip = document.getElementById("user-chip");

// «Sin NRC» describe el catálogo cargado (1.181 NRC de 19 áreas), no la oferta de la universidad.
const SIN_SECCIONES = "Esta materia no tiene secciones disponibles en el catálogo académico cargado";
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
  progreso: null, oferta: null, ofertaTodas: null, seleccion: [], ultimaValidacion: null, generados: null,
};

// Presentación de carreras (bloque 5). La procedencia la decide el catálogo; aquí solo se rotula.
const VERIFICACION = {
  verificada_manualmente: ["Verificada a mano", "tag-black"],
  extraida_automaticamente: ["Extraída automáticamente", "tag-aviso"],
};
const insigniaVerificacion = (v) => {
  const [t, c] = VERIFICACION[v] || [];
  return t ? `<span class="tag ${c}">${t}</span>` : "";
};
// «Modalidad presencial - 8 semestres» → «presencial · 8 semestres»
const modalidadCorta = (m) => String(m || "").replace(/^Modalidad\s+/i, "").replace(/\s+-\s+/, " · ");
const colegioDe = (c) => c.colegio || "Otros";
function agrupar(lista, clave) {
  const g = new Map();
  for (const x of lista) {
    const k = clave(x);
    if (!g.has(k)) g.set(k, []);
    g.get(k).push(x);
  }
  return [...g].sort((a, b) => a[0].localeCompare(b[0], "es"));
}

// ------------------------------------------------------------------ datos
async function cargarBase() {
  E.carreras ??= await api.carreras();
  const p = E.carreras.periodos?.[0];
  if (E.periodo !== (p?.id ?? null)) E.ofertaTodas = null;
  E.periodo = p?.id ?? null;
  E.periodoNombre = p?.nombre ?? "";
  E.consultado = p?.consultado ?? "";
}
async function cargarPerfil({ actualizarMalla = false } = {}) {
  E.perfil = await api.perfil();
  // Solo decide si se muestra el enlace: cada ruta /admin la autoriza el backend.
  E.admin = await api.adminEstado().then((r) => r.admin, () => false);
  if (E.perfil.carrera && (actualizarMalla || !E.malla || E.malla.carrera !== E.perfil.carrera)) {
    E.malla = await api.malla(E.perfil.carrera);
    E.oferta = null;
  }
}
async function recargarElegibilidad() {
  E.progreso = await api.aprobadas();
  const nueva = await api.elegibilidad(E.periodo);
  // También cubre cambios de avance desde otra pestaña o una importación.
  if (E.generados && JSON.stringify(nueva) !== JSON.stringify(E.eleg)) E.generados = null;
  E.eleg = nueva;
}
async function cargarOferta() {
  if (!E.oferta) E.oferta = (await api.oferta(E.periodo, { career: E.perfil.carrera })).secciones;
}
const materiaEleg = (c) => E.eleg?.materias.find((m) => m.codigo === c);
const creditosDe = (c) => materiaEleg(c)?.creditos ?? 0;

// ------------------------------------------------------------------ navegación
const RUTAS = {
  "/compartido": () => leerEnlace(app),
  "/entrar": vistaEntrar, "/registro": vistaRegistro, "/onboarding": vistaOnboarding, "/panel": vistaPanel,
  "/malla": vistaMalla, "/clases": vistaClases, "/oferta": vistaOferta, "/generar": vistaGenerar,
  "/horarios": vistaHorarios, "/perfil": vistaPerfil,
  "/admin": () => vistaAdmin(app), "/reportar": () => vistaReportar(app, { perfil: E.perfil }),
  "/semestre": async () => {
    await recargarElegibilidad();
    return vistaSemestre(app, {periodo: E.periodo, eleg: E.eleg, visitante: enVisita(), api});
  },
  "/plan": async () => { await recargarElegibilidad(); return vistaPlan(app, { eleg: E.eleg, malla: E.malla, carreras: E.carreras.carreras, progreso: E.progreso, recargar: recargarElegibilidad, visitante: enVisita() }); },
  "/recuperar": () => vistaRecuperar(app, { alEntrar: entrarConSesion }),
  "/privacidad": () => vistaPrivacidad(app), "/terminos": () => vistaTerminos(app),
};
const PUBLICAS = new Set(["/entrar", "/registro", "/recuperar"]);
const LIBRES = new Set(["/privacidad", "/terminos", "/compartido"]); // con o sin sesión, sin exigir el onboarding
function entrarConSesion(sesion) {
  E.sesion = sesion;
  E.perfil = null;
  ir("/panel");
}
// Tras cerrar sesión desde el perfil (cambio de contraseña, sesión revocada o cuenta eliminada).
function sesionTerminada() {
  window.dispatchEvent(new Event("usfq:salir"));
  Object.assign(E, { sesion: null, perfil: null, admin: false, malla: null, eleg: null, progreso: null, oferta: null,
    seleccion: [], generados: null, ultimaValidacion: null });
  ir("/entrar");
}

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
  window.dispatchEvent(new Event("usfq:antes-vista"));
  const revision = ++revisionRuta;
  if (estadoCopia() && location.hash !== "#/registro") return ir("/registro");
  const ruta = location.hash.replace(/^#/, "") || "/panel";
  const vista = RUTAS[ruta.split("?")[0]] || vistaPanel;
  const vigente = () => revision === revisionRuta && (location.hash.replace(/^#/, "") || "/panel") === ruta;
  if (!E.sesion && ((ruta === "/registro" && app.querySelector("#f-reg")) ||
      (ruta === "/entrar" && app.querySelector("#f-entrar")) ||
      (ruta === "/recuperar" && app.querySelector("#f-recuperar")))) return;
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
    const rutaBase = ruta.split("?")[0];
    if (!E.sesion && !PUBLICAS.has(rutaBase) && !LIBRES.has(rutaBase)) return ir("/entrar");
    if (E.sesion && PUBLICAS.has(rutaBase) && !(enVisita() && ruta === "/registro")) return ir("/panel");
    if (E.sesion && !LIBRES.has(rutaBase)) {
      if (!E.perfil) await cargarPerfil();
      if (!vigente()) return;
      if (!E.perfil.onboarding_completo && ruta !== "/onboarding") return ir("/onboarding");
    }
    if (enVisita() && ["/reportar", "/admin"].includes(rutaBase)) return ir("/perfil");
    pintarCabecera(ruta);
    app.innerHTML = cargando();
    await vista();
    if (!vigente()) return;
    vistaPintada = ruta;
    if (matchMedia("(max-width: 720px) and (prefers-reduced-motion: no-preference)").matches) {
      app.querySelector("h1")?.animate([{opacity: .6, transform: "translateY(4px)"}, {opacity: 1, transform: "none"}],
        {duration: 160, easing: "ease-out"});
    }
    app.focus({ preventScroll: true });
    if (rutaBase === "/panel") conectarAgenda(app);
  } catch (e) {
    if (!vigente()) return;
    console.warn(e);
    if (e.estado === 401) return sesionTerminada();
    app.innerHTML = errorHtml(e, { reintentar: true });
    app.querySelector("[data-reintentar]")?.addEventListener("click", () => enrutar());
  }
}
window.addEventListener("hashchange", enrutar);

function pintarCabecera(ruta) {
  const aviso = document.querySelector("#aviso-visita");
  aviso.hidden = !enVisita();
  aviso.querySelector("#conservar-visita")?.remove();
  if (enVisita() && E.perfil?.onboarding_completo && ruta !== "/registro") {
    aviso.insertAdjacentHTML("beforeend",
      ` <a id="conservar-visita" href="#/registro" class="btn btn-sm btn-ghost"><span class="texto-amplio">Crear cuenta y conservar</span>
        <span class="solo-movil">${t("visita.crear")} ${icono("flecha")}</span></a>`);
  }
  const dentro = E.sesion && E.perfil?.onboarding_completo;
  const enlaces = [["/panel", t("nav.panel")], ["/malla", t("nav.malla")], ["/clases", t("nav.clases")],
    ["/oferta", t("nav.oferta")], ["/generar", t("nav.generar")], ["/horarios", t("nav.horarios")],
    ["/semestre", t("nav.semestre")], ["/plan", t("nav.plan")], ["/perfil", t("nav.perfil")], ...(E.admin ? [["/admin", t("nav.admin")]] : [])];
  if (dentro) pintarNavegacion(nav, enlaces, ruta);
  else nav.replaceChildren();
  chip.innerHTML = E.sesion
    ? `<span class="chip-nombre">${esc(E.sesion.nickname)}</span><button class="btn btn-sm btn-ghost" id="btn-salir" aria-label="${t("cab.salir")}" title="${t("cab.salir")}">${icono("salir")}<span class="texto-amplio">${t("cab.salir")}</span></button>`
    : "";
  chip.querySelector("#btn-salir")?.addEventListener("click", salir);
  const banda = document.getElementById("banda-modo");
  banda.hidden = modo() !== "desarrollo";
  // Gastón adapta su bienvenida y sugerencias (no recibe datos del perfil por aquí).
  window.dispatchEvent(new CustomEvent("usfq:sesion", { detail: { activa: Boolean(E.sesion) } }));
}

async function salir() {
  if (estadoCopia()) { toast("Termina la copia o vuelve a la visita antes de salir.", "error"); return; }
  await api.salir();
  window.dispatchEvent(new Event("usfq:salir"));
  Object.assign(E, { sesion: null, perfil: null, admin: false, malla: null, eleg: null, progreso: null, oferta: null,
    seleccion: [], generados: null, ultimaValidacion: null });
  toast(t("toast.cerrada"));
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
  const en = document.documentElement.lang === "en";
  app.innerHTML = `<div class="bienvenida">
    <section class="entrada"><p class="ciclo">${esc(E.periodoNombre || E.periodo || "USFQ Schedule")}</p>
      <h1>${en ? "Your semester," : "Tu semestre,"}<br><em>${en ? "your schedule." : "a tu ritmo."}</em></h1>
      <p>${en ? "Explore your curriculum, compare timetables and plan your next courses." : "Explora tu malla, compara horarios y decide qué materias tomar."}</p>
      <button type="button" class="btn btn-red" id="visitar">${en ? "Continue as a guest" : "Explorar sin cuenta"} <span aria-hidden="true">→</span></button>
      <p class="small">${en ? "Guest plans last until you leave or reload this tab." : "La visita se borra al salir o recargar la pestaña."}</p>
      <div class="semana-portada" aria-hidden="true">${(en ? ["M","T","W","T","F"] : ["L","M","X","J","V"]).map((d) => `<span>${d}</span>`).join("")}
      <i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
    </section><section class="auth card hero">
    <h2>${t("entrar.titulo")}</h2>
    <p class="muted">${t("entrar.aviso")}</p>
    <form id="f-entrar" class="form" novalidate>
      <label class="field">${t("campo.usuario")}${icono("/perfil")}<input name="usuario" autocomplete="username" required></label>
      <label class="field">${t("campo.clave")}${icono("clave")}<input name="password" type="password" autocomplete="current-password" required></label>
      <div class="form-error" role="alert"></div>
      <button class="btn btn-red" type="submit">${t("entrar.boton")}</button>
    </form>
    <p class="small"><a href="#/recuperar">${t("entrar.olvide")}</a></p>
    <p class="small">${t("entrar.sin_cuenta")} <a href="#/registro">${t("entrar.crear")}</a></p>
  </section></div>`;
  app.querySelector("#visitar").addEventListener("click", async () => entrarConSesion(await iniciarVisita()));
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
      toast(t("toast.hola", { n: E.sesion.nickname }));
      ir("/panel");
    } catch (e) {
      err.textContent = e.message;
      f.querySelector("button").disabled = false;
    }
  });
}

window.addEventListener("beforeunload", (ev) => {
  if (estadoCopia()) { ev.preventDefault(); ev.returnValue = true; }
});

function descargarVisita() {
  descargar("visita-privada.json", JSON.stringify(datosVisita(), null, 2), "application/json");
}

async function transferir(registro, omitir = false) {
  const promesa = conservarVisita(registro, omitir);
  vistaRegistro();
  try {
    const { sesion, copiados } = await promesa;
    window.dispatchEvent(new Event("usfq:salir"));
    Object.assign(E, { malla: null, progreso: null, eleg: null, seleccion: [], generados: null, ultimaValidacion: null });
    toast(`Cuenta creada. Progreso verificado y horarios guardados: ${copiados}.`);
    entrarConSesion(sesion);
  } catch (e) {
    vistaRegistro();
    const error = app.querySelector("#f-reg .form-error");
    if (error) error.textContent = e.message + " La visita sigue disponible. Si se interrumpió el registro, comprueba tu cuenta antes de repetirlo.";
  }
}

function vistaCopia({ usuario, activa, error, incompatibles }) {
  app.innerHTML = `<section class="auth card hero"><h1>Conservar mi visita</h1>
    ${activa ? cargando("Comprobando tu cuenta y guardando los datos…") : `
    <p>Se creó la cuenta <b>${esc(usuario)}</b>. La copia quedó incompleta. No recargues la pestaña.</p>
    <p role="alert" class="form-error">${esc(error)}</p>
    ${incompatibles.length ? `<h2>Horarios sin guardar</h2><ul>${incompatibles.map((h) =>
      `<li>${esc(h.nombre)} · NRC ${esc(h.nrcs.join(", "))}</li>`).join("")}</ul>` : ""}
    <p>Los datos ya copiados siguen en la cuenta. Puedes guardar una copia privada de la visita para consultar los pendientes.</p>
    <div class="row"><button id="reintentar-copia" class="btn btn-red">Reintentar copia</button>
      <button id="descargar-visita" class="btn btn-ghost">Descargar visita privada</button>
      ${incompatibles.length ? '<button class="btn btn-ghost" id="omitir-copia">Omitir horarios incompatibles</button>' : ""}
      <button id="volver-visita" class="btn btn-ghost">Volver a la visita</button></div>`}</section>`;
  app.querySelector("#reintentar-copia")?.addEventListener("click", () => transferir());
  app.querySelector("#descargar-visita")?.addEventListener("click", descargarVisita);
  app.querySelector("#omitir-copia")?.addEventListener("click", async () => {
    if (await confirmar("Los horarios de la lista no se conservarán. ¿Terminar la copia?", "Omitir y terminar")) {
      transferir(undefined, true);
    }
  });
  app.querySelector("#volver-visita")?.addEventListener("click", async () => {
    if (await confirmar("Se cancela el reintento. La cuenta nueva y sus datos ya copiados se conservan. La visita continuará solo en esta pestaña.")) {
      volverAVisita();
      ir("/panel");
    }
  });
}

function vistaRegistro() {
  const estado = estadoCopia();
  if (estado) return vistaCopia(estado);
  const visita = enVisita() && datosVisita();
  app.innerHTML = `<section class="auth card hero">
    <img class="hero-logo" src="assets/logo-usfq.png" alt="USFQ">
    <h1>${t("reg.titulo")}</h1>
    <p class="muted">${t("reg.aviso")}</p>
    <form id="f-reg" class="form" novalidate>
      <label class="field">${t("campo.usuario")}<input name="usuario" autocomplete="username" required pattern="[a-z0-9._-]{3,40}">
        <span class="small muted">${t("reg.usuario_ayuda")}</span></label>
      <label class="field">${t("campo.nickname")}<input name="nickname" required minlength="3" maxlength="20"></label>
      <label class="field">${t("campo.clave")}<input name="password" type="password" autocomplete="new-password" required minlength="10">
        <span class="small muted">${t("reg.clave_ayuda")}</span></label>
      <label class="field">${t("campo.clave2")}<input name="password2" type="password" autocomplete="new-password" required></label>
      <div class="form-error" role="alert"></div>
      <p class="small muted">${t("reg.acepta")}</p>
      ${visita ? `<p id="resumen-visita">${esc(visita.perfil.carrera)} · ${visita.aprobadas.length} aprobadas ·
        ${visita.horarios.length} horarios. Se copiarán tu nivel, exoneraciones, preferencias guardadas y horarios compatibles sin puntaje.
        ${visita.perfil_doble ? `Se copiará la segunda carrera ${esc(visita.perfil_doble.segunda_carrera)} y su avance adicional.` : ""}
        ${visita.semestres ? "También se copiarán tu agenda, notas, metas y asistencias privadas." : ""}</p>
        <label class="check"><input id="aceptar-copia" type="checkbox"> Quiero guardar estos datos en mi cuenta nueva</label>` : ""}
      <button class="btn btn-red" type="submit" ${visita ? "disabled" : ""}>${t("reg.boton")}</button>
    </form>
    ${visita ? `<div class="row"><a href="#/panel" id="volver-visita">Volver a la visita</a>
      <button class="btn btn-ghost btn-sm" id="descargar-visita">Descargar visita privada</button></div>`
      : `<p class="small">${t("reg.ya")} <a href="#/entrar">${t("reg.entrar")}</a></p>`}
  </section>`;
  const f = app.querySelector("#f-reg");
  const aceptar = f.querySelector("#aceptar-copia");
  aceptar?.addEventListener("change", () => { f.querySelector("button").disabled = !aceptar.checked; });
  app.querySelector("#descargar-visita")?.addEventListener("click", descargarVisita);
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(f);
    const err = f.querySelector(".form-error");
    err.textContent = "";
    if (d.get("password") !== d.get("password2")) { err.textContent = t("reg.no_coinciden"); return; }
    if (visita) {
      if (!aceptar.checked || !f.reportValidity()) return;
      return transferir({ usuario: d.get("usuario").trim().toLowerCase(), nickname: d.get("nickname").trim(),
        password: d.get("password") });
    }
    f.querySelector("button").disabled = true;
    try {
      E.sesion = await api.registrar(String(d.get("usuario")).trim().toLowerCase(), String(d.get("password")),
        String(d.get("nickname")).trim());
      E.perfil = null;
      toast(t("toast.creada"));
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
  const revision = revisionRuta;
  const [progreso, pareja] = await Promise.all([api.aprobadas(), api.segundaCarrera().catch(() => null)]);
  if (revision !== revisionRuta) return;
  E.progreso = progreso;
  pasoAprobadas(pareja?.segunda_carrera);
}

function pasoCarrera() {
  const carreras = E.carreras.carreras;
  const colegios = [...new Set(carreras.map(colegioDe))].sort((a, b) => a.localeCompare(b, "es"));
  app.innerHTML = `<section class="card hero">
    <p class="tag tag-red">Paso 1 de 2</p>
    <h1>¿Cuál es tu carrera?</h1>
    <p class="muted">Usaremos su malla para saber qué materias tienes disponibles. Busca entre las ${carreras.length} carreras de grado.</p>
    <div class="filtros" role="search" aria-label="Buscar carrera">
      <label class="field crece">Nombre o código
        <input type="search" id="buscar-carrera" placeholder="Ej.: Psicología, Medicina o 1CMP" autocomplete="off"></label>
      <label class="field">Colegio
        <select id="colegio"><option value="">Todos los colegios</option>${colegios.map((c) => `<option>${esc(c)}</option>`).join("")}</select></label>
    </div>
    <p class="small muted" id="conteo-carreras" role="status" aria-live="polite"></p>
    <div id="lista-carreras"></div></section>`;
  const input = app.querySelector("#buscar-carrera");
  const colegio = app.querySelector("#colegio");
  const lista = app.querySelector("#lista-carreras");
  const conteo = app.querySelector("#conteo-carreras");
  const pintarLista = () => {
    const q = input.value.trim();
    const hallados = carreras.filter((c) => (!colegio.value || colegioDe(c) === colegio.value) &&
      coincide(`${c.id} ${c.titulo} ${colegioDe(c)} ${c.modalidad || ""}`, q));
    conteo.textContent = hallados.length === carreras.length ? `${carreras.length} carreras`
      : `${hallados.length} de ${carreras.length} carreras`;
    if (!hallados.length) {
      lista.innerHTML = `<div class="estado-vacio"><strong>No hay carreras que coincidan${q ? ` con «${esc(q)}»` : ""}.</strong>
        <p class="muted">Prueba con otra palabra, con el código (por ejemplo 1CMP) o con otro colegio.</p>
        <button class="btn btn-sm btn-ghost" type="button" id="limpiar-carreras">Limpiar filtros</button></div>`;
      lista.querySelector("#limpiar-carreras").addEventListener("click", () => {
        input.value = "";
        colegio.value = "";
        pintarLista();
        input.focus();
      });
      return;
    }
    lista.innerHTML = agrupar(hallados, colegioDe).map(([col, cs]) => `
      <section class="grupo" aria-labelledby="g-${esc(cs[0].id)}"><h2 class="h-grupo" id="g-${esc(cs[0].id)}">${esc(col)}
        <span class="muted small">${cs.length}</span></h2>
      <div class="choice-grid">${cs.map((c) => `
        <button class="choice" type="button" data-carrera="${esc(c.id)}"><strong>${esc(c.titulo)}</strong>
        <span class="muted small">${esc(c.id)} · ${esc(modalidadCorta(c.modalidad))} · ${c.materias} materias</span>
        ${insigniaVerificacion(c.verificacion)}</button>`).join("")}</div></section>`).join("");
    lista.querySelectorAll("[data-carrera]").forEach((b) => b.addEventListener("click", () => elegirCarrera(b)));
  };
  input.addEventListener("input", pintarLista);
  colegio.addEventListener("change", pintarLista);
  pintarLista();
  iniciarPaso(app);
}

async function elegirCarrera(boton) {
  const opciones = app.querySelectorAll("[data-carrera], #buscar-carrera, #colegio");
  opciones.forEach(b => { b.disabled = true; });
  boton.setAttribute("aria-busy", "true");
  try {
    await api.guardarPerfil({ carrera: boton.dataset.carrera });
    await cargarPerfil();
    E.progreso = await api.aprobadas();
    if (boton.isConnected) pasoAprobadas();
  } catch (e) {
    opciones.forEach(b => { b.disabled = false; });
    boton.removeAttribute("aria-busy");
    toast(e.message, "error");
  }
}

/** Ficha de la malla: versión, procedencia y fuente oficial (onboarding y panel). */
function fichaMalla(m, version) {
  return `<div class="ficha-malla">
    <div><strong>${esc(m.carrera)} · ${esc(m.titulo)}</strong>
      <span class="small muted">${esc(modalidadCorta(m.modalidad))}${m.colegio ? " · " + esc(m.colegio) : ""}</span></div>
    <dl class="datos">
      <div><dt>Versión de la malla</dt><dd>${esc(versionMalla(version || m.version))}</dd></div>
      <div><dt>Procedencia</dt><dd>${insigniaVerificacion(m.verificacion) || "—"}</dd></div>
      ${m.fuente ? `<div><dt>Fuente oficial</dt><dd><a href="${esc(m.fuente)}" target="_blank" rel="noopener noreferrer">Malla digital de la USFQ</a></dd></div>` : ""}
    </dl>
    ${m.verificacion === "extraida_automaticamente" ? `<p class="small">Esta malla se extrajo automáticamente de la malla digital y no se revisó a mano.
      Si un requisito no coincide con lo que te indicó tu coordinación, confía en tu coordinación.</p>` : ""}
  </div>`;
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

function pasoAprobadas(segundaActiva) {
  const marcadas = new Set(E.progreso.aprobadas);
  app.innerHTML = `<section class="card hero">
    <p class="tag tag-red">Paso 2 de 2</p>
    <h1>¿Qué materias ya aprobaste?</h1>
    <p class="muted inicio-nota">Puedes continuar ahora y completar tus aprobadas en Malla.</p>
    <details class="inicio-ficha" ${matchMedia("(min-width: 721px)").matches ? "open" : ""}>
      <summary>${esc(E.malla.carrera)} · ${esc(E.malla.titulo)}</summary>
      ${fichaMalla(E.malla, E.perfil.version_malla)}
    </details>
    <form id="f-apr">
      <details id="inicio-doble">
        <summary>¿Estudias otra carrera?</summary>
        <label class="field">Buscar por nombre o código
          <input id="inicio-buscar" type="search" autocomplete="off" placeholder="Buscar otra carrera"></label>
        <label class="field">Segunda carrera
          <select id="inicio-segunda" name="segunda"></select></label>
        <p class="small muted" role="status"></p>
      </details>
      <label class="field inicio-nivel">Tu semestre en Banner (opcional)
        <select name="nivel"><option value="">No lo sé</option>${NIVELES.map((n) =>
          `<option ${E.perfil.nivel === n ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label>
      <details class="inicio-exonera" ${E.perfil.ingles_exonerado || E.perfil.exoneracion_posgrado || matchMedia("(min-width: 721px)").matches ? "open" : ""}>
        <summary>Exoneraciones de inglés y posgrado</summary>
        <label class="field">Inglés exonerado hasta el nivel
          <select name="ingles">${[0, 1, 2, 3, 4, 5, 6].map((n) =>
            `<option value="${n}" ${E.perfil.ingles_exonerado === n ? "selected" : ""}>${n === 0 ? "Ninguno" : "Nivel " + n}</option>`).join("")}</select></label>
        <label class="check"><input type="checkbox" name="posgrado" ${E.perfil.exoneracion_posgrado ? "checked" : ""}>
          Tengo exoneración de prerrequisito por posgrado</label>
      </details>
      <div class="filtros">
        <label class="field crece">Buscar en tu malla
          <input type="search" id="buscar-apr" placeholder="Código o nombre de la materia" autocomplete="off"></label>
      </div>
      <p class="small" id="resumen-apr" role="status" aria-live="polite"></p>
      <p class="estado-vacio" id="apr-vacio" hidden>Ninguna materia de tu malla coincide con la búsqueda.</p>
      ${semestres(E.malla.materias.filter((m) => !m.marcador)).map(([s, ms]) => `
        <fieldset class="sem"><legend>${esc(nombreSemestre(s))}</legend>
        <div class="sem-barra"><button type="button" class="btn btn-sm btn-ghost" data-sem-todo>Marcar todo el semestre</button></div>
        <div class="check-list">${ms.map((m) => `
          <label class="check"><input type="checkbox" name="apr" value="${esc(m.codigo)}" data-cr="${Number(m.creditos) || 0}" ${marcadas.has(m.codigo) ? "checked" : ""}>
          <span class="code">${esc(m.codigo)}</span><span>${esc(m.nombre)}</span><span class="cr">${m.creditos} cr.</span></label>`).join("")}
        </div></fieldset>`).join("")}
      <div class="form-error" role="alert"></div>
      <div class="row between sticky-bottom">
        <button class="btn btn-ghost" type="button" id="cambiar-carrera">Cambiar carrera</button>
        <button class="btn btn-red" type="submit">Guardar y continuar</button>
      </div>
    </form></section>`;
  const f = app.querySelector("#f-apr");
  const cambiar = f.querySelector("#cambiar-carrera");
  const guardar = f.querySelector("[type=submit]");
  cambiar.addEventListener("click", async () => {
    if (segundaActiva && !await confirmar("Cambiar la carrera principal desactiva la segunda. ¿Continuar?")) return;
    cambiar.disabled = guardar.disabled = true;
    try {
      await api.guardarPerfil({ carrera: null });
      if (!f.isConnected) return;
      E.perfil.carrera = null;
      pasoCarrera();
    } catch (error) {
      cambiar.disabled = guardar.disabled = false;
      toast(error.message, "error");
    }
  });
  iniciarPaso(app);
  elegirSegunda(f, E.malla, E.carreras.carreras, segundaActiva);
  const guardarSegunda = prepararGuardado(f, api, E.malla.carrera);
  const casillas = () => [...f.querySelectorAll("input[name=apr]")];
  const resumen = () => {
    const marc = casillas().filter((x) => x.checked);
    const cr = marc.reduce((t, x) => t + Number(x.dataset.cr || 0), 0);
    f.querySelector("#resumen-apr").textContent = `${marc.length} ${marc.length === 1 ? "materia marcada" : "materias marcadas"} · ${cr} créditos`;
    f.querySelectorAll("fieldset.sem").forEach((fs) => {
      const todas = [...fs.querySelectorAll("input[name=apr]")].every((x) => x.checked);
      fs.querySelector("[data-sem-todo]").textContent = todas ? "Desmarcar el semestre" : "Marcar todo el semestre";
    });
  };
  f.addEventListener("change", (ev) => { if (ev.target.name === "apr") resumen(); });
  f.querySelectorAll("[data-sem-todo]").forEach((b) => b.addEventListener("click", () => {
    const cs = [...b.closest("fieldset").querySelectorAll("input[name=apr]")];
    const marcar = !cs.every((x) => x.checked);
    cs.forEach((x) => { x.checked = marcar; });
    resumen();
  }));
  // La búsqueda solo oculta filas: las marcadas ocultas siguen en el formulario y se guardan.
  const buscar = f.querySelector("#buscar-apr");
  buscar.addEventListener("input", () => {
    const q = buscar.value.trim();
    let visibles = 0;
    f.querySelectorAll("fieldset.sem").forEach((fs) => {
      let enSem = 0;
      fs.querySelectorAll("label.check").forEach((l) => {
        l.hidden = !coincide(l.textContent, q);
        if (!l.hidden) enSem += 1;
      });
      fs.hidden = enSem === 0;
      fs.querySelector("[data-sem-todo]").hidden = Boolean(q);
      visibles += enSem;
    });
    f.querySelector("#apr-vacio").hidden = visibles > 0;
  });
  resumen();
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (guardar.disabled) return;
    const d = new FormData(f);
    const activos = [...f.querySelectorAll(":enabled")];
    activos.forEach(el => { el.disabled = true; });
    try {
      await guardarSegunda(d.get("segunda"));
      await api.guardarAprobadas(d.getAll("apr"), E.progreso.equivalencias || {});
      await api.guardarPerfil({ ingles_exonerado: Number(d.get("ingles")), nivel: d.get("nivel") || null,
        exoneracion_posgrado: d.get("posgrado") === "on", onboarding_completo: true });
      await cargarPerfil();
      toast(enVisita() ? "Progreso aplicado en esta pestaña" : "Progreso guardado");
      ir("/panel");
    } catch (e) {
      const error = f.querySelector(".form-error");
      error.textContent = e.message;
      error.scrollIntoView({block: "center"});
      activos.forEach(el => { el.disabled = false; });
    }
  });
}

// ------------------------------------------------------------------ panel
async function vistaPanel() {
  // Un cambio rápido de idioma y de sección puede dejar una petición del panel en curso.
  const revision = revisionRuta;
  await recargarElegibilidad();
  if (revision !== revisionRuta) return;
  const [{horarios, principal}, semestre, segunda] = await Promise.all([
    consultarHorarios(api), api.semestre(E.periodo).catch(() => null), avanceSegunda(E.eleg, E.periodo),
  ]);
  if (revision !== revisionRuta) return;
  const c = E.eleg.conteo;
  const resumen = (informe) => {
    const codigo = informe.carrera;
    const titulo = E.carreras.carreras.find(x => x.id === codigo)?.titulo || codigo;
    const {aprobados, total} = informe.creditos;
    const porcentaje = total ? Math.round(100 * aprobados / total) : 0;
    const creditos = `${aprobados} de ${total} créditos`;
    return `<a class="panel-malla" href="#/malla?carrera=${encodeURIComponent(codigo)}">
      <span class="panel-carrera">${esc(titulo)}</span>${icono("flecha")}
      <span class="panel-creditos"><b>${esc(codigo)}</b> · ${esc(creditos)}</span>
      <span class="panel-anillo" role="progressbar" aria-valuemin="0" aria-valuemax="100"
        aria-valuenow="${porcentaje}" aria-label="Avance de ${esc(codigo)}" aria-valuetext="${esc(creditos)}">
        <svg viewBox="0 0 52 52" aria-hidden="true" fill="none" stroke-width="4.5">
          <circle cx="26" cy="26" r="23" stroke="var(--line)"/>
          ${porcentaje > 0 ? `<circle cx="26" cy="26" r="23" stroke="currentColor" pathLength="100"
            transform="rotate(-90 26 26)" stroke-dasharray="${porcentaje} 100" stroke-linecap="round"/>` : ""}
        </svg>
        <strong>${porcentaje}%</strong>
      </span></a>`;
  };
  const simbolos = {
    "panel-herramientas": "/plan", "panel-periodo": "/clases", "panel-semestres": "avance",
    "panel-guardados": "/horarios", "panel-fechas": "/semestre",
  };
  const desplegar = (id, nombre) => `<button type="button" class="solo-movil panel-desplegar"
    aria-controls="${id}" aria-expanded="false">${icono(simbolos[id])}<span>${esc(nombre)}</span></button>`;
  const conNrc = E.eleg.materias.filter((m) => m.estado === "habilitada" && !m.marcador && m.secciones_en_periodo > 0)
    .sort((a, b) => orden(a.semestre) - orden(b.semestre));
  const avance = semestres(E.eleg.materias).map(([s, ms]) => [s,
    ms.filter((m) => m.estado === "aprobada" || m.estado === "exonerada").reduce((t, m) => t + (m.creditos || 0), 0),
    ms.reduce((t, m) => t + (m.creditos || 0), 0)]);
  app.innerHTML = `
    ${panelHoy({nombre:E.perfil.nickname, semestre, horarios, periodo:E.periodo})}
    <section class="card hero panel-v3">
      <h2 class="hoy-avance">Tu avance</h2>
      <div class="panel-mallas">${resumen(E.eleg)}${segunda ? resumen(segunda) : ""}</div>
      ${segunda === null ? '<p class="small muted" role="status">No pudimos consultar tu segunda carrera. <a href="#/malla">Reintentar en Malla</a></p>' : ""}
      <div class="panel-acciones">
        <a class="btn btn-red" href="#/generar">${hayBorrador() ? "Continuar borrador" :
          '<span class="texto-amplio">Generar mis mejores horarios</span><span class="solo-movil">Generar horario</span>'}${icono("flecha")}</a>
        ${desplegar("panel-herramientas", "Herramientas de carrera")}
        <div id="panel-herramientas" class="panel-contenido">
          <p class="small muted">${esc([E.eleg.carrera, versionMalla(E.perfil.version_malla), E.periodoNombre].filter(Boolean).join(" · "))}</p>
          <div class="stats">
            <a class="stat" href="#/malla?f=aprobada"><b>${c.aprobada}</b>Aprobadas</a>
            <a class="stat stat-red" href="#/clases"><b>${c.habilitada}</b>Disponibles</a>
            <a class="stat" href="#/malla?f=bloqueada"><b>${c.bloqueada}</b>Bloqueadas</a>
          </div>
          <div class="row">
            <a class="btn btn-ghost" href="#/clases">${icono("editar")}<span class="texto-amplio">Armar horario a mano</span><span class="solo-movil">Armar a mano</span></a>
            <a class="btn btn-ghost" href="#/plan">${icono("/plan")}<span class="texto-amplio">Ver mi plan de carrera</span><span class="solo-movil">Mi plan</span></a>
          </div>
          <nav class="atajos" aria-label="Herramientas académicas"><a href="#/plan?ver=auditoria"><span class="texto-amplio">Requisitos de graduación</span><span class="solo-movil">Graduación</span></a>
            <a href="#/plan?ver=gpa">Simular GPA</a><a href="#/plan?ver=carreras">Comparar carreras</a></nav>
        </div>
      </div>
    </section>
    <div class="panel-grid">
      ${desplegar("panel-periodo", "Materias con NRC" + (segunda ? " · " + E.eleg.carrera : ""))}
      <section class="card panel-contenido" id="panel-periodo" aria-labelledby="t-periodo"><h2 id="t-periodo">${esc(E.periodoNombre || "Este período")}</h2>
        ${conNrc.length ? `<p class="small muted">${conNrc.length} de tus materias disponibles tienen NRC en este período. Las primeras según tu malla:</p>
          <ul class="materias-periodo">${conNrc.slice(0, 5).map((m) => `<li><span><b>${esc(m.codigo)}</b> ${esc(m.nombre)}</span>
            <span class="small muted">${esc(nombreSemestre(m.semestre))} · ${m.creditos} créditos · ${m.secciones_en_periodo} NRC</span></li>`).join("")}</ul>
          <div class="row"><a class="btn btn-sm btn-ghost" href="#/clases">Ver sus NRC</a><a class="btn btn-sm btn-ghost" href="#/oferta">Buscar en toda la oferta</a></div>`
          : `<div class="estado-vacio"><strong>Ninguna de tus materias disponibles tiene NRC en este período.</strong>
            <p class="muted">Revisa tus materias aprobadas o consulta la oferta completa.</p><a class="btn btn-sm btn-ghost" href="#/oferta">Ver la oferta</a></div>`}
      </section>
      ${desplegar("panel-semestres", "Avance por semestre" + (segunda ? " · " + E.eleg.carrera : ""))}
      <section class="card panel-contenido" id="panel-semestres" aria-labelledby="t-avance"><h2 id="t-avance">Avance por semestre${segunda ? " · " + esc(E.eleg.carrera) : ""}</h2>
        <ul class="avance">${avance.map(([s, hecho, total]) => {
          const p = total ? Math.round((hecho / total) * 100) : 0;
          return `<li><span>${esc(nombreSemestre(s))}</span>
            <span class="barra" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${p}"
              aria-label="${esc(nombreSemestre(s))}: ${hecho} de ${total} créditos"><span style="width:${p}%"></span></span>
            <span class="small muted">${hecho}/${total}</span></li>`;
        }).join("")}</ul>
      </section>
      ${desplegar("panel-guardados", "Horarios guardados (" + horarios.length + ")")}
      <section class="card panel-contenido" id="panel-guardados"><div class="row between"><h2>Horarios guardados</h2><a href="#/horarios" class="small">Ver todos</a></div>
      ${horarios.length ? `<ul class="lista">${horarios.slice(0, 3).map((h) => `<li><a href="#/horarios?id=${esc(h.id)}">${esc(h.nombre)}</a>
        <span class="muted small">${h.simulacion ? "Simulación · " : ""}${esc(h.periodo)} · ${h.nrcs.length} NRC${h.historico ? " · Histórico" : ""} · ${h.origen}</span></li>`).join("")}</ul>
        <div id="ultimo-horario"></div>`
        : `<div class="estado-vacio"><strong>Todavía no guardaste horarios.</strong>
          <p class="muted">Genera los mejores para tu progreso o ármalo a mano; luego guárdalo para verlo aquí.</p></div>`}
      </section>
    </div>
    ${agenda(E.periodo)}
    ${E.malla?.verificacion === "extraida_automaticamente" ? `<div class="notice neutral small">Tu malla se extrajo automáticamente de la
      <a href="${esc(E.malla.fuente || "#")}" target="_blank" rel="noopener noreferrer">malla digital de la USFQ</a> y no se revisó a mano:
      confirma los requisitos con tu coordinación.</div>` : ""}
    ${E.eleg.avisos.length ? `<div class="notice"><strong>Revisa tu progreso</strong><ul>${E.eleg.avisos.map((a) =>
      `<li>${esc(a.codigo)}: ${esc(a.mensaje)}</li>`).join("")}</ul></div>` : ""}
    <details class="card small"><summary>Reglas que no se pueden verificar</summary>
      <ul>${E.eleg.reglas_desconocidas.map((r) => `<li>${esc(r)}</li>`).join("")}</ul></details>`;
  // Una sola acción de generación. Antes de tener horario va al inicio de la tarjeta.
  const inicio = app.querySelector(".hoy-inicio + .panel-v3");
  if (inicio) inicio.prepend(inicio.querySelector(".panel-acciones .btn-red"));
  // Con la agenda vacía se conserva el acceso, sin desplazar la acción principal.
  if (semestre && !semestre.eventos.length) {
    app.querySelector(".hoy-panel").classList.add("panel-sin-eventos");
    app.querySelector(".hoy-cabecera").insertAdjacentHTML("beforeend",
      `<a class="solo-movil panel-agenda" href="#/semestre">${icono("/semestre")} Agenda</a>`);
  }
  const fechas = app.querySelector(".agenda ul");
  if (fechas) {
    fechas.id = "panel-fechas";
    fechas.classList.add("panel-contenido");
    fechas.insertAdjacentHTML("beforebegin", desplegar("panel-fechas", "Ver fechas del período"));
  }
  for (const boton of app.querySelectorAll(".panel-desplegar")) {
    boton.onclick = () => boton.setAttribute("aria-expanded", String(boton.getAttribute("aria-expanded") !== "true"));
  }
  // La vista compacta y la próxima clase usan siempre la misma propuesta.
  const caja = app.querySelector("#ultimo-horario");
  conectarHoy(app, semestre);
  const proxima = app.querySelector("#proxima-clase");
  if (proxima) await montarProximaClase(proxima, {horarios, periodo:E.periodo, api, principal,
    alMostrar(h) {
      if (!h) return caja.replaceChildren();
      caja.innerHTML = `<h3 class="small muted">Horario seleccionado · ${esc(h.nombre)}</h3>
        ${calendario(bloquesDeSecciones(h.detalle.secciones), { compacto: true })}`;
      accionesHorario(caja, h, E.periodo);
    },
  });
}

async function avanceSegunda(principal, periodo) {
  try {
    const perfil = await api.segundaCarrera();
    if (perfil.carrera !== principal.carrera) return null;
    if (!perfil.segunda_carrera) return;
    const doble = await api.elegibilidadDoble(periodo, perfil.segunda_carrera, perfil.aprobadas_segunda);
    const avance = doble.progreso_segunda;
    if (!mismoContexto(perfil, doble) || doble.carrera !== principal.carrera || doble.version !== principal.version ||
        avance?.carrera !== perfil.segunda_carrera || avance.version !== doble.version_segunda) return null;
    return avance;
  } catch (error) {
    if (error.estado === 401 || error.estado === 403) throw error;
    return null;
  }
}

// ------------------------------------------------------------------ malla
async function sincronizarMalla() {
  const coincide = () => E.malla && E.perfil.carrera === E.malla.carrera &&
    E.malla.carrera === E.eleg.carrera && E.malla.version === E.eleg.version;
  await recargarElegibilidad();
  if (coincide()) return;

  // Otra pestaña pudo cambiar la carrera o pudo publicarse una versión nueva.
  // Reintentar una vez con perfil y malla frescos, nunca mezclar dos conjuntos de requisitos.
  const carreraAnterior = E.malla?.carrera;
  await cargarPerfil({ actualizarMalla: true });
  if (carreraAnterior !== E.perfil.carrera) {
    Object.assign(E, { seleccion: [], generados: null, ultimaValidacion: null });
  }
  await recargarElegibilidad();
  if (!coincide()) throw new Error("La malla cambió. Vuelve a cargarla para revisar tu avance.");
}

async function vistaMalla() {
  const revision = revisionRuta;
  await sincronizarMalla();
  if (revision !== revisionRuta) return;
  let mallas = await cargarMallas(api, E);
  if (revision !== revisionRuta) return;
  const params = new URLSearchParams(location.hash.split("?")[1]);
  const memoria = memoriaMalla(E, mallas);
  const solicitada = params.get("carrera") || (!params.has("f") && memoria.actual);
  let carrera = mallas.segunda && solicitada === mallas.segunda.malla.carrera
    ? mallas.segunda.malla.carrera : mallas.principal.malla.carrera;
  const grupo = () => carrera === mallas.segunda?.malla.carrera ? mallas.segunda : mallas.principal;
  const claveMalla = () => JSON.stringify([carrera, grupo().malla.version]);
  const recordar = () => {
    if (!movilMalla.matches || !app.querySelector("#buscar-malla")) return;
    vista.y = window.scrollY;
    memoria.actual = carrera;
    memoria.porCarrera.set(claveMalla(), vista);
  };
  window.addEventListener("usfq:antes-vista", recordar, {once:true});
  const recuperar = () => memoria.porCarrera.get(claveMalla())
    || estadoInicial(semestres(grupo().eleg.materias), E.perfil.nivel);
  let vista = recuperar(), guardando = false;
  if (params.has("f")) {
    vista = estadoInicial(semestres(grupo().eleg.materias), E.perfil.nivel);
    vista.filtro = params.get("f") || "todas";
  }
  const restaurar = () => {
    pintar(vista.filtro);
    if (movilMalla.matches) window.scrollTo({top:vista.y, behavior:"instant"});
  };
  const cambiarCarrera = (id, materia = null) => {
    if (id === carrera || guardando) return;
    recordar();
    carrera = id;
    const anterior = vista.modo;
    vista = recuperar();
    if (!memoria.porCarrera.has(claveMalla())) vista.modo = anterior;
    if (materia) {
      const curso = grupo().eleg.materias.find(m => m.codigo === materia);
      Object.assign(vista, {consulta:"", filtro:"todas", modo:"semestres", ocultar:false});
      if (curso) vista.semestres.add(String(curso.semestre));
    }
    history.replaceState(history.state, "", "#/malla?carrera=" + encodeURIComponent(id));
    restaurar();
    if (materia) {
      const boton = app.querySelector(`[data-c="${CSS.escape(materia)}"]`);
      boton?.scrollIntoView({block:"nearest"});
      boton?.click();
    } else app.querySelector("[data-malla-carrera][aria-pressed=true]").focus({preventScroll:true});
  };

  // Deshacer invierte solo el código que cambió, nunca repone una copia antigua del avance.
  const alternar = (codigo, deshacer = false) => {
    const {aprobadas, equivalencias} = contextoMateria(mallas, carrera, codigo);
    if (aprobadas.has(codigo)) aprobadas.delete(codigo);
    else aprobadas.add(codigo);
    return guardar(codigo, [...aprobadas], equivalencias, deshacer);
  };
  const guardar = async (codigo, lista, equivalencias, deshacer = false) => {
    if (guardando || revision !== revisionRuta) return;
    const destino = carrera;
    const directa = movilMalla.matches && !Object.hasOwn(equivalencias, codigo) &&
      !Object.hasOwn(grupo().progreso.equivalencias || {}, codigo);
    app.querySelector(".mm-aviso")?.remove();
    app.querySelector("#malla-semestres")?.setAttribute("aria-busy", "true");
    guardando = true;
    try {
      if (destino === mallas.segunda?.malla.carrera) {
        await api.guardarSegunda({carrera:mallas.perfil.carrera, segunda_carrera:destino,
          revision:mallas.perfil.revision, aprobadas_segunda:lista});
        E.generados = null;
      } else if (directa) {
        const [actual, perfil] = await Promise.all([api.aprobadas(), api.perfil()]);
        if (revision !== revisionRuta) return;
        if (perfil.carrera !== destino) throw new Error("Tu carrera cambió. Vuelve a cargar la malla.");
        if (Object.hasOwn(actual.equivalencias, codigo)) throw new Error("Revisa la equivalencia registrada.");
        const nuevas = new Set(actual.aprobadas);
        if (lista.includes(codigo)) nuevas.add(codigo);
        else nuevas.delete(codigo);
        await api.guardarAprobadas([...nuevas], actual.equivalencias);
      } else {
        await api.guardarAprobadas(lista, equivalencias);
      }
      if (revision !== revisionRuta) return;
      await sincronizarMalla();
      if (revision !== revisionRuta) return;
      mallas = await cargarMallas(api, E);
      if (revision !== revisionRuta) return;
      if (carrera !== mallas.segunda?.malla.carrera) carrera = mallas.principal.malla.carrera;
      if (carrera !== destino) vista = recuperar();
      const y = window.scrollY;
      pintar(vista.filtro, carrera === destino ? codigo : null);
      if (movilMalla.matches) window.scrollTo({top:y, behavior:"instant"});
      if (directa && !deshacer && destino === carrera) {
        avisoAprobacion(app, codigo, lista.includes(codigo), () => alternar(codigo, true));
      } else toast(deshacer ? "Cambio deshecho" : "Progreso actualizado y elegibilidad recalculada");
    } catch (e) {
      if (revision !== revisionRuta) return;
      app.innerHTML = errorHtml(e, { reintentar: true });
      app.querySelector("[data-reintentar]")?.addEventListener("click", () => enrutar());
    } finally {
      guardando = false;
    }
  };

  const pintar = (f, enfocar = null) => {
    vista.filtro = f;
    if (f === "aprobada") vista.ocultar = false;
    const secundaria = carrera === mallas.segunda?.malla.carrera;
    const {malla, eleg} = secundaria ? mallas.segunda : mallas.principal;
    const ms = eleg.materias.filter(m => (f === "todas" || m.estado === f) &&
      (!vista.ocultar || m.estado !== "aprobada"));
    const estados = [["todas", "Todas"], ["aprobada", "Aprobadas"], ["habilitada", "Disponibles"],
      ["bloqueada", "Bloqueadas"]];
    const total = k => k === "todas" ? eleg.materias.length : eleg.conteo[k];
    app.innerHTML = `
      <section class="card md-cabecera">${selectorMallas(mallas, carrera)}
        <div class="row between"><div>
        <p class="muted small">${vista.modo === "mapa" ? "Explora las conexiones entre semestres." :
          vista.modo === "arbol" ? "Elige una materia y despliega sus requisitos." : "Toca una materia para revisar tu avance."}</p>
        ${selectorVista(vista.modo)}</div>
        <div class="chips" role="group" aria-label="Filtrar por estado">${estados.map(([k, t]) => `<button type="button" class="chip ${f === k ? "on" : ""}" data-f="${k}"
          aria-pressed="${f === k}">${t} <span>${total(k)}</span></button>`).join("")}</div></div>
        <div class="filtros"><label class="field crece"><span class="texto-amplio">Buscar en la malla</span>
          <input type="search" id="buscar-malla" aria-label="Buscar en la malla" placeholder="${mallas.segunda || movilMalla.matches ? "Buscar" : "Buscar por código o nombre"}"
            value="${esc(vista.consulta)}" autocomplete="off"></label>
          <label class="mm-ocultar"><input type="checkbox" id="ocultar-aprobadas" ${vista.ocultar ? "checked" : ""}>
            Ocultar aprobadas</label>
        </div>
        <p class="small muted" id="conteo-malla" role="status" aria-live="polite"></p>
        <div class="leyenda small"><span class="lg aprobada"></span>Aprobada <span class="lg habilitada"></span>Disponible
          <span class="lg bloqueada"></span>Bloqueada</div>
      </section>
      <section id="arbol-malla" aria-label="Árbol de prerrequisitos" ${vista.modo === "arbol" ? "" : "hidden"}></section>
      <section id="mapa-malla" aria-label="Mapa de materias y conexiones" ${vista.modo === "mapa" ? "" : "hidden"}></section>
      ${coberturaMalla(malla, eleg, E.periodo, secundaria)}
      <div class="malla" id="malla-semestres" ${vista.modo !== "semestres" ? "hidden" : ""}>${semestres(ms).map(([s, lista], i) =>
        grupoSemestre(s, nombreSemestre(s), lista, i, m => `<div class="mm-fila">
          <button class="tile ${m.estado} ${m.marcador ? "marcador" : ""}" data-c="${esc(m.codigo)}" aria-expanded="false" aria-controls="detalle">
          <span class="code">${esc(m.codigo)}</span><span class="nom">${esc(m.nombre)}</span>
          <span class="est">${etiquetaMateria(m)}</span></button>
          ${aprobacionRapida(contextoMateria(mallas, carrera, m.codigo))}</div>`)).join("") || vacio("No hay materias con este filtro.")}</div>
      <p class="estado-vacio" id="malla-vacia" hidden>Ninguna materia coincide con la búsqueda.</p>
      <div id="detalle"></div>`;
    const abrirSemestres = conectarSemestres(app, vista);
    app.querySelectorAll("[data-aprobacion]").forEach(b => {
      b.onclick = () => alternar(b.dataset.aprobacion);
    });
    app.querySelector("#ocultar-aprobadas").onchange = e => {
      vista.ocultar = e.target.checked;
      pintar(f === "aprobada" ? "todas" : f);
      app.querySelector("#ocultar-aprobadas").focus({preventScroll:true});
    };
    app.querySelectorAll("[data-f]").forEach((b) => b.addEventListener("click", () => {
      pintar(b.dataset.f);
      app.querySelector("[data-f][aria-pressed=true]").focus({preventScroll: true});
    }));
    app.querySelectorAll("[data-malla-carrera]").forEach(b => {
      b.onclick = () => cambiarCarrera(b.dataset.mallaCarrera);
    });
    app.querySelector("[data-reintentar-mallas]")?.addEventListener("click", () => enrutar());
    const abrirDetalle = (codigo, boton) => detalleMateria(codigo, contextoMateria(mallas, carrera, codigo),
      boton, guardar, () => cambiarCarrera(mallas.principal.malla.carrera, codigo));
    app.querySelectorAll("[data-c]").forEach(b => {
      b.onclick = () => {
        if (b.getAttribute("aria-expanded") === "true") app.querySelector("#detalle [data-cerrar]")?.click();
        else abrirDetalle(b.dataset.c, b);
      };
    });
    instalarCohortes(app);
    const buscar = app.querySelector("#buscar-malla");
    for (const modo of ["semestres", "arbol", "mapa"]) {
      const id = "vista-" + modo;
      app.querySelector("#" + id).onclick = () => {
        if (vista.modo === modo) return;
        vista.modo = modo;
        pintar(f);
        app.querySelector("#" + id).focus({preventScroll: true});
      };
    }
    const arbol = app.querySelector("#arbol-malla");
    const detalle = app.querySelector("#detalle");
    let actualizar;
    if (vista.modo === "mapa") {
      const mapa = app.querySelector("#mapa-malla");
      mapa.before(app.querySelector("#malla-vacia"));
      mapa.after(detalle);
      actualizar = montarMapa(mapa, malla, eleg, vista, abrirDetalle);
    } else if (vista.modo === "arbol") {
      arbol.after(app.querySelector("#malla-vacia"), detalle);
      actualizar = montarArbol(arbol, malla, eleg, vista, abrirDetalle, codigo => {
        vista.raiz = codigo;
        vista.abiertas.clear();
        vista.consulta = "";
        pintar("todas");
        app.querySelector("#arbol-raiz").focus();
      });
    }
    const filtrar = () => {
      vista.consulta = buscar.value.trim();
      abrirSemestres();
      const visibles = [];
      app.querySelectorAll(".semcol").forEach((col) => {
        let n = 0;
        col.querySelectorAll("[data-c]").forEach((t) => {
          t.parentElement.hidden = !coincide(t.textContent, vista.consulta);
          if (!t.parentElement.hidden) { n += 1; visibles.push(t.dataset.c); }
        });
        col.hidden = n === 0;
      });
      app.querySelector("#conteo-malla").textContent = vista.consulta ? `${visibles.length} materias coinciden` : "";
      app.querySelector("#malla-vacia").hidden = visibles.length > 0 || (!actualizar && !ms.length);
      detalle.replaceChildren();
      app.querySelector('.tile[aria-expanded="true"]')?.setAttribute("aria-expanded", "false");
      actualizar?.(visibles);
    };
    buscar.addEventListener("input", filtrar);
    filtrar();
    if (enfocar) {
      const atributo = vista.modo === "mapa" ? "data-nodo-mapa" : vista.modo === "arbol" ? "data-detalle-arbol" : "data-c";
      const boton = app.querySelector(`[${atributo}="${CSS.escape(enfocar)}"]`);
      const visible = boton?.getClientRects().length;
      const destino = visible ? boton : (movilMalla.matches ? app.querySelector(".md-cabecera h1") : buscar);
      if (destino.tagName === "H1") destino.tabIndex = -1;
      destino.focus({preventScroll:movilMalla.matches});
    }
  };
  restaurar();
}

function detalleMateria(codigo, contexto, origen, registrar, verPrincipal) {
  if (!contexto) return toast("La materia ya no está en tu malla. Actualiza la página para revisar tu carrera.");
  const {materia:m, aprobadas, equivalencias:eq, compartida, secundaria, aviso} = contexto;
  const guardar = (lista, equivalencias) => registrar(codigo, lista, equivalencias);
  const box = app.querySelector("#detalle");
  box.innerHTML = `<div class="drawer card" role="region" aria-labelledby="det-t">
    <div class="row between"><h2 id="det-t" tabindex="-1">${esc(m.codigo)} · ${esc(m.nombre)}</h2><button class="btn btn-sm btn-ghost" data-cerrar>Cerrar</button></div>
    <p><span class="tag ${m.estado === "bloqueada" ? "tag-red" : m.estado === "habilitada" ? "tag-black" : ""}">${etiquetaMateria(m)}</span>
      ${m.creditos} créditos · ${esc(nombreSemestre(m.semestre))}${m.secciones_en_periodo ? ` · ${m.secciones_en_periodo} NRC en ${esc(E.periodoNombre)}` : ""}</p>
    ${m.secciones_en_periodo === 0 && !m.marcador ? `<p class="small muted">${SIN_SECCIONES}.</p>` : ""}
    <p><strong>Requisito:</strong> ${m.requisito ? esc(m.requisito) : ["no_interpretable","no_consultado"].includes(m.estado_requisito) ? "Por confirmar con coordinación" : "ninguno"}</p>
    ${m.motivo ? `<div class="notice"><strong>Motivo:</strong> ${esc(m.motivo)}.</div>` : ""}
    ${m.requisitos_externos ? `<p class="small muted">Requisitos externos a la malla: ${esc(m.requisitos_externos.join(", "))}.</p>` : ""}
    ${m.equivalencia ? `<p class="small">Equivalencia declarada: ${esc(m.equivalencia)}</p>` : ""}
    ${m.marcador ? `<p class="small muted">Casilla genérica de la malla (electiva u optativa): elige la materia concreta al inscribirte.</p>` : compartida ? `
    <p class="small">${aviso ? esc(aviso) : "Esta materia se registra en tu carrera principal. Confirma su reconocimiento con coordinación."}</p>
    <button type="button" class="btn btn-ghost" data-ver-principal>Ver en la malla principal</button>` : `
    <div class="row">
      ${aprobadas.has(codigo) ? `<button class="btn btn-ghost" data-quitar>Quitar de aprobadas</button>`
        : `<button class="btn" data-aprobar>Marcar como aprobada</button>`}
      ${secundaria || enVisita() ? "" : eq[codigo] ? `<button class="btn btn-ghost" data-quitar-eq>Quitar equivalencia</button>` : `
      <form class="row" data-eq><input class="search" name="eq" aria-label="Equivalencia" placeholder="Materia equivalente" required>
      <button class="btn btn-ghost">Registrar equivalencia</button></form>`}
    </div>`}</div>`;
  if (origen?.matches(".tile")) {
    app.querySelector('.tile[aria-expanded="true"]')?.setAttribute("aria-expanded", "false");
    origen.setAttribute("aria-expanded", "true");
  }
  box.querySelector("[data-ver-principal]")?.addEventListener("click", verPrincipal);
  const cerrar = () => {
    box.querySelector("dialog")?.close();
    box.replaceChildren();
    if (origen?.matches(".tile")) origen.setAttribute("aria-expanded", "false");
    origen?.focus({preventScroll:movilMalla.matches});
  };
  box.querySelector("[data-cerrar]").addEventListener("click", cerrar);
  box.querySelector("[data-aprobar]")?.addEventListener("click", () => guardar([...aprobadas, codigo], eq));
  box.querySelector("[data-quitar]")?.addEventListener("click", () => guardar([...aprobadas].filter((c) => c !== codigo), eq));
  box.querySelector("[data-quitar-eq]")?.addEventListener("click", () => {
    const n = { ...eq }; delete n[codigo]; guardar([...aprobadas], n);
  });
  box.querySelector("[data-eq]")?.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guardar([...aprobadas].filter((c) => c !== codigo), { ...eq, [codigo]: new FormData(ev.target).get("eq") });
  });
  mostrarFicha(box, cerrar);
}

// ------------------------------------------------------------------ clases y constructor manual
// No reconstruir las vistas al girar el teléfono: conserva la selección y los ajustes.
const movilHorarios = window.matchMedia("(max-width: 720px)");
function prepararAtajos() {
  // La lista accesible ya contiene las mismas clases ordenadas por día y hora.
  if (movilHorarios.matches) {
    for (const cal of app.querySelectorAll(":is(#panel-sel,#resultados,#det) .cal:not(:has(.h-agenda))")) {
      const boton = document.createElement("button");
      boton.type = "button";
      boton.className = "btn btn-ghost no-print h-agenda";
      boton.dataset.movilHorarios = "";
      boton.textContent = "Ver por día";
      boton.addEventListener("click", () => {
        const agenda = cal.classList.toggle("h-por-dia");
        boton.textContent = agenda ? "Ver semana" : "Ver por día";
        cal.scrollLeft = 0;
      });
      cal.addEventListener("keydown", e => {
        if (!movilHorarios.matches || e.target !== cal || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        const dia = cal.querySelector(".week .col")?.offsetWidth;
        if (!dia || cal.scrollWidth <= cal.clientWidth) return;
        e.preventDefault();
        cal.scrollLeft += e.key === "ArrowRight" ? dia : -dia;
      });
      cal.querySelector("figcaption").append(boton);
    }
  }
  for (const elemento of app.querySelectorAll("[data-movil-horarios]")) elemento.hidden = !movilHorarios.matches;
}
movilHorarios.addEventListener("change", prepararAtajos);
movilHorarios.addEventListener("change", e => {
  for (const item of app.querySelectorAll(".perfil-seccion")) {
    // Al rotar el teléfono, conserva cualquier formulario que se esté editando.
    if (!item.matches(":focus-within") && !item.dataset.editado) item.open = !e.matches;
  }
});
app.addEventListener("click", e => {
  const boton = e.target.closest("[data-salto-horario]");
  if (!boton) return;
  const destino = document.getElementById(boton.dataset.saltoHorario);
  destino?.focus({ preventScroll: true });
  destino?.scrollIntoView({ block: "center" });
});

async function vistaClases() {
  const ruta = revisionRuta;
  let revisionSeleccion = 0;
  await recargarElegibilidad();
  await cargarOferta();
  let verBloqueadas = false;
  let texto = "";
  let profesor = "";
  const nrcsSel = () => E.seleccion.flatMap((s) => s.nrcs);

  const pintar = () => {
    if (ruta !== revisionRuta) return;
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
        <div class="atajos-horario" data-movil-horarios hidden>
          <button type="button" class="btn btn-ghost" data-salto-horario="buscar">Buscar</button>
          <button type="button" class="btn btn-red" id="ir-seleccion" data-salto-horario="titulo-seleccion">
            Ver selección · ${E.seleccion.length}</button>
        </div>
        ${materias.map((m) => cursoHtml(m, porCodigo.get(m.codigo) || [])).join("") || vacio("No hay materias con estos filtros.")}
      </section>
      <aside class="sticky" id="panel-sel">${seleccionHtml()}</aside></div>`;
    prepararAtajos();
    const b = app.querySelector("#buscar");
    b.addEventListener("input", () => { texto = b.value.toLowerCase(); pintarConFoco("#buscar"); });
    const bp = app.querySelector("#buscar-prof");
    bp.addEventListener("input", () => { profesor = bp.value.toLowerCase(); pintarConFoco("#buscar-prof"); });
    app.querySelector("#ver-bloq").addEventListener("change", (e) => { verBloqueadas = e.target.checked; pintar(); });
    app.querySelectorAll("[data-elegir]").forEach((x) => x.addEventListener("click", () => elegir(x.dataset.elegir)));
    app.querySelectorAll(".course [data-quitar]").forEach((x) => x.addEventListener("click", () => quitar(x.dataset.quitar)));
    enlazarSeleccion();
    if (E.seleccion.length) {
      accionesHorario(app.querySelector("#panel-sel .card"), {
        nombre: "Tu selección", periodo: E.periodo, nrcs: E.seleccion.flatMap(s => s.nrcs),
        detalle: E.ultimaValidacion || { valido: false, secciones: E.seleccion.flatMap(s => s.secciones || []) },
      }, E.periodo);
    }
    // Solo acepta una fila activa de esta vista. Se ignora el contenido del portapapeles de arrastre.
    const destino = app.querySelector("#panel-sel");
    let activo = null;
    const limpiar = () => {
      activo = null;
      destino.classList.remove("soltar");
    };
    for (const boton of app.querySelectorAll("[data-elegir]")) {
      const fila = boton.closest("tr");
      fila.draggable = true;
      fila.addEventListener("dragstart", (e) => {
        activo = boton;
        e.dataTransfer.effectAllowed = "copy";
        e.dataTransfer.setData("application/x-usfq-seccion", "local");
        destino.classList.add("soltar");
      });
      fila.addEventListener("dragend", limpiar);
    }
    destino.addEventListener("dragover", (e) => {
      if (!activo) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "copy";
    });
    destino.addEventListener("drop", (e) => {
      e.preventDefault();
      const boton = activo;
      limpiar();
      if (boton?.isConnected) boton.click();
    });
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
      !secciones.length ? `<div class="empty">${SIN_SECCIONES} (${esc(E.periodoNombre)}).</div>` :
      `<table class="nrc" tabindex="0"><thead><tr><th>NRC</th><th>Componente</th><th>Horario</th><th>Docente</th><th>Cupos</th><th>Agrupado con</th><th></th></tr></thead><tbody>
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
      if (ruta !== revisionRuta) return;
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
      if (ruta !== revisionRuta) return;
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
        const simulacion = soloSinCupo(E.ultimaValidacion);
        await api.guardarHorario({ nombre, periodo: E.periodo, nrcs: nrcsSel(), origen: "manual", simulacion });
        toast(simulacion ? "Simulación guardada" : "Horario guardado");
      } catch (e) {
        toast(e.message, "error");
        if (e.extra?.problemas) { E.ultimaValidacion = { valido: false, problemas: e.extra.problemas }; pintar(); }
      }
    });
    panel.querySelector("#limpiar-sel")?.addEventListener("click", async () => {
      if (await confirmar("¿Quitar todas las materias de la selección?")) { revisionSeleccion++; E.seleccion = []; E.ultimaValidacion = null; pintar(); }
    });
  }

  async function validarSeleccion() {
    if (ruta !== revisionRuta) return;
    const revision = ++revisionSeleccion;
    E.ultimaValidacion = null;
    app.querySelector("#panel-sel .acciones-rapidas")?.remove();
    const guardar = app.querySelector("#guardar-sel button");
    if (guardar) guardar.disabled = true;
    if (!E.seleccion.length) return;
    try {
      const resultado = await api.validar(E.periodo, nrcsSel());
      if (revision === revisionSeleccion && ruta === revisionRuta) E.ultimaValidacion = resultado;
    } catch (e) {
      if (revision === revisionSeleccion && ruta === revisionRuta) toast(e.message, "error");
    }
  }

  function soloSinCupo(v) {
    return !v?.valido && !!v?.problemas?.length && v.problemas.every((p) => p.tipo === "sin_cupo");
  }

  function seleccionHtml() {
    const v = E.ultimaValidacion;
    const creditos = E.seleccion.reduce((t, s) => t + creditosDe(s.codigo), 0);
    const secciones = E.seleccion.flatMap((s) => s.secciones || []);
    return `<div class="card"><h2 id="titulo-seleccion" tabindex="-1">Tu selección</h2>
      <button type="button" id="volver-clases" class="btn btn-ghost" data-movil-horarios hidden
        data-salto-horario="buscar">Volver a clases</button>
      <p class="arrastre-ayuda small muted">Arrastra una fila aquí o pulsa Elegir. Se respetan los horarios de la oferta.</p>
      ${soloSinCupo(v) ? '<p class="notice">Simulación privada. Hay secciones sin cupo en el corte histórico.</p>' : ""}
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
      ${v ? (v.valido ? `<p class="ok small">✓ Sin cruces y con vinculaciones correctas. ${secciones.some((s) => s.disponibles == null) ? "Cupos por confirmar." : "Cupos históricos, confirma la disponibilidad actual."}</p>` :
        `<ul class="problemas small">${v.problemas.map((p) => `<li><b>${esc(p.tipo.replaceAll("_", " "))}:</b> ${esc(p.mensaje)}</li>`).join("")}</ul>
        ${Object.entries(v.alternativas || {}).filter(([, a]) => a.length).map(([c, alts]) => `<div class="small alternativas"><b>${esc(c)}</b>: opciones que encajan con el resto
          ${alts.map((a) => `<button class="btn btn-sm btn-ghost" type="button" data-cambiar="${esc(c)}" data-nrcs="${esc(a.nrcs.join("+"))}">
            Cambiar a NRC ${esc(a.nrcs.join(" + "))}<span class="muted"> · ${esc(a.secciones.map((x) => horarioTexto(x.reuniones)).join(" / "))}</span></button>`).join("")}</div>`).join("")}`) : ""}
      ${v?.resumen?.dias?.length ? `<p class="small muted">${resumenTexto(v.resumen)}</p>` : ""}
      ${v?.restricciones_sin_verificar?.length ? `<p class="small muted">Sin verificar: ${esc(v.restricciones_sin_verificar.join("; "))}</p>` : ""}
      ${calendario(bloquesDeSecciones(secciones), { compacto: true })}
      ${E.seleccion.length ? `<form id="guardar-sel" class="row"><input class="search" name="nombre" placeholder="Nombre del horario" required maxlength="60" value="Mi horario">
        <button class="btn btn-red" ${!v?.valido && !soloSinCupo(v) ? "disabled" : ""}>${soloSinCupo(v) ? "Guardar simulación" : "Guardar"}</button></form>
        <button class="btn btn-sm btn-ghost" id="limpiar-sel">Vaciar selección</button>` : ""}
    </div>`;
  }

  if (E.seleccion.length) await validarSeleccion();
  pintar();
}

// ------------------------------------------------------------------ generador
// ------------------------------------------------------------------ oferta y docentes (bloque 5, solo consulta)
const POR_PAGINA = 25;
async function vistaOferta() {
  E.ofertaTodas ??= (await api.oferta(E.periodo)).secciones;
  const secciones = E.ofertaTodas;
  const enMalla = new Set((E.malla?.materias || []).map((m) => m.codigo));
  const f = { modo: "materias", q: "", dia: "", franja: "", cupo: false, malla: false, docente: null, limite: POR_PAGINA };
  app.innerHTML = `<section class="card"><h1>Oferta y docentes · ${esc(E.periodoNombre)}</h1>
      <p class="muted small">Toda la oferta publicada del período, de todas las carreras. Es solo consulta: para armar tu horario
        usa «Clases y NRC» o «Generar». Los docentes salen de la oferta publicada; no hay valoraciones ni rankings.</p>
      <div class="segmentado" role="group" aria-label="Qué buscar">
        <button type="button" data-modo="materias" aria-pressed="true">Materias y NRC</button>
        <button type="button" data-modo="docentes" aria-pressed="false">Docentes</button>
      </div>
      <div id="filtros-oferta"></div>
    </section>
    <p class="small muted" id="conteo-oferta" role="status" aria-live="polite"></p>
    <div id="res-oferta"></div>`;
  const filtros = app.querySelector("#filtros-oferta");
  const res = app.querySelector("#res-oferta");
  const conteo = app.querySelector("#conteo-oferta");

  const filaSeccion = (s) => `<tr><td class="num"><b>${esc(s.nrc)}</b><span class="small muted"> P${esc(s.paralelo)}</span></td>
    <td>${esc(s.componente)}</td><td>${horarioSeccion(s)}</td>
    <td>${s.docentes.length ? s.docentes.map((d) => `<button type="button" class="enlace" data-docente="${esc(d)}">${esc(d)}</button>`).join(" / ")
      : `<span class="muted">${esc(docentesTexto(s))}</span>`}</td>
    <td>${esc(cuposTexto(s))}${s.llena ? ` <span class="tag tag-red">Sin cupo al corte</span>` : ""}</td></tr>`;
  const tabla = (lista) => `<table class="nrc" tabindex="0"><thead><tr><th>NRC</th><th>Componente</th><th>Horario</th><th>Docente</th><th>Cupos</th></tr></thead>
    <tbody>${lista.map(filaSeccion).join("")}</tbody></table>`;
  const enlazarDocentes = () => res.querySelectorAll("[data-docente]").forEach((b) => b.addEventListener("click", () => {
    f.modo = "docentes";
    f.docente = b.dataset.docente;
    pintar();
  }));

  const pintarMaterias = () => {
    const [ini, fin] = FRANJAS[f.franja] || [];
    const hallados = secciones.filter((s) =>
      coincide(`${s.codigo} ${s.nombre} ${s.nrc}`, f.q) &&
      (!f.cupo || s.disponibles > 0) &&
      (!f.malla || enMalla.has(s.codigo)) &&
      (f.dia === "" || s.reuniones.some((r) => r.dia === Number(f.dia))) &&
      (!ini || s.reuniones.some((r) => r.inicio >= ini && r.inicio < fin)));
    const grupos = agrupar(hallados, (s) => s.codigo);
    conteo.textContent = `${hallados.length} NRC en ${grupos.length} materias`;
    if (!grupos.length) {
      res.innerHTML = vacio("No hay NRC con estos filtros.", "Quita algún filtro o busca por otro código, nombre o NRC.");
      return;
    }
    res.innerHTML = grupos.slice(0, f.limite).map(([codigo, ss]) => `<article class="course">
        <div class="course-head"><span class="code">${esc(codigo)}</span><span>${esc(ss[0].nombre)}</span>
          <span class="meta">${ss[0].creditos} créditos · ${ss.length} NRC${enMalla.has(codigo) ? " · en tu malla" : ""}</span></div>
        ${tabla(ss)}</article>`).join("") +
      (grupos.length > f.limite ? `<div class="row"><button class="btn btn-ghost" type="button" id="mas">Mostrar más materias
        (${grupos.length - f.limite} restantes)</button></div>` : "");
    res.querySelector("#mas")?.addEventListener("click", () => { f.limite += POR_PAGINA; pintarMaterias(); });
    enlazarDocentes();
  };

  let revision = 0;
  const buscarDocentes = async () => {
    const r = ++revision;
    if (f.q.length < 2) {
      conteo.textContent = "";
      res.innerHTML = vacio("Escribe al menos dos letras del nombre del docente.");
      return;
    }
    res.innerHTML = cargando("Buscando docentes…");
    try {
      const d = await api.profesores(E.periodo, f.q);
      if (r !== revision || f.modo !== "docentes" || f.docente) return;
      conteo.textContent = `${d.profesores.length} docentes`;
      res.innerHTML = d.profesores.length ? `<div class="choice-grid">${d.profesores.map((p) => `
        <button class="choice" type="button" data-docente="${esc(p.nombre)}"><strong>${esc(p.nombre)}</strong>
          <span class="muted small">${p.nrcs.length} NRC · ${esc(p.materias.join(", "))}</span></button>`).join("")}</div>`
        : vacio("Ningún docente coincide con la búsqueda.", "Revisa la ortografía o busca por apellido.");
      enlazarDocentes();
    } catch (e) {
      if (r !== revision) return;
      res.innerHTML = errorHtml(e, { reintentar: true });
      res.querySelector("[data-reintentar]")?.addEventListener("click", buscarDocentes);
    }
  };

  const pintarDocente = () => {
    const ss = secciones.filter((s) => s.docentes.includes(f.docente));
    conteo.textContent = `${ss.length} NRC de ${f.docente}`;
    res.innerHTML = `<section class="card"><div class="row between"><h2 tabindex="-1" id="t-docente">${esc(f.docente)}</h2>
        <button class="btn btn-sm btn-ghost" type="button" id="volver-docentes">Volver a la búsqueda</button></div>
      <p class="small muted">${ss.length} NRC en ${esc(E.periodoNombre)}. Para preferir o evitar a un docente, usa las preferencias de
        <a href="#/generar">Generar</a>.</p>
      ${ss.length ? tabla(ss) + calendario(bloquesDeSecciones(ss)) : vacio("Este docente no tiene NRC en el período.")}</section>`;
    res.querySelector("#volver-docentes").addEventListener("click", () => { f.docente = null; pintar(); filtros.querySelector("input")?.focus(); });
    res.querySelector("#t-docente").focus();
  };

  const pintar = () => {
    app.querySelectorAll("[data-modo]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.modo === f.modo)));
    if (f.modo === "materias") {
      filtros.innerHTML = `<div class="filtros" role="search" aria-label="Buscar en la oferta">
        <label class="field crece">Materia o NRC<input type="search" id="q-oferta" value="${esc(f.q)}" placeholder="Código, nombre o NRC" autocomplete="off"></label>
        <label class="field">Día<select id="dia-oferta"><option value="">Cualquier día</option>${DIAS.slice(0, 6).map((d, i) =>
          `<option value="${i}" ${f.dia === String(i) ? "selected" : ""}>${d}</option>`).join("")}</select></label>
        <label class="field">Empieza en la<select id="franja-oferta"><option value="">Cualquier hora</option>${Object.entries(FRANJAS).map(([k, v]) =>
          `<option value="${k}" ${f.franja === k ? "selected" : ""}>${esc(v[2])}</option>`).join("")}</select></label>
        <label class="check"><input type="checkbox" id="cupo-oferta" ${f.cupo ? "checked" : ""}> Solo con cupos históricos</label>
        ${enMalla.size ? `<label class="check"><input type="checkbox" id="malla-oferta" ${f.malla ? "checked" : ""}> Solo materias de mi malla</label>` : ""}
      </div>`;
      const q = filtros.querySelector("#q-oferta");
      q.addEventListener("input", retrasar(() => { f.q = q.value.trim(); f.limite = POR_PAGINA; pintarMaterias(); }, 150));
      filtros.querySelector("#dia-oferta").addEventListener("change", (e) => { f.dia = e.target.value; pintarMaterias(); });
      filtros.querySelector("#franja-oferta").addEventListener("change", (e) => { f.franja = e.target.value; pintarMaterias(); });
      filtros.querySelector("#cupo-oferta").addEventListener("change", (e) => { f.cupo = e.target.checked; pintarMaterias(); });
      filtros.querySelector("#malla-oferta")?.addEventListener("change", (e) => { f.malla = e.target.checked; pintarMaterias(); });
      pintarMaterias();
      return;
    }
    filtros.innerHTML = `<div class="filtros" role="search" aria-label="Buscar docentes">
      <label class="field crece">Nombre del docente<input type="search" id="q-docente" value="${esc(f.docente ? "" : f.q)}"
        placeholder="Nombre o apellido" autocomplete="off"></label></div>`;
    const q = filtros.querySelector("#q-docente");
    q.addEventListener("input", retrasar(() => { f.q = q.value.trim(); f.docente = null; buscarDocentes(); }));
    if (f.docente) pintarDocente();
    else buscarDocentes();
  };
  app.querySelectorAll("[data-modo]").forEach((b) => b.addEventListener("click", () => {
    if (f.modo === b.dataset.modo && !f.docente) return;
    f.modo = b.dataset.modo;
    f.docente = null;
    f.q = "";
    pintar();
  }));
  pintar();
}

async function vistaGenerar() {
  const revision = revisionRuta;
  const params = new URLSearchParams(location.hash.split("?")[1] || "");
  await sincronizarMalla();
  if (revision !== revisionRuta) return;
  await cargarOferta();
  const [pref, pareja] = await Promise.all([api.preferencias(), api.segundaCarrera().catch(() => null)]);
  if (pareja && pareja.carrera !== E.perfil.carrera) throw new Error("Tu perfil cambió. Vuelve a abrir el generador.");
  const conOferta = new Set(E.oferta.map((s) => s.codigo));
  const profes = await api.profesores(E.periodo);
  const guardado = params.get("horario") ? await api.horario(params.get("horario")) : null;
  if (revision !== revisionRuta) return;
  if (guardado && (guardado.historico || !guardado.segunda_carrera ||
      guardado.carrera !== E.perfil.carrera || guardado.periodo !== E.periodo)) {
    app.innerHTML = vacio("El horario no corresponde a tu carrera y período actuales.") +
      '<a class="btn btn-ghost" href="#/generar">Iniciar otra búsqueda</a>';
    return;
  }
  const reanudar = !guardado && !params.get("segunda");
  const borrador = reanudar && recuperarBorrador(E, pareja);
  const anterior = reanudar && E.generados?.periodo === E.periodo &&
    E.generados.revisionPerfil === pareja?.revision ? E.generados : null;
  const inicial = guardado ? {...contextoDoble(guardado), usos: guardado.detalle.secciones.map(s => [s.codigo, "req"])}
    : borrador ? borrador.seleccion
    : anterior ? {...contextoDoble(anterior), usos: anterior.usosVista}
    : params.get("segunda") && params.get("segunda") !== pareja?.segunda_carrera
      ? {segunda_carrera: params.get("segunda")} : contextoDoble(pareja || {});
  const franjaMarcada = (lista, [ini, fin]) => (lista || []).some((r) => r.inicio === ini && r.fin === fin);
  app.innerHTML = `<section class="card gen-pagina"><div class="gen-titulo"><h1>Generar horario</h1>
    <span class="small muted">Cupos históricos</span></div>
    ${pareja ? "" : '<p class="notice small">No se pudo consultar tu segunda carrera. <a href="#/perfil">Ver perfil</a></p>'}
    <div class="gen-explica">
    <p class="muted small"><span class="detalle-motor">El motor usa el grafo curricular, el índice AVL, backtracking/CSP, branch and bound y Top-K con heap.</span>
      Compara opciones compatibles con tu avance. Los cupos son históricos, sin información en tiempo real.</p>
    <p class="small">Una materia prioritaria suma tres veces los puntos de una opcional. Una obligatoria debe estar en cada resultado.</p>
    </div>
    <div class="gen-pasos" role="group" aria-label="Pasos del generador" data-movil-horarios hidden>
      <button type="button" id="ir-materias" data-paso-gen="materias">Materias</button>
      <button type="button" id="ir-ajustes" data-paso-gen="preferencias">Preferencias</button>
      <button type="button" id="ir-generar" data-paso-gen="resultados" disabled>Resultados</button>
    </div>
    <div id="gen-carreras"></div>
    ${guardado ? `<p class="notice small" id="contexto-regeneracion">A partir de «${esc(guardado.nombre)}». Marcamos las materias disponibles como obligatorias.
      Puedes elegir otros NRC y guardar una nueva versión sin modificar el original.</p>` : ""}
    <form id="f-gen">
      <h3 id="titulo-materias" tabindex="-1">Materias</h3>
      <div id="gen-materias"></div>
      <details class="gen-guia small"><summary>Cómo elegir materias</summary>
        <p>Usa Obligatoria para incluirla siempre. Prioritaria vale tres veces una Opcional. Las de cero créditos también ocupan tiempo.</p>
        <p>Si no marcas ninguna, se proponen hasta cinco de los primeros semestres con materias disponibles.</p>
      </details>
      <fieldset id="gen-bloques" class="field"><legend>Bloques personales</legend>
        <p class="small muted">Reserva tiempo sin clases. El motivo se queda aquí y los bloques solo se usan para esta búsqueda.</p>
        <div id="franjas-personales"></div>
        <div><button type="button" class="btn btn-sm btn-ghost" id="agregar-franja">Añadir bloque</button></div>
      </fieldset>
      <div class="grid-form" id="gen-preferencias">
        <div class="gen-grupo">
        <button type="button" id="gen-docentes" data-grupo-gen data-movil-horarios hidden aria-expanded="false">NRC y docentes</button>
        <label class="field">Simular sin estos NRC<input name="excluidos" class="search" placeholder="Separados por comas" maxlength="300">
          <span class="small muted">Excluye hasta 30 secciones del período sin cambiar tus horarios guardados.</span></label>
        <label class="field">NRC fijados<input name="fijados" placeholder="p. ej. 4348, 4090" class="search"></label>
        <label class="field">Profesores preferidos<input name="pref" list="dl-prof" class="search" value="${esc((pref.profesores_preferidos || []).join("; "))}" placeholder="Separados por ;"></label>
        <label class="field">Profesores preferidos: cómo usarlos<select name="modo_pref">${MODOS}</select>
          <span class="small muted">Preferencia: suman puntos sin descartar otros paralelos. Obligatorio: solo sus paralelos.</span></label>
        <label class="field">Profesores a evitar<input name="evit" list="dl-prof" class="search" value="${esc((pref.profesores_evitar || []).join("; "))}" placeholder="Separados por ;"></label>
        <label class="field">Profesores a evitar: cómo usarlos<select name="modo_evit">${MODOS}</select>
          <span class="small muted">Obligatorio: nunca sus paralelos. Preferencia: restan puntos.</span></label>
        </div>
        <h3 data-movil-horarios hidden>Disponibilidad</h3>
        <label class="field">Hora de entrada (desde)<input type="time" name="hora_entrada" step="300"></label>
        <label class="field">Hora de salida (hasta)<input type="time" name="hora_salida" step="300"></label>
        <label class="field">Entrada y salida: cómo usarlas<select name="modo_horario">${MODOS}</select></label>
        <datalist id="dl-prof">${profes.profesores.map((p) => `<option value="${esc(p.nombre)}">`).join("")}</datalist>
        <label class="field">Día libre preferido<select name="free_day"><option value="">Ninguno</option>${DIAS.slice(0, 6).map((d, i) =>
          `<option value="${i}" ${pref.free_day === i ? "selected" : ""}>${d}</option>`).join("")}</select></label>
        <fieldset class="field"><legend>Días sin clases (obligatorio)</legend><div class="row">${DIAS.slice(0, 6).map((d, i) =>
          `<label class="small"><input type="checkbox" name="bloq" value="${i}" ${(pref.dias_bloqueados || []).includes(i) ? "checked" : ""}> ${DIAS_CORTOS[i]}</label>`).join("")}</div></fieldset>
        <div class="gen-grupo">
        <button type="button" id="gen-franjas" data-grupo-gen data-movil-horarios hidden aria-expanded="false">Franjas a preferir o evitar</button>
        <fieldset class="field"><legend>Horario preferido</legend>${Object.entries(FRANJAS).map(([k, f]) =>
          `<label class="small"><input type="checkbox" name="prefr" value="${k}" ${franjaMarcada(pref.preferred_ranges, f) ? "checked" : ""}> ${f[2]}</label>`).join("")}</fieldset>
        <fieldset class="field"><legend>Horario a evitar</legend>${Object.entries(FRANJAS).map(([k, f]) =>
          `<label class="small"><input type="checkbox" name="evitr" value="${k}" ${franjaMarcada(pref.avoided_ranges, f) ? "checked" : ""}> ${f[2]}</label>`).join("")}</fieldset>
        </div>
        <fieldset class="field"><legend>Optimizar</legend>
          <label class="small"><input type="checkbox" name="gaps" ${pref.minimize_gaps ? "checked" : ""}> Menos huecos</label>
          <label class="small"><input type="checkbox" name="days" ${pref.minimize_days ? "checked" : ""}> Menos días de clase</label></fieldset>
        <h3 data-movil-horarios hidden>Carga y resultados</h3>
        <label class="field">Créditos mínimos<input type="number" name="cmin" min="12" max="16" value="${pref.creditos_min ?? 12}"></label>
        <label class="field">Créditos máximos<input type="number" name="cmax" min="12" max="16" value="${pref.creditos_max ?? 16}"></label>
        <div class="gen-grupo">
        <button type="button" id="gen-avanzado" data-grupo-gen data-movil-horarios hidden aria-expanded="false">Opciones avanzadas</button>
        <label class="field">Cantidad de horarios<input type="number" name="k" min="1" max="20" value="${pref.k ?? 5}"></label>
        <label class="field">Algoritmo<select name="metodo"><option value="branch_and_bound">Branch and bound</option>
          <option value="backtracking">Backtracking + heap Top-K</option></select></label>
        <fieldset class="field"><legend>Más opciones</legend>
          <label class="small"><input type="checkbox" name="diversidad"> Horarios variados (no solo los de mayor puntaje)</label>
          <label class="small"><input type="checkbox" name="incluir_llenas"> Incluir secciones sin cupo</label></fieldset>
        </div>
      </div>
      <div class="row gen-pie">
        <div class="gen-barra">
        <button id="gen-ajustes" type="button" class="btn btn-ghost" data-movil-horarios hidden>Preferencias</button>
        <button class="btn btn-red btn-grande" type="submit" id="btn-generar"><span class="texto-amplio">Generar los mejores horarios</span><span class="solo-movil">Generar</span></button>
        </div>
        <button class="btn btn-ghost" type="button" id="guardar-pref">Guardar como mis preferencias</button>
        <button class="btn btn-ghost" type="button" id="descartar-borrador">Reiniciar búsqueda</button>
      </div>
    </form></section>
    <section id="resultados" tabindex="-1" aria-label="Resultados"></section>`;
  const f = app.querySelector("#f-gen");
  prepararAtajos();
  let enCurso = null;
  const invalidar = () => {
    if (enCurso) {
      enCurso.abort();
      enCurso = null;
      f.querySelector("#btn-generar").disabled = false;
    }
    E.generados = null;
    app.querySelector("#resultados").replaceChildren();
    app.querySelector("#ir-generar").disabled = true;
  };
  const doble = montarGenerador(f, {api, malla: E.malla, eleg: E.eleg, carreras: E.carreras.carreras,
    oferta: conOferta, periodo: E.periodo, inicial, pareja, invalidar});
  if (guardado?.simulacion) f.elements.incluir_llenas.checked = true;
  const franjas = f.querySelector("#franjas-personales");
  const agregar = f.querySelector("#agregar-franja");
  const agregarBloque = () => {
    const fila = document.createElement("div");
    fila.className = "grid-form";
    fila.innerHTML = `<label class="field">Actividad<select data-tipo>
      <option>Trabajo</option><option>Deporte</option><option>Transporte</option><option>Otra</option></select></label>
      <label class="field">Día<select data-dia>${DIAS.map((d, i) => `<option value="${i}">${d}</option>`).join("")}</select></label>
      <label class="field">Desde<input type="time" required data-inicio></label>
      <label class="field">Hasta<input type="time" required data-fin></label>
      <button class="btn btn-sm btn-ghost" type="button">Quitar bloque</button>`;
    const desde = fila.querySelector("[data-inicio]");
    const hasta = fila.querySelector("[data-fin]");
    fila.addEventListener("input", () => hasta.setCustomValidity(desde.value && hasta.value && desde.value >= hasta.value
      ? "El final del bloque debe ser posterior al inicio." : ""));
    fila.querySelector("button").addEventListener("click", () => {
      fila.remove(); agregar.disabled = false; agregar.focus();
      franjas.dispatchEvent(new Event("change", {bubbles:true}));
    });
    franjas.append(fila);
    agregar.disabled = franjas.children.length >= 28;
    return fila;
  };
  agregar.addEventListener("click", () => agregarBloque().querySelector("select").focus());
  const pasos = conectarPasos(f, {estado:E, pareja, doble, datos:borrador, agregarBloque,
    movil:movilHorarios, reiniciar:() => ir("/generar"), invalidar});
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
      franjas_bloqueadas: [...franjas.children].map((fila) => ({
        dia: Number(fila.querySelector("[data-dia]").value), inicio: fila.querySelector("[data-inicio]").value,
        fin: fila.querySelector("[data-fin]").value,
      })),
      excluidos: String(d.get("excluidos") || "").split(/[\s,;]+/).filter(Boolean),
      hora_entrada: d.get("hora_entrada") || null, hora_salida: d.get("hora_salida") || null,
      modo_horario: d.get("modo_horario"), diversidad: d.get("diversidad") === "on",
      incluir_llenas: d.get("incluir_llenas") === "on",
      modo_profesores: { preferidos: d.get("modo_pref"), evitar: d.get("modo_evit") },
    };
    const requeridas = [], opcionales = [];
    for (const [k, v] of d.entries()) {
      if (!k.startsWith("m:") || !v) continue;
      (v === "req" ? requeridas : opcionales).push(v === "req" ? k.slice(2) : [k.slice(2), v === "alta" ? 3 : 1]);
    }
    const fijados = String(d.get("fijados") || "").split(/[\s,;]+/).filter(Boolean);
    return { p, solicitud: { periodo: E.periodo, requeridas, opcionales, fijados, metodo: d.get("metodo"), ...p, ...extra, ...doble.contexto() } };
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
      const opc = new Map(cambios.opcionales || []);
      f.querySelectorAll('select[name^="m:"]').forEach((sel) => {
        const c = sel.name.slice(2);
        sel.value = cambios.requeridas.includes(c) ? "req" : opc.has(c) ? (opc.get(c) === 3 ? "alta" : "opt") : sel.value === "req" ? "opt" : sel.value;
      });
      f.querySelector(".tabla-materias")?.dispatchEvent(new Event("change"));
    }
  };
  E.aplicarSugerencia = (sug) => { aplicarCambios(sug.cambios); toast(`Aplicado: ${sug.descripcion}`); f.requestSubmit(); };
  window.addEventListener("usfq:antes-vista", () => {
    enCurso?.abort();
    E.aplicarSugerencia = null;
  }, {once:true});
  app.querySelector("#guardar-pref").addEventListener("click", async () => {
    try { await api.guardarPreferencias(leer().p); toast("Preferencias guardadas"); } catch (e) { toast(e.message, "error"); }
  });
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (enCurso || !f.isConnected || !doble.contexto()) return;
    const res = app.querySelector("#resultados");
    const btn = app.querySelector("#btn-generar");
    if (btn.disabled) return;
    btn.disabled = true;
    const control = new AbortController();
    enCurso = control;
    E.generados = null;
    const solicitud = leer().solicitud;
    const usosVista = doble.usos();
    const inicio = Date.now();
    // Progreso honesto: tiempo transcurrido, sin porcentaje (no se conoce el tamaño del espacio de búsqueda).
    res.innerHTML = `<div class="card estado-carga" aria-busy="true" role="status"><span class="spinner" aria-hidden="true"></span>
      <span>Buscando horarios… <b id="transcurrido">0 s</b>. La búsqueda tiene un tiempo máximo; si lo alcanza, verás resultados parciales marcados como tales.</span>
      <button class="btn btn-sm btn-ghost" type="button" id="cancelar">Cancelar</button></div>`;
    pasos.resultados();
    const reloj = setInterval(() => { const t = res.querySelector("#transcurrido"); if (t) t.textContent = `${Math.round((Date.now() - inicio) / 1000)} s`; }, 500);
    res.querySelector("#cancelar").addEventListener("click", () => control.abort());
    try {
      const respuesta = await api.generar(solicitud, control.signal);
      if (!f.isConnected || control !== enCurso) return;
      if (!mismoContexto(respuesta, solicitud)) throw new Error("La respuesta corresponde a otra combinación de carreras.");
      E.generados = {...respuesta, usosVista, firmaVista: doble.firma(), revisionPerfil:pareja?.revision};
      pintarResultados(res, pasos);
      pasos.enfocarResultados();
    } catch (e) {
      if (!f.isConnected || control !== enCurso) return;
      res.innerHTML = e.codigo === "CANCELLED"
        ? `<div class="card notice">Búsqueda cancelada. El servidor puede terminar la búsqueda en curso, pero no se mostrará ni se guardará nada.</div>`
        : e.codigo === "SERVER_BUSY" ? `<div class="card notice" role="status">El motor está ocupado. Conservamos tus opciones.
          <button class="btn btn-sm" type="button" id="reintentar-motor" disabled>Reintentar en 2 s</button></div>` : errorHtml(e);
      const reintentar = res.querySelector("#reintentar-motor");
      if (reintentar) {
        reintentar.onclick = () => f.requestSubmit();
        setTimeout(() => { reintentar.disabled = false; reintentar.textContent = "Volver a buscar"; }, 2000);
      }
    } finally {
      clearInterval(reloj);
      if (enCurso === control) { enCurso = null; btn.disabled = false; }
    }
  });
  await doble.listo;
  if (f.isConnected && anterior && doble.contexto() && mismoContexto(anterior, doble.contexto()) &&
      anterior.firmaVista === doble.firma()) {
    E.generados = anterior;
    pintarResultados(app.querySelector("#resultados"), pasos);
  }
  if (f.isConnected) pasos.retomar();
}

function resumenOpcion(r) {
  if (!r) return "";
  const nombres = r.dias_libres.map(d => DIAS[d].toLowerCase()).join(", ");
  const clase = r.dias.length === 1 ? "1 día" : r.dias.length + " días";
  const libres = nombres ? nombres + (r.dias_libres.length === 1 ? " libre" : " libres") : "sin días libres entre semana";
  return `<strong>${esc(r.primera_hora)} – ${esc(r.ultima_hora)}</strong>
    <span>${clase}<span class="texto-amplio"> de clase</span> · ${libres}</span>
    <span>${esc(r.huecos_minutos)} min de huecos</span>`;
}

function resumenTexto(r) {
  if (!r) return "";
  const libres = r.dias_libres.length ? `libre: ${r.dias_libres.map((d) => DIAS[d]).join(", ")}` : "sin días libres entre semana";
  return `${r.dias.length} días de clase (${libres}) · de ${r.primera_hora} a ${r.ultima_hora} · ${r.huecos_minutos} min de huecos`;
}

function sinCupo(h) {
  return h.materias.some((m) => m.secciones.some((s) => s.llena));
}

function pintarResultados(res, pasos) {
  const g = E.generados;
  // Igual escala horaria para la propuesta principal y todos sus respaldos.
  const semanas = g.horarios.map(h => prepararSemana(h.materias.flatMap(m => m.secciones), g.periodo));
  const completas = semanas.filter(s => s.bloques.length && !s.sinHora.length);
  const eje = completas.length ? {
    desde: Math.min(...completas.map(s => s.desde)), hasta: Math.max(...completas.map(s => s.hasta)),
  } : {};
  const sinOpc = Object.entries(g.sin_opciones || {});
  const fecha = g.consultado && new Date(g.consultado).toLocaleDateString("es-EC", {timeZone:"America/Guayaquil"});
  const cantidad = g.horarios.length === 1 ? "1 opción" : g.horarios.length + " opciones";
  res.innerHTML = `<div class="card gen-informe"><div class="row between">
      <h2><span class="texto-amplio">Resultados</span><span class="solo-movil">${cantidad}</span></h2>
      <span class="tag ${g.estado === "optimo" ? "tag-black" : "tag-red"}">${g.estado === "optimo" ? "Óptimos verificados" : "Resultados parciales"}</span></div>
    ${g.segunda_carrera ? `<p class="gen-pareja">Doble carrera · ${esc(E.perfil.carrera)} + ${esc(g.segunda_carrera)}</p>` : ""}
    <p class="small muted ${g.estado === "optimo" ? "texto-amplio" : ""}">${esc(g.estado_descripcion)}</p>
    ${g.sugeridas ? '<p class="small muted">El motor eligió las materias porque no marcaste ninguna.</p>' : ""}
    <p class="small">${esc(g.aviso_oferta || "Los cupos son históricos.")} ${fecha ? "Consulta del " + esc(fecha) : ""}</p>
    ${g.excluidos?.length ? `<p class="notice">Simulación sin los NRC ${esc(g.excluidos.join(", "))}.</p>` : ""}
    ${g.horarios.length > 1 ? `<button type="button" class="btn btn-ghost" id="comparar-generados"
      aria-expanded="false" aria-controls="comparacion-generados">Comparar principal y ${g.horarios.length > 2 ? "dos respaldos" : "respaldo"}</button>` : ""}
    ${sinOpc.length ? `<div class="notice small"><strong>Materias sin opciones válidas:</strong><ul>${sinOpc.map(([c, m]) =>
      `<li>${esc(c)}: ${m.sin_secciones ? SIN_SECCIONES.toLowerCase() : m.vinculacion === "desconocida" ? "vinculación de componentes no publicada" :
        `${m.faltan_componentes?.length ? "Falta " + esc(m.faltan_componentes.join(", ")) + ". " : ""}${m.llenas?.length || 0} NRC llenos en la consulta histórica, ${m.sin_horario?.length || 0} sin horario, ${m.restringidas?.length || 0} restringidos, ${m.profesor_evitado?.length || 0} con profesor evitado`}</li>`).join("")}</ul></div>` : ""}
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
  <div id="comparacion-generados" hidden></div>
  ${g.horarios.map((h, indice) => `<article class="card resultado">
    <span class="tag ${h.posicion === 1 ? "tag-black" : ""}">${h.posicion === 1 ? "Principal" : "Respaldo " + (h.posicion - 1)}</span>
    <div class="row between"><h3><span class="texto-amplio">#${h.posicion} · ${h.puntaje} puntos · </span>${h.creditos} créditos<span class="solo-movil"> · ${h.materias.length === 1 ? "1 materia" : h.materias.length + " materias"}</span></h3>
      <div class="row"><button class="btn btn-sm btn-red" data-guardar="${h.posicion}">${sinCupo(h) ? "Guardar simulación" : "Guardar"}</button>
      ${g.segunda_carrera ? "" : `<button class="btn btn-sm btn-ghost" data-abrir="${h.posicion}">Editar a mano</button>`}</div></div>
    ${sinCupo(h) ? '<p class="notice">Simulación · Hay secciones sin cupo en el corte histórico. Confirma la disponibilidad con la universidad.</p>' : ""}
    <div class="resumen-opcion"><p class="small muted">${resumenOpcion(h.resumen)}${h.posicion_por_puntaje && h.posicion_por_puntaje !== h.posicion ? ` · #${h.posicion_por_puntaje} por puntaje` : ""}</p>
    ${miniSemana(semanas[indice], eje)}</div>
    <button type="button" class="btn btn-ghost" data-detalle-gen data-movil-horarios hidden
      aria-expanded="false" aria-controls="gen-detalle-${h.posicion}">NRC y detalles</button>
    <div id="gen-detalle-${h.posicion}" class="gen-detalle">
    <p class="solo-movil small">${h.puntaje} puntos</p>
    <ul class="explica small">${h.explicacion.filter((t) => t.peso !== 0).map((t) =>
      `<li>${esc(TERMINOS[t.termino] || t.termino)}: ${t.valor} × ${t.peso} = <b>${t.puntos}</b></li>`).join("") || "<li>Sin preferencias activas: todos empatan.</li>"}
      ${h.profesores_preferidos.length ? `<li>Profesores preferidos: ${esc(h.profesores_preferidos.join(", "))}</li>` : ""}</ul>
    <table class="nrc" tabindex="0"><thead><tr><th>Materia</th><th>NRC</th><th>Horario</th><th>Docente</th><th>Cupos</th></tr></thead><tbody>
    ${h.materias.flatMap((m) => m.secciones.map((s, i) => `<tr><td>${i === 0 ? `<b>${esc(m.codigo)}</b> ${esc(m.nombre)}` : `<span class="small muted">↳ ${esc(s.componente)}</span>`}</td>
      <td class="num">${esc(s.nrc)} <button type="button" class="btn btn-sm btn-ghost" data-sustituir="${esc(s.nrc)}"
        data-pos="${h.posicion}" aria-label="Sustituir NRC ${esc(s.nrc)}">Sustituir</button></td>
      <td>${horarioSeccion(s)}</td><td>${esc(docentesTexto(s))}</td><td>${esc(cuposTexto(s))}</td></tr>`)).join("")}
    </tbody></table>
    ${calendario(bloquesDeSecciones(h.materias.flatMap((m) => m.secciones)), { compacto: true })}</div>
  </article>`).join("")}`;
  res.querySelectorAll("article.resultado").forEach((caja, i) => {
    const h = g.horarios[i];
    accionesHorario(caja, {
      nombre: h.posicion === 1 ? "Principal" : "Respaldo " + (h.posicion - 1),
      periodo: g.periodo, nrcs: h.nrcs, simulacion: sinCupo(h),
      detalle: { valido: true, secciones: h.materias.flatMap(m => m.secciones),
        restricciones_sin_verificar: avisosDeOpcion(g.restricciones_sin_verificar, h.nrcs) },
    }, E.periodo);
    conectarDetalle(caja);
  });
  prepararAtajos();
  res.querySelector("#comparar-generados")?.addEventListener("click", (e) => {
    const caja = res.querySelector("#comparacion-generados");
    caja.hidden = !caja.hidden;
    e.currentTarget.setAttribute("aria-expanded", String(!caja.hidden));
    if (!caja.hidden) {
      caja.innerHTML = comparacionHtml(g.horarios.slice(0, 3).map((h, i) => ({
        nombre: i === 0 ? "Principal" : "Respaldo " + i,
        detalle: { creditos: h.creditos, secciones: h.materias.flatMap((m) => m.secciones) },
      })), {});
      prepararAtajos();
      caja.scrollIntoView({ block: "nearest" });
    }
  });
  res.querySelectorAll("[data-sustituir]").forEach((b) => b.addEventListener("click", () => {
    const h = g.horarios.find((x) => x.posicion === Number(b.dataset.pos));
    const f = app.querySelector("#f-gen");
    const codigos = new Set(h.materias.map((m) => m.codigo));
    const nrc = b.dataset.sustituir;
    const excluidos = new Set([...f.elements.excluidos.value.split(/[\s,;]+/).filter(Boolean), nrc]);
    if (excluidos.size > 30) return toast("Puedes excluir hasta 30 secciones.", "error");
    f.elements.excluidos.value = [...excluidos].join(", ");
    f.elements.fijados.value = f.elements.fijados.value.split(/[\s,;]+/).filter((n) => h.nrcs.includes(n) && !excluidos.has(n)).join(", ");
    f.querySelectorAll('select[name^="m:"]').forEach((sel) => { sel.value = codigos.has(sel.name.slice(2)) ? "req" : ""; });
    f.querySelector(".tabla-materias")?.dispatchEvent(new Event("change"));
    pasos.sustituir();
    f.elements.excluidos.dispatchEvent(new Event("change", {bubbles:true}));
    toast("Se mantendrán las materias de esta opción. Revisa las condiciones y pulsa Generar.");
  }));
  res.querySelectorAll("[data-sugerencia]").forEach((b) => b.addEventListener("click", () => {
    const sug = (g.sugerencias || []).find((x) => x.id === b.dataset.sugerencia);
    if (sug && E.aplicarSugerencia) E.aplicarSugerencia(sug);
  }));
  res.querySelectorAll("[data-guardar]").forEach((b) => b.addEventListener("click", async () => {
    const h = g.horarios.find((x) => x.posicion === Number(b.dataset.guardar));
    try {
      await api.guardarHorario({ ...contextoDoble(g), simulacion: sinCupo(h), nombre: `Generado #${h.posicion}`, periodo: g.periodo, nrcs: h.nrcs, origen: "generado", puntaje: h.puntaje, comprobante_puntaje: h.comprobante_puntaje });
      b.disabled = true; b.textContent = "Guardado";
      toast(sinCupo(h) ? "Simulación guardada" : "Horario guardado");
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
  const revision = revisionRuta;
  const {horarios:lista, principal} = await consultarHorarios(api);
  if (revision !== revisionRuta) return;
  const params = new URLSearchParams(location.hash.split("?")[1] || "");
  const id = params.get("id");
  const comparar = (params.get("comparar") || "").split(",").filter((x) => lista.some((h) => h.id === x && !h.historico));
  const comparables = lista.filter((h) => !h.historico);
  app.innerHTML = `<div class="grid-2 ${comparar.length >= 2 && !id ? "comparando" : ""}"><section class="card" id="mis-horarios"><h1>Mis horarios</h1>
    <div id="portada-principal"></div>
    <div id="otras-propuestas">
    ${lista.length ? `<ul class="lista">${lista.map((h) => `<li class="${h.id === id ? "on" : ""}">
      <div class="row">${h.historico ? "" : `<input type="checkbox" class="sel-comparar" value="${esc(h.id)}" aria-label="Comparar ${esc(h.nombre)}" ${comparar.includes(h.id) ? "checked" : ""}>`}
      <a href="#/horarios?id=${esc(h.id)}">${esc(h.nombre)}</a></div>
      ${h.segunda_carrera ? `<span class="gen-pareja">Doble carrera · ${esc(h.carrera)} + ${esc(h.segunda_carrera)}</span>` : ""}
      <span class="small muted">${h.simulacion ? "Simulación · " : ""}${esc(h.periodo)} · ${h.nrcs.length} NRC${h.historico ? " · Histórico" : ""} · ${h.origen}${h.puntaje != null ? " · " + h.puntaje + " pts" : ""} · ${esc(new Date(h.creado).toLocaleString("es-EC"))}</span></li>`).join("")}</ul>
      ${comparables.length >= 2 ? `<div class="row comparar-barra"><button class="btn btn-sm btn-red" id="btn-comparar" disabled>Comparar</button>
        <span class="small muted" id="n-comparar">Marca 2 o 3 horarios para compararlos.</span></div>` : ""}`
      : `<p class="muted">Aún no guardaste horarios. <span class="texto-amplio">Genera uno o ármalo a mano.</span></p>
        <div class="solo-movil primer-horario">
          <a class="btn btn-red" href="#/generar">Generar horario</a>
          <a class="btn btn-ghost" href="#/clases">Armar a mano</a>
        </div>`}
    </div></section><section id="det">${id || comparar.length >= 2 ? cargando() : vacio("Elige un horario para verlo.")}</section></div>`;
  const marcados = () => [...app.querySelectorAll(".sel-comparar:checked")].map((x) => x.value);
  const actualizarBarra = () => {
    const n = marcados().length;
    const b = app.querySelector("#btn-comparar");
    if (!b) return;
    b.disabled = n < 2 || n > 3;
    app.querySelector("#n-comparar").textContent = n > 3 ? "Compara hasta 3 horarios a la vez." : n < 2 ? "Marca 2 o 3 horarios para compararlos." : `${n} horarios marcados.`;
  };
  app.querySelectorAll(".sel-comparar").forEach((x) => x.addEventListener("change", actualizarBarra));
  app.querySelector("#btn-comparar")?.addEventListener("click", () => ir("/horarios?comparar=" + marcados().join(",")));
  actualizarBarra();
  if (comparar.length >= 2 && !id) {
    try {
      const [horarios, pref] = await Promise.all([Promise.all(comparar.slice(0, 3).map((x) => api.horario(x))),
        api.preferencias().catch(() => ({}))]);
      if (revision !== revisionRuta) return;
      app.querySelector("#det").innerHTML = comparacionHtml(horarios, pref);
      prepararAtajos();
    } catch (e) {
      if (revision === revisionRuta) app.querySelector("#det").innerHTML = errorHtml(e);
    }
    return;
  }
  if (!id) {
    const elegido = lista.find(h => h.id === principal?.id && h.periodo === E.periodo && !h.simulacion && !h.historico);
    if (elegido) {
      try {
        const h = await api.horario(elegido.id);
        if (revision === revisionRuta && h.id === elegido.id && h.periodo === E.periodo) portadaPrincipal(app, h);
      } catch {
        if (revision === revisionRuta) toast("No se pudo abrir el horario principal.", "error");
      }
    }
    return;
  }
  try {
    const h = await api.horario(id);
    if (revision !== revisionRuta) return;
    const d = h.detalle;
    const compatible = h.periodo === E.periodo && (!h.segunda_carrera || h.carrera === E.perfil.carrera);
    app.querySelector("#det").innerHTML = `<div class="card"><div class="row between"><h2>${esc(h.nombre)}</h2>
      <button class="btn btn-sm btn-ghost" id="borrar">Eliminar</button></div>
      <div class="fijar-horario no-print"></div>
      ${h.segunda_carrera ? `<p class="gen-pareja">Doble carrera · ${esc(h.carrera)} + ${esc(h.segunda_carrera)}</p>
        <p class="small muted no-print">Aprobadas adicionales de ${esc(h.segunda_carrera)} · ${esc(h.aprobadas_segunda?.join(", ") || "Ninguna")}</p>
        ${compatible || h.historico ? "" : '<p class="notice small">La carrera principal o el período cambiaron. Este horario solo se puede consultar.</p>'}` : ""}
      ${h.historico ? `<p class="notice">Histórico. Sus NRC se guardaron con una versión anterior. Por confirmar en la oferta vigente.</p>
        <p class="small">NRC registrados: ${esc(h.nrcs.join(", "))}</p>` : `
      <p class="small muted">${esc(h.periodo)} · ${d.creditos} créditos · ${h.simulacion ? "Simulación de cupo" : d.valido ? (d.restricciones_sin_verificar?.length ? "sigue siendo válido según las reglas verificadas; hay restricciones pendientes" : "sigue siendo válido") : "ya no es válido"}</p>
      ${d.valido ? "" : `<div class="notice small"><strong>${h.simulacion ? "Condiciones por resolver" : "Cambios desde que lo guardaste"}</strong><ul>${d.problemas.map((p) => `<li>${esc(p.mensaje)}</li>`).join("")}</ul>
        ${Object.entries(d.alternativas || {}).filter(([, a]) => a.length).map(([c, alts]) => `<p><b>${esc(c)}</b>: secciones que hoy encajan con el resto —
          ${alts.map((a) => `NRC ${esc(a.nrcs.join(" + "))} (${esc(a.secciones.map((x) => horarioTexto(x.reuniones)).join(" / "))})`).join("; ")}.</p>`).join("")}
        ${!h.segunda_carrera && Object.values(d.alternativas || {}).some((a) => a.length) ? `<p>Para cambiarlo, arma la nueva versión en <a href="#/clases">Clases y NRC</a>; el horario guardado no se modifica.</p>` : ""}</div>`}
      ${d.restricciones_sin_verificar?.length ? `<div class="notice small"><strong>Restricciones sin verificar:</strong><ul>${d.restricciones_sin_verificar.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
      <table class="nrc" tabindex="0"><thead><tr><th>NRC</th><th>Materia</th><th>Horario</th><th>Docente</th><th>Cupos</th></tr></thead><tbody>
      ${d.secciones.map((s) => `<tr><td class="num">${esc(s.nrc)}</td><td>${esc(s.codigo)} · ${esc(s.componente)}</td><td>${horarioSeccion(s)}</td><td>${esc(docentesTexto(s))}</td><td>${esc(cuposTexto(s))}</td></tr>`).join("")}
      </tbody></table>${calendario(bloquesDeSecciones(d.secciones))}
      <div class="row no-print acciones-horario">
        <details class="exportar"><summary class="btn btn-sm btn-ghost">Exportar a mi calendario (.ics)</summary>
          <form id="f-ics" class="filtros">
            <label class="field">Primer día de clases<input type="date" name="desde" required></label>
            <label class="field">Último día de clases<input type="date" name="hasta" required></label>
            <label class="field">Recordatorio<select name="aviso">
              <option value="0" selected>Sin recordatorio</option><option value="10">10 minutos antes</option>
              <option value="15">15 minutos antes</option><option value="30">30 minutos antes</option>
              <option value="60">1 hora antes</option></select></label>
            <button class="btn btn-sm btn-red">Descargar .ics</button>
          </form>
          <p class="small muted">Verifica las fechas de tu sección en el calendario oficial antes de exportar.
            Cada clase se repite semanalmente entre esas fechas (si un bloque publicado trae sus propias fechas, se usan esas).
            Los feriados y las recuperaciones no se descuentan. Puedes activar las notificaciones en tu calendario.
            El recordatorio es opcional y no vigila cupos.</p>
          <div class="form-error" role="alert"></div>
        </details>
        <button class="btn btn-sm btn-ghost" type="button" id="imprimir">Imprimir</button>
        ${compatible && h.segunda_carrera ? `<a class="btn btn-sm btn-ghost" id="regenerar-doble"
          href="#/generar?horario=${encodeURIComponent(h.id)}">Volver a generar</a>` : ""}
        ${compatible && d.valido && !h.segunda_carrera ? `<button class="btn btn-sm btn-ghost" type="button" id="editar">Editar en el constructor</button>` : ""}
        ${compatible && (d.valido || (h.segunda_carrera && h.simulacion)) ?
          `<button class="btn btn-sm btn-ghost" type="button" id="duplicar">Duplicar</button>` : ""}
      </div>`}</div>`;
    if (compatible && !h.historico && !h.simulacion && d.valido)
      conectarPrincipal(app.querySelector("#det .fijar-horario"), h, api, principal);
    if (!h.historico) accionesHorario(app.querySelector("#det .card"), h, E.periodo);
    if (!enVisita() && !h.historico && !h.simulacion && modo() !== "desarrollo") {
      const compartir = document.createElement("div");
      compartir.className = "no-print";
      app.querySelector("#det .card").append(compartir);
      enlacesHorario(compartir, id);
    }
    if (!h.historico && !h.simulacion && modo() !== "desarrollo") compararConAmigo(app.querySelector("#det .card"), h);
    if (movilHorarios.matches) app.querySelector("#det").scrollIntoView({block:"start", behavior:"instant"});
    prepararAtajos();
    app.querySelector("#imprimir")?.addEventListener("click", () => window.print());
    // Editar no modifica el guardado: carga sus NRC en el constructor para guardar una versión nueva.
    app.querySelector("#editar")?.addEventListener("click", () => {
      const porMateria = new Map();
      for (const s of d.secciones) porMateria.set(s.codigo, [...(porMateria.get(s.codigo) || []), s]);
      E.seleccion = [...porMateria].map(([codigo, secs]) => ({ codigo, nrcs: secs.map((x) => x.nrc), secciones: secs,
        alternativas: [] }));
      E.ultimaValidacion = null;
      toast(`«${h.nombre}» cargado en el constructor; guárdalo con otro nombre al terminar`);
      ir("/clases");
    });
    app.querySelector("#duplicar")?.addEventListener("click", async () => {
      try {
        const copia = await api.guardarHorario({ nombre: `${h.nombre} (copia)`.slice(0, 60), periodo: h.periodo,
          nrcs: h.nrcs, origen: "manual", ...contextoDoble(h), ...(h.simulacion ? {simulacion:true} : {}) });
        toast("Horario duplicado");
        ir("/horarios?id=" + encodeURIComponent(copia.id));
      } catch (e) { toast(e.message, "error"); }
    });
    app.querySelector("#f-ics")?.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const datos = new FormData(ev.target);
      const error = ev.target.parentElement.querySelector(".form-error");
      try {
        const { ics, eventos } = crearIcs({ nombre: h.nombre, secciones: d.secciones, desde: datos.get("desde"),
          hasta: datos.get("hasta"), aviso: Number(datos.get("aviso") || 0) });
        if (!eventos) throw new Error("Ninguna clase cae entre esas fechas.");
        error.textContent = "";
        const archivo = `horario-${h.nombre.normalize("NFD").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, "").toLowerCase() || "usfq"}.ics`;
        descargar(archivo, ics);
        toast(`Calendario descargado: ${eventos} clases semanales`);
      } catch (e) { error.textContent = e.message; }
    });
    app.querySelector("#borrar").addEventListener("click", async () => {
      if (!(await confirmar(`¿Eliminar «${h.nombre}»?`, "Eliminar"))) return;
      await api.borrarHorario(h.id);
      toast("Horario eliminado");
      ir("/horarios");
    });
  } catch (e) {
    if (revision === revisionRuta) app.querySelector("#det").innerHTML = errorHtml(e);
  }
}

// ------------------------------------------------------------------ perfil
async function vistaPerfil() {
  const revision = revisionRuta;
  await cargarPerfil();
  if (revision !== revisionRuta) return;
  const p = E.perfil;
  app.innerHTML = `<section class="perfil-vista">
    <h1>Perfil</h1>
    <div class="card" id="perfil-carreras" aria-label="Carreras" role="region">${cargando("Consultando carreras…")}</div>
    <details id="perfil-datos" class="perfil-seccion card" ${movilHorarios.matches ? "" : "open"}>
    <summary>${icono("/perfil")} Datos y carrera principal</summary>
    <form id="f-perfil" class="form">
      <label class="field">Nickname<input name="nickname" value="${esc(p.nickname)}" minlength="3" maxlength="20" required></label>
      <label class="field">Carrera<select name="carrera">${agrupar(E.carreras.carreras, colegioDe).map(([col, cs]) =>
        `<optgroup label="${esc(col)}">${cs.map((c) => `<option value="${esc(c.id)}" ${p.carrera === c.id ? "selected" : ""}>${esc(c.id)} · ${esc(c.titulo)} (${esc(modalidadCorta(c.modalidad))})</option>`).join("")}</optgroup>`).join("")}</select></label>
      <span id="perfil-carrera" class="solo-movil muted small" aria-hidden="true"></span>
      <label class="field">Inglés exonerado hasta el nivel<select name="ingles">${[0, 1, 2, 3, 4, 5, 6].map((n) =>
        `<option value="${n}" ${p.ingles_exonerado === n ? "selected" : ""}>${n === 0 ? "Ninguno" : "Nivel " + n}</option>`).join("")}</select></label>
      <label class="field">Nivel en Banner<select name="nivel"><option value="">No lo sé</option>${NIVELES.map((n) =>
        `<option ${p.nivel === n ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
        <span class="small muted">Se usa para las restricciones «CLASES INCLUIDOS/EXCLUIDOS» de cada NRC.</span></label>
      <label class="check"><input type="checkbox" name="posgrado" ${p.exoneracion_posgrado ? "checked" : ""}> Exoneración de prerrequisito por posgrado</label>
      <p class="small muted">Malla: ${esc([versionMalla(p.version_malla), VERIFICACION[E.malla?.verificacion]?.[0]?.toLowerCase()].filter(Boolean).join(" · ") || p.carrera)} · Usuario: ${esc(E.sesion.usuario)}</p>
      <div class="form-error" role="alert"></div>
      <div class="row"><button class="btn btn-red">Guardar cambios</button><a class="btn btn-ghost" href="#/onboarding" id="rehacer">Revisar materias aprobadas</a></div>
    </form>
    </details>
    ${enVisita() ? "" : `<details id="perfil-cuenta" class="perfil-seccion card" ${movilHorarios.matches ? "" : "open"}>
      <summary>${icono("clave")} Cuenta y seguridad</summary>
      <section id="seguridad" class="seccion-seguridad" aria-labelledby="t-seguridad"></section>
    </details>`}
    <button type="button" class="btn btn-ghost" id="perfil-gaston">Personalizar a Gastón</button></section>`;
  for (const item of app.querySelectorAll(".perfil-seccion")) {
    item.addEventListener("input", () => { item.dataset.editado = "1"; }, {once:true});
  }
  const edicion = editarCarreras(app.querySelector("#perfil-carreras"), {
    api, malla:E.malla, carreras:E.carreras.carreras, visita:enVisita(),
    abrir:new URLSearchParams(location.hash.split("?")[1] || "").get("ver") === "segunda",
    alCambiar() { E.generados = null; },
  });
  app.querySelector("#perfil-gaston").onclick = e => {
    document.querySelector("#asis").dispatchEvent(new CustomEvent("gaston:personalizar", {detail: e.currentTarget}));
  };
  if (!enVisita()) seccionSeguridad(app.querySelector("#seguridad"), { usuario: E.sesion.usuario, alSalir: sesionTerminada });
  app.querySelector("#rehacer").addEventListener("click", async (ev) => {
    ev.preventDefault();
    await api.guardarPerfil({ onboarding_completo: false });
    E.perfil.onboarding_completo = false;
    ir("/onboarding");
  });
  const f = app.querySelector("#f-perfil");
  // El selector nativo corta las carreras largas. Repetir la opción completa solo en móvil.
  const mostrarCarrera = () => {
    app.querySelector("#perfil-carrera").textContent = f.elements.carrera.selectedOptions[0]?.textContent || "";
  };
  mostrarCarrera();
  f.elements.carrera.addEventListener("change", mostrarCarrera);
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(f);
    const cambios = { nickname: d.get("nickname").trim(), ingles_exonerado: Number(d.get("ingles")), nivel: d.get("nivel") || null,
      exoneracion_posgrado: d.get("posgrado") === "on" };
    if (d.get("carrera") !== p.carrera) {
      const aviso = app.querySelectorAll("[data-perfil-carrera]").length > 1
        ? "Se desactivará la segunda carrera y se conservará su historial. ¿Cambiar la carrera principal?"
        : "¿Cambiar la carrera activa y volver a calcular la elegibilidad?";
      if (!(await confirmar(aviso))) return;
      cambios.carrera = d.get("carrera");
    }
    try {
      const r = await api.guardarPerfil(cambios);
      E.sesion.nickname = r.nickname;
      E.seleccion = [];
      E.generados = null;
      E.eleg = null;
      await cargarPerfil();
      toast(r.ignoradas?.length
        ? `Guardado. ${r.ignoradas.length} materias aprobadas no son de esta malla: se conservan en tu historial.`
        : "Perfil guardado");
      montarAsistente();
enrutar();
    } catch (e) { f.querySelector(".form-error").textContent = e.message; }
  });
  await edicion;
}

montarAsistente();
enrutar();
