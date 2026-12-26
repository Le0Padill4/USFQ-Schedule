// Comparador de horarios guardados: métricas calculadas en el navegador a partir del detalle que ya devuelve
// la API (NRC, horarios y docentes reales del catálogo). No cambia ningún horario: solo los pone lado a lado.
import { DIAS, bloquesDeSecciones, calendario, esc } from "./ui.js";

const min = (hhmm) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(-2));
const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const franja = (f) => (Array.isArray(f) ? { dia: f[0], a: f[1], b: f[2] } : { dia: Number(f.dia), a: min(f.inicio), b: min(f.fin) });
const cruza = (r, f) => r.dia === f.dia && min(r.inicio) < f.b && f.a < min(r.fin);

/** Métricas de un horario: créditos, días, huecos, entrada/salida, docentes y preferencias cumplidas. */
export function metricas(detalle, pref = {}) {
  const secciones = detalle.secciones || [];
  const reuniones = secciones.flatMap((s) => (s.reuniones || []).map((r) => ({ ...r, s })));
  const porDia = new Map();
  for (const r of reuniones) porDia.set(r.dia, [...(porDia.get(r.dia) || []), r]);
  let huecos = 0;
  let huecoMax = 0;
  let entrada = null;
  let salida = null;
  for (const lista of porDia.values()) {
    lista.sort((a, b) => min(a.inicio) - min(b.inicio));
    let fin = null;
    for (const r of lista) {
      if (fin !== null && min(r.inicio) > fin) {
        huecos += min(r.inicio) - fin;
        huecoMax = Math.max(huecoMax, min(r.inicio) - fin);
      }
      fin = Math.max(fin ?? 0, min(r.fin));
    }
    const ini = min(lista[0].inicio);
    entrada = entrada === null ? ini : Math.min(entrada, ini);
    salida = salida === null ? fin : Math.max(salida, fin);
  }
  const docentes = [...new Set(secciones.flatMap((s) => s.docentes || []))].sort((a, b) => a.localeCompare(b, "es"));
  const sinDocente = secciones.filter((s) => !(s.docentes || []).length).length;
  const dias = [...porDia.keys()].sort();
  const libres = [0, 1, 2, 3, 4].filter((d) => !porDia.has(d));

  const prefs = [];
  if (pref.free_day) prefs.push({ texto: "Un día libre entre semana", ok: libres.length > 0 });
  if ((pref.dias_bloqueados || []).length) {
    const usados = pref.dias_bloqueados.filter((d) => porDia.has(Number(d)));
    prefs.push({ texto: "Días bloqueados libres", ok: !usados.length,
      detalle: usados.length ? `con clases el ${usados.map((d) => DIAS[d]).join(", ")}` : "" });
  }
  if (pref.hora_entrada && entrada !== null) {
    prefs.push({ texto: `Entrar desde las ${pref.hora_entrada}`, ok: entrada >= min(pref.hora_entrada) });
  }
  if (pref.hora_salida && salida !== null) {
    prefs.push({ texto: `Salir hasta las ${pref.hora_salida}`, ok: salida <= min(pref.hora_salida) });
  }
  const evitar = new Set(pref.profesores_evitar || []);
  if (evitar.size) {
    const hay = docentes.filter((d) => evitar.has(d));
    prefs.push({ texto: "Sin docentes que prefieres evitar", ok: !hay.length, detalle: hay.join(", ") });
  }
  const preferidos = new Set(pref.profesores_preferidos || []);
  if (preferidos.size) {
    const hay = docentes.filter((d) => preferidos.has(d));
    prefs.push({ texto: "Con docentes preferidos", ok: hay.length > 0, detalle: hay.join(", ") });
  }
  const evitadas = (pref.avoided_ranges || []).map(franja);
  if (evitadas.length) {
    const n = reuniones.filter((r) => evitadas.some((f) => cruza(r, f))).length;
    prefs.push({ texto: "Fuera de las franjas que evitas", ok: n === 0, detalle: n ? `${n} clases dentro` : "" });
  }
  const preferidas = (pref.preferred_ranges || []).map(franja);
  if (preferidas.length) {
    const n = reuniones.filter((r) => preferidas.some((f) => cruza(r, f))).length;
    prefs.push({ texto: "Dentro de tus franjas preferidas", ok: n > 0, detalle: `${n} de ${reuniones.length} clases` });
  }
  return {
    creditos: detalle.creditos ?? secciones.reduce((t, s) => t + (s.creditos || 0), 0),
    materias: [...new Set(secciones.map((s) => s.codigo))].sort(),
    dias, libres, huecos, huecoMax, entrada, salida, docentes, sinDocente, prefs,
    cumplidas: prefs.filter((p) => p.ok).length,
  };
}

/** Frases que explican en qué se diferencian los horarios (la base es el primero). */
export function explicar(horarios, ms) {
  const nombres = horarios.map((h) => h.nombre);
  const frases = [];
  const mejor = (clave, menor = true) => {
    const vals = ms.map((m) => m[clave]);
    const obj = menor ? Math.min(...vals) : Math.max(...vals);
    return vals.every((v) => v === obj) ? null : nombres[vals.indexOf(obj)];
  };
  ms.forEach((m) => { m.diasN = m.dias.length; });
  const nd = mejor("diasN");
  if (nd) frases.push(`«${nd}» va menos días a la universidad (${Math.min(...ms.map((m) => m.diasN))}).`);
  const nh = mejor("huecos");
  if (nh) frases.push(`«${nh}» tiene menos tiempo muerto entre clases (${Math.min(...ms.map((m) => m.huecos))} min por semana).`);
  const ne = mejor("entrada", false);
  if (ne) frases.push(`«${ne}» empieza más tarde (${hhmm(Math.max(...ms.map((m) => m.entrada ?? 0)))}).`);
  const ns = mejor("salida");
  if (ns) frases.push(`«${ns}» termina más temprano (${hhmm(Math.min(...ms.map((m) => m.salida ?? 1440)))}).`);
  const nc = mejor("creditos", false);
  if (nc) frases.push(`«${nc}» suma más créditos (${Math.max(...ms.map((m) => m.creditos))}).`);
  if (ms.some((m) => m.prefs.length)) {
    const np = mejor("cumplidas", false);
    if (np) frases.push(`«${np}» cumple más de tus preferencias guardadas.`);
  }
  ms.forEach((m, i) => {
    const propias = m.materias.filter((c) => !ms.some((otro, j) => j !== i && otro.materias.includes(c)));
    if (propias.length) frases.push(`Solo «${nombres[i]}» incluye ${propias.join(", ")}.`);
  });
  const nrcs = horarios.map((h) => new Set((h.detalle.secciones || []).map((x) => x.nrc)));
  const distintos = horarios.map((h, i) => (h.detalle.secciones || []).filter((x) => !nrcs.every((n, j) => j === i || n.has(x.nrc))));
  const materiasCambian = [...new Set(distintos.flat().map((x) => x.codigo))].sort();
  if (!frases.length) frases.push("Empatan en días, huecos, horas de entrada y salida y créditos.");
  if (materiasCambian.length) {
    frases.push(`Cambian los NRC en ${materiasCambian.join(", ")}.`);
  }
  return frases;
}

export function comparacionHtml(horarios, pref) {
  horarios = horarios.map((h) => h.simulacion || h.detalle?.secciones?.some((s) => s.llena)
    ? { ...h, nombre: h.nombre + " (simulación)" } : h);
  const ms = horarios.map((h) => metricas(h.detalle, pref));
  const nombres = horarios.map((h) => h.nombre);
  const fila = (titulo, fn) => `<tr><th scope="row">${titulo}</th>${ms.map((m, i) => `<td>${fn(m, i)}</td>`).join("")}</tr>`;
  const prefsFilas = [...new Set(ms.flatMap((m) => m.prefs.map((p) => p.texto)))].map((t) => fila(esc(t), (m) => {
    const p = m.prefs.find((x) => x.texto === t);
    return p ? `<span class="tag ${p.ok ? "tag-black" : "tag-aviso"}">${p.ok ? "Sí" : "No"}</span>${p.detalle ? ` <span class="small muted">${esc(p.detalle)}</span>` : ""}` : "—";
  })).join("");
  return `<section class="card comparacion">
    <h2>Comparación</h2>
    <p class="small muted">Oferta histórica. Confirma secciones, docentes y cupos al matricularte.</p>
    <ul class="explicacion">${explicar(horarios, ms).map((f) => `<li>${esc(f)}</li>`).join("")}</ul>
    <div class="tabla-desplazable" tabindex="0"><table class="nrc comparar">
      <thead><tr><th></th>${nombres.map((n) => `<th scope="col">${esc(n)}</th>`).join("")}</tr></thead>
      <tbody>
        ${fila("Créditos", (m) => `<b>${m.creditos}</b>`)}
        ${fila("Materias", (m) => esc(m.materias.join(", ")))}
        ${fila("Días con clases", (m) => `${m.dias.length} · ${esc(m.dias.map((d) => DIAS[d].slice(0, 3)).join(" "))}`)}
        ${fila("Días libres (lun–vie)", (m) => esc(m.libres.map((d) => DIAS[d]).join(", ") || "Ninguno"))}
        ${fila("Entrada más temprana", (m) => (m.entrada === null ? "—" : hhmm(m.entrada)))}
        ${fila("Salida más tarde", (m) => (m.salida === null ? "—" : hhmm(m.salida)))}
        ${fila("Huecos por semana", (m) => `${m.huecos} min${m.huecoMax ? ` · el mayor ${m.huecoMax} min` : ""}`)}
        ${fila("Docentes", (m) => esc(m.docentes.join("; ") || "Sin asignar") + (m.sinDocente ? ` <span class="small muted">(${m.sinDocente} sección(es) sin docente publicado)</span>` : ""))}
        ${prefsFilas}
      </tbody></table></div>
    ${ms.some((m) => m.prefs.length) ? "" : '<p class="small muted">Guarda tus preferencias en «Generar» para ver cuáles cumple cada horario.</p>'}
    <div class="comparar-calendarios">${horarios.map((h) => `<div><h3>${esc(h.nombre)}</h3>
      ${calendario(bloquesDeSecciones(h.detalle.secciones || []), { compacto: true })}</div>`).join("")}</div>
  </section>`;
}
