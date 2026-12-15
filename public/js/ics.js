// Exporta un horario guardado a iCalendar (RFC 5545), en el navegador y sin servicios externos.
// La app no conoce las fechas oficiales del período: el estudiante indica el primer y el último día de
// clases (del calendario académico de la USFQ). Si un bloque publicado trae sus propias fechas, se usan esas.

const ZONA = "America/Guayaquil"; // UTC−5 todo el año (sin horario de verano)
const BYDAY = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"];
const LETRAS = { L: 0, M: 1, X: 2, J: 3, V: 4, S: 5, D: 6 };
const FECHA = /^\d{4}-\d{2}-\d{2}$/;

const texto = (v) => String(v ?? "").replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,")
  .replace(/\r?\n/g, "\\n");
const compacta = (iso) => iso.replaceAll("-", "");
const hora = (hhmm) => hhmm.replace(":", "") + "00";

function utc(d) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getUTCFullYear()}${p(d.getUTCMonth() + 1)}${p(d.getUTCDate())}T${p(d.getUTCHours())}${p(d.getUTCMinutes())}${p(d.getUTCSeconds())}Z`;
}

/** Día (YYYY-MM-DD) del primer `dia` (0 = lunes) en o después de `desde`. */
function primerDia(desde, dia) {
  const d = new Date(desde + "T12:00:00Z");
  const actual = (d.getUTCDay() + 6) % 7; // getUTCDay: 0 = domingo
  d.setUTCDate(d.getUTCDate() + ((dia - actual + 7) % 7));
  return d.toISOString().slice(0, 10);
}

/** Fin del último día de clases en Ecuador (23:59:59 −05:00), en UTC, como pide RRULE UNTIL con TZID. */
function hastaUtc(hasta) {
  const d = new Date(hasta + "T23:59:59-05:00");
  return utc(d);
}

/** Pliega líneas de más de 75 octetos (UTF-8), como exige la RFC 5545. */
function plegar(linea) {
  const enc = new TextEncoder();
  const partes = [];
  let actual = "";
  let octetos = 0;
  for (const c of linea) {
    const n = enc.encode(c).length;
    const limite = partes.length ? 74 : 75; // las continuaciones empiezan con un espacio
    if (octetos + n > limite) {
      partes.push(actual);
      actual = "";
      octetos = 0;
    }
    actual += c;
    octetos += n;
  }
  partes.push(actual);
  return partes.join("\r\n ");
}

/** Reuniones de una sección: [{dia, inicio, fin, desde, hasta, lugar}]. */
function reunionesDe(sec, desde, hasta) {
  const lugar = (r) => [r.campus, r.edificio, r.aula && `Aula ${r.aula}`].filter(Boolean).join(" · ");
  if (sec.bloques_publicados?.length) {
    return sec.bloques_publicados.filter((b) => b.dias && b.inicio && b.fin).flatMap((b) =>
      [...b.dias].filter((l) => l in LETRAS).map((l) => ({
        dia: LETRAS[l], inicio: b.inicio, fin: b.fin, lugar: lugar(b) || sec.lugar || "",
        desde: FECHA.test(b.fecha_inicio || "") ? b.fecha_inicio : desde,
        hasta: FECHA.test(b.fecha_fin || "") ? b.fecha_fin : hasta,
      })));
  }
  return (sec.reuniones || []).map((r) => ({ dia: r.dia, inicio: r.inicio, fin: r.fin, desde, hasta,
    lugar: lugar(r) || sec.lugar || "" }));
}

/** Minutos de aviso que el estudiante puede elegir; 0 = sin recordatorio (valor por defecto). */
export const AVISOS_MINUTOS = [0, 10, 15, 30, 60];

/**
 * Crea el texto .ics de un horario. El recordatorio es opcional y lo elige el estudiante: queda en su propio
 * calendario (VALARM), sin notificaciones del servidor ni seguimiento de cupos.
 * @param {{nombre: string, secciones: object[], desde: string, hasta: string, aviso?: number, ahora?: Date}} datos
 * @returns {{ics: string, eventos: number}}
 */
export function crearIcs({ nombre, secciones, desde, hasta, aviso = 0, ahora = new Date() }) {
  if (!FECHA.test(desde || "") || !FECHA.test(hasta || "")) throw new Error("Indica el primer y el último día de clases.");
  aviso = Number(aviso) || 0;
  if (!AVISOS_MINUTOS.includes(aviso)) throw new Error("Elige un recordatorio de la lista.");
  if (hasta < desde) throw new Error("El último día de clases debe ser posterior al primero.");
  const sello = utc(ahora);
  const lineas = [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//USFQ Schedule//Horario//ES", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
    `X-WR-CALNAME:${texto(nombre)}`, `X-WR-TIMEZONE:${ZONA}`,
    "BEGIN:VTIMEZONE", `TZID:${ZONA}`, "BEGIN:STANDARD", "DTSTART:19700101T000000", "TZOFFSETFROM:-0500",
    "TZOFFSETTO:-0500", "TZNAME:-05", "END:STANDARD", "END:VTIMEZONE",
  ];
  let eventos = 0;
  for (const s of secciones) {
    for (const r of reunionesDe(s, desde, hasta)) {
      if (r.hasta < r.desde) continue;
      const dia = primerDia(r.desde, r.dia);
      if (dia > r.hasta) continue; // ese día de la semana no cae dentro de las fechas
      eventos += 1;
      const docentes = s.docentes?.length ? s.docentes.join(" / ") : "Sin docente asignado";
      lineas.push(
        "BEGIN:VEVENT",
        `UID:${compacta(dia)}-${s.nrc}-${r.dia}-${hora(r.inicio)}@usfq-schedule`,
        `DTSTAMP:${sello}`,
        `DTSTART;TZID=${ZONA}:${compacta(dia)}T${hora(r.inicio)}`,
        `DTEND;TZID=${ZONA}:${compacta(dia)}T${hora(r.fin)}`,
        `RRULE:FREQ=WEEKLY;BYDAY=${BYDAY[r.dia]};UNTIL=${hastaUtc(r.hasta)}`,
        `SUMMARY:${texto(`${s.codigo} · ${s.componente || "Clase"} (NRC ${s.nrc})`)}`,
        `DESCRIPTION:${texto(`${s.nombre ? s.nombre + ". " : ""}Docente: ${docentes}. Confirma NRC, aula y fechas en el sistema de la USFQ.`)}`,
        ...(r.lugar ? [`LOCATION:${texto(r.lugar)}`] : []),
        ...(aviso ? ["BEGIN:VALARM", "ACTION:DISPLAY", `TRIGGER:-PT${aviso}M`,
          `DESCRIPTION:${texto(`${s.codigo} en ${aviso} minutos`)}`, "END:VALARM"] : []),
        "END:VEVENT",
      );
    }
  }
  lineas.push("END:VCALENDAR");
  return { ics: lineas.map(plegar).join("\r\n") + "\r\n", eventos };
}

/** Descarga un texto como archivo (sin dependencias ni servicios externos). */
export function descargar(nombreArchivo, contenido, tipo = "text/calendar;charset=utf-8") {
  const url = URL.createObjectURL(new Blob([contenido], { type: tipo }));
  const a = document.createElement("a");
  a.href = url;
  a.download = nombreArchivo;
  a.hidden = true;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
