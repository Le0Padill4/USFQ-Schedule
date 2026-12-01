// Lógica pura del planificador (sin DOM) para poder probarla con `node --test`.
// Reglas de la malla: expresiones Y/O ('&' y '|', '&' tiene mayor precedencia),
// igual que el contrato "AND de OR" de domain/curriculum_graph/rules.py.

export const DAYS = ["L", "M", "X", "J", "V", "S", "D"];
export const DAY_NAMES = {
  L: "Lunes", M: "Martes", X: "Miércoles", J: "Jueves", V: "Viernes", S: "Sábado", D: "Domingo",
};

/** "cmp-3002", "CMP3002", " cmp 3002e " -> "CMP 3002" / "CMP 3002E". */
export function normalizeCode(raw) {
  const s = String(raw ?? "").toUpperCase().replace(/[^A-Z0-9]+/g, " ").trim();
  const m = s.match(/^([A-Z]{2,6})\s*(\d{3,4}[A-Z]?)$/);
  return m ? `${m[1]} ${m[2]}` : s;
}

// ---------------------------------------------------------------- requisitos

function tokenize(expr) {
  const tokens = [];
  const re = /\s*(\(|\)|&|\||[A-Z]+>=\d+|[A-Z]{2,6} \d{3,4}[A-Z]?)/gy;
  let m;
  let pos = 0;
  while (pos < expr.length) {
    re.lastIndex = pos;
    m = re.exec(expr);
    if (!m) {
      if (/^\s*$/.test(expr.slice(pos))) break;
      throw new Error(`Requisito no reconocido cerca de: "${expr.slice(pos)}"`);
    }
    tokens.push(m[1]);
    pos = re.lastIndex;
  }
  return tokens;
}

/** Convierte "A & (B | C)" en un árbol {type:'and'|'or'|'course'|'test'}. */
export function parseReq(expr) {
  if (!expr || !expr.trim()) return null;
  const tokens = tokenize(expr);
  let i = 0;
  const peek = () => tokens[i];
  const take = () => tokens[i++];

  function atom() {
    const t = take();
    if (t === "(") {
      const node = orExpr();
      if (take() !== ")") throw new Error(`Falta ')' en: ${expr}`);
      return node;
    }
    if (t === undefined || t === ")" || t === "&" || t === "|") {
      throw new Error(`Requisito mal formado: ${expr}`);
    }
    const test = t.match(/^([A-Z]+)>=(\d+)$/);
    if (test) return { type: "test", code: test[1], min: Number(test[2]) };
    return { type: "course", code: t };
  }
  function andExpr() {
    const items = [atom()];
    while (peek() === "&") { take(); items.push(atom()); }
    return items.length === 1 ? items[0] : { type: "and", items };
  }
  function orExpr() {
    const items = [andExpr()];
    while (peek() === "|") { take(); items.push(andExpr()); }
    return items.length === 1 ? items[0] : { type: "or", items };
  }
  const tree = orExpr();
  if (i !== tokens.length) throw new Error(`Sobran símbolos en: ${expr}`);
  return tree;
}

/** ctx = {passed:Set<string>, tests:{ESLEXO:number, GREXO:number}} */
export function evalReq(tree, ctx) {
  if (!tree) return true;
  switch (tree.type) {
    case "course": return ctx.passed.has(tree.code);
    case "test": return (ctx.tests?.[tree.code] ?? 0) >= tree.min;
    case "and": return tree.items.every((t) => evalReq(t, ctx));
    case "or": return tree.items.some((t) => evalReq(t, ctx));
    default: throw new Error(`Nodo desconocido ${tree.type}`);
  }
}

/** Texto legible de lo que falta (solo las ramas no cumplidas). */
export function describeMissing(tree, ctx, names = {}) {
  if (!tree || evalReq(tree, ctx)) return "";
  const label = (t) => {
    if (t.type === "course") return names[t.code] ? `${t.code} (${names[t.code]})` : t.code;
    if (t.type === "test") return t.code === "ESLEXO" ? `inglés exonerado nivel ≥ ${t.min}` : `${names[t.code] ?? t.code}`;
    const parts = t.items.filter((x) => !evalReq(x, ctx)).map((x) => (x.type === "and" || x.type === "or") ? `(${label(x)})` : label(x));
    if (t.type === "or") return t.items.map((x) => (x.type === "and" ? `(${label(x)})` : label(x))).join(" o ");
    return parts.join(" y ");
  };
  return label(tree);
}

/** Todos los códigos de materia que aparecen en la expresión. */
export function reqCodes(tree, out = new Set()) {
  if (!tree) return out;
  if (tree.type === "course") out.add(tree.code);
  else if (tree.items) tree.items.forEach((t) => reqCodes(t, out));
  return out;
}

/** Clasifica la malla para un estudiante: aprobadas, habilitadas y bloqueadas. */
export function classifyCourses(courses, ctx, names = {}) {
  const passed = [];
  const eligible = [];
  const blocked = [];
  for (const c of courses) {
    if (ctx.passed.has(c.code)) { passed.push(c); continue; }
    const tree = parseReq(c.req);
    if (evalReq(tree, ctx)) eligible.push(c);
    else blocked.push({ ...c, missing: describeMissing(tree, ctx, names) });
  }
  return { passed, eligible, blocked };
}

/** Avisos cuando se marca una materia aprobada sin su prerrequisito marcado. */
export function inconsistentPassed(courses, ctx) {
  const out = [];
  for (const c of courses) {
    if (!ctx.passed.has(c.code)) continue;
    if (!evalReq(parseReq(c.req), ctx)) out.push(c.code);
  }
  return out;
}

// ---------------------------------------------------------------- oferta

function parseTime(raw) {
  const s = String(raw ?? "").trim();
  const m = s.match(/^(\d{1,2}):?(\d{2})$/);
  if (!m) return null;
  const h = Number(m[1]);
  const min = Number(m[2]);
  if (h > 23 || min > 59) return null;
  return h * 60 + min;
}

export function formatTime(minutes) {
  const h = String(Math.floor(minutes / 60)).padStart(2, "0");
  const m = String(minutes % 60).padStart(2, "0");
  return `${h}:${m}`;
}

const FULL_DAYS = {
  LUNES: "L", MARTES: "M", MIERCOLES: "X", "MIÉRCOLES": "X", JUEVES: "J", VIERNES: "V", SABADO: "S", "SÁBADO": "S", DOMINGO: "D",
  LUN: "L", MAR: "M", MIE: "X", "MIÉ": "X", JUE: "J", VIE: "V", SAB: "S", "SÁB": "S", DOM: "D",
  MONDAY: "L", TUESDAY: "M", WEDNESDAY: "X", THURSDAY: "J", FRIDAY: "V", SATURDAY: "S", SUNDAY: "D",
};

/** "LXV", "L,X,V", "Lunes Miércoles", "MWF" (inglés) -> ["L","X","V"]. */
export function parseDays(raw) {
  const s = String(raw ?? "").toUpperCase().trim();
  if (!s) return [];
  const words = s.split(/[\s,;/-]+/).filter(Boolean);
  if (words.every((w) => FULL_DAYS[w])) return [...new Set(words.map((w) => FULL_DAYS[w]))];
  const letters = s.replace(/[^A-Z]/g, "").split("");
  const english = letters.some((ch) => "TRFU".includes(ch));
  const map = english
    ? { M: "L", T: "M", W: "X", R: "J", F: "V", S: "S", U: "D" }
    : { L: "L", M: "M", X: "X", W: "X", J: "J", V: "V", S: "S", D: "D" };
  const out = [];
  for (const ch of letters) {
    if (!map[ch]) throw new Error(`Día no reconocido: "${raw}"`);
    if (!out.includes(map[ch])) out.push(map[ch]);
  }
  return out;
}

function splitCsvLine(line, sep) {
  const out = [];
  let cur = "";
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (quoted) {
      if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; }
      else if (ch === '"') quoted = false;
      else cur += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === sep) { out.push(cur); cur = ""; }
    else cur += ch;
  }
  out.push(cur);
  return out.map((v) => v.trim());
}

const ALIASES = {
  nrc: ["nrc"],
  code: ["codigo", "código", "code", "materia", "curso", "subject_course"],
  name: ["nombre", "titulo", "título", "title", "name"],
  section: ["paralelo", "seccion", "sección", "section"],
  teacher: ["docente", "profesor", "instructor", "teacher"],
  capacity: ["cupos", "capacidad", "cupo", "capacity"],
  enrolled: ["inscritos", "matriculados", "enrolled"],
  available: ["disponibles", "cupos_disponibles", "available", "vacantes"],
  term: ["periodo", "período", "term"],
  place: ["lugar", "aula", "salon", "salón", "room"],
  days: ["dias", "días", "days"],
  start: ["inicio", "hora_inicio", "desde", "start"],
  end: ["fin", "hora_fin", "hasta", "end"],
  schedule: ["horario", "schedule"],
  credits: ["creditos", "créditos", "credits"],
  kind: ["tipo", "tipo_curso", "componente", "type"],
};

function pick(obj, key) {
  for (const alias of ALIASES[key]) {
    if (obj[alias] !== undefined && obj[alias] !== "") return obj[alias];
  }
  return undefined;
}

function toInt(v) {
  if (v === undefined || v === null || v === "") return null;
  const n = Number(String(v).replace(/[^\d-]/g, ""));
  return Number.isFinite(n) ? n : null;
}

/** "LX 07:00-08:20; J 10:00-11:20" -> bloques. */
export function parseScheduleText(raw) {
  const blocks = [];
  const s = String(raw ?? "").trim();
  if (!s) return blocks;
  for (const part of s.split(/[;|\n]+/)) {
    const m = part.trim().match(/^(.+?)\s+(\d{1,2}:?\d{2})\s*[-–a]+\s*(\d{1,2}:?\d{2})$/i);
    if (!m) throw new Error(`Horario no reconocido: "${part.trim()}"`);
    for (const day of parseDays(m[1])) blocks.push({ day, start: parseTime(m[2]), end: parseTime(m[3]) });
  }
  return blocks;
}

function lowerKeys(o) {
  const r = {};
  for (const [k, v] of Object.entries(o)) r[k.trim().toLowerCase().replace(/\s+/g, "_")] = v;
  return r;
}

function blocksFromRecord(rec) {
  const blocks = [];
  const horarios = rec.horarios ?? rec.blocks ?? rec.sesiones;
  if (Array.isArray(horarios)) {
    for (const h0 of horarios) {
      const h = lowerKeys(h0);
      const start = parseTime(pick(h, "start"));
      const end = parseTime(pick(h, "end"));
      const days = h.day ? parseDays(h.day) : parseDays(pick(h, "days"));
      for (const day of days) blocks.push({ day, start, end });
    }
  } else if (pick(rec, "schedule")) {
    blocks.push(...parseScheduleText(pick(rec, "schedule")));
  } else if (pick(rec, "days") !== undefined) {
    const start = parseTime(pick(rec, "start"));
    const end = parseTime(pick(rec, "end"));
    for (const day of parseDays(pick(rec, "days"))) blocks.push({ day, start, end });
  }
  for (const b of blocks) {
    if (b.start === null || b.end === null || b.end <= b.start) {
      throw new Error(`Hora inválida en NRC ${pick(rec, "nrc")}`);
    }
  }
  return blocks;
}

/**
 * Lee la oferta (JSON o CSV). Cada fila de CSV es un bloque horario; las filas
 * con el mismo (periodo, NRC) se agrupan en una sola sección.
 */
export function parseOffering(text, filename = "") {
  const trimmed = text.replace(/^﻿/, "").trim();
  let records;
  if (/\.json$/i.test(filename) || trimmed.startsWith("{") || trimmed.startsWith("[")) {
    const data = JSON.parse(trimmed);
    const list = Array.isArray(data) ? data : (data.ofertas ?? data.secciones ?? data.sections ?? data.offerings);
    if (!Array.isArray(list)) throw new Error("El JSON debe ser una lista o tener la clave 'ofertas'.");
    const term = Array.isArray(data) ? undefined : data.periodo;
    records = list.map((r) => ({ periodo: term, ...lowerKeys(r) }));
  } else {
    const lines = trimmed.split(/\r?\n/).filter((l) => l.trim());
    if (lines.length < 2) throw new Error("El CSV no tiene filas de datos.");
    const sep = (lines[0].match(/;/g) || []).length > (lines[0].match(/,/g) || []).length ? ";" : ",";
    const header = splitCsvLine(lines[0], sep).map((h) => h.toLowerCase().replace(/\s+/g, "_"));
    records = lines.slice(1).map((line) => {
      const cells = splitCsvLine(line, sep);
      const rec = {};
      header.forEach((h, i) => { rec[h] = cells[i] ?? ""; });
      return rec;
    });
  }

  const byKey = new Map();
  for (const rec of records) {
    const nrc = String(pick(rec, "nrc") ?? "").trim();
    const code = normalizeCode(pick(rec, "code"));
    if (!nrc || !code) throw new Error("Cada fila necesita NRC y código de materia.");
    const term = String(pick(rec, "term") ?? "").trim();
    const key = `${term}|${nrc}`;
    let sec = byKey.get(key);
    if (!sec) {
      const capacity = toInt(pick(rec, "capacity"));
      const enrolled = toInt(pick(rec, "enrolled"));
      const availableField = toInt(pick(rec, "available"));
      sec = {
        nrc, term, code,
        name: String(pick(rec, "name") ?? "").trim(),
        section: String(pick(rec, "section") ?? "").trim(),
        teacher: String(pick(rec, "teacher") ?? "").trim(),
        place: String(pick(rec, "place") ?? "").trim(),
        kind: String(pick(rec, "kind") ?? "").trim(),
        credits: toInt(pick(rec, "credits")),
        capacity, enrolled,
        available: availableField !== null ? availableField
          : capacity !== null && enrolled !== null ? capacity - enrolled
          : null,
        blocks: [],
      };
      byKey.set(key, sec);
    } else if (sec.code !== code) {
      throw new Error(`El NRC ${nrc} aparece con dos materias (${sec.code} y ${code}).`);
    }
    sec.blocks.push(...blocksFromRecord(rec));
  }
  return [...byKey.values()];
}

// ---------------------------------------------------------------- cruces y cupo

export function overlaps(a, b) {
  return a.day === b.day && a.start < b.end && b.start < a.end;
}

/** Devuelve los cruces de `section` con las secciones ya elegidas. */
export function conflictsWith(section, chosen) {
  const out = [];
  for (const other of chosen) {
    if (other.nrc === section.nrc && other.term === section.term) continue;
    for (const a of section.blocks) {
      const hit = other.blocks.find((b) => overlaps(a, b));
      if (hit) { out.push({ other, day: a.day, start: Math.max(a.start, hit.start), end: Math.min(a.end, hit.end) }); break; }
    }
  }
  return out;
}

/**
 * Componentes (Teoría, Ejercicios, Laboratorio...) que la oferta tiene para una
 * materia elegida y que todavía no se eligieron.
 */
export function missingComponents(chosen, offer) {
  const out = [];
  for (const code of new Set(chosen.map((c) => c.code))) {
    const offered = new Set(offer.filter((s) => s.code === code).map((s) => s.kind).filter(Boolean));
    const picked = new Set(chosen.filter((c) => c.code === code).map((c) => c.kind));
    for (const kind of offered) if (!picked.has(kind)) out.push({ code, kind });
  }
  return out;
}

/**
 * ¿Se puede elegir la sección? Reglas: tiene cupo, no repite materia (por componente) y no se
 * cruza con lo ya elegido. Una sección sin dato de cupo se permite con aviso.
 */
export const MIN_CREDITS = 12;
export const MAX_CREDITS = 16;

/**
 * Créditos de una selección: cada materia cuenta una sola vez aunque tenga
 * varios componentes (Teoría + Laboratorio). `creditsFor(code, section)`
 * devuelve los créditos de la materia (por defecto, los de la sección).
 */
export function totalCredits(chosen, creditsFor = (_code, sec) => sec.credits ?? 0) {
  const seen = new Map();
  for (const sec of chosen) if (!seen.has(sec.code)) seen.set(sec.code, Number(creditsFor(sec.code, sec)) || 0);
  let sum = 0;
  for (const c of seen.values()) sum += c;
  return sum;
}

/** Estado del horario respecto al rango de créditos permitido. */
export function creditStatus(credits, min = MIN_CREDITS, max = MAX_CREDITS) {
  if (credits < min) return { ok: false, reason: `Te faltan ${min - credits} créditos: el mínimo es ${min}.` };
  if (credits > max) return { ok: false, reason: `Te pasas por ${credits - max} créditos: el máximo es ${max}.` };
  return { ok: true, reason: "" };
}

export function canChoose(section, chosen, limits = {}) {
  if (section.available !== null && section.available <= 0) {
    return { ok: false, reason: "Sin cupo disponible" };
  }
  const max = limits.maxCredits ?? MAX_CREDITS;
  const creditsFor = limits.creditsFor ?? ((_code, sec) => sec.credits ?? 0);
  if (!chosen.some((c) => c.code === section.code)) {
    const now = totalCredits(chosen, creditsFor);
    const add = Number(creditsFor(section.code, section)) || 0;
    if (now + add > max) {
      return { ok: false, reason: `Superaría el máximo de ${max} créditos (llevas ${now}, esta materia suma ${add})` };
    }
  }
  const same = chosen.find((c) => c.code === section.code && (c.kind ?? "") === (section.kind ?? "") && c.nrc !== section.nrc);
  if (same) {
    const what = section.kind ? `${same.code} · ${section.kind}` : same.code;
    return { ok: false, reason: `Ya elegiste ${what} (NRC ${same.nrc})` };
  }
  const hits = conflictsWith(section, chosen);
  if (hits.length) {
    const h = hits[0];
    return {
      ok: false,
      reason: `Cruce con ${h.other.code} NRC ${h.other.nrc} el ${DAY_NAMES[h.day]} ${formatTime(h.start)}–${formatTime(h.end)}`,
    };
  }
  return { ok: true, reason: section.available === null ? "Cupo no informado en la oferta" : "" };
}
