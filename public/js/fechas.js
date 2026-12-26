// Transcripción manual de las filas del semestre regular, no de módulos ni posgrados.
import { descargar } from "./ics.js";
const fuente = "https://www.usfq.edu.ec/sites/default/files/2026-01/calendario_academico_usfq_segundo_semestre_2026-2027_202620.pdf?itok=VmPMlq3kjP";
export const fechas = [
  ["2027-01-11", "Inicio de clases"],
  ["2027-04-13", "Apertura de evaluación docente"],
  ["2027-04-27", "Cierre de evaluación docente"],
  ["2027-05-04", "Último día de clases"],
  ["2027-05-07", "Inicio de exámenes finales"],
  ["2027-05-14", "Fin de exámenes finales"],
];
const clave = "usfq-avisos-202620";
function preferencia() {
  try { return localStorage.getItem(clave) === "si"; } catch { return false; }
}
export function agenda(periodo) {
  if (periodo !== "202620") return "";
  return `<section class="card agenda"><div class="row between"><h2>Fechas académicas</h2>
    <a href="${fuente}" target="_blank" rel="noopener noreferrer">Calendario oficial USFQ ↗</a></div>
    <p class="muted small">Grado · Semestre regular 202620. Verifica las fechas propias de tu módulo o programa.</p>
    <ul>${fechas.map(([dia,titulo]) => `<li><time datetime="${dia}">${fecha(dia)}</time>${titulo}</li>`).join("")}</ul>
    <div class="row"><button class="btn btn-ghost" id="avisos-ics">Añadir al calendario (.ics)</button>
    <label class="check"><input type="checkbox" id="avisos-pagina" ${preferencia()?"checked":""}> Avisarme al abrir el panel</label></div>
    <p class="small muted">El archivo incluye una alarma un día antes. Tu calendario administra las alertas importadas.</p>
    <details class="suscripcion"><summary>Suscribirme a las fechas de grado</summary>
      <p>Se incluyen solo las seis fechas públicas del semestre regular. Tus horarios y actividades se mantienen privados.</p>
      <label class="field">URL de suscripción para tu calendario
        <input id="grado-url" readonly value="https://usfq-schedule.vercel.app/grado-202620.ics"></label>
      <div class="row"><button class="btn btn-ghost btn-sm" type="button" id="copiar-grado" aria-label="Copiar URL del calendario de grado">Copiar URL</button>
        <a aria-label="Abrir en mi calendario las fechas públicas de grado" href="webcal://usfq-schedule.vercel.app/grado-202620.ics">Abrir en mi calendario</a></div>
      <p class="small muted">Pega la URL en la opción de suscripción de tu calendario. La aplicación que uses decide
        cuándo actualizarla. Si ya importaste el archivo, revisa posibles duplicados.</p>
      <span id="grado-estado" role="status"></span>
    </details>
    <p role="status" id="proxima-fecha"></p></section>`;
}
function fecha(dia) {
  return new Date(dia+"T12:00:00Z").toLocaleDateString("es-EC",{day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
}
export function recordatorios(instante = new Date()) {
  const lineas = ["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//USFQ Schedule//Calendario 202620//ES"];
  const ahora = instante.toISOString().replace(/[-:]/g,"").replace(/\.\d+Z/,"Z");
  for (const [dia,nombre] of fechas) {
    const inicio = dia.replaceAll("-","");
    lineas.push("BEGIN:VEVENT","UID:grado-"+inicio+"@usfq-schedule.vercel.app","DTSTAMP:"+ahora,
      "DTSTART;VALUE=DATE:"+inicio,"SUMMARY:USFQ · "+nombre,"BEGIN:VALARM","ACTION:DISPLAY",
      "DESCRIPTION:Mañana · "+nombre,"TRIGGER:-P1D","END:VALARM","END:VEVENT");
  }
  return [...lineas,"END:VCALENDAR",""].join("\r\n");
}
export function conectarAgenda(app) {
  const o = app.querySelector("#avisos-pagina");
  if (!o) return;
  app.querySelector("#copiar-grado").addEventListener("click", async () => {
    const campo = app.querySelector("#grado-url");
    const estado = app.querySelector("#grado-estado");
    try {
      await navigator.clipboard.writeText(campo.value);
      estado.textContent = "URL pública copiada.";
    } catch {
      campo.focus();
      campo.select();
      estado.textContent = "Copia la URL seleccionada.";
    }
  });
  const aviso = app.querySelector("#proxima-fecha");
  function pintar() {
    const hoy = new Date(Date.now()-5*3600000).toISOString().slice(0,10); // Quito, UTC−05
    const siguiente = fechas.find(([dia]) => dia >= hoy);
    aviso.textContent = !o.checked ? "" : siguiente ? siguiente[1]+" · "+fecha(siguiente[0]) : "Terminó este período.";
  }
  o.addEventListener("change", () => {
    pintar();
    try { localStorage.setItem(clave, o.checked ? "si" : "no"); }
    catch { aviso.textContent += " El navegador no permite guardar esta preferencia."; }
  });
  app.querySelector("#avisos-ics").addEventListener("click", () => descargar("grado-202620.ics",recordatorios()));
  pintar();
}
