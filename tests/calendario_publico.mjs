import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {fechas, recordatorios} from "../public/js/fechas.js";

test("La suscripción anónima coincide exactamente con las seis fechas públicas", () => {
  const archivo = readFileSync(new URL("../public/grado-202620.ics", import.meta.url), "utf8");
  assert.equal(archivo, recordatorios(new Date("2026-12-26T17:44:00Z")));
  assert.equal(fechas.length, 6);
  assert.equal(archivo.match(/BEGIN:VEVENT/g).length, 6);
  assert.equal(new Set(archivo.match(/^UID:.+/gm)).size, 6);
  assert.ok(archivo.endsWith("END:VCALENDAR\r\n"));
  assert.doesNotMatch(archivo, /@agenda|ATTENDEE|LOCATION|NRC|Aula|ORGANIZER|TOKEN/i);
  for (const l of archivo.split("\r\n")) assert.ok(Buffer.byteLength(l) <= 75);
});
