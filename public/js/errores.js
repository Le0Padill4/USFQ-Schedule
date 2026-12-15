// Reporte de errores con consentimiento: si la página falla, se ofrece revisar un reporte. Nada se envía
// automáticamente: el texto se precarga en «Reportar un problema», el estudiante lo edita y decide si lo envía.
// No se guarda en ningún almacenamiento ni va en la URL, y se borran correos y números largos.
let pendiente = null;
let avisado = false;

/** Quita datos que no deben viajar en un reporte (correos, números de 7 o más dígitos) y acorta el texto. */
export function limpiarError(texto) {
  return String(texto || "Error desconocido")
    .replace(/[^\s@]+@[^\s@]+\.[^\s@]+/g, "[correo]")
    .replace(/\d{7,}/g, "[número]")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 300);
}

/** Devuelve (y olvida) el error que el estudiante eligió reportar. */
export function tomarErrorPendiente() {
  const e = pendiente;
  pendiente = null;
  return e;
}

export function iniciarReporteErrores({ conSesion, ir }) {
  const ofrecer = (mensaje) => {
    if (avisado || !conSesion()) return;
    avisado = true; // una vez por carga de página
    const ruta = (location.hash.replace(/^#/, "").split("?")[0] || "/");
    const aviso = document.createElement("div");
    aviso.className = "aviso-version aviso-error";
    aviso.setAttribute("role", "alert");
    aviso.innerHTML = `<span>Algo falló en esta pantalla. ¿Quieres revisar un reporte para el equipo? Nada se envía sin tu
      confirmación.</span><button class="btn btn-sm btn-red" type="button" data-accion="revisar">Revisar reporte</button>
      <button class="btn btn-sm btn-ghost" type="button" data-accion="cerrar">Cerrar</button>`;
    aviso.addEventListener("click", (ev) => {
      const accion = ev.target.closest("button")?.dataset.accion;
      if (!accion) return;
      aviso.remove();
      if (accion === "revisar") {
        pendiente = { ruta, mensaje: limpiarError(mensaje) };
        ir("/reportar");
      }
    });
    document.body.append(aviso);
  };
  window.addEventListener("error", (ev) => {
    if (ev.filename && !ev.filename.startsWith(location.origin)) return; // extensiones u otros orígenes
    ofrecer(ev.message);
  });
  window.addEventListener("unhandledrejection", (ev) => {
    const r = ev.reason;
    if (r && typeof r === "object" && "estado" in r) return; // errores de la API: ya se muestran en pantalla
    ofrecer(r?.message || r);
  });
}
