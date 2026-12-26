import {test} from "node:test";
import assert from "node:assert/strict";
import {contextoDoble} from "../public/js/visitante.js";
import {mismoContexto, materiasGenerador, resumenSeleccion, opcionesCarrera} from "../public/js/doble-carrera.js";

const principal = {carrera:"1AAA", titulo:"Principal", modalidad:"Presencial"};
const otra = {id:"1BBB", titulo:"Computación", modalidad:"Modalidad presencial"};
const contexto = {segunda_carrera:otra.id, aprobadas_segunda:["BBB 2010","BBB 1001"]};
const materia = (codigo, carreras, mas={}) => ({codigo, carreras, creditos:3, estado:"habilitada", secciones_en_periodo:2, ...mas});
const materias = [materia("A",[principal.carrera]), materia("B",[otra.id]), materia("C",["1AAA","1BBB"]),
  materia("D",["1BBB"],{estado:"bloqueada"}), materia("E",["1BBB"],{marcador:true}),
  materia("F",["1BBB"],{estado:"desconocida"}), materia("G",["1AAA"],{secciones_en_periodo:0}),
  materia("H",["1BBB"],{estado:"aprobada"})];

test("Solo se envía el contexto del horario y jamás el perfil", () => {
  const respuesta = {...contexto, carrera:"1AAA", materias, aprobadas:["A"]};
  const copia = contextoDoble(respuesta);
  assert.deepEqual(copia, contexto);
  copia.aprobadas_segunda.reverse();
  assert.notDeepEqual(respuesta.aprobadas_segunda, copia.aprobadas_segunda);
  assert.ok(mismoContexto(respuesta,copia));
  assert.ok(!mismoContexto(respuesta,{}));
  assert.ok(!mismoContexto(respuesta,{...copia,aprobadas_segunda:[]}));
  assert.deepEqual(contextoDoble({aprobadas_segunda:["H"]}),{});
});

test("Las carreras se buscan por título o código y se explican las incompatibilidades", () => {
  const todas = [{...principal,id:"1AAA"},otra,{...otra,id:"MED",titulo:"Medicina Humana"},
    {...otra,id:"1BCC",titulo:"Finanzas",modalidad:"En línea"},{...otra,id:"1ADD",titulo:"Principal"},
    {...otra,id:"1AEN",titulo:" PRINCIPAL  "}];
  assert.deepEqual(opcionesCarrera(principal,todas,"computacion").map(c=>c.id),["1BBB"]);
  assert.deepEqual(opcionesCarrera(principal,todas,"1bb").map(c=>c.id),["1BBB"]);
  assert.deepEqual(opcionesCarrera(principal,todas,"").filter(c=>!c.motivo).map(c=>c.id),["1BBB"]);
});

test("Dos mallas no habilitan cursos bloqueados, marcadores ni materias sin NRC", () => {
  const r = materiasGenerador({...contexto,carrera:"1AAA",materias},new Set(["G"]));
  assert.deepEqual(r.disponibles.map(m=>[m.codigo,m.origen]),[["A","principal"],["B","segunda"],["C","ambas"]]);
  assert.deepEqual(r.exclusivas.map(m=>m.codigo),["B","D","F","H"]);
  assert.deepEqual(r.sinOferta.map(m=>m.codigo),["G"]);
  assert.equal(resumenSeleccion(r.disponibles,new Map([["A","req"],["B","alta"],["C","req"]])),
    "3 materias · 6 cr. fijos · hasta 9 cr.");
  assert.ok(materias.every(m=>!("origen" in m)));
});

test("Una sola carrera sigue usando exclusivamente su oferta y sus créditos", () => {
  const m = materia("A",undefined,{creditos:0,secciones_en_periodo:0});
  const r = materiasGenerador({carrera:"1AAA", materias:[m,materia("B")]},new Set(["A"]));
  assert.equal(r.disponibles.length,1);
  assert.equal(r.exclusivas.length,0);
  assert.equal(resumenSeleccion(r.disponibles,new Map([["A","req"]])),"1 materia · 0 cr.");
  assert.equal(resumenSeleccion(r.disponibles,new Map()),"Selección automática");
});
