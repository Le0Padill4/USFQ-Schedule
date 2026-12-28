import assert from "node:assert/strict";
import {test} from "node:test";
import {prepararSemana, relojQuito, miniSemana} from "../public/js/pantalla-horario.js";

const lunes = {dia:0, inicio:"08:30", fin:"09:50"};
const materia = {codigo:"SYN 1001", nrc:"9001", reuniones:[lunes]};
const publicada = {dias:"LX", inicio:"10:00", fin:"11:00", fecha_inicio:"2027-01-11", fecha_fin:"2027-01-18",
  edificio:"Sintético", aula:"302"};

test("La publicación conserva el aula y las fechas de cada bloque sin duplicar el patrón genérico", () => {
  const datos = [{...materia, bloques_publicados:[publicada]}, {...materia, nrc:"9002"}];
  const copia = structuredClone(datos);
  const semana = prepararSemana(datos, "202620");
  assert.deepEqual(semana.bloques.map(b => [b.dia, b.inicio, b.seccion.nrc]),
    [[0,"08:30","9002"], [0,"10:00","9001"], [2,"10:00","9001"]]);
  assert.match(semana.bloques[2].lugar, /Sintético.*302/);
  assert.equal(semana.desde, 480);
  assert.equal(semana.hasta, 660);
  assert.deepEqual(datos, copia);
});

test("Los fines de semana y el fin de día 24:00 son válidos, sin dibujar datos incompletos", () => {
  const semana = prepararSemana([{...materia, reuniones:[
    {...lunes, dia:6, inicio:"23:30", fin:"24:00"}, {...lunes, fin:"25:00"}, {...lunes, dia:7},
    {...lunes, inicio:"11:45"}, {...lunes, inicio:null}]}]);
  assert.equal(semana.bloques.length, 1);
  assert.equal(semana.bloques[0].dia, 6);
  assert.equal(semana.hasta, 1440);
  assert.equal(prepararSemana([{...materia, reuniones:[]}]).bloques.length, 0);
});

test("Línea en Quito según el día local, fechas inclusivas y horas visibles con final exclusivo", () => {
  const semana = prepararSemana([{...materia, bloques_publicados:[publicada]}], "202620");
  const reloj = fecha => relojQuito(semana, new Date(fecha));
  assert.deepEqual(reloj("2027-01-11T15:05Z"), {dia:0, hora:"10:05", minuto:605, linea:true});
  assert.equal(reloj("2027-01-18T15:00Z").linea, true);
  assert.equal(reloj("2027-01-18T16:00Z").linea, false);
  assert.equal(reloj("2027-01-12T15:30Z").linea, false);
  assert.equal(reloj("2027-01-25T15:00Z").linea, false);
  assert.equal(reloj("2027-01-11T04:59Z").dia, 6);
});

test("Solo usar el calendario regular conocido si la sección no especifica otras fechas ni sesión", () => {
  const ahora = new Date("2027-01-11T14:00Z");
  const linea = (seccion, periodo="202620") => relojQuito(prepararSemana([seccion], periodo), ahora).linea;
  assert.equal(linea(materia), true);
  assert.equal(linea(materia, "203040"), false);
  assert.equal(linea({...materia, sesion:"Módulo 1"}), false);
  for (const fechas of [{fecha_inicio:"2027-01-12"}, {fecha_fin:"2027-01-10"},
    {fecha_inicio:"2027-02-30", fecha_fin:"2027-03-01"}, {fecha_inicio:"2027-01-01"}])
    assert.equal(linea({...materia, reuniones:[{...lunes,...fechas}]}), false);
});

test("La miniatura respeta la publicación, el fin de semana y los huecos sin copiar el lugar", () => {
  const html = miniSemana(prepararSemana([
    {...materia, bloques_publicados:[publicada]},
    {...materia, reuniones:[lunes,{dia:6, inicio:"23:30", fin:"24:00"}]},
  ], "202620"));
  assert.match(html, /role="img"/);
  assert.match(html, /Lunes 08:30–09:50, 10:00–11:00/);
  assert.match(html, /Miércoles 10:00–11:00/);
  assert.match(html, /Domingo 23:30–24:00/);
  assert.doesNotMatch(html, /Sintético|302|NaN|Infinity/);
  assert.equal(html.match(/<i /g).length, 4);
});

test("La miniatura no inventa huecos si faltan horas", () => {
  assert.equal(miniSemana(prepararSemana([], "202620")), "");
  for (const reuniones of [[], [{...lunes, dia:7}], [{...lunes, inicio:"10:00"}]]) {
    assert.equal(miniSemana(prepararSemana([materia, {reuniones}], "202620")), "");
  }
});

test("El mismo tramo ocupa la misma posición al comparar dos horarios", () => {
  const eje = {desde:480, hasta:680};
  const opcion = miniSemana(prepararSemana([materia], "202620"), eje);
  const otra = miniSemana(prepararSemana([materia,{...materia, bloques_publicados:[publicada]}], "202620"), eje);
  for (const html of [opcion,otra]) assert.match(html, /top:15.000%;height:40.000%/);
});
