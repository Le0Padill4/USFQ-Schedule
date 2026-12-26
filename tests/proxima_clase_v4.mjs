import assert from "node:assert/strict";
import {test} from "node:test";
import {horariosElegibles, proximaClase} from "../public/js/proxima-clase.js";

const lunes = {dia:0, inicio:"08:00", fin:"09:30"};
const seccion = {codigo:"SYN 1001", nrc:"9991", lugar:"Aula de prueba", reuniones:[lunes]};
const h = (id, secciones = [seccion], extra = {}) => ({id, nombre:"Prueba", creado:"2026-12-25T00:00:00Z",
  periodo:"202620", historico:false, simulacion:false, detalle:{valido:true, secciones}, ...extra});
const ahora = new Date("2027-01-11T12:59:00Z");

test("Solo horarios vigentes del período y sin mezclar secciones ni simulaciones", () => {
  const planes = [h("a"), h("b",[],{simulacion:true}), h("c",[],{historico:true}),
    h("d",[],{periodo:"202510"}), h("e",[seccion],{creado:"2026-12-26T00:00:00Z"}),
    h("f",[],{detalle:{valido:false}})];
  assert.deepEqual(horariosElegibles(planes,"202620").map(x=>x.id), ["e","a"]);
  assert.equal(proximaClase(planes[1],ahora), null);
  assert.equal(proximaClase(planes[2],ahora), null);
  assert.equal(proximaClase(planes[5],ahora), null);
});

test("Horario regular 202620, con inicio inclusivo, fin exclusivo y límites de clases", () => {
  const plan = h("a");
  const primera = proximaClase(plan,new Date("2026-12-01T01:00Z"));
  assert.equal(primera.fecha, "2027-01-11");
  assert.equal(primera.fuente, "regular");
  assert.equal(proximaClase(plan, ahora).enCurso, false);
  assert.equal(proximaClase(plan,new Date("2027-01-11T13:00Z")).enCurso, true);
  assert.equal(proximaClase(plan,new Date("2027-01-11T14:30Z")).fecha, "2027-01-18");
  assert.equal(proximaClase(plan,new Date("2027-05-05T01:00Z")), null);
});

test("Un bloque publicado prevalece sobre el patrón genérico y no se extiende fuera de su rango", () => {
  const bloque = {dias:"XJ",inicio:"19:30",fin:"21:00",fecha_inicio:"2027-01-14",fecha_fin:"2027-01-20",
    campus:"Prueba", edificio:"A", aula:"102"};
  const plan = h("b",[{...seccion,bloques_publicados:[bloque]}]);
  const primera = proximaClase(plan,ahora);
  assert.equal(primera.fecha, "2027-01-14");
  assert.equal(primera.fuente, "seccion");
  assert.match(primera.lugar, /102/);
  assert.equal(proximaClase(plan,new Date("2027-01-15T01:45Z")).enCurso, true);
  assert.equal(proximaClase(plan,new Date("2027-01-15T02:00Z")).fecha, "2027-01-20");
  assert.equal(proximaClase(plan,new Date("2027-01-21T02:00Z")), null);
});

test("Sin período conocido o en módulo se indica solamente el patrón, sin inventar fechas", () => {
  const r = proximaClase(h("a",[seccion],{periodo:"203040"}), ahora);
  assert.equal(r.fecha, null);
  assert.equal(r.fuente, "patron");
  assert.equal(r.dia, 0);
  assert.equal(r.enCurso, false);
  assert.equal(proximaClase(h("a",[{...seccion,sesion:"Módulo 1"}]),ahora).fecha,null);
});

test("Descarta tiempos inválidos y escoge el primer inicio entre todos los NRC", () => {
  const otra = {...seccion,nrc:"9992",reuniones:[{...lunes,inicio:"07:00"}]};
  assert.equal(proximaClase(h("a",[seccion,otra]),ahora).nrc,"9992");
  for (const r of [{...lunes,dia:7}, {...lunes,fin:"00:10"}, {...lunes,inicio:"30:00"},
    {...lunes,fecha_inicio:"2027-02-30"}, {...lunes,fecha_inicio:"2027-05-05",fecha_fin:"2027-01-01"}])
    assert.equal(proximaClase(h("a",[{...seccion,reuniones:[r]}]),ahora), null);
});
