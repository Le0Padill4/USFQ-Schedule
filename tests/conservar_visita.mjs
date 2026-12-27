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

test("las preferencias no transferibles se rechazan sin perder las anteriores", async () => {
  const visita = nuevaVisita();
  const validas = { creditos_min: 12, creditos_max: 16, k: 5, minimize_gaps: true };
  await visita.guardarPreferencias(validas);
  for (const cambio of [
    { creditos_min: 16, creditos_max: 12 }, { creditos_min: 0 }, { creditos_max: 17 }, { creditos_max: 12.5 },
    { k: 0 }, { k: 21 }, { k: 3.5 }, { profesores_evitar: ["a".repeat(121)] },
    { profesores_preferidos: Array(51).fill("Prueba") },
  ]) {
    await assert.rejects(visita.guardarPreferencias({ ...validas, ...cambio }));
    assert.deepEqual(visita.copia().preferencias, validas);
  }
});

test("una simulación con cupo recuperado no se duplica si se pierde la respuesta", async () => {
  const perfil = { carrera: "1CMP" };
  const simulacion = { ...horario, simulacion: true };
  const estado = { datos: { perfil, aprobadas: [], preferencias: {}, horarios: [simulacion] } };
  const guardados = [];
  const enviar = async (metodo, recurso, valor) => {
    if (recurso === "profile") return perfil;
    if (recurso === "passed-courses") return { aprobadas: [] };
    if (recurso === "schedules" && metodo === "POST") {
      guardados.push({ ...valor, simulacion: false });
      throw new Error("Se perdió la respuesta");
    }
    return guardados;
  };
  await assert.rejects(copiarVisita(estado, enviar), /respuesta/);
  assert.equal(await copiarVisita(estado, enviar), 1);
  assert.equal(guardados.length, 1);
  assert.deepEqual(horariosPendientes([simulacion, horario], guardados), [simulacion]);
  assert.deepEqual(horariosPendientes([horario], [simulacion]), [horario]);
  assert.deepEqual(horariosPendientes([simulacion, simulacion], guardados), [simulacion]);
});

test("la visita conserva el contexto doble al validar, guardar y transferir sin cambiar la carrera", async () => {
  const peticiones = [];
  const visita = nuevaVisita(async (metodo, ruta, datos) => {
    peticiones.push({metodo, ruta, datos});
    return {valido: true, problemas: []};
  });
  const doble = {segunda_carrera: "1MAC", aprobadas_segunda: ["ABC 1234"]};
  await visita.guardarPerfil({carrera: "1CMP"});
  await visita.elegibilidadDoble("202620", doble.segunda_carrera, doble.aprobadas_segunda);
  assert.equal(peticiones[0].ruta, "/api/v1/visitor/eligibility");
  assert.deepEqual(peticiones[0].datos.aprobadas_segunda, doble.aprobadas_segunda);
  const h = await visita.guardarHorario({...horario, ...doble});
  const guardado = await visita.horario(h.id);
  assert.equal(guardado.carrera, "1CMP");
  assert.equal(guardado.segunda_carrera, "1MAC");
  for (const {datos} of peticiones.slice(1)) {
    assert.deepEqual(datos.seleccion, {periodo: horario.periodo, nrcs: horario.nrcs, ...doble});
  }
  const copia = visita.copia();
  assert.deepEqual(copia.aprobadas, []);
  assert.deepEqual(copia.horarios, [{...horario, ...doble}]);
  copia.horarios[0].aprobadas_segunda.pop();
  assert.deepEqual(visita.copia().horarios[0].aprobadas_segunda, doble.aprobadas_segunda);
  assert.equal(horariosPendientes(visita.copia().horarios, [horario, {...horario,...doble,aprobadas_segunda:[]}]).length, 1);
  assert.equal(horariosPendientes(visita.copia().horarios, [guardado]).length, 0);
});

test("la visita conserva la elección principal con el nuevo identificador privado", async () => {
  const visita = nuevaVisita(async () => ({valido:true, problemas:[]}));
  await visita.guardarPerfil({carrera:"1CMP"});
  const h = await visita.guardarHorario(horario);
  await visita.guardarHorario({...horario, nombre:"Otro horario"});
  await visita.fijarHorarioPrincipal(h.id);
  assert.deepEqual(await visita.horarioPrincipal(), {id:h.id});
  const datos = visita.copia();
  assert.equal(JSON.stringify(datos).includes(h.id), false);
  const guardados = [];
  let principal = null;
  const enviar = async (metodo, recurso, valor) => {
    if (recurso === "profile") return datos.perfil;
    if (recurso === "passed-courses") return {aprobadas:[]};
    if (recurso === "primary-schedule") {
      if (metodo === "PUT") principal = valor;
      return principal;
    }
    if (recurso === "schedules" && metodo === "POST") guardados.unshift({...valor, id:"nuevo-" + guardados.length});
    return guardados;
  };
  const estado = {datos};
  assert.equal(await copiarVisita(estado, enviar), 2);
  assert.deepEqual(principal, {id:"nuevo-0"});
  assert.equal(await copiarVisita(estado, enviar), 2);
  assert.equal(guardados.length, 2);
  await visita.borrarHorario(h.id);
  assert.deepEqual(await visita.horarioPrincipal(), {id:null});
  await assert.rejects(visita.fijarHorarioPrincipal(h.id));
});
