import {test} from "node:test";
import assert from "node:assert/strict";
import {nuevaVisita, copiarVisita} from "../public/js/visitante.js";

const par = {carrera:"1AAA", segunda_carrera:"1BBB"};
const elegible = async (_m, _url, {perfil, segunda_carrera, aprobadas_segunda}) => ({
  carrera:perfil.carrera, segunda_carrera, aprobadas_segunda:[...new Set(aprobadas_segunda)].sort()
});

test("Cambiar o quitar segunda preserva el historial por pareja sin tocar la principal", async () => {
  const v = nuevaVisita(elegible);
  await v.guardarPerfil({carrera:par.carrera});
  await v.guardarAprobadas(["A"]);
  const inicial = await v.segundaCarrera();
  assert.equal(inicial.segunda_carrera, null);
  const ambos = await v.guardarSegunda({...par, revision:inicial.revision, aprobadas_segunda:["B"]});
  assert.deepEqual(ambos.aprobadas_segunda, ["B"]);
  ambos.aprobadas_segunda.push("extra");
  await assert.rejects(v.guardarSegunda({...par, revision:inicial.revision}));
  const sin = await v.guardarSegunda({...par, segunda_carrera:null,revision:ambos.revision});
  assert.equal(sin.segunda_carrera, null);
  assert.equal(v.copia().perfil_doble, undefined);
  const otra = await v.guardarSegunda({...par,segunda_carrera:"1CCC",revision:sin.revision});
  assert.deepEqual(otra.aprobadas_segunda, []);
  const recuperada = await v.guardarSegunda({...par, revision:otra.revision});
  assert.deepEqual(recuperada.aprobadas_segunda, ["B"]);
  assert.deepEqual(v.copia().aprobadas,["A"]);
  assert.deepEqual(v.copia().perfil_doble,{...par,aprobadas_segunda:["B"]});
  await v.guardarPerfil({carrera:"1DDD"});
  assert.equal((await v.segundaCarrera()).segunda_carrera,null);
});

test("Una consulta antigua no pisa un cambio de carrera durante la espera", async () => {
  let contestar;
  const v = nuevaVisita((...args)=>new Promise(r=>{contestar=()=>r(elegible(...args));}));
  await v.guardarPerfil({carrera:par.carrera});
  const pendiente = v.guardarSegunda({...par,revision:(await v.segundaCarrera()).revision});
  await v.guardarPerfil({carrera:"1DDD"});
  contestar();
  await assert.rejects(pendiente);
  assert.equal((await v.segundaCarrera()).segunda_carrera,null);
});

test("Una copia reintentada conserva la segunda y respeta una edición posterior", async () => {
  const v = nuevaVisita(elegible);
  await v.guardarPerfil({carrera:par.carrera});
  await v.guardarSegunda({...par,revision:(await v.segundaCarrera()).revision,aprobadas_segunda:["B"]});
  const estado={datos:v.copia()};
  let actual={carrera:"1AAA", segunda_carrera:null, aprobadas_segunda:[], revision:0}, escrituras=0;
  const enviar=async (metodo, ruta, body)=>{
    if (ruta==="profile") return estado.datos.perfil;
    if (ruta==="passed-courses") return {aprobadas:[]};
    assert.equal(ruta,"second-career");
    if (metodo==="GET") return actual;
    assert.equal(metodo,"PUT");
    assert.equal(body.revision,actual.revision);
    actual={...body,revision:actual.revision+1};
    escrituras++;
    throw new Error("Sin red");
  };
  await assert.rejects(copiarVisita(estado,enviar), /Sin red/);
  await copiarVisita(estado,enviar);
  assert.equal(escrituras,1);
  actual={...actual,aprobadas_segunda:["C"],revision:2};
  await assert.rejects(copiarVisita(estado,enviar));
  assert.equal(escrituras,1);
});
