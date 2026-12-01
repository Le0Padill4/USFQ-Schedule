// Ejecutar con: node --test tests/web/
// Usa solo el módulo de Node (sin dependencias). Las ofertas de estas pruebas
// son sintéticas (NRC "A1", "B1"...): no representan NRC reales.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  normalizeCode, parseReq, evalReq, classifyCourses, describeMissing, parseDays,
  parseOffering, conflictsWith, canChoose, missingComponents, totalCredits, creditStatus,
} from "../../public/logic.js";

const MALLAS = JSON.parse(readFileSync(new URL("../../public/data/mallas.json", import.meta.url), "utf8"));
const ctx = (passed, exo = 0) => ({ passed: new Set(passed), tests: { ESLEXO: exo } });

test("normaliza códigos de materia", () => {
  assert.equal(normalizeCode("cmp-3002"), "CMP 3002");
  assert.equal(normalizeCode("CMP3002"), "CMP 3002");
  assert.equal(normalizeCode(" mat 2004e "), "MAT 2004E");
});

test("todas las expresiones de la malla se pueden leer", () => {
  for (const career of Object.values(MALLAS.careers)) {
    for (const c of career.courses) assert.doesNotThrow(() => parseReq(c.req), c.code);
  }
});

test("Y tiene mayor precedencia que O", () => {
  const t = parseReq("AA 1000 | BB 1000 & CC 1000");
  assert.equal(evalReq(t, ctx(["AA 1000"])), true);
  assert.equal(evalReq(t, ctx(["BB 1000"])), false);
  assert.equal(evalReq(t, ctx(["BB 1000", "CC 1000"])), true);
});

test("prueba de nivel ESLEXO", () => {
  const t = parseReq("CMP 3002 & (ENG 1001E | ESL 0006 | ESLEXO>=6)");
  assert.equal(evalReq(t, ctx(["CMP 3002"], 5)), false);
  assert.equal(evalReq(t, ctx(["CMP 3002"], 6)), true);
  assert.equal(evalReq(t, ctx(["CMP 3002", "ESL 0006"])), true);
});

test("expresiones mal formadas lanzan error", () => {
  assert.throws(() => parseReq("CMP 3002 &"));
  assert.throws(() => parseReq("(CMP 3002"));
  assert.throws(() => parseReq("CMP 3002 CMP 3005"));
});

test("habilitadas y bloqueadas en 1CMP", () => {
  const courses = MALLAS.careers["1CMP"].courses;
  const { eligible, blocked } = classifyCourses(courses, ctx(["CMP 2102"]), MALLAS.names);
  assert.ok(eligible.some((c) => c.code === "CMP 3002"));
  const b = blocked.find((c) => c.code === "CMP 4007");
  assert.ok(b);
  assert.match(b.missing, /CMP 3002/);
  assert.match(b.missing, /CMP 3005/);
});

test("una equivalencia fuera de malla habilita el grupo O", () => {
  const courses = MALLAS.careers["1CMP"].courses;
  const { eligible } = classifyCourses(courses, ctx(["MAT 1301"]));
  assert.ok(eligible.some((c) => c.code === "MAT 2004"));
});

test("una materia aprobada no se ofrece otra vez", () => {
  const courses = MALLAS.careers["1CMP"].courses;
  const { eligible, passed } = classifyCourses(courses, ctx(["ESP 1001"]));
  assert.ok(passed.some((c) => c.code === "ESP 1001"));
  assert.ok(!eligible.some((c) => c.code === "ESP 1001"));
});

test("describeMissing devuelve vacío si se cumple", () => {
  assert.equal(describeMissing(parseReq("CMP 2102"), ctx(["CMP 2102"])), "");
});

test("lee días en español e inglés", () => {
  assert.deepEqual(parseDays("LXV"), ["L", "X", "V"]);
  assert.deepEqual(parseDays("Lunes, Miércoles"), ["L", "X"]);
  assert.deepEqual(parseDays("MWF"), ["L", "X", "V"]);
  assert.deepEqual(parseDays("TR"), ["M", "J"]);
  assert.throws(() => parseDays("LQ"));
});

const CSV = `periodo;nrc;codigo;nombre;paralelo;docente;dias;inicio;fin;cupos;inscritos
202620;A1;CMP-3002;Estructuras de Datos;1;Docente 1;LX;07:00;08:20;30;30
202620;A2;CMP-3002;Estructuras de Datos;2;Docente 2;LX;07:00;08:20;30;12
202620;B1;CMP-3005;Teoría de la Computación;1;Docente 3;LX;08:00;09:20;25;5
202620;B2;CMP-3005;Teoría de la Computación;2;Docente 3;MJ;10:00;11:20;25;5
202620;B2;CMP-3005;Teoría de la Computación;2;Docente 3;V;10:00;10:50;25;5`;

test("lee CSV y agrupa bloques por NRC", () => {
  const offer = parseOffering(CSV, "oferta.csv");
  assert.equal(offer.length, 4);
  const b2 = offer.find((s) => s.nrc === "B2");
  assert.equal(b2.code, "CMP 3005");
  assert.equal(b2.blocks.length, 3);
  assert.equal(offer.find((s) => s.nrc === "A1").available, 0);
  assert.equal(offer.find((s) => s.nrc === "A2").available, 18);
});

test("lee JSON con horarios anidados y campo disponibles", () => {
  const offer = parseOffering(JSON.stringify({
    periodo: "202620",
    ofertas: [{ nrc: "C1", codigo: "MAT 2004", nombre: "Discretas", disponibles: 3,
      horarios: [{ dias: "MJ", inicio: "0830", fin: "0950" }] }],
  }), "oferta.json");
  assert.equal(offer[0].term, "202620");
  assert.equal(offer[0].available, 3);
  assert.deepEqual(offer[0].blocks.map((b) => b.day), ["M", "J"]);
  assert.equal(offer[0].blocks[0].start, 8 * 60 + 30);
});

test("rechaza un NRC repetido con dos materias y horas inválidas", () => {
  assert.throws(() => parseOffering("nrc,codigo,dias,inicio,fin\nZ1,CMP 3002,L,07:00,08:00\nZ1,CMP 3005,L,09:00,10:00"));
  assert.throws(() => parseOffering("nrc,codigo,dias,inicio,fin\nZ1,CMP 3002,L,09:00,08:00"));
});

test("sin cupo no se puede elegir", () => {
  const offer = parseOffering(CSV, "oferta.csv");
  const r = canChoose(offer.find((s) => s.nrc === "A1"), []);
  assert.equal(r.ok, false);
  assert.equal(r.reason, "Sin cupo disponible");
});

test("detecta cruces y deja elegir lo que no se cruza", () => {
  const offer = parseOffering(CSV, "oferta.csv");
  const a2 = offer.find((s) => s.nrc === "A2");
  const b1 = offer.find((s) => s.nrc === "B1");
  const b2 = offer.find((s) => s.nrc === "B2");
  assert.equal(conflictsWith(b1, [a2]).length, 1);
  const r = canChoose(b1, [a2]);
  assert.equal(r.ok, false);
  assert.match(r.reason, /Cruce con CMP 3002 NRC A2/);
  assert.equal(canChoose(b2, [a2]).ok, true);
});

test("bloques contiguos no son cruce", () => {
  const offer = parseOffering("nrc,codigo,dias,inicio,fin,cupos\nX1,AAA 1000,L,07:00,08:00,5\nX2,BBB 1000,L,08:00,09:00,5");
  assert.equal(canChoose(offer[1], [offer[0]]).ok, true);
});

test("no se elige dos veces la misma materia", () => {
  const offer = parseOffering(CSV, "oferta.csv");
  const a2 = offer.find((s) => s.nrc === "A2");
  const otro = { ...a2, nrc: "A9", blocks: [{ day: "S", start: 600, end: 660 }], available: 4 };
  assert.equal(canChoose(otro, [a2]).ok, false);
});

test("Teoría y Ejercicios de la misma materia se pueden elegir juntos", () => {
  const offer = parseOffering(`nrc,codigo,tipo,dias,inicio,fin,cupos,inscritos
K1,MAT 1201,Teoría,LX,07:00,08:20,30,10
K2,MAT 1201,Ejercicios,V,07:00,07:50,30,10
K3,MAT 1201,Teoría,MJ,07:00,08:20,30,10`);
  const [k1, k2, k3] = offer;
  assert.equal(k1.kind, "Teoría");
  assert.equal(canChoose(k2, [k1]).ok, true);
  const r = canChoose(k3, [k1]);
  assert.equal(r.ok, false);
  assert.match(r.reason, /MAT 1201 · Teoría/);
  assert.deepEqual(missingComponents([k1], offer), [{ code: "MAT 1201", kind: "Ejercicios" }]);
  assert.deepEqual(missingComponents([k1, k2], offer), []);
});

test("la oferta real publicada es coherente con la malla", () => {
  const text = readFileSync(new URL("../../public/data/oferta.json", import.meta.url), "utf8");
  const meta = JSON.parse(text);
  assert.equal(meta.periodo, "202620");
  const offer = parseOffering(text, "oferta.json");
  assert.ok(offer.length > 100);
  const malla = new Set(Object.values(MALLAS.careers).flatMap((c) => c.courses.map((x) => x.code)));
  const extra = new Set(["ADM 4006", "DIT 4001", "ICV 4080", "IIN 4011", "REL 4005"]);
  for (const s of offer) {
    assert.ok(malla.has(s.code) || extra.has(s.code), s.code);
    assert.ok(s.capacity !== null && s.enrolled !== null, s.nrc);
    for (const b of s.blocks) assert.ok(b.start < b.end, s.nrc);
  }
  assert.equal(new Set(offer.map((s) => s.nrc)).size, offer.length);
  // Docentes: solo el nombre (excepción de AGENTS.md); nunca correo ni ID Banner.
  const conDocente = offer.filter((s) => s.teacher);
  assert.ok(conDocente.length > offer.length / 2, "la mayoría de NRC traen docente");
  for (const s of meta.ofertas) {
    assert.deepEqual(Object.keys(s).filter((k) => /profesor|mail|banner|instructor/i.test(k)), [], s.nrc);
    assert.ok(!/@|\d{6,}/.test(s.docente ?? ""), `solo nombres en ${s.nrc}`);
  }
});

test("los créditos cuentan una vez por materia y respetan 12–16", () => {
  const offer = parseOffering(`nrc,codigo,tipo,dias,inicio,fin,cupos,inscritos,creditos
C1,AAA 1001,Teoría,L,07:00,08:00,30,1,3
C2,AAA 1001,Laboratorio,L,08:00,09:00,30,1,0
C3,BBB 1001,Teoría,M,07:00,08:00,30,1,3
C4,CCC 1001,Teoría,X,07:00,08:00,30,1,3
C5,DDD 1001,Teoría,J,07:00,08:00,30,1,3
C6,EEE 1001,Teoría,V,07:00,08:00,30,1,3
C7,FFF 1001,Teoría,S,07:00,08:00,30,1,3`);
  const [c1, c2, c3, c4, c5, c6, c7] = offer;
  assert.equal(totalCredits([c1, c2]), 3);
  assert.equal(creditStatus(9).ok, false);
  assert.match(creditStatus(9).reason, /faltan 3/);
  assert.equal(creditStatus(12).ok, true);
  assert.equal(creditStatus(16).ok, true);
  assert.equal(creditStatus(17).ok, false);
  const five = [c1, c3, c4, c5, c6];          // 15 créditos
  const r = canChoose(c7, five);              // 15 + 3 = 18 > 16
  assert.equal(r.ok, false);
  assert.match(r.reason, /máximo de 16 créditos/);
  assert.equal(canChoose(c2, [c1, c3, c4, c5, c6]).ok, true);  // el laboratorio no suma
  const byMalla = (code) => (code === "FFF 1001" ? 1 : 3);
  assert.equal(canChoose(c7, five, { creditsFor: byMalla }).ok, true); // 15 + 1 = 16
});
