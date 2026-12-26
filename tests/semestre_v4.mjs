import assert from "node:assert/strict";
import {test} from "node:test";
import {agendaIcs, asistencia, balance, estadoEvento, fechaQuito, mes, semana, semanaActual}
  from "../public/js/semestre-calculos.js";
import {resumenSemestre} from "../public/js/semestre.js";

const ahora = new Date("2027-01-04T04:51:00Z");
const tarea = {
  id: "d43404eb-370f-41e1-90b3-c90789936faa", tipo: "entrega", materia: "SYN 1101", titulo: "Diseño",
  fecha: "2027-01-03", hora: "23:50", hecho: false, peso: 40, nota: 80, aviso: 15,
};
const futuro = {...tarea, fecha: "2027-01-04", id: "668d49e8-4930-40c6-abf1-c891b732572b"};

test("El domingo de Quito aún pertenece a la semana anterior, incluso desde otra zona", () => {
  assert.equal(fechaQuito(ahora), "2027-01-03");
  const dias = semana("2027-01-03");
  assert.equal(dias[0], "2026-12-28");
  assert.equal(dias.at(-1), "2027-01-03");
  assert.equal(mes("2028-02-23").filter(d => d?.startsWith("2028-02")).length, 29);
  assert.equal(estadoEvento(tarea, ahora), "atrasada");
  assert.equal(estadoEvento({...tarea, hecho:true}, ahora), "hecha");
  assert.equal(estadoEvento(futuro, ahora), "pendiente");
  const r = semanaActual([futuro, tarea, {...tarea, hecho:true}], ahora);
  assert.equal(r.hechas, 1);
  assert.equal(r.total, 2);
  assert.equal(r.atrasadas, 1);
  assert.deepEqual(r.pendientes, [tarea, futuro]);
});

test("La nota requerida se redondea hacia arriba sin ignorar ceros ni exigir ponderaciones completas", () => {
  const r = balance([tarea, {...tarea, peso:10, nota:null}], 85);
  assert.equal(r.puntos, 32);
  assert.equal(r.promedio, 80);
  assert.equal(r.evaluado, 40);
  assert.equal(r.sinAsignar, 50);
  assert.equal(r.necesaria, 88.34);
  assert.equal(balance([{peso:25,nota:0}], 75).necesaria, 100);
  assert.equal(balance([{peso:90,nota:100}], 80).necesaria, 0);
  assert.ok(balance([{peso:90,nota:0}], 80).necesaria > 100);
  assert.equal(balance([{peso:100,nota:60}], 60).necesaria, null);
  assert.equal(balance([{peso:0,nota:40}], null).promedio, null);
  assert.equal(balance([],null).necesaria, null);
  assert.equal(balance([{peso:33.33,nota:70}],70).necesaria, 70);
  for (const invalido of [[tarea,{peso:60.01,nota:null}], [{peso:-1,nota:null}], [{peso:1,nota:101}]])
    assert.throws(() => balance(invalido, 80));
});

test("Asistencia informativa sin inventar tratamiento de justificaciones", () => {
  const datos = ["falta","presente","presente","justificada"].map(estado => ({estado}));
  const r = asistencia(datos);
  assert.equal(r.presentes, 2);
  assert.equal(r.faltas, 1);
  assert.equal(r.justificadas, 1);
  assert.equal(r.porcentaje, 200/3);
  assert.equal(asistencia([{estado:"justificada"}]).porcentaje, null);
});

test("El ICS escapa texto, conserva la fecha al cruzar medianoche y omite datos académicos privados", () => {
  const maliciosa = {...tarea,titulo:"Prueba, día;\r\nEND:VEVENT\r\n" + "ñ".repeat(94)};
  const ics = agendaIcs([maliciosa, {...futuro, hecho:true}], ahora);
  assert.equal((ics.match(/^BEGIN:VEVENT/gm)||[]).length, 1);
  assert.equal((ics.match(/^END:VEVENT/gm)||[]).length, 1);
  assert.ok(ics.includes("DTSTART:20270104T045000Z"));
  assert.ok(ics.includes("TRIGGER:-PT15M"));
  assert.ok(ics.includes("Prueba\\, día\\;\\nEND:VEVENT"));
  assert.ok(ics.split("\r\n").every(l => Buffer.byteLength(l) <= 75));
  assert.ok(!/nota|peso|SCORE|asistencia/i.test(ics));
  assert.ok(!agendaIcs([{...tarea,aviso:0}], ahora).includes("VALARM"));
  assert.throws(() => agendaIcs([{...tarea,fecha:"2027-02-30"}]));
  assert.throws(() => agendaIcs([{...tarea,aviso:-1}]));
  assert.throws(() => agendaIcs([{...tarea,id:"x\nEND:VEVENT"}]));
});

test("El panel escapa las etiquetas de origen personal y no devuelve notas", () => {
  const html = resumenSemestre({eventos:[{...tarea, titulo:"<img src=x>",materia:"<b>"}]});
  assert.match(html,/&lt;img/);
  assert.doesNotMatch(html,/<img|\bnota\b|\bpeso\b/);
  assert.match(html,/#\/semestre/);
});
