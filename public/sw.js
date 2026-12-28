// Service worker de USFQ Schedule. Reglas de privacidad (docs/pwa.md):
// - Nunca intercepta ni guarda /api/: sesiones, progreso, horarios y datos de la cuenta van siempre a la red.
// - Solo guarda recursos públicos y estáticos del mismo origen (HTML, CSS, JS, íconos y logo).
// - Red primero: con conexión siempre se usa la versión desplegada; la caché solo responde sin conexión.
// - Actualización controlada: la versión nueva espera hasta que el usuario pulse «Actualizar».
const VERSION = "usfq-schedule-v4.5-agenda";
const ESTATICOS = [
  "agenda.css", "uso-movil.css", "js/inicio-carrera.js", "js/deslizar.js", "panel-movil.css", "js/panel-movil.js",
  "malla-movil.css", "js/malla-movil.js", "generador-movil.css", "js/generador-movil.js",
  "panel-ligero.css", "malla-doble.css", "js/malla-doble.js", "perfil-doble.css", "js/perfil-doble.js",
  "doble-carrera.css", "js/doble-carrera.js",
  "mapa.css", "js/mapa.js", "hoy.css", "js/hoy.js", "matricula.css", "js/matricula.js",
  "pantalla-horario.css", "js/pantalla-horario.js", "estilos-gaston.css", "js/estilos-gaston.js",
  "assets/asistente/gaston-concentrado.png", "assets/asistente/gaston-graduado.png", "assets/asistente/gaston-musica.png",
  "arbol.css", "js/arbol-datos.js", "js/arbol.js",
  "amigos.css", "js/amigos.js", "proxima-clase.css", "js/proxima-clase.js",
  "semestre.css", "js/semestre-calculos.js", "js/semestre.js",
  "movil-academico.css",
  "movil-semestre.css",
  "movil-horarios.css",
  "movil.css", "js/navegacion.js", "plan-academico.css", "js/academico.js", "js/estudios.js", "js/visitante.js", "js/cobertura.js", "js/enlaces.js", "js/fechas.js", "estudiantes.css", "accesibilidad.css",
  "./", "index.html", "styles.css", "app.css", "tema-oscuro.css", "config.js", "manifest.webmanifest",
  "js/tema.js", "js/app.js", "js/api.js", "js/ui.js", "js/ics.js", "js/asistente.js", "js/cuentas.js", "js/plan.js",
  "js/comparar.js", "js/admin.js", "js/i18n.js", "js/pwa.js", "js/errores.js",
  "assets/logo-usfq.png", "favicon.ico", "apple-touch-icon.png",
  "assets/icons/gaston-16.png", "assets/icons/gaston-32.png", "assets/icons/gaston-48.png",
  "assets/icons/gaston-96.png", "assets/icons/gaston-180.png", "assets/icons/gaston-192.png",
  "assets/icons/gaston-512.png", "assets/icons/gaston-maskable-512.png",
];

self.addEventListener("install", (ev) => {
  ev.waitUntil(caches.open(VERSION).then((c) => c.addAll(ESTATICOS)).catch(() => undefined));
});

self.addEventListener("activate", (ev) => {
  ev.waitUntil(caches.keys().then((claves) =>
    Promise.all(claves.filter((k) => k.startsWith("usfq-schedule-") && k !== VERSION).map((k) => caches.delete(k)))));
});

self.addEventListener("message", (ev) => {
  if (ev.data && ev.data.tipo === "ACTUALIZAR") self.skipWaiting();
});

function esPublico(url, peticion) {
  if (url.search || url.origin !== self.location.origin || peticion.method !== "GET") return false;
  if (url.pathname.startsWith("/api/") || url.pathname === "/ready" || url.pathname === "/health") return false;
  if (peticion.headers.get("authorization")) return false;
  return peticion.mode === "navigate" || /\.(?:html|css|js|png|ico|svg|webmanifest|woff2?)$/.test(url.pathname);
}

self.addEventListener("fetch", (ev) => {
  const url = new URL(ev.request.url);
  if (!esPublico(url, ev.request)) return; // el navegador la resuelve: nada de esto se guarda
  ev.respondWith((async () => {
    try {
      const resp = await fetch(ev.request);
      if (resp.ok && resp.type === "basic" && !resp.headers.get("set-cookie")) {
        const copia = resp.clone();
        caches.open(VERSION).then((c) => c.put(ev.request, copia)).catch(() => undefined);
      }
      return resp;
    } catch (error) {
      const guardada = await caches.match(ev.request, { ignoreSearch: true });
      if (guardada) return guardada;
      if (ev.request.mode === "navigate") {
        const inicio = await caches.match("index.html");
        if (inicio) return inicio;
      }
      throw error;
    }
  })());
});
