import {esc} from "./ui.js";
import {mismoContexto} from "./doble-carrera.js";

// La malla principal de la sesión sigue alimentando el resto de las vistas.
// El segundo informe es individual. El informe combinado pertenece al generador.
export async function cargarMallas(api, {malla, eleg, progreso, periodo}) {
  const datos = {principal:{malla, eleg, progreso}, segunda:null};
  let perfil;
  try {
    perfil = await api.segundaCarrera();
    if (perfil.carrera !== malla.carrera) throw new Error("Tu carrera cambió. Vuelve a cargar la malla.");
    if (!perfil.segunda_carrera) return datos;
    const [otra, doble] = await Promise.all([
      api.malla(perfil.segunda_carrera),
      api.elegibilidadDoble(periodo, perfil.segunda_carrera, perfil.aprobadas_segunda),
    ]);
    const avance = doble.progreso_segunda;
    if (!avance || doble.carrera !== perfil.carrera || doble.version !== malla.version ||
        !mismoContexto(perfil, doble) || otra.carrera !== perfil.segunda_carrera ||
        avance.carrera !== otra.carrera || avance.version !== otra.version) {
      throw new Error("Las versiones de las mallas no coinciden.");
    }
    datos.segunda = {malla:otra, eleg:avance, progreso:{aprobadas:perfil.aprobadas_segunda}};
    datos.perfil = perfil;
    datos.avisos = doble.avisos || [];
  } catch (e) {
    if (e.estado === 401 || e.estado === 403 || (perfil && perfil.carrera !== malla.carrera)) throw e;
    datos.noDisponible = true;
  }
  return datos;
}

function resumen({malla, eleg}, seleccionada) {
  const {aprobados, total} = eleg.creditos;
  const materias = eleg.conteo.aprobada;
  const porcentaje = total ? Math.round(100 * aprobados / total) : 0;
  const cantidad = materias === 1 ? "1 aprobada" : materias + " aprobadas";
  return `<button type="button" data-malla-carrera="${esc(malla.carrera)}" aria-pressed="${seleccionada}">
    <span class="md-codigo">${esc(malla.carrera)} <span>${porcentaje} %</span></span>
    <progress class="md-barra" aria-hidden="true" value="${porcentaje}" max="100"></progress>
    <span class="md-cifras"><span>${aprobados}/${total} cr.</span> <span>${cantidad}</span></span>
    <span class="sr-only">${esc(malla.titulo)}</span>
  </button>`;
}

export function selectorMallas({principal, segunda, noDisponible}, carrera) {
  const actual = segunda?.malla.carrera === carrera ? segunda : principal;
  return `<div class="md-encabezado">
    <h1>Malla<span class="texto-amplio"> curricular</span></h1>
    <a href="#/perfil?ver=segunda">${segunda || noDisponible ? "Mis carreras" : "Añadir segunda carrera"}</a>
  </div>
  ${noDisponible ? `<p class="notice">No se pudo consultar la segunda carrera.
    <button type="button" class="btn btn-sm btn-ghost" data-reintentar-mallas>Reintentar</button></p>` : ""}
  ${segunda ? `<div role="group" aria-label="Avance por carrera" class="md-mallas">
      ${resumen(principal, actual === principal)}${resumen(segunda, actual === segunda)}
    </div>
    <p class="md-titulo">${esc(actual.malla.titulo)}</p>` : ""}`;
}

export function contextoMateria({principal, segunda, avisos}, carrera, codigo) {
  const activa = [principal, segunda].find(v => v?.malla.carrera === carrera);
  const materia = activa?.eleg.materias.find(m => m.codigo === codigo);
  if (!materia) return null;
  const compartida = activa === segunda && principal.eleg.materias.some(m => m.codigo === codigo);
  return {
    materia, compartida, secundaria: activa === segunda,
    aviso: compartida ? avisos.find(a => a.codigo === codigo)?.mensaje : null,
    aprobadas: new Set(activa.progreso.aprobadas),
    equivalencias: activa.progreso.equivalencias || {},
  };
}
