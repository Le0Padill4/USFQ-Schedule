import { test } from "node:test";
import assert from "node:assert/strict";
import { nuevaVisita, copiarVisita, horariosPendientes } from "../public/js/visitante.js";

const horario = { nombre: "Opción", origen: "generado", periodo: "202620", nrcs: ["21", "22"] };

test("la copia privada excluye campos de cuenta, identificadores y puntajes", async () => {
  const visita = nuevaVisita(async () => ({ valido: true, problemas: [] }));
  await visita.guardarPerfil({ carrera: "1CMP", nickname: "Temporal", ingles_exonerado: 2 });
  await visita.guardarHorario({ ...horario, puntaje: 1, comprobante_puntaje: "ejemplo" });
  const datos = visita.copia();
  assert.equal(datos.perfil.ingles_exonerado, 2);
  assert.ok(!("nickname" in datos.perfil));
  assert.deepEqual(datos.horarios, [horario]);
  datos.horarios[0].nrcs.pop();
  assert.equal(visita.copia().horarios[0].nrcs.length, 2);
});

test("un horario repetido cuenta dos veces y un horario sin cupo sigue siendo una simulación", () => {
  const simulacion = { ...horario, simulacion: true };
  const guardados = [{ ...horario, nrcs: [...horario.nrcs].reverse(), id: "actual", simulacion: false }];
  assert.deepEqual(horariosPendientes([horario, horario, simulacion], guardados), [horario, simulacion]);
});

test("la verificación detecta una respuesta incompleta del perfil antes de guardar horarios", async () => {
  const estado = { datos: { perfil: { carrera: "1CMP" }, aprobadas: [], preferencias: {}, horarios: [horario] } };
  const llamadas = [];
  await assert.rejects(copiarVisita(estado, async (metodo, recurso) => {
    llamadas.push([metodo, recurso]);
    return { carrera: "1MAC" };
  }), /perfil/);
  assert.deepEqual(llamadas, [["PATCH", "profile"], ["GET", "profile"]]);
});

test("mantiene la marca de simulación al transferir el horario sin puntaje", async () => {
  const perfil = { carrera: "1CMP" };
  const horarios = [{ ...horario, simulacion: true }];
  const estado = { datos: { perfil, aprobadas: [], preferencias: {}, horarios } };
  const guardados = [];
  const cantidad = await copiarVisita(estado, async (metodo, recurso, valor) => {
    if (recurso === "profile") return perfil;
    if (recurso === "passed-courses") return { aprobadas: [] };
    if (recurso === "schedules" && metodo === "POST") guardados.push(valor);
    return guardados;
  });
  assert.equal(cantidad, 1);
  assert.deepEqual(guardados, horarios);
});
