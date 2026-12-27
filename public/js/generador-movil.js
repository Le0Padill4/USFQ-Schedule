import {confirmar} from "./ui.js";

// Un solo borrador en memoria. No se serializa ni se envía junto con el perfil.
// La referencia de sesión cambia incluso al entrar de nuevo con el mismo nombre.
let borrador = null;
export function hayBorrador() { return borrador !== null; }
window.addEventListener("usfq:salir", () => { borrador = null; });

export function recuperarBorrador(estado, pareja) {
  if (borrador && (borrador.sesion !== estado.sesion || borrador.carrera !== estado.perfil.carrera ||
      borrador.periodo !== estado.periodo || borrador.revision !== pareja?.revision)) borrador = null;
  return borrador;
}

const camposBloque = ["tipo", "dia", "inicio", "fin"];
function leerBloque(fila) {
  return Object.fromEntries(camposBloque.map(c => [c, fila.querySelector(`[data-${c}]`).value]));
}

function restaurar(f, datos, agregarBloque) {
  for (const control of f.querySelectorAll("#gen-preferencias [name]")) {
    const valores = datos.preferencias.getAll(control.name);
    if (control.type === "checkbox") control.checked = valores.includes(control.value);
    else if (valores.length) control.value = valores[0];
  }
  for (const bloque of datos.bloques) {
    const fila = agregarBloque();
    for (const c of camposBloque) fila.querySelector(`[data-${c}]`).value = bloque[c];
    fila.dispatchEvent(new Event("input"));
  }
  for (const id of datos.grupos) f.querySelector("#" + id)?.setAttribute("aria-expanded", "true");
}

// Los controles de escritorio y del celular son los mismos. Al girar no se
// vuelven a solicitar datos ni se reemplazan nodos del formulario.
export function conectarPasos(f, {estado, pareja, doble, datos, agregarBloque, movil, reiniciar, invalidar}) {
  const pagina = f.parentElement;
  const resultados = pagina.nextElementSibling;
  const pasos = [...pagina.querySelectorAll("[data-paso-gen]")];
  const ajustes = f.querySelector("#gen-ajustes");
  const [materias, , opciones] = pasos;
  const grupos = [...f.querySelectorAll("[data-grupo-gen]")];
  const sesion = estado.sesion;
  const carrera = estado.perfil.carrera;
  const periodo = estado.periodo;
  let editado = !!datos;
  let salir = false;
  if (datos) restaurar(f, datos, agregarBloque);
  const mostrar = (paso, enfocar = true) => {
    if (paso === "resultados" && !resultados.childElementCount) paso = "materias";
    pagina.dataset.paso = paso;
    opciones.disabled = !resultados.childElementCount;
    for (const boton of pasos) {
      if (paso === boton.dataset.pasoGen) boton.setAttribute("aria-current", "step");
      else boton.removeAttribute("aria-current");
    }
    ajustes.textContent = paso === "preferencias" ? "Volver a materias" : "Preferencias";
    const foco = paso === "resultados" ? resultados : paso === "preferencias" ? f.querySelector("#agregar-franja") : materias;
    if (enfocar && movil.matches) {
      foco.focus({preventScroll:true});
      pagina.scrollIntoView({block:"start", behavior:"instant"});
    }
  };
  for (const boton of pasos) boton.onclick = () => mostrar(boton.dataset.pasoGen);
  ajustes.onclick = () => mostrar(pagina.dataset.paso === "preferencias" ? "materias" : "preferencias");
  grupos.forEach(b => {
    b.onclick = () => b.setAttribute("aria-expanded", String(b.getAttribute("aria-expanded") !== "true"));
  });
  const mostrarPreferencia = control => {
    control.closest(".gen-grupo")?.querySelector("button")?.setAttribute("aria-expanded", "true");
    mostrar("preferencias", false);
  };
  // Si hay errores, el navegador debe poder enfocar el campo nativo invalidado.
  f.addEventListener("invalid", e => mostrarPreferencia(e.target), true);
  const editar = () => { editado = true; };
  pagina.addEventListener("input", editar);
  pagina.addEventListener("change", editar);
  pagina.addEventListener("click", e => {
    if (e.target.closest("#gen-doble, #gen-una, #agregar-franja, #franjas-personales button")) editar();
  });
  const cambio = e => {
    // Buscar o filtrar no modifica la solicitud que se generó.
    if (e.target.closest(".tabla-materias, #gen-bloques, #gen-preferencias")) invalidar();
  };
  f.addEventListener("input", cambio);
  f.addEventListener("change", cambio);
  f.querySelector("#agregar-franja").addEventListener("click", invalidar);
  // En escritorio se ven todos los controles. Si se gira el equipo después
  // de editar, abrir la sección correcta, nunca resultados ya descartados.
  pagina.addEventListener("focusin", e => {
    if (movil.matches || !e.target.matches("input, select, button")) return;
    if (e.target.closest("#gen-preferencias, #gen-bloques")) mostrarPreferencia(e.target);
    else if (e.target.closest("#gen-materias, #gen-carreras")) mostrar("materias", false);
  });
  const descartar = f.querySelector("#descartar-borrador");
  descartar.onclick = async () => {
    const aviso = "¿Descartar las materias, los bloques y los ajustes de esta búsqueda? Conservarás tus preferencias y horarios guardados.";
    if (!(await confirmar(aviso, "Reiniciar")) || !f.isConnected) return;
    salir = true;
    borrador = null;
    invalidar();
    reiniciar();
  };
  window.addEventListener("usfq:antes-vista", () => {
    if (salir || !f.isConnected || sesion !== estado.sesion || !editado) return;
    const preferencias = new FormData();
    for (const campo of f.querySelectorAll("#gen-preferencias [name]")) {
      if (campo.type !== "checkbox" || campo.checked) preferencias.append(campo.name, campo.value);
    }
    borrador = {
      sesion, periodo, carrera, revision:pareja?.revision, seleccion:doble.seleccion(),
      preferencias, bloques:[...f.querySelector("#franjas-personales").children].map(leerBloque),
      grupos:grupos.filter(b => b.getAttribute("aria-expanded") === "true").map(b => b.id),
      paso:pagina.dataset.paso, y:window.scrollY, movil:movil.matches,
      detalles:[...resultados.querySelectorAll('[data-detalle-gen][aria-expanded="true"]')]
        .map(b => b.getAttribute("aria-controls")),
    };
  }, {once:true});
  mostrar("materias", false);
  return {
    resultados() { editar(); mostrar("resultados"); },
    enfocarResultados() {
      if (movil.matches && pagina.dataset.paso === "resultados") pagina.scrollIntoView({block:"start", behavior:"instant"});
    },
    sustituir() {
      editar();
      mostrarPreferencia(f.elements.excluidos);
      f.elements.excluidos.focus();
      f.elements.excluidos.scrollIntoView({block:"center"});
    },
    retomar() {
      if (!datos && !resultados.childElementCount) return;
      mostrar(datos?.paso || "resultados", false);
      if (!datos || datos.movil !== movil.matches || datos.paso !== pagina.dataset.paso) return;
      for (const boton of resultados.querySelectorAll("[data-detalle-gen]")) {
        if (datos.detalles.includes(boton.getAttribute("aria-controls"))) boton.setAttribute("aria-expanded", "true");
      }
      // La malla y todos los bloques ya están montados. Evitar un desplazamiento
      // diferido que podría interrumpir la siguiente interacción.
      window.scrollTo({top:datos.y, behavior:"instant"});
    },
  };
}

export function conectarDetalle(caja) {
  const boton = caja.querySelector("[data-detalle-gen]");
  const ampliar = caja.querySelector("[data-ampliar-horario]");
  const editar = caja.querySelector("[data-abrir]");
  if (ampliar) {
    const acciones = ampliar.parentElement;
    const guardar = caja.querySelector("[data-guardar]");
    guardar.before(ampliar);
    if (editar) acciones.prepend(editar);
    ampliar.lastChild.textContent = " Ver horario";
  }
  boton.onclick = () => boton.setAttribute("aria-expanded", String(boton.getAttribute("aria-expanded") !== "true"));
}
