import {test} from "node:test";
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {crearArbol} from "../public/js/arbol-datos.js";

const curso = (codigo, grupos = [], extra = {}) => ({codigo, nombre: "Materia " + codigo, grupos, ...extra});
const malla = {
  carrera: "1SYN", version: "v1",
  materias: [
    curso("A"), curso("B"), curso("C", [["A"]]),
    curso("D", [["A"], ["B", "C"]], {notas_minimas: {A: "C", B: "P"}}),
    curso("E", [["B", "EXT 1000"], ["ESLEXO>=3", "GREXO>=1", "EXT 1000"]]),
  ],
};
const eleg = {
  carrera: "1SYN", version: "v1", ingles_exonerado: 4, exoneracion_posgrado: false,
  materias: [
    {codigo: "D", estado: "bloqueada", faltan: [["B", "C"]], motivo: "Falta una alternativa."},
    {codigo: "A", estado: "aprobada"}, {codigo: "B", estado: "aprobada", origen: "equivalencia"},
    {codigo: "C", estado: "exonerada"}, {codigo: "E", estado: "habilitada"},
  ],
};

test("mantiene la malla completa en orden y separa grupos Y de opciones O sin recalcular elegibilidad", () => {
  const antes = structuredClone([malla, eleg]);
  const {materias, nodo} = crearArbol(malla, eleg);
  assert.deepEqual(materias.map(m => m.codigo), ["A", "B", "C", "D", "E"]);
  assert.equal(materias[3].estado, "bloqueada");
  assert.equal(nodo("A").estado, "Aprobada");
  assert.equal(nodo("B").estado, "Equivalencia declarada");
  assert.equal(nodo("C").estado, "Exonerada");
  assert.equal(nodo("E").estado, "Disponible");
  assert.deepEqual(nodo("D"), {
    codigo: "D", nombre: "Materia D", estado: "Bloqueada", tipo: "materia", aviso: "Falta una alternativa.",
    grupos: [["A"], ["B", "C"]], notas: {A: "C", B: "P"}, dependientes: [],
  });
  assert.deepEqual(nodo("B").dependientes, ["D", "E"]);
  assert.deepEqual(nodo("C").dependientes, ["D"]);
  assert.deepEqual(nodo("A").dependientes, ["C", "D"]);
  const rama = nodo("D");
  rama.grupos[1].reverse();
  rama.notas.A = "P";
  rama.dependientes.push("Z");
  assert.deepEqual(nodo("D").grupos, [["A"], ["B", "C"]]);
  assert.equal(nodo("D").notas.A, "C");
  assert.deepEqual(nodo("D").dependientes, []);
  assert.deepEqual([malla, eleg], antes);
});

test("códigos externos y condiciones no son materias ni generan reglas implícitas", () => {
  const {nodo} = crearArbol(malla, eleg);
  const externo = nodo("EXT 1000");
  assert.equal(externo.tipo, "externo");
  assert.deepEqual(externo.dependientes, ["E"]);
  assert.deepEqual(externo.grupos, []);
  assert.equal(nodo("ESLEXO>=3").tipo, "condicion");
  assert.match(nodo("ESLEXO>=3").nombre, /inglés.*3/i);
  assert.equal(nodo("ESLEXO>=3").estado, "Cumplida según lo declarado");
  assert.equal(nodo("GREXO>=1").estado, "No cumplida según lo declarado");
  assert.match(nodo("GREXO>=1").nombre, /posgrado/i);
  assert.equal(nodo("OTRA>=1").estado, "Por verificar");
  assert.equal(nodo("A").aviso, "");
});

test("reglas inciertas, casillas y datos incompletos nunca se presentan como ausencia de requisitos", () => {
  const {nodo} = crearArbol({materias: [
    curso("X", [], {estado_requisito: "no_interpretable", notas_minimas: {A: "C"}, requisito: "A"}),
    curso("Y", [["A"]], {estado_requisito: "no_consultado"}),
    curso("Z", [["A"]], {ajuste_regla: "Regla ajustada por ciclo."}),
    curso("OPT", [], {marcador: true}), curso("M", [["A"], []]), {codigo: "N", nombre: "N"},
  ]}, {materias: [{codigo: "X", estado: "aprobada"}, {codigo: "Y", estado: "habilitada"}]});
  for (const c of ["X", "Y", "M", "N", "OPT"]) {
    assert.ok(nodo(c).aviso);
    assert.deepEqual(nodo(c).grupos, []);
  }
  assert.equal(nodo("X").estado, "Aprobada");
  assert.deepEqual(nodo("X").notas, {A: "C"});
  assert.equal(nodo("Y").estado, "Por verificar");
  assert.equal(nodo("OPT").tipo, "marcador");
  assert.match(nodo("Z").aviso, /ajustada por ciclo/);
  assert.deepEqual(nodo("Z").grupos, [["A"]]);
  assert.deepEqual(nodo("A").dependientes, ["Z"]);
});

test("las exoneraciones solo se aplican donde las declara el motor y nunca ocultan una regla incierta", () => {
  const plan = {materias: [curso("A", [], {estado_requisito: "no_consultado"}), curso("B")]};
  const {nodo} = crearArbol(plan, {ingles_exonerado: 4, exoneracion_posgrado: true,
    materias: [{codigo: "A", estado: "exonerada", motivo: "Exoneración declarada."}]});
  assert.equal(nodo("A").estado, "Exonerada");
  assert.match(nodo("A").aviso, /coordinación/);
  assert.equal(nodo("B").estado, "Pendiente");
  assert.equal(nodo("ESLEXO>=4").estado, "Cumplida según lo declarado");
  assert.equal(nodo("ESLEXO>=5").estado, "No cumplida según lo declarado");
  assert.equal(nodo("GREXO>=1").estado, "Cumplida según lo declarado");
});

test("corta ciclos solo en la ruta actual y conserva referencias compartidas", () => {
  const {nodo} = crearArbol({materias: [
    curso("A", [["B"], ["C"]]), curso("B", [["D"]]), curso("C", [["D"]]), curso("D", [["B"]]),
  ]});
  const ruta = ["A", "B", "D"];
  const ciclo = nodo("B", ruta);
  assert.equal(ciclo.tipo, "ciclo");
  assert.match(ciclo.aviso, /ciclo/i);
  assert.deepEqual(ciclo.grupos, []);
  assert.deepEqual(nodo("B", ["A", "C", "D"]).grupos, [["D"]]);
  assert.deepEqual(nodo("D", ["A", "B"]).grupos, [["B"]]);
  assert.deepEqual(ruta, ["A", "B", "D"]);
});

test("si no coincide la versión o carrera, no mezcla progreso ni condiciones", () => {
  for (const cambio of [{carrera: "2SYN"}, {version: "v2"}]) {
    const {nodo} = crearArbol(malla, {...eleg, ...cambio});
    assert.notEqual(nodo("A").estado, "Aprobada");
    assert.match(nodo("A").aviso, /versión|carrera/);
    assert.equal(nodo("ESLEXO>=3").estado, "Por verificar");
    assert.deepEqual(nodo("D").grupos, [["A"], ["B", "C"]]);
  }
});

test("el contrato del servicio conserva nombres, grupos, notas y relaciones en cada malla local", () => {
  const catalogo = JSON.parse(execFileSync("python3", ["-B", "-c", `
import json
from pathlib import Path
from services.academico import ServicioAcademico
from services.catalogo import catalogo_de_mallas
datos = json.loads(Path("public/data/mallas.json").read_text(encoding="utf-8"))
servicio = ServicioAcademico(catalogo_de_mallas(datos, {}))
print(json.dumps([[servicio.malla(c), servicio.elegibilidad(c)] for c in datos["careers"]]))
`], {encoding: "utf-8", maxBuffer: 8 * 1024 * 1024}));
  assert.ok(catalogo.length > 0);
  for (const [plan, avance] of catalogo) {
    const {nodo, materias} = crearArbol(plan, avance);
    assert.equal(materias.length, plan.materias.length);
    for (const m of plan.materias) {
      const n = nodo(m.codigo);
      assert.equal(n.nombre, m.nombre);
      assert.deepEqual(n.grupos, m.grupos);
      assert.deepEqual(n.notas, m.notas_minimas || {});
      if (m.marcador || m.ajuste_regla || ["no_interpretable", "no_consultado"].includes(m.estado_requisito))
        assert.ok(n.aviso, m.codigo);
      for (const grupo of n.grupos)
        for (const c of grupo) assert.ok(nodo(c).dependientes.includes(m.codigo));
    }
  }
});
