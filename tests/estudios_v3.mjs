import {test} from "node:test";
import assert from "node:assert/strict";
import {leerHistorial, calcularGpa, rutaCritica, auditar, comparar, proyectar, emprendimiento, computacion}
  from "../public/js/academico.js";

const m = (codigo, datos = {}) => ({codigo, nombre: codigo, estado: "habilitada", creditos: 3, grupos: [], ...datos});
const a = m("SYN 1001"), b = m("SYN 1002", {grupos: [[a.codigo]]});
const c = m("SYN 1003", {grupos: [[b.codigo, "EXT 1003"]]});
const d = m("SYN 1004", {estado_requisito: "no_consultado", grupos: [[b.codigo]]});
const lista = [a, b, c, d, m("OPT 1", {marcador: true})];

test("CSV acotado, sin columnas personales ni casillas, sin ejecutar fórmulas", () => {
  assert.deepEqual(leerHistorial("\uFEFFcódigo\r\nsyn1001\r\nSYN 1001\r\nSYN 9999\r\nOPT 1\r\n", lista),
    [a.codigo, a.codigo, "", ""]);
  for (const invalido of ["codigo,nombre\nSYN 1001,Persona", "codigo\n=1+1", "codigo\n<script>",
    "codigo\n\0", "codigo\n" + "A".repeat(65536), "codigo\n" + "SYN 1001\n".repeat(301), "codigo\n"])
    assert.throws(() => leerHistorial(invalido, lista));
});

test("GPA ponderado, años previos, período, simulación y meta", () => {
  const nota = (nota, creditos, periodo = "actual") => ({nota, creditos, periodo});
  const r = calcularGpa([nota("A", 3, "anterior"), nota("B", 2), nota("F", 1), nota("C", 0),
    ...["P", "P-", "P+", "W", "I", "R", "H"].map(n => nota(n, 3)), nota("N", 3, "futuro")], 4);
  assert.equal(r.actual, 2);
  assert.equal(r.acumulado, 3);
  assert.equal(r.simulado, 2);
  assert.equal(r.necesario, 6);
  assert.equal(calcularGpa([nota("P", 4)]).actual, null);
  assert.equal(calcularGpa([nota("F", 3)]).actual, 0);
  for (const x of [nota("A+", 3), nota("A", -1), nota("B", NaN), nota("C", 1, "antes")])
    assert.throws(() => calcularGpa([x]));
  assert.throws(() => calcularGpa([], 4.1));
});

test("Ruta pendiente no confunde alternativas con condiciones obligatorias ni ignora ciclos", () => {
  assert.deepEqual(rutaCritica(lista), [a.codigo, b.codigo]);
  assert.deepEqual(rutaCritica([{...a, estado:"aprobada"}, b]), []);
  assert.deepEqual(rutaCritica([{...a, grupos:[[b.codigo]]}, b]), []);
});

test("Auditoría cuenta una sola vez los créditos y reconoce inglés exonerado sin créditos", () => {
  const r = auditar([{...a, estado:"aprobada"}, b, d, m("ESL 0001", {estado:"exonerada",creditos:0}),
    m("ARTE", {marcador:true}), m("OPT 1", {marcador:true})]);
  assert.equal(r.cubiertos, 3);
  assert.equal(r.pendientes, 12);
  assert.equal(r.grupos["Inglés"].length, 1);
  assert.equal(r.grupos["Colegio General"].length, 1);
  assert.equal(r.grupos["Electivas y optativas"].length, 1);
  assert.equal(r.revisar.length, 1);
});

test("Comparación excluye marcadores, códigos ambiguos y PASEM, nunca aplica una equivalencia declarada", () => {
  const origen = [{...a, estado:"aprobada"}, {...b, estado:"aprobada", origen:"equivalencia"},
    c, m("PAS 4000", {estado:"aprobada"}), m("OPT 1", {marcador:true})];
  const destino = [a,b,{...c,creditos:4},m("PAS 4000"),m("OPT 1", {marcador:true})];
  const r = comparar(origen, destino);
  assert.equal(r.reutilizables, 3);
  assert.deepEqual(r.compartidas.map(x=>x.codigo), [a.codigo]);
  assert.equal(r.adicionales.length, 4);
  assert.equal(r.conflictos.length, 3);
  assert.equal(r.doble.length, 4);
  assert.equal(origen[0].estado, "aprobada");
});

test("Carga, dependencias, alternativas y reglas desconocidas en escenarios", () => {
  const r = proyectar([...lista, m("SYN 1010",{grupos:[[a.codigo],["EXT 1010"]]})], 6);
  assert.deepEqual(r.semestres.map(s=>s.map(x=>x.codigo)), [[a.codigo, "OPT 1"], [b.codigo], [c.codigo]]);
  assert.deepEqual(r.sinUbicar.map(x=>x.codigo), [d.codigo, "SYN 1010"]);
  assert.throws(() => proyectar(lista,0));
});

test("Minors según la malla oficial, sin asumir que se comparten cursos exigidos por la carrera", () => {
  assert.deepEqual(emprendimiento(false).map(x=>x.codigo), ["ADM 3002","ADM 3093","ADM 4011","FIN 3084","ADM 4003"]);
  assert.equal(emprendimiento(true)[3].codigo,"FIN 2001");
  assert.equal(proyectar(emprendimiento(false),15).semestres.length,3);
  const materias = ["CMP 1001","CMP 1002","CMP 2001","CMP 2002","CMP 3001","CMP 3002","CMP 4001"].map(c=>m(c));
  const r = computacion([materias[0]], materias);
  assert.equal(r.seleccion.length,6);
  assert.equal(new Set(r.seleccion).size,6);
  assert.equal(r.conflictos.length,1);
  assert.equal(computacion(materias,materias).seleccion.length,0);
});

test("Incompatibilidades y separación de PASEM y trabajo final en doble carrera", async () => {
  const {incompatibilidadDoble, segundaCarrera} = await import("../public/js/academico.js");
  const grado = {titulo:"Carrera sintética", modalidad:"Modalidad presencial"};
  assert.equal(incompatibilidadDoble(grado, {...grado, titulo:"Otro"}), null);
  for (const titulo of ["Medicina", "Medicina Veterinaria", "Odontología", grado.titulo])
    assert.ok(incompatibilidadDoble(grado, {...grado, titulo}));
  assert.ok(incompatibilidadDoble(grado, {titulo:"Otra", modalidad:"En línea"}));
  const origen = [a,m("PAS 4000")], destino = [a,b,m("PAS 4000")];
  assert.deepEqual(segundaCarrera(origen, comparar(origen,destino), 12).semestres, [origen, destino.slice(1)]);
});

test("Cada malla publicada conserva créditos, orden Y/O y espacios en los escenarios", async () => {
  const {execFileSync} = await import("node:child_process");
  const {suma} = await import("../public/js/academico.js");
  // Se leen únicamente las mallas del repositorio. Sin API ni oferta.
  const catalogo = JSON.parse(execFileSync("python3", ["-c", `
import json
from pathlib import Path
from services.academico import ServicioAcademico
from services.catalogo import catalogo_de_mallas
datos=json.loads(Path("public/data/mallas.json").read_text(encoding="utf-8"))
s=ServicioAcademico(catalogo_de_mallas(datos, {}))
print(json.dumps([s.malla(c)["materias"] for c in datos["careers"]]))
`], {encoding:"utf-8", maxBuffer: 8 * 1024 * 1024}));
  assert.ok(catalogo.length >= 66);
  for (const ms of catalogo) {
    const auditoria = auditar(ms);
    assert.equal(suma(Object.values(auditoria.grupos).flat()), suma(ms));
    const ruta = rutaCritica(ms);
    assert.equal(new Set(ruta).size, ruta.length);
    const {semestres, sinUbicar} = proyectar(ms, 15);
    assert.equal(suma([...semestres.flat(),...sinUbicar]), suma(ms));
    const previas = new Set();
    for (const semestre of semestres) {
      assert.ok(suma(semestre) <= 15);
      for (const x of semestre) assert.ok(x.grupos.every(g=>g.some(c=>previas.has(c))));
      semestre.forEach(x=>previas.add(x.codigo));
    }
    for (const destino of catalogo) {
      const r = comparar(ms,destino);
      assert.equal(suma(r.adicionales)+suma(r.compartidas),suma(destino));
    }
  }
});
