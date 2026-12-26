import assert from "node:assert/strict";
import {test} from "node:test";
import {panelHoy, resumenDia} from "../public/js/hoy.js";

const ahora = new Date("2027-01-11T04:30:00Z"); // Domingo, 23:30 en Quito
const dato = (titulo, hora, tipo = "tarea", fecha = "2027-01-10", hecho = false) =>
  ({titulo, tipo, fecha, hora, hecho, materia:"SYN 1001"});
const panel = (eventos, horarios = []) => panelHoy({nombre:"Dani", periodo:"202620",
  semestre:eventos ? {eventos} : null, horarios}, ahora);

test("El día es el de Quito y los exámenes futuros tienen su propia sección", () => {
  const actividades = [
    dato("Trabajo", "23:59", "entrega"), dato("Curso", "23:40", "evento"),
    dato("Examen de mañana", "09:00", "examen", "2027-01-11"),
    dato("A tiempo", "23:30", "examen"), dato("Diario", "21:00"),
    dato("Examen anterior", "21:00", "examen"), dato("Hecha", "23:50", "tarea", "2027-01-10", true),
    dato("Otro día", "14:00", "tarea", "2027-01-12"), dato("Ayer", "12:00", "entrega", "2027-01-09"),
  ];
  const copia = structuredClone(actividades);
  const r = resumenDia(actividades, ahora);
  assert.equal(r.fecha, "2027-01-10");
  assert.deepEqual(r.dia.map(e=>e.titulo), ["Diario", "Examen anterior", "Curso", "Trabajo"]);
  assert.deepEqual(r.examenes.map(e=>e.titulo), ["A tiempo", "Examen de mañana"]);
  assert.deepEqual(r.otros.map(e=>e.titulo), ["Ayer", "Otro día"]);
  assert.equal(r.semana.hechas, 1);
  assert.equal(r.semana.total, 7);
  assert.equal(r.semana.atrasadas, 3);
  assert.deepEqual(actividades, copia);
  const lunes = resumenDia(actividades, new Date("2027-01-11T05:00:00Z"));
  assert.equal(lunes.fecha, "2027-01-11");
  assert.equal(lunes.semana.total, 2);
  assert.equal(lunes.semana.hechas, 0);
  assert.deepEqual(lunes.examenes.map(e=>e.titulo), ["Examen de mañana"]);
});

test("El resumen no repite vencimientos ni muestra datos de evaluación", () => {
  const html = panel([
    dato("Proyecto único", "23:50", "entrega"),
    {...dato("Examen único", "23:42", "examen"), nota:87.25, peso:21.37},
    dato("Tarea vencida", "08:12"), dato("Entrega futura", "07:00", "entrega", "2027-02-03"),
    dato("Ya lista", "23:50", "tarea", "2027-01-10", true),
  ]);
  for (const titulo of ["Proyecto único","Examen único","Tarea vencida","Entrega futura"])
    assert.equal(html.split(titulo).length, 2, titulo);
  assert.match(html, /4 pendientes/);
  assert.match(html, /Atrasada/);
  assert.doesNotMatch(html, /Ya lista|87[,.]25|21[,.]37/);
  assert.match(html, /href="#\/semestre"/);
});

test("Los textos personales son texto escapado y no se inventan registros", () => {
  const html = panelHoy({nombre:"<script>A", periodo:"202620", horarios:[],
    semestre:{eventos:[{...dato("<img src=x>", "23:59"), materia:"<b>SYN</b>"}]}}, ahora);
  assert.doesNotMatch(html, /<script>|<img|<b>SYN/);
  assert.match(html, /&lt;script&gt;/);
  assert.match(html, /&lt;img/);
  assert.match(html, /&lt;b&gt;/);
  assert.match(panel([]), /Añade/);
  assert.match(panel(null), /No se pudo cargar/);
  assert.doesNotMatch(panel(null), /Añade|al día|0 pendientes/);
  assert.match(panel([dato("Hecho", "19:00", "tarea", "2027-01-10", true)]), /al día/);
});

test("Solo los planes elegibles del período reservan espacio para el selector", () => {
  const descartados = [{periodo:"202620", historico:true}, {periodo:"202620", simulacion:true},
    {periodo:"202620", detalle:{valido:false}}, {periodo:"202510"}];
  assert.doesNotMatch(panel([], descartados), /id="proxima-clase"/);
  assert.match(panel([], descartados), /href="#\/horarios"/);
  assert.match(panel([], [...descartados, {periodo:"202620", id:"uno"}]), /id="proxima-clase"/);
});

test("La vista compacta mantiene disponibles las actividades restantes de cada grupo", () => {
  const lista = Array.from({length:8}, (_,i)=>dato("Prueba-" + i, "23:5" + i, i < 4 ? "tarea" : "examen"));
  const html = panel(lista);
  assert.match(html, /data-grupo="dia"/);
  assert.match(html, /data-grupo="examenes"/);
  assert.match(html, /8 pendientes/);
  for (const e of lista) assert.equal(html.split(e.titulo).length, 2, e.titulo);
});
