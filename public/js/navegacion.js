// Una sola lista de enlaces. En pantallas estrechas, las rutas secundarias se abren con «Más».
const principales = new Set(["/panel", "/malla", "/generar", "/horarios"]);
const iconos = {
  "/clases": "M5 4h14v16H5zM8 8h8M8 12h8M8 16h4",
  "/oferta": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
  "/semestre": "M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2M7 3v4m10-4v4M3 10h18m-13 5 3 3 5-5",
  "/plan": "m2 8 10-5 10 5-10 5zM6 11v6q6 5 12 0v-6m4-3v8",
  "/perfil": "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2",
  "/admin": "M12 2 3 6v5q0 7 9 11 9-4 9-11V6zM8 12l3 3 5-6",
  sistema: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 2v20M15 6v12m3-10v8",
  claro: "M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5",
  oscuro: "M20.8 14A9.5 9.5 0 0 1 10 3.2 9.5 9.5 0 1 0 20.8 14Z",
  salir: "M10 4H4v16h6m-1-8h12m-5-5 5 5-5 5",
  flecha: "M4 12h16m-6-6 6 6-6 6",
  editar: "m4 16 13-13 4 4L8 20l-5 1zM14 6l4 4",
  clave: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2",
  "/panel": "M3 10l9-7 9 7v10h-6v-7H9v7H3z",
  "/malla": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  "/generar": "M12 2l2.8 7.2L22 12l-7.2 2.8L12 22l-2.8-7.2L2 12l7.2-2.8z",
  "/horarios": "M4 5h16v16H4zM8 3v4M16 3v4M4 10h16M8 14h2M14 14h2M8 17h2",
  avance: "M4 19v-5m5 5V9m5 10v-8m5 8V4",
  mas: "M4 7h16M4 12h16M4 17h16",
};
export function icono(r) {
  return '<svg class="icono-movil" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" aria-hidden="true"><path d="' + iconos[r] + '"/></svg>';
}
// En WebKit un toque en otro enlace puede quitar el foco sin indicar un destino.
// Cerrar en ese momento ocultaría el enlace antes del clic que debe activarlo.
function cerrarDesdeFuera(evento) {
  const boton = document.querySelector('#nav-mas[aria-expanded="true"]');
  if (boton && !boton.closest("nav").contains(evento.target)) boton.setAttribute("aria-expanded", "false");
}

// Se mueven los controles originales, con sus listeners y el tema/idioma actuales.
// Al salir desaparece «Más» y los dos botones vuelven a la cabecera.
let ubicarPreferencias;
function preferenciasAdaptables(nav) {
  const controles = document.querySelector(".preferencias-ui");
  const usuario = document.getElementById("user-chip");
  const movil = matchMedia("screen and (max-width: 720px)");
  function ubicar() {
    const menu = movil.matches && nav.querySelector("#nav-extra");
    const foco = document.activeElement;
    if (menu && !menu.contains(controles)) {
      menu.append(controles);
      if (controles.contains(foco)) nav.querySelector("#nav-mas").focus({preventScroll:true});
    } else if (!menu && controles.parentNode !== usuario.parentNode) {
      usuario.before(controles);
      if (controles.contains(foco)) foco.focus({preventScroll:true});
    }
  }
  movil.addEventListener("change", ubicar);
  window.addEventListener("usfq:sesion", ubicar);
  return ubicar;
}

export function pintarNavegacion(nav, enlaces, ruta) {
  ubicarPreferencias ??= preferenciasAdaptables(nav);
  document.addEventListener("pointerdown", cerrarDesdeFuera, true);
  document.addEventListener("focusin", cerrarDesdeFuera, true);
  const actual = ruta.split("?")[0];
  const ingles = document.documentElement.lang === "en";
  const cortos = ingles ? {"/panel":"Home", "/malla":"Courses", "/horarios":"Saved"} : {"/horarios":"Horarios"};
  const enlace = ([r, t]) => '<a href="#' + r + '"' + (actual === r ? ' aria-current="page"' : '') + '>' +
    (iconos[r] ? icono(r) : '') + (cortos[r]
      ? '<span class="texto-amplio">' + t + '</span><span class="solo-movil">' + cortos[r] + '</span>'
      : '<span>' + t + '</span>') + '</a>';
  const otros = enlaces.filter(([r]) => !principales.has(r));
  const texto = ingles ? "More" : "Más";
  nav.innerHTML = enlaces.filter(([r]) => principales.has(r)).map(enlace).join("") +
    '<button type="button" id="nav-mas" aria-expanded="false" aria-controls="nav-extra"' +
    (otros.some(([r]) => r === actual) ? ' class="actual"' : '') + '>' + icono("mas") + texto + '</button>' +
    '<div id="nav-extra">' + otros.map(enlace).join("") + '</div>';
  ubicarPreferencias();
  const boton = nav.querySelector("#nav-mas");
  const abierto = () => boton.getAttribute("aria-expanded") === "true";
  boton.onclick = () => {
    boton.setAttribute("aria-expanded", String(!abierto()));
    if (abierto()) {
      nav.querySelector("#nav-extra").scrollTop = 0;
      nav.querySelector("#nav-extra a")?.focus({preventScroll:true});
    }
  };
  nav.onkeydown = (e) => {
    if (abierto() && e.key === "Escape") {
      boton.setAttribute("aria-expanded", "false");
      boton.focus({preventScroll:true});
    }
  };
  nav.onclick = (e) => {
    if (e.target.closest("a") && abierto()) {
      boton.setAttribute("aria-expanded", "false");
      boton.focus({preventScroll:true});
    }
  };
}
