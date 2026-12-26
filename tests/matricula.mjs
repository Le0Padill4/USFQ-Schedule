import test from "node:test";
import assert from "node:assert/strict";
import {agruparNrc, permiteMatricula, avisosDeOpcion} from "../public/js/matricula.js";

const secciones = [{codigo:"ABC 1010", nrc:"00001", componente:"Teoría"},
  {codigo:"ZZZ 1010", nrc:"12345"}, {codigo:"ABC 1010", nrc:"45678", componente:"Laboratorio"}];
test("Mantiene los ceros, agrupa componentes y elimina repetidos", () => {
  const grupos = agruparNrc([...secciones, secciones[0]]);
  assert.deepEqual(grupos.map(g => g.secciones.map(s => s.nrc)), [["00001","45678"], ["12345"]]);
  assert.equal(grupos[0].secciones[1].componente, "Laboratorio");
});
test("No prepara una matrícula incompleta, conflictiva o con identificadores que no sean NRC", () => {
  for (const nrc of [null, " ", "nrc", "0\n1", "00001"]) {
    assert.deepEqual(agruparNrc([...secciones, {codigo:"DEF 1234", nrc}]), []);
  }
  assert.deepEqual(agruparNrc([]), []);
});
test("Solo horarios válidos y actuales, sin simulaciones ni discrepancias con la lista guardada", () => {
  const h = {periodo:"202620", detalle:{valido:true, secciones}, nrcs:["00001", "12345", "45678"]};
  assert.ok(permiteMatricula(h, h.periodo));
  for (const cambio of [{historico:true},{simulacion:true},{detalle:{valido:false,secciones}},{periodo:"202510"},
    {nrcs:["00001"]},{detalle:null}, {nrcs:[]}]) assert.equal(permiteMatricula({...h,...cambio},h.periodo),false);
});
test("Conserva las restricciones de los NRC elegidos y los avisos generales", () => {
  const avisos = ["NRC 123: nivel", "NRC 12: carrera", "Confirmar requisitos"];
  assert.deepEqual(avisosDeOpcion(avisos, ["12"]), avisos.slice(1));
  assert.deepEqual(avisosDeOpcion(undefined, ["12"]), []);
});
