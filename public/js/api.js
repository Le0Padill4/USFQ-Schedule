// Cliente de la API (docs/contratos_paa.md). La sesión es una cookie HttpOnly de la API:
// esta capa nunca ve ni guarda contraseñas o tokens. Solo conserva el token CSRF en memoria.

import { nuevaVisita } from "./visitante.js";
let visita = null;
export const enVisita = () => visita !== null;
export function iniciarVisita() {
  csrf = null;
  visita = nuevaVisita(pedir);
  return visita.sesion();
}

const CONFIG = window.USFQ_CONFIG || { apiBase: null };
let csrf = null;

export class ErrorApi extends Error {
  constructor(estado, codigo, mensaje, extra = {}) {
    super(mensaje);
    this.estado = estado;
    this.codigo = codigo;
    this.extra = extra;
  }
}

export const configurada = () => CONFIG.apiBase !== null && CONFIG.apiBase !== undefined;
export const modo = () => CONFIG.modo || "produccion";

async function pedir(metodo, ruta, cuerpo, { signal } = {}) {
  if (!configurada()) throw new ErrorApi(0, "NO_BACKEND", "El backend todavía no está configurado.");
  const opciones = { method: metodo, credentials: enVisita() ? "omit" : "include", headers: { Accept: "application/json" }, signal };
  if (cuerpo !== undefined) {
    opciones.headers["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(cuerpo);
  }
  if (metodo !== "GET" && csrf) opciones.headers["X-CSRF-Token"] = csrf;
  let r;
  try {
    r = await fetch(CONFIG.apiBase + ruta, opciones);
  } catch (e) {
    if (e && e.name === "AbortError") throw new ErrorApi(0, "CANCELLED", "Búsqueda cancelada.");
    throw new ErrorApi(0, "NETWORK", "No se pudo conectar con el servidor.");
  }
  if (r.status === 204) return null;
  let datos = null;
  try { datos = await r.json(); } catch { /* respuesta vacía o no JSON */ }
  if (!r.ok) {
    const e = (datos && datos.error) || {};
    const { codigo, mensaje, ...extra } = e;
    throw new ErrorApi(r.status, codigo || "HTTP_" + r.status, mensaje || "Error del servidor", extra);
  }
  return datos;
}

const q = (params) => {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") s.set(k, v);
  const t = s.toString();
  return t ? "?" + t : "";
};

const cuenta = {
  compartir: (id) => pedir("POST", "/api/v1/me/schedules/" + encodeURIComponent(id) + "/share"),
  revocar: (id) => pedir("DELETE", "/api/v1/me/schedules/" + encodeURIComponent(id) + "/share"),
  compartido: (token) => pedir("POST", "/api/v1/shared-schedules", { token }),
  async sesion() {
    try {
      const s = await pedir("GET", "/api/v1/auth/session");
      csrf = s.csrf;
      return s;
    } catch (e) {
      if (e.estado === 401) { csrf = null; return null; }
      throw e;
    }
  },
  async registrar(usuario, password, nickname) {
    await pedir("POST", "/api/v1/auth/register", { usuario, password, nickname });
    return api.sesion();
  },
  async entrar(usuario, password) {
    await pedir("POST", "/api/v1/auth/login", { usuario, password });
    return api.sesion();
  },
  async salir() { await pedir("POST", "/api/v1/auth/logout"); csrf = null; },
  perfil: () => pedir("GET", "/api/v1/me/profile"),
  guardarPerfil: (cambios) => pedir("PATCH", "/api/v1/me/profile", cambios),
  aprobadas: () => pedir("GET", "/api/v1/me/passed-courses"),
  agregarAprobadas: (carrera, aprobadas) => pedir("PATCH", "/api/v1/me/passed-courses", { carrera, aprobadas }),
  guardarAprobadas: (aprobadas, equivalencias = {}) =>
    pedir("PUT", "/api/v1/me/passed-courses", { aprobadas, equivalencias }),
  elegibilidad: (term) => pedir("GET", "/api/v1/me/eligibility" + q({ term })),
  preferencias: () => pedir("GET", "/api/v1/me/preferences"),
  guardarPreferencias: (p) => pedir("PUT", "/api/v1/me/preferences", p),
  horarios: () => pedir("GET", "/api/v1/me/schedules"),
  horario: (id) => pedir("GET", "/api/v1/me/schedules/" + encodeURIComponent(id)),
  guardarHorario: (h) => pedir("POST", "/api/v1/me/schedules", h),
  borrarHorario: (id) => pedir("DELETE", "/api/v1/me/schedules/" + encodeURIComponent(id)),
  carreras: () => pedir("GET", "/api/v1/careers"),
  malla: (id) => pedir("GET", `/api/v1/careers/${encodeURIComponent(id)}/curriculum`),
  cobertura: (term) => pedir("GET", "/api/v1/careers/coverage" + q({ term })),
  cohorte: (id, anio) => pedir("GET",
    `/api/v1/careers/${encodeURIComponent(id)}/curriculum/cohorts/${encodeURIComponent(anio)}`),
  oferta: (term, extra = {}) => pedir("GET", "/api/v1/offerings" + q({ term, ...extra })),
  profesores: (term, texto) => pedir("GET", "/api/v1/instructors" + q({ term, q: texto })),
  componentes: (term, nrc, career, seleccion) =>
    pedir("GET", `/api/v1/offerings/${encodeURIComponent(term)}/${encodeURIComponent(nrc)}/components` +
      q({ career, selected: seleccion.join(",") })),
  preguntasAsistente: () => pedir("GET", "/api/v1/assistant/faq"),
  // «conversacion» lleva solo referencias de la charla (última materia, profesor, horario); el servidor la valida.
  preguntarAsistente: (mensaje, conversacion) =>
    pedir("POST", "/api/v1/assistant/messages", conversacion ? { mensaje, conversacion } : { mensaje }),
  validar: (periodo, nrcs) => pedir("POST", "/api/v1/schedules/validate", { periodo, nrcs }),
  // «signal» (AbortController) permite cancelar la espera desde la interfaz.
  generar: (solicitud, signal) => pedir("POST", "/api/v1/schedules/generate", solicitud, { signal }),
  // Cuentas (api/cuentas.py). Las contraseñas y códigos solo viajan en el cuerpo de la petición.
  cambiarClave: async (actual, nueva) => { await pedir("POST", "/api/v1/auth/change-password", { actual, nueva }); csrf = null; },
  sesiones: () => pedir("GET", "/api/v1/me/sessions"),
  cerrarSesion: (id) => pedir("DELETE", "/api/v1/me/sessions/" + encodeURIComponent(id)),
  cerrarOtras: () => pedir("POST", "/api/v1/me/sessions/revoke-others"),
  exportar: () => pedir("GET", "/api/v1/me/export"),
  eliminarCuenta: async (password, confirmacion) => {
    await pedir("POST", "/api/v1/me/account/delete", { password, confirmacion });
    csrf = null;
  },
  recuperacion: () => pedir("GET", "/api/v1/me/recovery"),
  generarCodigos: (password) => pedir("POST", "/api/v1/me/recovery/codes", { password }),
  confirmarCodigo: (codigo) => pedir("POST", "/api/v1/me/recovery/confirm", { codigo }),
  proyectarPlan: (parametros) => pedir("POST", "/api/v1/me/plan/projection", parametros),
  planes: () => pedir("GET", "/api/v1/me/plans"),
  crearPlan: (plan) => pedir("POST", "/api/v1/me/plans", plan),
  actualizarPlan: (id, plan) => pedir("PUT", "/api/v1/me/plans/" + encodeURIComponent(id), plan),
  borrarPlan: (id) => pedir("DELETE", "/api/v1/me/plans/" + encodeURIComponent(id)),
  reportar: (r) => pedir("POST", "/api/v1/me/reports", r),
  misReportes: () => pedir("GET", "/api/v1/me/reports"),
  adminEstado: () => pedir("GET", "/api/v1/admin/status"),
  adminResumen: () => pedir("GET", "/api/v1/admin/overview"),
  adminReportes: (estado) => pedir("GET", "/api/v1/admin/reports" + q({ estado })),
  adminCambiarReporte: (id, estado, nota) => pedir("PATCH", "/api/v1/admin/reports/" + encodeURIComponent(id), { estado, nota }),
  adminAuditoria: () => pedir("GET", "/api/v1/admin/audit"),
  adminPublicar: (id) => pedir("POST", `/api/v1/admin/snapshots/${encodeURIComponent(id)}/publish`),
  adminValidar: (mallas, oferta) => pedir("POST", "/api/v1/admin/imports/validate", { mallas, oferta }),
  async recuperar(usuario, codigo, nueva) {
    const r = await pedir("POST", "/api/v1/auth/recover", { usuario, codigo, nueva });
    const s = await api.sesion();
    return { ...s, codigos_restantes: r.codigos_restantes };
  },
};


// Solo las operaciones explícitamente públicas se comparten entre visita y cuenta.
const publicas = new Set(["carreras", "malla", "oferta", "profesores", "componentes", "preguntasAsistente",
  "preguntarAsistente", "compartido", "cohorte", "cohortes", "cobertura"]);
export const api = new Proxy(cuenta, {
  get(obj, clave) {
    if (!visita || publicas.has(clave)) return obj[clave];
    if (clave === "salir") return async () => { visita = null; };
    if (Object.hasOwn(visita, clave)) return visita[clave];
    return async () => { throw new ErrorApi(403, "VISITA", "Inicia sesión para usar esta función."); };
  },
});
