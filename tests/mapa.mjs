import test from "node:test";
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {trazarMapa} from "../public/js/mapa.js";

const materia = (codigo, semestre, grupos = [], extra = {}) =>
  ({codigo, nombre: "Curso " + codigo, semestre, grupos, ...extra});

test("ordena semestres numéricamente, conserva casillas y distingue cada grupo obligatorio de sus alternativas", () => {
  const malla = {materias: [
    materia("OPT", "V", [], {marcador: true}),
    materia("D", "10", [["A"], ["B", "EXT"], ["C", "ESLEXO>=1"]]),
    materia("B", "2"), materia("A", "1"), materia("C", "2", [["A"]]),
    materia("Q", "10", [], {estado_requisito: "no_consultado", notas_minimas: {A: "C"}}),
  ]};
  const antes = structuredClone(malla);
  const {columnas, nodos, enlaces} = trazarMapa(malla, {materias: [{codigo: "A", estado: "aprobada"}]});
  assert.deepEqual(columnas.map(c => c.semestre), ["1", "2", "10", "V"]);
  assert.equal(nodos.size, malla.materias.length);
  assert.equal(nodos.get("OPT").tipo, "marcador");
  assert.equal(nodos.get("A").estado, "Aprobada");
  assert.equal(nodos.get("Q").estado, "Por verificar");
  assert.deepEqual(nodos.get("D").grupos, [["A"], ["B", "EXT"], ["C", "ESLEXO>=1"]]);
  assert.deepEqual(enlaces.filter(e => e.hasta === "D").map(e => [e.desde, e.alternativa]),
    [["A", false], ["B", true], ["C", true]]);
  assert.equal(enlaces.length, 4);
  assert.deepEqual(malla, antes);
});

test("los saltos, requisitos del mismo semestre y ciclos se trazan sin expandir recursivamente", () => {
  const {enlaces} = trazarMapa({materias: [
    materia("A", "1", [["B"]]), materia("B", "1", [["C"]]), materia("C", "3", [["A"]]), materia("X", "2"),
  ]});
  assert.equal(enlaces.length, 3);
  for (const e of enlaces) {
    assert.match(e.trazo, /^M/);
    assert.doesNotMatch(e.trazo, /NaN|undefined|Infinity/);
  }
  assert.equal(trazarMapa({materias: []}).nodos.size, 0);
});

test("cada materia ocupa una sola casilla y cada relación interna se conserva en las mallas del repositorio", () => {
  const catalogo = JSON.parse(execFileSync("python3", ["-B", "-c", `
import json
from pathlib import Path
from services.academico import ServicioAcademico
from services.catalogo import catalogo_de_mallas
datos = json.loads(Path("public/data/mallas.json").read_text(encoding="utf-8"))
servicio = ServicioAcademico(catalogo_de_mallas(datos, {}))
print(json.dumps([servicio.malla(c) for c in datos["careers"]]))
`], {encoding: "utf-8", maxBuffer: 8 * 1024 * 1024}));
  assert.ok(catalogo.length);
  for (const malla of catalogo) {
    const {nodos, enlaces, columnas} = trazarMapa(malla);
    const posiciones = new Set();
    const conexiones = new Set();
    assert.equal(nodos.size, malla.materias.length);
    for (const m of malla.materias) {
      const n = nodos.get(m.codigo);
      posiciones.add([n.x, n.y].join(","));
      assert.equal(columnas[n.columna].semestre, m.semestre);
      for (const grupo of m.grupos) {
        for (const origen of grupo) {
          if (nodos.has(origen)) conexiones.add(JSON.stringify([origen, m.codigo, grupo.length > 1]));
        }
      }
    }
    assert.equal(posiciones.size, nodos.size);
    assert.deepEqual(new Set(enlaces.map(e => JSON.stringify([e.desde, e.hasta, e.alternativa]))), conexiones);
  }
});
