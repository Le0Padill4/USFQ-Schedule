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
    sinReuniones: secciones.some(s => !s.reuniones?.length),
    cumplidas: prefs.filter((p) => p.ok).length,
  };
}

// Evita declarar que una sección sin reuniones conocidas tiene más días libres.
function rango(ms, valor, mayor = false) {
  const valores = ms.map(valor);
  if (valores.some(v => !Number.isFinite(v))) return null;
  const mejor = mayor ? Math.max(...valores) : Math.min(...valores);
  const indices = valores.flatMap((v, i) => v === mejor ? [i] : []);
  return { mejor, indices, todos: indices.length === ms.length, valores };
}

function conHoras(m) {
  return m.dias.length > 0 && !m.sinReuniones;
}

function ventajas(ms, nombres) {
  function criterio(titulo, valor, formato, mayor = false) {
    const r = rango(ms, m => conHoras(m) ? valor(m) : null, mayor);
    if (!r) return { titulo, resumen: "Sin datos suficientes", celda: (i, contenido) => conHoras(ms[i]) ? contenido : "—" };
    const quienes = r.indices.map(i => esc(nombres[i])).join(" · ");
    const empate = r.indices.length > 1;
    const detalle = r.todos ? "Empate entre todos" : (empate ? "Empate · " : "") + quienes;
    const resumen = "<b>" + formato(r.mejor) + "</b><span>" + detalle + "</span>";
    function celda(i, contenido) {
      if (r.indices.includes(i)) {
        const etiqueta = r.todos ? "Empate" : empate ? "Mejor · empate" : "Mejor";
        return contenido + '<strong class="cmp-mejor">' + etiqueta + '</strong>';
      }
      const delta = Math.abs(r.valores[i] - r.mejor);
      const indice = mayor ? (delta === 1 ? "1 día menos" : delta + " días menos") : "+" + delta + " min";
      return contenido + '<span class="cmp-delta">' + indice + '</span>';
    }
    return { titulo, resumen, celda };
  }
  return {
    libres: criterio("Más días libres · lun–vie", m => m.libres.length, d => d === 1 ? "1 día" : d + " días", true),
    huecos: criterio("Menos huecos por semana", m => m.huecos, v => v + " min"),
    salida: criterio("Salida más temprana", m => m.salida, hhmm),
  };
}

/** Frases sobre otras diferencias. No se da prioridad al primer horario si varios empatan. */
export function explicar(horarios, ms) {
  const nombres = horarios.map((h) => h.nombre);
  const frases = [];
  function agregar(valor, mayor, texto) {
    const r = rango(ms, valor, mayor);
    if (!r || r.todos) return;
    const quien = r.indices.map(i => "«" + nombres[i] + "»").join(" y ");
    frases.push(quien + " · " + texto(r.mejor) + ".");
  }
  if (ms.every(conHoras)) {
    agregar(m => m.dias.length, false, n => "menos días con clases (" + n + ")");
    agregar(m => m.entrada, true, n => "entrada más tarde (" + hhmm(n) + ")");
  } else {
    frases.push("Faltan horas de clase publicadas. No se pueden comparar días libres, huecos ni salidas.");
  }
  agregar(m => m.creditos, true, n => "más créditos (" + n + ")");
  if (ms.every(m => m.prefs.length && conHoras(m))) {
    agregar(m => m.cumplidas, true, n => "más preferencias cumplidas (" + n + ")");
  }
  ms.forEach((m, i) => {
    const propias = m.materias.filter((c) => !ms.some((otro, j) => j !== i && otro.materias.includes(c)));
    if (propias.length) frases.push(`Solo «${nombres[i]}» incluye ${propias.join(", ")}.`);
  });
  const nrcs = horarios.map((h) => new Set((h.detalle.secciones || []).map((x) => x.nrc)));
  const distintos = horarios.map((h, i) => (h.detalle.secciones || []).filter((x) => !nrcs.every((n, j) => j === i || n.has(x.nrc))));
  const materiasCambian = [...new Set(distintos.flat().map((x) => x.codigo))].sort();

  if (materiasCambian.length) {
    frases.push(`Cambian los NRC en ${materiasCambian.join(", ")}.`);
  }
  if (!frases.length) frases.push("Consulta los tres criterios y el detalle de cada horario en la tabla.");
  return frases;
}

export function comparacionHtml(horarios, pref) {
  horarios = horarios.map((h) => h.simulacion || h.detalle?.secciones?.some((s) => s.llena)
    ? { ...h, nombre: h.nombre + " (simulación)" } : h);
  const ms = horarios.map((h) => metricas(h.detalle, pref));
  const nombres = horarios.map((h) => h.nombre);
  const mejores = ventajas(ms, nombres);
  const fila = (titulo, fn) => `<tr><th scope="row">${titulo}</th>${ms.map((m, i) => `<td>${fn(m, i)}</td>`).join("")}</tr>`;
  const prefsFilas = [...new Set(ms.flatMap((m) => m.prefs.map((p) => p.texto)))].map((t) => fila(esc(t), (m) => {
    const p = m.prefs.find((x) => x.texto === t);
    return p ? `<span class="tag ${p.ok ? "tag-black" : "tag-aviso"}">${p.ok ? "Sí" : "No"}</span>${p.detalle ? ` <span class="small muted">${esc(p.detalle)}</span>` : ""}` : "—";
  })).join("");
  return `<section class="card comparacion">
    <h2>Comparación</h2>
    <p class="small muted">Oferta histórica. Confirma secciones, docentes y cupos al matricularte.</p>
    <dl class="cmp-ventajas" aria-label="Mejor opción por criterio">
      ${Object.values(mejores).map(v => `<div><dt>${v.titulo}</dt><dd>${v.resumen}</dd></div>`).join("")}
    </dl>
    <ul class="explicacion">${explicar(horarios, ms).map((f) => `<li>${esc(f)}</li>`).join("")}</ul>
    <div class="tabla-desplazable" tabindex="0" role="region" aria-label="Detalle comparativo de horarios">
    <table class="nrc comparar" aria-label="Métricas por horario">
      <thead><tr><th></th>${nombres.map((n) => `<th scope="col">${esc(n)}</th>`).join("")}</tr></thead>
      <tbody>
        ${fila("Créditos", (m) => `<b>${m.creditos}</b>`)}
        ${fila("Materias", (m) => esc(m.materias.join(", ")))}
        ${fila("Días con clases", (m) => !conHoras(m) ? "—" : `${m.dias.length} · ${esc(m.dias.map((d) => DIAS[d].slice(0, 3)).join(" "))}`)}
        ${fila("Días libres (lun–vie)", (m, i) => mejores.libres.celda(i,
          esc(m.libres.map((d) => DIAS[d]).join(", ") || "Ninguno")))}
        ${fila("Entrada más temprana", (m) => (!conHoras(m) ? "—" : hhmm(m.entrada)))}
        ${fila("Salida más tarde", (m, i) => mejores.salida.celda(i, m.salida === null ? "—" : hhmm(m.salida)))}
        ${fila("Huecos por semana", (m, i) => mejores.huecos.celda(i, `${m.huecos} min${m.huecoMax ? ` · el mayor ${m.huecoMax} min` : ""}`))}
        ${fila("Docentes", (m) => esc(m.docentes.join("; ") || "Sin asignar") + (m.sinDocente ? ` <span class="small muted">(${m.sinDocente} sección(es) sin docente publicado)</span>` : ""))}
        ${prefsFilas}
      </tbody></table></div>
    ${ms.some((m) => m.prefs.length) ? "" : '<p class="small muted">Guarda tus preferencias en «Generar» para ver cuáles cumple cada horario.</p>'}
    <div class="comparar-calendarios">${horarios.map((h) => `<div><h3>${esc(h.nombre)}</h3>
      ${calendario(bloquesDeSecciones(h.detalle.secciones || []), { compacto: true })}</div>`).join("")}</div>
  </section>`;
}
