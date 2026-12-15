// Registro del service worker, actualización controlada e instalación. No guarda datos de la cuenta.
import { t } from "./i18n.js";

let aviso = null;

function ofrecerActualizacion(reg) {
  if (!reg.waiting || aviso) return;
  aviso = document.createElement("div");
  aviso.className = "aviso-version";
  aviso.setAttribute("role", "status");
  aviso.innerHTML = `<span>${t("pwa.nueva")}</span><button class="btn btn-sm btn-red" type="button">${t("pwa.actualizar")}</button>`;
  aviso.querySelector("button").addEventListener("click", () => {
    aviso.querySelector("button").disabled = true;
    reg.waiting?.postMessage({ tipo: "ACTUALIZAR" });
  });
  document.body.append(aviso);
}

export function iniciarPwa() {
  if (!("serviceWorker" in navigator) || !window.isSecureContext) return;
  let recargando = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (recargando || !aviso) return; // solo recarga si el usuario pidió actualizar
    recargando = true;
    location.reload();
  });
  window.addEventListener("load", async () => {
    try {
      const reg = await navigator.serviceWorker.register("sw.js");
      ofrecerActualizacion(reg);
      reg.addEventListener("updatefound", () => {
        reg.installing?.addEventListener("statechange", () => {
          if (navigator.serviceWorker.controller) ofrecerActualizacion(reg);
        });
      });
      setInterval(() => reg.update().catch(() => undefined), 60 * 60 * 1000);
    } catch (e) {
      console.warn("Service worker no registrado", e);
    }
  });
  // Instalación: el botón solo aparece cuando el navegador lo permite.
  const boton = document.getElementById("instalar");
  let evento = null;
  window.addEventListener("beforeinstallprompt", (ev) => {
    ev.preventDefault();
    evento = ev;
    if (boton) boton.hidden = false;
  });
  boton?.addEventListener("click", async () => {
    if (!evento) return;
    evento.prompt();
    await evento.userChoice.catch(() => undefined);
    evento = null;
    boton.hidden = true;
  });
  window.addEventListener("appinstalled", () => { if (boton) boton.hidden = true; });
}
