// Una sola lista de enlaces. En pantallas estrechas, las rutas secundarias se abren con «Más».
const iconos = {
  "/panel": "M3 10l9-7 9 7v10h-6v-7H9v7H3z",
  "/malla": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  "/generar": "M12 2l2.8 7.2L22 12l-7.2 2.8L12 22l-2.8-7.2L2 12l7.2-2.8z",
  "/horarios": "M4 5h16v16H4zM8 3v4M16 3v4M4 10h16M8 14h2M14 14h2M8 17h2",
  mas: "M4 7h16M4 12h16M4 17h16",
};
function icono(r) {
  return '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" aria-hidden="true"><path d="' + iconos[r] + '"/></svg>';
}
// En WebKit un toque en otro enlace puede quitar el foco sin indicar un destino.
// Cerrar en ese momento ocultaría el enlace antes del clic que debe activarlo.
function cerrarDesdeFuera(evento) {
  const boton = document.querySelector('#nav-mas[aria-expanded="true"]');
  if (boton && !boton.closest("nav").contains(evento.target)) boton.setAttribute("aria-expanded", "false");
}
export function pintarNavegacion(nav, enlaces, ruta) {
  document.addEventListener("pointerdown", cerrarDesdeFuera, true);
  document.addEventListener("focusin", cerrarDesdeFuera, true);
  const actual = ruta.split("?")[0];
  const enlace = ([r, t]) => '<a href="#' + r + '"' + (actual === r ? ' aria-current="page"' : '') + '>' +
    (iconos[r] ? icono(r) : '') + '<span>' + t + '</span></a>';
  const otros = enlaces.filter(([r]) => !iconos[r]);
  const texto = document.documentElement.lang === "en" ? "More" : "Más";
  nav.innerHTML = enlaces.filter(([r]) => iconos[r]).map(enlace).join("") +
    '<button type="button" id="nav-mas" aria-expanded="false" aria-controls="nav-extra"' +
    (otros.some(([r]) => r === actual) ? ' class="actual"' : '') + '>' + icono("mas") + texto + '</button>' +
    '<div id="nav-extra">' + otros.map(enlace).join("") + '</div>';
  const boton = nav.querySelector("#nav-mas");
  const abierto = () => boton.getAttribute("aria-expanded") === "true";
  boton.onclick = () => {
    boton.setAttribute("aria-expanded", String(!abierto()));
    if (abierto()) nav.querySelector("#nav-extra a")?.focus();
  };
  nav.onkeydown = (e) => {
    if (abierto() && e.key === "Escape") {
      boton.setAttribute("aria-expanded", "false");
      boton.focus();
    }
  };
  nav.onclick = (e) => {
    if (e.target.closest("a") && abierto()) {
      boton.setAttribute("aria-expanded", "false");
      boton.focus();
    }
  };
}
