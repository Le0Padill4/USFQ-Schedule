// Vista de solo lectura del contrato de ServicioAcademico. El motor decide la elegibilidad.
import {incierta} from "./academico.js";

const confirmar = "Confirma los requisitos con tu coordinación.";

function gruposValidos(m) {
  // Un grupo ilegible invalida la expresión completa. Eliminarlo relajaría la regla.
  if (!Array.isArray(m.grupos) || m.grupos.some(g => !Array.isArray(g) || !g.length ||
      g.some(c => typeof c !== "string" || !c.trim()))) return false;
  if (!m.grupos.length) return !m.requisito && m.estado_requisito !== "publicado";
  return !["no_interpretable", "no_consultado"].includes(m.estado_requisito);
}

function estadoMateria(m) {
  if (m.marcador) return "Casilla por confirmar";
  if (m.estado === "aprobada") return m.origen === "equivalencia" ? "Equivalencia declarada" : "Aprobada";
  if (m.estado === "exonerada") return "Exonerada";
  if (incierta(m)) return "Por verificar";
  return m.estado === "habilitada" ? "Disponible" : m.estado === "bloqueada" ? "Bloqueada" : "Pendiente";
}

function condicion([, clave, nivel], eleg) {
  let nombre = "Condición de la malla", cumplida;
  if (clave === "ESLEXO") {
    nombre = "Exoneración de inglés de nivel " + nivel + " o superior";
    if (Number.isInteger(eleg?.ingles_exonerado)) cumplida = eleg.ingles_exonerado >= Number(nivel);
  } else if (clave === "GREXO" && nivel === "1") {
    nombre = "Exoneración de prerrequisito por posgrado";
    if (typeof eleg?.exoneracion_posgrado === "boolean") cumplida = eleg.exoneracion_posgrado;
  }
  const estado = cumplida === undefined ? "Por verificar" :
    cumplida ? "Cumplida según lo declarado" : "No cumplida según lo declarado";
  return {tipo: "condicion", nombre, estado};
}

/**
 * Conserva el orden de la malla y devuelve un solo nivel por consulta.
 * Cada grupo es obligatorio (Y) y sus códigos son alternativas (O).
 * Los ancestros son los códigos anteriores al actual, solo en esta rama.
 */
export function crearArbol(malla, eleg) {
  const incompatible = eleg && (eleg.carrera !== malla.carrera || eleg.version !== malla.version);
  const aviso = incompatible ? "La carrera o la versión de la malla cambió. Actualiza para ver tu avance." : "";
  const avance = incompatible ? null : eleg;
  const estados = new Map(avance?.materias?.map(m => [m.codigo, m]));
  const materias = malla.materias.map(m => {
    // Los requisitos provienen de la malla completa, nunca del filtro ni de los grupos que faltan.
    const progreso = estados.get(m.codigo);
    return {...progreso, ...m, estado: progreso?.estado ?? m.estado,
      marcador: m.marcador || m.estado_requisito === "casilla",
      grupos: gruposValidos(m) ? m.grupos.map(g => [...g]) : null};
  });
  const mapa = new Map(materias.map(m => [m.codigo, m]));
  const inverso = new Map();
  for (const m of materias) {
    if (m.marcador) continue;
    for (const grupo of m.grupos || []) {
      for (const c of grupo) {
        if (!inverso.has(c)) inverso.set(c, new Set());
        inverso.get(c).add(m.codigo);
      }
    }
  }

  function nodo(codigo, ancestros = []) {
    const m = mapa.get(codigo);
    const base = {codigo, nombre: m?.nombre || codigo, aviso, grupos: [], notas: {},
      dependientes: [...(inverso.get(codigo) || [])]};
    if (ancestros.includes(codigo)) {
      return {...base, tipo: "ciclo", estado: "Por verificar", dependientes: [],
        aviso: "Hay un ciclo en esta rama. " + confirmar};
    }
    if (!m) {
      const regla = /^([A-Z]+)>=(\d+)$/.exec(codigo);
      if (regla) return {...base, ...condicion(regla, avance)};
      return {...base, tipo: "externo", nombre: "Materia fuera de la malla",
        estado: avance?.aprobadas?.includes(codigo) ? "Registrada en tu avance" : "Por verificar"};
    }
    const avisos = [aviso, m.ajuste_regla, m.motivo];
    if (m.marcador) avisos.push("Elige la materia concreta para verificar sus requisitos.");
    else if (incierta(m) && !(m.estado === "desconocida" && m.motivo)) avisos.push(confirmar);
    return {...base, tipo: m.marcador ? "marcador" : "materia", estado: estadoMateria(m),
      aviso: avisos.filter(Boolean).join(" "), grupos: m.marcador ? [] : (m.grupos || []).map(g => [...g]),
      notas: {...m.notas_minimas}};
  }

  return {materias, nodo};
}
