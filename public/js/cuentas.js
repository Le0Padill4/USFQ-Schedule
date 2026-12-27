// Cuentas: recuperación de contraseña, seguridad en el perfil, aviso de privacidad y términos de uso.
// Nunca se guardan contraseñas ni códigos: viajan solo en la petición y se borran del formulario al terminar.
import { api } from "./api.js";
import { descargar } from "./ics.js";
import { confirmar, esc, toast } from "./ui.js";

const fecha = (iso) => (iso ? new Date(iso).toLocaleString("es-EC", { dateStyle: "medium", timeStyle: "short" }) : "—");

// ------------------------------------------------------------------ recuperar contraseña (público)
export function vistaRecuperar(app, { alEntrar }) {
  app.innerHTML = `<section class="auth card hero">
    <img class="hero-logo" src="assets/logo-usfq.png" alt="USFQ">
    <h1>Recupera tu cuenta</h1>
    <p class="muted">Usa uno de los <strong>códigos de recuperación</strong> que generaste en tu perfil. Cada código
      sirve una sola vez. Si no generaste códigos, no es posible recuperar la cuenta: el planificador no guarda tu correo.</p>
    <form id="f-recuperar" class="form" novalidate>
      <label class="field">Usuario<input name="usuario" autocomplete="username" required></label>
      <label class="field">Código de recuperación<input name="codigo" autocomplete="one-time-code" required
        placeholder="XXXX-XXXX-XXXX" spellcheck="false"></label>
      <label class="field">Contraseña nueva<input name="nueva" type="password" autocomplete="new-password" required minlength="10">
        <span class="small muted">Al menos 10 caracteres. No uses tu contraseña institucional.</span></label>
      <label class="field">Repite la contraseña<input name="nueva2" type="password" autocomplete="new-password" required></label>
      <div class="form-error" role="alert"></div>
      <button class="btn btn-red" type="submit">Cambiar contraseña y entrar</button>
    </form>
    <p class="small"><a href="#/entrar">Volver a iniciar sesión</a></p>
  </section>`;
  const f = app.querySelector("#f-recuperar");
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(f);
    const err = f.querySelector(".form-error");
    err.textContent = "";
    if (d.get("nueva") !== d.get("nueva2")) { err.textContent = "Las contraseñas no coinciden."; return; }
    f.querySelector("button").disabled = true;
    try {
      const s = await api.recuperar(String(d.get("usuario")).trim().toLowerCase(), String(d.get("codigo")),
        String(d.get("nueva")));
      f.reset();
      toast(`Contraseña cambiada. Te quedan ${s.codigos_restantes} códigos de recuperación.`);
      alEntrar(s);
    } catch (e) {
      err.textContent = e.codigo === "FEATURE_NOT_READY"
        ? "La recuperación con códigos todavía no está disponible. Intenta más tarde." : e.message;
      f.querySelector("button").disabled = false;
    }
  });
}

// ------------------------------------------------------------------ seguridad en el perfil
export async function seccionSeguridad(cont, { usuario, alSalir }) {
  cont.innerHTML = `<h2 id="t-seguridad">Cuenta y seguridad</h2>
    <div class="seguridad">
      <section class="card" aria-labelledby="t-recuperacion"><h3 id="t-recuperacion">Recuperación de contraseña</h3>
        <div id="recuperacion" aria-live="polite"><p class="muted small">Cargando…</p></div></section>
      <section class="card" aria-labelledby="t-sesiones"><h3 id="t-sesiones">Sesiones abiertas</h3>
        <div id="sesiones" aria-live="polite"><p class="muted small">Cargando…</p></div></section>
      <section class="card" aria-labelledby="t-clave"><h3 id="t-clave">Cambiar contraseña</h3>
        <form id="f-clave" class="form" novalidate>
          <label class="field">Contraseña actual<input name="actual" type="password" autocomplete="current-password" required></label>
          <label class="field">Contraseña nueva<input name="nueva" type="password" autocomplete="new-password" required minlength="10"></label>
          <div class="form-error" role="alert"></div>
          <button class="btn btn-ghost">Cambiar contraseña</button>
          <p class="small muted">Al cambiarla se cierran todas tus sesiones, incluida esta.</p>
        </form></section>
      <section class="card" aria-labelledby="t-datos"><h3 id="t-datos">Tus datos</h3>
        <p class="small">Descarga en JSON tu perfil, progreso, preferencias, horarios, planes y reportes. No incluye tu
          contraseña ni tus sesiones.</p>
        <button class="btn btn-ghost" id="exportar">Exportar mis datos</button>
        <details><summary>Progreso para MCP local</summary>
          <p class="small">Descarga tu carrera, versión de malla, códigos aprobados o con equivalencia declarada y
            exoneraciones. Solo para un cliente de confianza. El archivo contiene información académica privada.</p>
          <button class="btn btn-ghost" id="exportar-progreso-mcp" aria-label="Descargar resumen MCP">Descargar resumen MCP</button>
        </details>
        <p class="small muted">Lee el <a href="#/privacidad">aviso de privacidad</a> y los <a href="#/terminos">términos de uso</a>.</p>
      </section>
      <section class="card zona-peligro" aria-labelledby="t-eliminar"><h3 id="t-eliminar">Eliminar cuenta</h3>
        <p class="small">Borra tu cuenta, progreso, preferencias, horarios, planes y sesiones. <strong>No se puede deshacer.</strong>
          Los reportes que enviaste se conservan sin tu usuario.</p>
        <form id="f-eliminar" class="form" novalidate>
          <label class="field">Escribe tu usuario para confirmar<input name="confirmacion" autocomplete="off" required>
            <span class="small muted">Tu usuario es <strong>${esc(usuario)}</strong>.</span></label>
          <label class="field">Contraseña<input name="password" type="password" autocomplete="current-password" required></label>
          <div class="form-error" role="alert"></div>
          <button class="btn btn-red">Eliminar mi cuenta</button>
        </form></section>
    </div>`;

  cont.querySelector("#exportar").addEventListener("click", async (ev) => {
    ev.target.disabled = true;
    try {
      const datos = await api.exportar();
      descargar(`usfq-schedule-${usuario}.json`, JSON.stringify(datos, null, 2), "application/json;charset=utf-8");
      toast("Exportación descargada");
    } catch (e) { toast(e.message); } finally { ev.target.disabled = false; }
  });

  cont.querySelector("#exportar-progreso-mcp").addEventListener("click", async (ev) => {
    if (!(await confirmar("¿Descargar tu progreso académico para autorizar su lectura por un cliente MCP local? " +
      "Guarda el archivo en privado. El cliente que elijas podrá consultar tu avance.", "Descargar"))) return;
    ev.target.disabled = true;
    try {
      const estado = await api.elegibilidad();
      if (!cont.isConnected) return;
      const resumen = {
        carrera: estado.carrera, version: estado.version,
        aprobadas: estado.materias.filter((m) => m.estado === "aprobada").map((m) => m.codigo),
        ingles_exonerado: estado.ingles_exonerado, exoneracion_posgrado: estado.exoneracion_posgrado,
        autorizar_mcp: true,
      };
      descargar("exportacion-mcp-local.json", JSON.stringify(resumen), "application/json;charset=utf-8");
      toast("Resumen descargado. Guárdalo con permisos privados.");
    } catch (e) { toast(e.message, "error"); } finally { ev.target.disabled = false; }
  });

  const fc = cont.querySelector("#f-clave");
  fc.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(fc);
    const err = fc.querySelector(".form-error");
    err.textContent = "";
    if (String(d.get("nueva")).length < 10) { err.textContent = "La contraseña nueva debe tener al menos 10 caracteres."; return; }
    try {
      await api.cambiarClave(String(d.get("actual")), String(d.get("nueva")));
      fc.reset();
      toast("Contraseña cambiada. Vuelve a iniciar sesión.");
      alSalir();
    } catch (e) { err.textContent = e.message; }
  });

  const fe = cont.querySelector("#f-eliminar");
  fe.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const d = new FormData(fe);
    const err = fe.querySelector(".form-error");
    err.textContent = "";
    if (String(d.get("confirmacion")).trim().toLowerCase() !== usuario) {
      err.textContent = "Escribe tu usuario exactamente para confirmar."; return;
    }
    if (!(await confirmar("Se borrarán tu cuenta y todos tus datos. Esto no se puede deshacer. ¿Eliminar la cuenta?",
      "Eliminar definitivamente"))) return;
    try {
      await api.eliminarCuenta(String(d.get("password")), String(d.get("confirmacion")).trim().toLowerCase());
      fe.reset();
      toast("Tu cuenta fue eliminada");
      alSalir();
    } catch (e) { err.textContent = e.message; }
  });

  await Promise.all([pintarSesiones(cont.querySelector("#sesiones"), alSalir),
    pintarRecuperacion(cont.querySelector("#recuperacion"), usuario)]);
}

async function pintarSesiones(caja, alSalir) {
  try {
    const { sesiones } = await api.sesiones();
    caja.innerHTML = `<ul class="lista-sesiones">${sesiones.map((s) => `<li>
        <span>${s.actual ? "<strong>Esta sesión</strong>" : "Otra sesión"} · iniciada ${esc(fecha(s.creada))}${
          s.expira ? ` · vence ${esc(fecha(s.expira))}` : ""}</span>
        <button class="btn btn-sm btn-ghost" data-sid="${esc(s.id)}" data-actual="${s.actual}">Cerrar</button></li>`).join("")}</ul>
      ${sesiones.length > 1 ? '<button class="btn btn-sm btn-ghost" id="cerrar-otras">Cerrar las demás sesiones</button>' : ""}`;
    caja.querySelectorAll("[data-sid]").forEach((b) => b.addEventListener("click", async () => {
      await api.cerrarSesion(b.dataset.sid);
      if (b.dataset.actual === "true") { alSalir(); return; }
      toast("Sesión cerrada");
      pintarSesiones(caja, alSalir);
    }));
    caja.querySelector("#cerrar-otras")?.addEventListener("click", async () => {
      const r = await api.cerrarOtras();
      toast(`${r.cerradas} sesiones cerradas`);
      pintarSesiones(caja, alSalir);
    });
  } catch (e) { caja.innerHTML = `<p class="small">${esc(e.message)}</p>`; }
}

async function pintarRecuperacion(caja, usuario) {
  let estado;
  try { estado = await api.recuperacion(); } catch (e) { caja.innerHTML = `<p class="small">${esc(e.message)}</p>`; return; }
  if (!estado.disponible) {
    caja.innerHTML = '<p class="small muted">La recuperación con códigos todavía no está disponible. Intenta más tarde.</p>';
    return;
  }
  const resumen = !estado.activa
    ? '<p class="small"><strong>No tienes códigos.</strong> Si olvidas tu contraseña no podrás recuperar la cuenta.</p>'
    : estado.verificada
      ? `<p class="small"><span class="tag">Verificada</span> Te quedan ${estado.restantes} de 10 códigos.</p>`
      : '<p class="small"><span class="tag tag-aviso">Sin verificar</span> Escribe uno de tus códigos para activarlos.</p>';
  caja.innerHTML = `${resumen}
    <form id="f-codigos" class="form form-inline" novalidate>
      <label class="field">Contraseña<input name="password" type="password" autocomplete="current-password" required></label>
      <button class="btn btn-ghost">${estado.activa ? "Generar códigos nuevos" : "Generar códigos"}</button>
      <div class="form-error" role="alert"></div>
    </form>
    ${estado.activa && !estado.verificada ? formularioConfirmar() : ""}
    <div id="codigos-nuevos"></div>`;
  const f = caja.querySelector("#f-codigos");
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (estado.activa && !(await confirmar("Los códigos anteriores dejarán de servir. ¿Generar códigos nuevos?"))) return;
    try {
      const { codigos } = await api.generarCodigos(String(new FormData(f).get("password")));
      f.reset();
      mostrarCodigos(caja, codigos, usuario);
    } catch (e) { f.querySelector(".form-error").textContent = e.message; }
  });
  enlazarConfirmar(caja, usuario);
}

const formularioConfirmar = () => `<form id="f-confirmar" class="form form-inline" novalidate>
    <label class="field">Escribe uno de tus códigos<input name="codigo" autocomplete="off" spellcheck="false" required
      placeholder="XXXX-XXXX-XXXX"></label>
    <button class="btn btn-red">Verificar</button>
    <div class="form-error" role="alert"></div></form>`;

function enlazarConfirmar(caja, usuario) {
  const fc = caja.querySelector("#f-confirmar");
  fc?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      await api.confirmarCodigo(String(new FormData(fc).get("codigo")));
      toast("Recuperación verificada");
      pintarRecuperacion(caja, usuario);
    } catch (e) { fc.querySelector(".form-error").textContent = e.message; }
  });
}

function mostrarCodigos(caja, codigos, usuario) {
  const texto = `USFQ Schedule — códigos de recuperación de «${usuario}»\nCada código sirve una sola vez.\n\n${codigos.join("\n")}\n`;
  caja.querySelector("#codigos-nuevos").innerHTML = `<div class="notice">
      <p><strong>Guarda estos códigos ahora.</strong> No se volverán a mostrar.</p>
      <ol class="codigos">${codigos.map((c) => `<li><code>${esc(c)}</code></li>`).join("")}</ol>
      <div class="row"><button class="btn btn-sm btn-ghost" id="bajar-codigos">Descargar .txt</button></div>
    </div>${caja.querySelector("#f-confirmar") ? "" : formularioConfirmar()}`;
  caja.querySelector("#bajar-codigos").addEventListener("click", () =>
    descargar(`usfq-schedule-recuperacion-${usuario}.txt`, texto, "text/plain;charset=utf-8"));
  enlazarConfirmar(caja, usuario);
}

// ------------------------------------------------------------------ privacidad y términos (públicos)
export function vistaPrivacidad(app) {
  app.innerHTML = `<article class="card documento">
    <h1>Aviso de privacidad</h1>
    <p class="small muted">Actualizado el 26 de diciembre de 2026.</p>
    <h2>Qué guardamos</h2>
    <ul>
      <li><strong>Cuenta:</strong> usuario, nickname y un hash Argon2 de tu contraseña (nunca la contraseña).</li>
      <li><strong>Datos académicos que tú escribes:</strong> carrera principal, segunda carrera opcional, materias aprobadas, equivalencias declaradas,
        nivel de inglés, preferencias, horarios guardados y planes de carrera. Al quitar una segunda carrera,
        se conserva en privado el historial de aprobadas de esa combinación para recuperarlo si la reactivas.
        Se incluye en la exportación de la cuenta y se borra al eliminarla.</li>
      <li><strong>Mi semestre.</strong> Actividades, fechas, avisos, notas, ponderaciones, metas y asistencias
        que registres en tu cuenta. Puedes exportarlos y se borran al eliminar la cuenta.</li>
      <li><strong>Sesiones:</strong> un hash del identificador de sesión y su fecha de vencimiento (12 horas).</li>
      <li><strong>Recuperación:</strong> hashes de tus códigos de un solo uso. No pedimos correo ni teléfono.</li>
      <li><strong>Reportes</strong> que envíes sobre materias, requisitos, horarios o la aplicación.</li>
    </ul>
    <h2>Tu visita y tus simulaciones</h2>
    <p>Sin cuenta, el progreso, la agenda y los horarios duran hasta salir o recargar la pestaña.
      Puedes transferirlos a una cuenta nueva si aceptas la copia durante el registro. Para calcular
      resultados, enviamos a la API tu selección, carrera, materias y exoneraciones. Las preferencias de tema,
      idioma y avisos se guardan en este navegador. El CSV se lee aquí y solo se guardan los códigos
      que confirmes. Las notas del simulador de GPA se calculan en esta página.</p>
    <p>Si creas un enlace, quien lo tenga podrá leer materias, componentes, NRC, días y horas durante
      siete días. Puedes revocarlo o sustituirlo desde Mis horarios. El servidor guarda una huella del enlace.
      La comparación con un amigo ocurre en su navegador. El enlace excluye tu perfil, las aprobadas adicionales, la agenda y las calificaciones.
      La suscripción al calendario incluye solo las fechas públicas de grado. Si importas tu archivo personal,
      las actividades que exportes se guardarán en el calendario que elijas.</p>
    <p>Contamos por día solicitudes, tiempos y errores sin asociar esos totales a cuentas. Para limitar
      abusos usamos identificadores técnicos temporales. Descarga el resumen de progreso para MCP solo en
      un equipo de confianza. El archivo contiene información académica.</p>
    <h2>Qué no hacemos</h2>
    <ul>
      <li>No pedimos tu usuario ni tu contraseña institucional de la USFQ, y no nos conectamos a tu cuenta universitaria.</li>
      <li>No vendemos tus datos ni usamos publicidad o rastreadores de terceros.</li>
      <li>Gastón no usa servicios externos de inteligencia artificial: responde con el catálogo y el motor académico.</li>
      <li>La aplicación instalada no guarda tus datos personales en su caché sin conexión.</li>
    </ul>
    <h2>Dónde se guardan</h2>
    <p>En una base PostgreSQL de Supabase. La aplicación se sirve desde Vercel. Los registros técnicos no incluyen
      contraseñas, tokens ni el contenido de tus mensajes a Gastón.</p>
    <h2>Tus derechos</h2>
    <p>Desde <a href="#/perfil">tu perfil</a> puedes exportar tus datos en JSON, cerrar sesiones y eliminar tu cuenta.
      Al eliminarla se borran tu cuenta y tus datos; los reportes que enviaste se conservan sin tu usuario para
      corregir el catálogo. Las sesiones vencidas se borran automáticamente.</p>
    <h2>Administración</h2>
    <p>Las personas administradoras ven métricas agregadas y los reportes enviados, pero no tus contraseñas, tus
      materias aprobadas ni tus horarios. Toda acción administrativa queda registrada.</p>
  </article>`;
}

export function vistaTerminos(app) {
  app.innerHTML = `<article class="card documento">
    <h1>Términos de uso</h1>
    <p class="small muted">Vigentes desde el 14 de diciembre de 2026.</p>
    <ol>
      <li><strong>No es un sistema oficial.</strong> USFQ Schedule es un proyecto académico. Confirma NRC, cupos,
        vinculaciones, prerrequisitos y requisitos de graduación en los sistemas de la universidad antes de inscribirte.</li>
      <li><strong>Orientativo.</strong> Los planes de carrera y las proyecciones no garantizan oferta futura, cupos ni
        fechas de graduación. Las mallas extraídas automáticamente pueden tener errores: repórtalos.</li>
      <li><strong>Tu cuenta.</strong> Crea una cuenta propia con una contraseña que no uses en otro lugar, nunca la
        institucional. Guarda tus códigos de recuperación: sin ellos no podemos recuperar tu cuenta.</li>
      <li><strong>Uso aceptable.</strong> No intentes acceder a cuentas ajenas, saturar el servicio, extraer datos de
        forma automatizada ni eludir los límites de uso.</li>
      <li><strong>Datos académicos.</strong> El catálogo proviene de fuentes autorizadas. No se permite redistribuirlo.</li>
      <li><strong>Cambios.</strong> Si estos términos cambian, se publicará la fecha de la nueva versión aquí.</li>
    </ol>
  </article>`;
}
