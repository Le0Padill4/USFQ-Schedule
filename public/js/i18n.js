// Español / inglés. Español es el idioma por defecto; el inglés se elige con el botón «EN» y se recuerda en
// localStorage (solo la preferencia). Cubre la estructura de la app (navegación, cabecera, pie, acceso, avisos
// y actualización); los nombres de materias, requisitos y respuestas de Gastón se muestran como los publica la
// USFQ, en español.
const TEXTOS = {
  es: {
    "visita.temporal": "Visita temporal", "visita.aviso": "Se borra al salir o recargar.", "visita.crear": "Crear cuenta",
    "nav.panel": "Panel", "nav.malla": "Malla", "nav.clases": "Clases y NRC", "nav.oferta": "Oferta y docentes",
    "nav.generar": "Generar", "nav.horarios": "Mis horarios", "nav.semestre": "Mi semestre", "nav.plan": "Mi plan", "nav.perfil": "Perfil",
    "nav.admin": "Admin", "nav.secciones": "Secciones",
    "cab.salir": "Salir", "cab.subtitulo": "Planificador de horarios", "cab.tema": "Tema", "cab.idioma": "Idioma",
    "tema.sistema": "Tema: sistema", "tema.claro": "Tema: claro", "tema.oscuro": "Tema: oscuro",
    "idioma.cambiar": "English", "idioma.corto": "EN",
    "saltar": "Saltar al contenido",
    "red.sin": "Sin conexión. Lo que ves puede estar desactualizado y no se guardará nada hasta que vuelvas a conectarte.",
    "pie.aviso": "Proyecto académico (CMP 3002 · PAA). No es un sistema oficial de la USFQ: confirma NRC, cupos, " +
      "vinculaciones y prerrequisitos en el sistema de la universidad antes de inscribirte.",
    "pie.privacidad": "Privacidad", "pie.terminos": "Términos de uso", "pie.reportar": "Reportar un problema",
    "pie.instalar": "Instalar la app",
    "pwa.nueva": "Hay una versión nueva de USFQ Schedule.", "pwa.actualizar": "Actualizar",
    "entrar.titulo": "Inicia sesión",
    "entrar.aviso": "Usa tu cuenta del planificador. <strong>No uses tu usuario ni tu contraseña institucional de la USFQ.</strong>",
    "campo.usuario": "Usuario", "campo.clave": "Contraseña", "campo.nickname": "Nickname",
    "campo.clave2": "Repite la contraseña", "entrar.boton": "Entrar", "entrar.olvide": "¿Olvidaste tu contraseña?",
    "entrar.sin_cuenta": "¿No tienes cuenta?", "entrar.crear": "Crea una",
    "reg.titulo": "Crea tu cuenta", "reg.aviso": "Crea una cuenta propia del planificador. No uses tu contraseña institucional.",
    "reg.usuario_ayuda": "3 a 40 caracteres: letras minúsculas, números, punto, guion o guion bajo.",
    "reg.clave_ayuda": "Al menos 10 caracteres.",
    "reg.acepta": "Al crear la cuenta aceptas los <a href=\"#/terminos\">términos de uso</a> y el " +
      "<a href=\"#/privacidad\">aviso de privacidad</a>.",
    "reg.boton": "Crear cuenta", "reg.ya": "¿Ya tienes cuenta?", "reg.entrar": "Inicia sesión",
    "reg.no_coinciden": "Las contraseñas no coinciden.",
    "toast.hola": "Hola, {n}", "toast.creada": "Cuenta creada", "toast.cerrada": "Sesión cerrada",
  },
  en: {
    "visita.temporal": "Guest mode", "visita.aviso": "Cleared on exit or reload.", "visita.crear": "Create account",
    "nav.panel": "Dashboard", "nav.malla": "Curriculum", "nav.clases": "Classes & CRN", "nav.oferta": "Offering & faculty",
    "nav.generar": "Generate", "nav.horarios": "My schedules", "nav.semestre": "My semester", "nav.plan": "My plan", "nav.perfil": "Profile",
    "nav.admin": "Admin", "nav.secciones": "Sections",
    "cab.salir": "Sign out", "cab.subtitulo": "Schedule planner", "cab.tema": "Theme", "cab.idioma": "Language",
    "tema.sistema": "Theme: system", "tema.claro": "Theme: light", "tema.oscuro": "Theme: dark",
    "idioma.cambiar": "Español", "idioma.corto": "ES",
    "saltar": "Skip to content",
    "red.sin": "You are offline. What you see may be out of date and nothing will be saved until you reconnect.",
    "pie.aviso": "Academic project (CMP 3002 · PAA). Not an official USFQ system: confirm CRNs, seats, linked " +
      "sections and prerequisites in the university system before registering.",
    "pie.privacidad": "Privacy", "pie.terminos": "Terms of use", "pie.reportar": "Report a problem",
    "pie.instalar": "Install the app",
    "pwa.nueva": "A new version of USFQ Schedule is available.", "pwa.actualizar": "Update",
    "entrar.titulo": "Sign in",
    "entrar.aviso": "Use your planner account. <strong>Do not use your USFQ institutional username or password.</strong>",
    "campo.usuario": "Username", "campo.clave": "Password", "campo.nickname": "Nickname",
    "campo.clave2": "Repeat the password", "entrar.boton": "Sign in", "entrar.olvide": "Forgot your password?",
    "entrar.sin_cuenta": "No account yet?", "entrar.crear": "Create one",
    "reg.titulo": "Create your account", "reg.aviso": "Create a planner account. Do not use your institutional password.",
    "reg.usuario_ayuda": "3 to 40 characters: lowercase letters, digits, dot, hyphen or underscore.",
    "reg.clave_ayuda": "At least 10 characters.",
    "reg.acepta": "By creating an account you accept the <a href=\"#/terminos\">terms of use</a> and the " +
      "<a href=\"#/privacidad\">privacy notice</a> (in Spanish).",
    "reg.boton": "Create account", "reg.ya": "Already have an account?", "reg.entrar": "Sign in",
    "reg.no_coinciden": "The passwords do not match.",
    "toast.hola": "Hi, {n}", "toast.creada": "Account created", "toast.cerrada": "Signed out",
  },
};

export const idioma = () => (document.documentElement.lang === "en" ? "en" : "es");

/** Texto en el idioma actual; las claves sin traducción caen al español. ``{n}`` se reemplaza con ``vars.n``. */
export function t(clave, vars = {}) {
  const texto = TEXTOS[idioma()][clave] ?? TEXTOS.es[clave] ?? clave;
  return texto.replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? ""));
}

/** Aplica ``data-i18n`` (texto) y ``data-i18n-html`` (marcado propio, nunca datos del usuario) del documento. */
export function traducirDocumento(raiz = document) {
  raiz.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  raiz.querySelectorAll("[data-i18n-html]").forEach((el) => { el.innerHTML = t(el.dataset.i18nHtml); });
  raiz.querySelectorAll("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.i18nAria)));
}

export function cambiarIdioma(nuevo) {
  document.documentElement.lang = nuevo;
  try { localStorage.setItem("usfq-idioma", nuevo); } catch (e) { /* sin persistencia */ }
  traducirDocumento();
  window.dispatchEvent(new Event("usfq:idioma"));
}
