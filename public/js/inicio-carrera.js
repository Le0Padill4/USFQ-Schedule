import {opcionesCarrera} from "./doble-carrera.js";
import {esc} from "./ui.js";

// Al pasar de una lista larga al siguiente paso, el navegador puede mantener
// el desplazamiento en el mismo nodo <main>. El título es el nuevo punto de partida.
export function iniciarPaso(app) {
  const titulo = app.querySelector("h1");
  titulo.tabIndex = -1;
  titulo.focus({preventScroll: true});
  window.scrollTo({top: 0, behavior: "instant"});
}

export function elegirSegunda(form, malla, carreras, activa) {
  const zona = form.querySelector("#inicio-doble");
  if (activa) {
    zona.innerHTML = `<summary>Segunda carrera · ${esc(activa)}</summary>
      <p class="small">Al terminar podrás cambiarla en Perfil y revisar sus aprobadas en Malla.</p>`;
    return;
  }
  const buscar = zona.querySelector("#inicio-buscar");
  const elegir = zona.querySelector("#inicio-segunda");
  const resumen = zona.querySelector("summary");
  const aviso = zona.querySelector("[role=status]");
  const actualizar = () => {
    resumen.textContent = elegir.value ? "Segunda carrera · " + elegir.value : "¿Estudias otra carrera?";
    aviso.textContent = elegir.value
      ? "Marca sus materias exclusivas en Malla. Confirma la combinación con tu coordinación."
      : elegir.disabled ? "No hay coincidencias compatibles." : "Puedes añadirla después en Perfil.";
  };
  const listar = () => {
    const opciones = opcionesCarrera(malla, carreras, buscar.value.trim()).filter(c => !c.motivo);
    elegir.innerHTML = '<option value="">Solo mi carrera principal</option>' +
      opciones.map(c => `<option value="${esc(c.id)}">${esc(c.id)} · ${esc(c.titulo)}</option>`).join("");
    elegir.disabled = !opciones.length;
    actualizar();
  };
  buscar.oninput = listar;
  buscar.onkeydown = e => {
    if (e.key === "Enter") {
      e.preventDefault();
      if (!elegir.disabled) elegir.focus();
    }
  };
  elegir.onchange = actualizar;
  listar();
}

// Leer la revisión cuando el estudiante activa la opción. Nunca sobrescribir una
// selección hecha en otra pestaña mientras estaba terminando el primer ingreso.
export function prepararGuardado(form, api, carrera) {
  const zona = form.querySelector("#inicio-doble");
  if (!zona.querySelector("select")) return async () => {};
  let estado;
  const consultar = () => api.segundaCarrera().catch(() => null);
  zona.addEventListener("toggle", () => { if (zona.open) estado ??= consultar(); });
  return async id => {
    if (!id) return;
    const datos = await (estado ?? consultar());
    if (!datos || datos.carrera !== carrera || (datos.segunda_carrera && datos.segunda_carrera !== id)) {
      estado = null;
      throw new Error("Revisa tu segunda carrera en Perfil. Puedes continuar solo con la principal.");
    }
    if (datos.segunda_carrera === id) return;
    estado = null;
    const guardada = await api.guardarSegunda({carrera, revision: datos.revision, segunda_carrera: id});
    estado = Promise.resolve(guardada);
  };
}
