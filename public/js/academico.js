// Cálculos locales sin acceso a red ni a datos de sesión. El motor del servidor es la
// única autoridad sobre la elegibilidad para el generador. Fuentes en docs/estudios_v3.md.
export const MAX_BYTES = 65536;
export const NOTAS = Object.freeze({
  A: 4, B: 3, C: 2, D: 1, F: 0, N: 0, P: null, "P-": null, "P+": null,
  W: null, R: null, RT: null, I: null, H: null, AU: null,
});

export function leerHistorial(texto, materias) {
  // Subconjunto de CSV de una columna. No copiar, registrar ni mostrar texto no reconocido.
  if (typeof texto !== "string" || texto.length > MAX_BYTES) throw new Error("Archivo demasiado grande.");
  const filas = texto.trim().split(/\r\n?|\n/);
  if (!/^c[oó]digo$/i.test(filas.shift()) || filas.length === 0 || filas.length > 300)
    throw new Error("Usa la cabecera codigo y entre 1 y 300 filas de materias aprobadas.");
  const permitidos = new Set(materias.filter(m => !m.marcador).map(m => m.codigo));
  return filas.map((fila, i) => {
    const codigo = fila.trim().toUpperCase().replace(/^([A-Z]{2,5})\s*(\d{4}[A-Z]?)$/, "$1 $2");
    if (fila.length > 64 || !/^[A-Z0-9][A-Z0-9 /-]*$/.test(codigo))
      throw new Error(`Revisa la fila ${i + 2}. Solo se aceptan códigos en una columna.`);
    return permitidos.has(codigo) ? codigo : "";
  });
}

export function calcularGpa(filas, meta = null) {
  if (meta !== null && (!Number.isFinite(meta) || meta < 0 || meta > 4)) throw new Error("Meta fuera de escala.");
  const grupos = new Map(["anterior", "actual", "futuro"].map(k => [k, {puntos: 0, creditos: 0}]));
  for (const {periodo, creditos, nota} of filas) {
    const g = grupos.get(periodo);
    if (!g || !Object.hasOwn(NOTAS, nota) || !Number.isFinite(creditos) || creditos < 0 || creditos > 999)
      throw new Error("Revisa créditos y notas.");
    if (NOTAS[nota] === null) continue;
    g.creditos += creditos;
    g.puntos += creditos * NOTAS[nota];
  }
  const [a, b, c] = grupos.values();
  const acumulados = a.creditos + b.creditos;
  const total = acumulados + c.creditos;
  const puntos = a.puntos + b.puntos;
  return {
    actual: b.creditos ? b.puntos / b.creditos : null,
    acumulado: acumulados ? puntos / acumulados : null,
    simulado: c.creditos ? (puntos + c.puntos) / total : null,
    necesario: c.creditos && meta !== null ? (meta * total - puntos) / c.creditos : null,
    acumulados, futuros: c.creditos,
  };
}

export const completa = m => ["aprobada", "exonerada"].includes(m.estado);
export const incierta = m => m.estado === "desconocida" || !!m.ajuste_regla ||
  ["no_interpretable", "no_consultado"].includes(m.estado_requisito) || !Array.isArray(m.grupos);
export const suma = ms => ms.reduce((n, m) => n + m.creditos, 0);

export function rutaCritica(materias) {
  // Cadena obligatoria más larga del subgrafo pendiente. Los OR no fuerzan
  // cursar una alternativa concreta. Una componente cíclica no se presenta como ruta.
  const pendientes = materias.filter(m => !completa(m) && !incierta(m) && !m.marcador);
  const hijos = new Map(pendientes.map(m => [m.codigo, []]));
  const grado = new Map(pendientes.map(m => [m.codigo, 0]));
  for (const m of pendientes) {
    for (const grupo of m.grupos) {
      if (grupo.length !== 1 || !hijos.has(grupo[0])) continue;
      hijos.get(grupo[0]).push(m.codigo);
      grado.set(m.codigo, grado.get(m.codigo) + 1);
    }
  }
  const cola = [...grado.keys()].filter(c => grado.get(c) === 0);
  const rutas = new Map(cola.map(c => [c, [c]]));
  let mejor = [];
  for (const codigo of cola) {
    const ruta = rutas.get(codigo);
    if (ruta.length > mejor.length) mejor = ruta;
    for (const hijo of hijos.get(codigo)) {
      if ((rutas.get(hijo)?.length ?? 0) <= ruta.length) rutas.set(hijo, [...ruta, hijo]);
      grado.set(hijo, grado.get(hijo) - 1);
      if (!grado.get(hijo)) cola.push(hijo);
    }
  }
  return mejor.length > 1 ? mejor : [];
}

export function auditar(materias) {
  // Tramos orientativos, sin doble conteo. Colegio General puede solaparse con
  // especialización. Nunca se deduce el cumplimiento de Writing Intensive o titulación.
  const grupos = {"Obligatorias de la malla": [], "Electivas y optativas": [], "Colegio General": [],
    "Inglés": [], "Requisitos especiales": [], "Otras casillas por confirmar": []};
  for (const m of materias) {
    const c = m.codigo;
    let categoria = "Obligatorias de la malla";
    if (/^ESL[ -]/.test(c)) categoria = "Inglés";
    else if (esFinal(m) || /coloquios|internado rotativo/i.test(m.nombre)) categoria = "Requisitos especiales";
    else if (/electiva|optativa/i.test(m.nombre) || /OPT|ELECT/.test(c)) categoria = "Electivas y optativas";
    else if (/^(ESP 1001|ARL 100[12]|ARL 2001|PRC 2000|GST 0010|DEP 0010|ARTE|CCSS|HUM|CIENCIAS|LIT\/ ?FIL|CG )/.test(c))
      categoria = "Colegio General";
    else if (m.marcador) categoria = "Otras casillas por confirmar";
    grupos[categoria].push(m);
  }
  const cubiertos = suma(materias.filter(completa));
  return {grupos, cubiertos, pendientes: suma(materias) - cubiertos, revisar: materias.filter(incierta)};
}

function esFinal(m) {
  return /^PAS | \d99[12]E?$/.test(m.codigo) ||
    /pasem|titulaci[oó]n|integrador|evaluaci[oó]n integral|trabajo final/i.test(m.nombre);
}

export function incompatibilidadDoble(origen, destino) {
  if ([origen, destino].some(m => /^(medicina( humana)?|odontolog[ií]a|.*veterinaria)$/i.test(m.titulo.trim())))
    return "El manual excluye Medicina, Odontología y Veterinaria de la segunda carrera simultánea.";
  if ([origen, destino].some(m => !/\bpresencial\b/i.test(m.modalidad)))
    return "Se requieren dos carreras presenciales. No se pudo comprobar esta condición.";
  if (origen.titulo.trim().toLowerCase() === destino.titulo.trim().toLowerCase())
    return "Dos itinerarios de una misma carrera no constituyen una segunda carrera.";
  return null;
}

export function comparar(origen, destino) {
  const mapa = new Map(origen.filter(m => !m.marcador).map(m => [m.codigo, m]));
  const compartidas = [], conflictos = [], adicionales = [], reutilizadas = [];
  for (const m of destino) {
    const previa = !m.marcador && mapa.get(m.codigo);
    if (!previa) { adicionales.push(m); continue; }
    const motivo = esFinal(m) || esFinal(previa) ? "práctica o curso final" :
      previa.origen === "equivalencia" || previa.estado === "exonerada" ? "equivalencia o exoneración declarada" :
      previa.creditos !== m.creditos ? "créditos distintos" : previa.nombre !== m.nombre ? "nombre diferente" :
      incierta(previa) || incierta(m) ? "regla no verificada" :
      JSON.stringify(previa.grupos) !== JSON.stringify(m.grupos) ? "prerrequisitos distintos" :
      JSON.stringify(previa.notas_minimas) !== JSON.stringify(m.notas_minimas) ? "mínimos distintos" : null;
    if (motivo) {
      conflictos.push({...m, motivo});
      adicionales.push(m);
      continue;
    }
    compartidas.push(m);
    if (completa(previa)) reutilizadas.push(m);
  }
  const hechas = new Set(reutilizadas.map(m => m.codigo));
  return {compartidas, conflictos, adicionales, reutilizadas, reutilizables: suma(reutilizadas),
    cambio: destino.filter(m => !hechas.has(m.codigo)), doble: adicionales};
}

export function proyectar(materias, carga, aprobadas = []) {
  // En un escenario no incorporado al perfil solo se ordena por dependencias
  // publicadas. Las casillas reservan su carga. No se habilita la matrícula.
  if (!Number.isInteger(carga) || carga < 1 || carga > 24) throw new Error("Revisa la carga.");
  const cursadas = new Set(aprobadas);
  const semestres = [];
  let pendientes = [...materias];
  while (pendientes.length) {
    const semestre = [];
    let cr = 0;
    for (const m of pendientes) {
      if (incierta(m) || cr + m.creditos > carga || semestre.length >= 8) continue;
      if (!m.grupos.every(g => g.some(c => cursadas.has(c)))) continue;
      semestre.push(m);
      cr += m.creditos;
    }
    if (!semestre.length) break;
    semestres.push(semestre);
    semestre.forEach(m => cursadas.add(m.codigo));
    pendientes = pendientes.filter(m => !semestre.includes(m));
  }
  return {semestres, sinUbicar: pendientes};
}

// Segunda carrera secuencial. Evita intercambiar requisitos de igual código pero
// distinto significado, y reserva PASEM y materia final para después de la primera.
export function segundaCarrera(origen, comparacion, carga) {
  const primera = proyectar(origen.filter(m => !completa(m)), carga, origen.filter(completa).map(m => m.codigo));
  if (primera.sinUbicar.length) return {...primera, sinUbicar: [...primera.sinUbicar, ...comparacion.doble]};
  const segunda = proyectar(comparacion.doble, carga, comparacion.compartidas.map(m => m.codigo));
  return {semestres: [...primera.semestres, ...segunda.semestres], sinUbicar: segunda.sinUbicar,
    finPrimera: primera.semestres.length};
}

// CADE · malla de Emprendimiento 2026. FIN 2001 es la alternativa para CADE.
// Su prerrequisito no se detalla en el PDF, por lo que requiere otra fuente.
export function emprendimiento(cade, materias = []) {
  const curso = (codigo, nombre, grupos = []) => ({codigo, nombre, creditos: 3, grupos});
  const base = [["ADM 3002"]];
  const fin = cade ? materias.find(m => m.codigo === "FIN 2001" && !m.marcador) ??
    {...curso("FIN 2001", "Principios de Finanzas"), estado_requisito: "no_consultado"} :
    curso("FIN 3084", "Finanzas y Emprendimiento", base);
  return [
    curso("ADM 3002", "Emprendimiento"), curso("ADM 3093", "Sostenibilidad Integral"),
    curso("ADM 4011", "Gestión de la Innovación", base), fin,
    curso("ADM 4003", "Gestión del Emprendimiento", [...base, [fin.codigo]]),
  ];
}

// Minor de Computación. Asignación de mayor a menor umbral, sin repetir
// cursos ni contar los CMP obligatorios de la carrera del estudiante.
export function computacion(origen, materias) {
  const excluidas = new Set(origen.map(m => m.codigo));
  const cursos = Array.from(new Map(materias.filter(m => !m.marcador && /^CMP [1-9]\d{3}E?$/.test(m.codigo)
    && m.creditos === 3).map(m => [m.codigo, m])).values());
  const conflictos = cursos.filter(m => excluidas.has(m.codigo));
  const candidatos = cursos.filter(m => !excluidas.has(m.codigo) && !incierta(m))
    .sort((a,b) => a.codigo.localeCompare(b.codigo));
  const seleccion = [];
  const faltantes = [];
  for (const nivel of [3, 3, 2, 2, 1, 1]) {
    const i = candidatos.findIndex(m => Number(m.codigo[4]) >= nivel);
    if (i === -1) faltantes.push(nivel * 1000);
    else seleccion.push(...candidatos.splice(i, 1));
  }
  return {seleccion, faltantes, conflictos, candidatos};
}
