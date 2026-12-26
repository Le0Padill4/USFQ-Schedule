// Preferencia visual del navegador. El icono instalado y el contenido del chat se conservan.
const estilos = [
  ["clasico", "Clásico", "assets/icons/gaston-180.png"],
  ["concentrado", "Estudioso", "assets/asistente/gaston-concentrado.png"],
  ["musica", "Con música", "assets/asistente/gaston-musica.png"],
  ["graduado", "Graduado", "assets/asistente/gaston-graduado.png"],
];

function vestir(raiz, id) {
  const [clave, , archivo] = estilos.find(([k]) => k === id) || estilos[0];
  raiz.dataset.estilo = clave;
  for (const foto of raiz.querySelectorAll(".gaston-figura, .asis-avatar")) {
    foto.querySelector("[data-avatar]")?.remove();
    if (clave === "clasico") continue;
    const imagen = document.createElement("source");
    imagen.dataset.avatar = clave;
    imagen.srcset = archivo;
    foto.prepend(imagen);
  }
}

export function instalarEstilos(raiz, guardado) {
  vestir(raiz, guardado.leer("estilo"));
  raiz.querySelector("#personalizar-gaston").onclick = e => personalizar(e.currentTarget);
  raiz.addEventListener("gaston:personalizar", e => personalizar(e.detail));
  function personalizar(origen) {
    if (document.querySelector("#estilos-gaston")) return;
    const dialogo = document.createElement("dialog");
    dialogo.id = "estilos-gaston";
    dialogo.setAttribute("aria-labelledby", "estilo-titulo");
    dialogo.innerHTML = `<h2 id="estilo-titulo">Personaliza a Gastón</h2>
      <p class="muted">Elige cómo se verá en la app en este navegador.</p>
      <div class="estilo-opciones" role="group" aria-label="Aspecto de Gastón">
        ${estilos.map(([k, nombre, imagen]) =>
          `<button type="button" data-estilo="${k}" aria-pressed="${k === raiz.dataset.estilo}">
            <img src="${imagen}" width="112" height="112" alt="">${nombre}
          </button>`).join("")}
      </div>
      <div class="row"><button type="button" class="btn btn-ghost" data-cancelar>Cancelar</button>
        <button type="button" class="btn btn-red" data-aplicar>Aplicar</button></div>`;
    const opciones = dialogo.querySelectorAll("[data-estilo]");
    let elegido = raiz.dataset.estilo;
    for (const boton of opciones) {
      if (boton.dataset.estilo === elegido) boton.autofocus = true;
      boton.onclick = () => {
        elegido = boton.dataset.estilo;
        opciones.forEach(b => b.setAttribute("aria-pressed", String(b === boton)));
      };
    }
    const salir = () => dialogo.close();
    dialogo.querySelector("[data-cancelar]").onclick = salir;
    dialogo.querySelector("[data-aplicar]").onclick = () => {
      vestir(raiz, elegido);
      guardado.escribir("estilo", elegido === "clasico" ? null : elegido);
      salir();
    };
    window.addEventListener("hashchange", salir);
    dialogo.onclose = () => {
      window.removeEventListener("hashchange", salir);
      dialogo.remove();
      if (origen.isConnected) {
        const destino = origen.getClientRects().length ? origen : raiz.querySelector("#asis-limpiar");
        destino?.focus({ preventScroll: true });
      }
    };
    document.body.append(dialogo);
    dialogo.showModal();
  }
}
