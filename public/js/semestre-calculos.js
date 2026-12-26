// Cálculos deterministas sobre registros personales. Las fechas civiles son de Quito.
const DIA = 86400000;
const iso = d => d.toISOString().slice(0, 10);
const civil = fecha => new Date(fecha + "T12:00:00Z");
const instante = e => new Date(e.fecha + "T" + e.hora + ":00-05:00");
export const fechaQuito = (ahora = new Date()) => iso(new Date(+ahora - 5 * 3600000));
export const sumarDias = (fecha, n) => iso(new Date(+civil(fecha) + n * DIA));
const lunes = fecha => sumarDias(fecha, -(civil(fecha).getUTCDay() + 6) % 7);

export function semana(fecha) {
  const primero = lunes(fecha);
  return Array.from({length:7}, (_, i) => sumarDias(primero, i));
}

export function moverMes(fecha, n) {
  const d = civil(fecha.slice(0, 7) + "-01");
  d.setUTCMonth(d.getUTCMonth() + n);
  return iso(d);
}

export function mes(fecha) {
  const inicio = moverMes(fecha, 0);
  const primero = lunes(inicio);
  const dias = (+civil(moverMes(fecha, 1)) - civil(primero)) / DIA;
  return Array.from({length:Math.ceil(dias / 7) * 7}, (_, i) => sumarDias(primero, i));
}

export function estadoEvento(e, ahora = new Date()) {
  if (e.hecho) return "hecha";
  return instante(e) < ahora ? "atrasada" : "pendiente";
}

export const porFecha = (a, b) => a.fecha.localeCompare(b.fecha) || a.hora.localeCompare(b.hora);

export function semanaActual(eventos, ahora = new Date()) {
  const dias = new Set(semana(fechaQuito(ahora)));
  const actuales = eventos.filter(e => dias.has(e.fecha));
  const pendientes = eventos.filter(e => !e.hecho).sort(porFecha);
  return {
    total: actuales.length, hechas: actuales.filter(e => e.hecho).length, pendientes,
    atrasadas: pendientes.filter(e => estadoEvento(e, ahora) === "atrasada").length,
  };
}

// Centésimas enteras para evitar falsos excesos de 100 % y redondeos por debajo de la meta.
function unidades(n) {
  if (!Number.isFinite(n) || n < 0 || n > 100 || Math.abs(n * 100 - Math.round(n * 100)) > 1e-8)
    throw new Error("Usa valores entre 0 y 100, con hasta dos decimales.");
  return Math.round(n * 100);
}

export function balance(eventos, objetivo) {
  let suma = 0, evaluado = 0, producto = 0;
  for (const e of eventos) {
    const peso = unidades(e.peso);
    suma += peso;
    if (e.nota !== null) {
      evaluado += peso;
      producto += peso * unidades(e.nota);
    }
  }
  if (suma > 10000) throw new Error("Los pesos de esta materia superan el 100 %. Revisa la ponderación.");
  const restante = 10000 - evaluado;
  const faltan = objetivo == null ? null : unidades(objetivo) * 10000 - producto;
  return {
    puntos: producto / 1000000, promedio: evaluado ? producto / evaluado / 100 : null,
    evaluado: evaluado / 100, sinAsignar: (10000 - suma) / 100,
    necesaria: !restante || faltan == null ? null : Math.max(0, Math.ceil(faltan / restante) / 100),
  };
}

export function asistencia(registros) {
  const contar = estado => registros.filter(a => a.estado === estado).length;
  const presentes = contar("presente"), faltas = contar("falta");
  return {presentes, faltas, justificadas:contar("justificada"),
    porcentaje:presentes + faltas ? 100 * presentes / (presentes + faltas) : null};
}

const escapar = s => String(s).replace(/\\/g, "\\\\").replace(/([,;])/g, "\\$1").replace(/\r\n?|\n/g, "\\n")
  .replace(/[\x00-\x1f\x7f]/g, " ");
const sello = d => d.toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "Z");
const encoder = new TextEncoder();
function plegar(texto) {
  let linea = "", ancho = 0;
  for (const c of texto) {
    const n = encoder.encode(c).length;
    if (ancho + n > 75) { linea += "\r\n "; ancho = 1; }
    linea += c;
    ancho += n;
  }
  return linea;
}

/** RFC 5545. Vencimientos puntuales UTC con UID estable. Ni notas ni metas ni asistencias. */
export function agendaIcs(eventos, ahora = new Date(), revision = 0) {
  if (!Number.isSafeInteger(revision) || revision < 0) throw new Error("Versión de agenda no válida.");
  const lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//USFQ Schedule//Agenda//ES", "CALSCALE:GREGORIAN"];
  for (const e of eventos.filter(x => !x.hecho)) {
    if (!/^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i.test(e.id) ||
      !Number.isInteger(e.aviso) || e.aviso < 0 || e.aviso > 10080 ||
      !/^\d{4}-\d{2}-\d{2}$/.test(e.fecha) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(e.hora) ||
      !Number.isFinite(+instante(e)) || fechaQuito(instante(e)) !== e.fecha)
      throw new Error("Revisa fecha, hora y recordatorio antes de exportar.");
    const titulo = escapar([e.materia, e.titulo].filter(Boolean).join(" · "));
    lineas.push("BEGIN:VEVENT", "UID:" + e.id + "@agenda.usfq-schedule", "DTSTAMP:" + sello(ahora), "SEQUENCE:" + Math.min(revision, 2147483647),
      "DTSTART:" + sello(instante(e)), "SUMMARY:" + titulo, "CLASS:PRIVATE", "TRANSP:TRANSPARENT");
    if (e.aviso) lineas.push("BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-PT" + e.aviso + "M",
      "DESCRIPTION:" + titulo, "END:VALARM");
    lineas.push("END:VEVENT");
  }
  lineas.push("END:VCALENDAR");
  return lineas.map(plegar).join("\r\n") + "\r\n";
}
