import {test} from "node:test";
import assert from "node:assert/strict";
import {cargarMallas, selectorMallas, contextoMateria} from "../public/js/malla-doble.js";

const principal = {
  malla: {carrera:"1AAA", titulo:"Carrera A", version:"v1"},
  periodo: "SYN1",
  eleg: {carrera:"1AAA", version:"v1", creditos:{aprobados:3,total:12}, conteo:{aprobada:1},
    materias:[{codigo:"A"}, {codigo:"C", estado:"aprobada"}, {codigo:"D"}]},
  progreso: {aprobadas:["C"], equivalencias:{D:"Otra materia"}},
};
const otra = {carrera:"1BBB", titulo:'B <carrera> "dos"', version:"v2"};
const perfil = {carrera:"1AAA", segunda_carrera:"1BBB", aprobadas_segunda:["B"], revision:4};
const informe = {
  ...perfil, version:"v1", avisos:[{codigo:"D",mensaje:"Reglas diferentes"}],
  progreso_segunda:{carrera:"1BBB",version:"v2",creditos:{aprobados:6,total:12},conteo:{aprobada:2},
    materias:[{codigo:"B",estado:"aprobada"},{codigo:"C",estado:"aprobada"},{codigo:"D",estado:"bloqueada"}]},
};
const api = {
  segundaCarrera: async () => perfil,
  malla: async id => {assert.equal(id, otra.carrera); return otra;},
  elegibilidadDoble: async (...args) => {
    assert.deepEqual(args, [principal.periodo, otra.carrera, ["B"]]);
    return informe;
  },
};

test("Una carrera no genera una simulación. El perfil permite añadir la segunda", async () => {
  const datos = await cargarMallas({segundaCarrera: async () => ({carrera:"1AAA",segunda_carrera:null})}, principal);
  assert.equal(datos.segunda, null);
  const html = selectorMallas(datos, "1AAA");
  assert.match(html, /#\/perfil\?ver=segunda/);
  assert.doesNotMatch(html, /data-malla-carrera/);
});

test("Cada malla muestra sus créditos y materias, sin sumar la otra", async () => {
  const datos = await cargarMallas(api, principal);
  assert.equal(datos.segunda.eleg, informe.progreso_segunda);
  const html = selectorMallas(datos, "1BBB");
  assert.match(html, /data-malla-carrera="1AAA" aria-pressed="false"/);
  assert.match(html, /data-malla-carrera="1BBB" aria-pressed="true"/);
  assert.match(html, /25 %/);
  assert.match(html, /<progress [^>]*value="25" max="100"/);
  assert.doesNotMatch(html, /style=/);
  assert.match(html, /50 %/);
  assert.match(html, /1 aprobada\b/);
  assert.match(html, /2 aprobadas/);
  assert.match(html, /&lt;carrera&gt;/);
  assert.doesNotMatch(html, /<carrera>/);
});

test("Las exclusivas se editan aparte. Una coincidencia solo se gestiona en la principal", async () => {
  const datos = await cargarMallas(api, principal);
  const exclusiva = contextoMateria(datos,"1BBB","B");
  assert.deepEqual([...exclusiva.aprobadas], ["B"]);
  assert.equal(exclusiva.compartida, false);
  assert.deepEqual(exclusiva.equivalencias, {});
  assert.equal(contextoMateria(datos,"1BBB","C").compartida, true);
  assert.equal(contextoMateria(datos,"1BBB","D").aviso, "Reglas diferentes");
  assert.equal(contextoMateria(datos,"1AAA","D").equivalencias.D, "Otra materia");
  assert.equal(contextoMateria(datos,"1BBB","A"), null);
  assert.equal(contextoMateria(datos,"1XXX","A"), null);
  assert.deepEqual(principal.progreso.aprobadas, ["C"]);
});

test("Cuando el catálogo cambia o falla la consulta, no se mezclan los avances", async () => {
  for (const cambio of [
    {segundaCarrera: async () => { throw new Error("sin red"); }},
    {malla: async () => ({...otra,version:"vieja"})},
    {elegibilidadDoble: async () => ({...informe, carrera:"1XXX"})},
    {elegibilidadDoble: async () => ({...informe, aprobadas_segunda:[]})},
    {elegibilidadDoble: async () => ({...informe, progreso_segunda:null})},
  ]) {
    const datos = await cargarMallas({...api,...cambio}, principal);
    assert.equal(datos.segunda, null);
    assert.equal(datos.principal.eleg, principal.eleg);
    assert.match(selectorMallas(datos,"1AAA"), /Reintentar/);
  }
  await assert.rejects(cargarMallas({...api, segundaCarrera:async () => {throw {estado:401};}}, principal),
    e => e.estado === 401);
  await assert.rejects(cargarMallas({...api, segundaCarrera:async () => ({...perfil,carrera:"1CCC"})}, principal));
});
