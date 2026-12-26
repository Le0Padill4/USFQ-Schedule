import assert from "node:assert/strict";
import { test } from "node:test";
import { tokenCompartido, cruzarHorarios, tiempoComun } from "../public/js/amigos.js";

const token = "x".repeat(43);
const base = new URL("https://ejemplo.test/sub/#/horarios?id=local");
const real = "https://ejemplo.test/sub/#/compartido?t=" + token;
const clase = (dia, inicio, fin) => ({ dia, inicio, fin });
const seccion = (codigo, nrc, ...reuniones) => ({ codigo, nrc, reuniones });
const horario = (...secciones) => ({ periodo: "202620", secciones });
const compartida = seccion("MAT 1201", "12", clase(0, "11:30", "12:15"));
const propio = horario(compartida, seccion("OTR 1200", "13", clase(0, "08:00", "09:00")));
const otro = horario(compartida, seccion("OTR 1200", "14", clase(0, "09:00", "10:00")),
  seccion("PRI 1234", "15", clase(0, "11:00", "12:00"), clase(6, "11:00", "12:00")));

test("acepta exclusivamente la forma exacta del enlace creado en esta instalación", () => {
  assert.equal(tokenCompartido("  " + real + " ", base), token);
  for (const enlace of [token, real + "&x=1", real + "#", real + "z", real.slice(0, -1), real.replace("sub/", ""),
    real.replace("sub/", "x/../sub/"), real.replace("https", "http"), real.replace("test/", "test:5678/"),
    real.replace("test/", "test.evil/"), real.replace("test/", "test@evil.test/"), real.replace("://", "://a@"),
    real.replace("t=", "t=%0a"), real.replace("t=", "t=\n"), real.replace("#", "?q=1#"), "javascript:alert(1)"]) {
    assert.equal(tokenCompartido(enlace, base), null);
  }
});

test("las coincidencias exigen NRC y código, y excluyen los datos privados del otro horario", () => {
  const resultado = cruzarHorarios(propio, otro);
  assert.deepEqual(resultado.juntos, [{ codigo: "MAT 1201", nrc: "12" }]);
  assert.deepEqual(resultado.otros, ["OTR 1200"]);
  assert.ok(!JSON.stringify(resultado).includes("PRI 1234"));
  assert.throws(() => cruzarHorarios(propio, { ...otro, periodo: "202710" }), /período/);
  assert.throws(() => cruzarHorarios(propio, horario({ ...compartida, codigo: "OTR 1200" })), /NRC/);
});

test("el tiempo común fusiona solapes y clases contiguas y respeta los minutos exactos", () => {
  const resultado = cruzarHorarios(propio, otro);
  const opciones = { desde: "08:30", hasta: "13:11", minimo: 56, finSemana: true };
  const dias = tiempoComun(resultado, opciones);
  assert.deepEqual(dias[0], ["10:00–11:00", "12:15–13:11"]);
  assert.deepEqual(dias[1], ["08:30–13:11"]);
  assert.deepEqual(dias[6], ["08:30–11:00", "12:00–13:11"]);
  assert.equal(tiempoComun(resultado, { ...opciones, finSemana: false }).length, 5);
  assert.deepEqual(tiempoComun(resultado, { ...opciones, minimo: 57 })[0], ["10:00–11:00"]);
  assert.deepEqual(tiempoComun(resultado, { ...opciones, hasta: "10:00" })[0], []);
  assert.throws(() => tiempoComun(resultado, { ...opciones, desde: "13:11" }));
});

test("nunca infiere disponibilidad a partir de datos incompletos", () => {
  const resultado = cruzarHorarios(propio, horario({ ...compartida, reuniones: [] }));
  assert.equal(resultado.juntos.length, 1);
  assert.equal(resultado.incompleto, true);
  assert.throws(() => tiempoComun(resultado, { desde: "08:00", hasta: "18:00", minimo: 30 }));
  for (const r of [clase(7, "11:30", "12:00"), clase(0, "12:30", "12:00"), clase(1, "25:00", "26:00")]) {
    assert.throws(() => cruzarHorarios(propio, horario(seccion("OTR 1200", "14", r))));
  }
  assert.throws(() => cruzarHorarios(propio, horario()));
  assert.throws(() => cruzarHorarios(propio, horario(compartida, compartida)));
});

test("los huecos coinciden con una referencia minuto a minuto en 128 pares de horarios", () => {
  const hhmm = (n) => [Math.floor(n / 60), n % 60].map((t) => String(t).padStart(2, "0")).join(":");
  let semilla = 31;
  const tomar = (n) => {
    semilla = (Math.imul(1664525, semilla) + 1013904223) >>> 0;
    return semilla % n;
  };
  for (let caso = 0; caso < 128; caso++) {
    const ocupado = new Uint8Array(1440);
    function jornada(nrc) {
      const clases = Array.from({ length: 1 + tomar(12) }, () => {
        const inicio = tomar(1200), fin = inicio + 1 + tomar(180);
        ocupado.fill(1, inicio, fin);
        return clase(0, hhmm(inicio), hhmm(fin));
      });
      return horario(seccion("TST " + nrc, nrc, ...clases));
    }
    const datos = cruzarHorarios(jornada("01"), jornada("02"));
    const a = tomar(600), b = 601 + tomar(820), minimo = 1 + tomar(90);
    const referencia = [];
    let inicio = a;
    for (let minuto = a; minuto <= b; minuto++) {
      if (minuto === b || ocupado[minuto]) {
        if (minuto - inicio >= minimo) referencia.push(hhmm(inicio) + "–" + hhmm(minuto));
        inicio = minuto + 1;
      }
    }
    assert.deepEqual(tiempoComun(datos, { desde: hhmm(a), hasta: hhmm(b), minimo })[0], referencia);
  }
});
