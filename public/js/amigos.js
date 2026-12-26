// Comparación bajo demanda. El servidor recibe únicamente el token de lectura del otro horario.
import { DIAS, esc } from "./ui.js";

export function tokenCompartido(texto, sitio) {
  // Solo se acepta el formato canónico creado por enlacesHorario. No se navega al valor pegado.
  const prefijo = sitio.origin + sitio.pathname + "#/compartido?t=";
  const valor = texto.trim();
  if (!valor.startsWith(prefijo)) return null;
  const token = valor.slice(prefijo.length);
  return /^[A-Za-z0-9_-]{43}$/.test(token) ? token : null;
}

function minutos(hora) {
  if (typeof hora !== "string" || !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(hora)) throw new Error("Hora inválida");
  return Number(hora.slice(0, 2)) * 60 + Number(hora.slice(3));
}

const hora = (n) => String(Math.floor(n / 60)).padStart(2, "0") + ":" + String(n % 60).padStart(2, "0");

function validarSecciones(secciones, ocupados) {
  if (!Array.isArray(secciones) || !secciones.length || secciones.length > 100) throw new Error("Horario inválido");
  const porNrc = new Map();
  for (const { nrc, codigo, reuniones } of secciones) {
    if (typeof nrc !== "string" || !nrc.length || porNrc.has(nrc) || typeof codigo !== "string" ||
        !codigo.length || !Array.isArray(reuniones)) throw new Error("Sección inválida");
    porNrc.set(nrc, codigo);
    for (const { dia, inicio, fin } of reuniones) {
      const a = minutos(inicio), b = minutos(fin);
      if (!Number.isInteger(dia) || dia < 0 || dia > 6 || a >= b) throw new Error("Reunión inválida");
      ocupados[dia].push([a, b]);
    }
  }
  return porNrc;
}

const PERIODO = "El enlace y tu horario corresponden a períodos distintos.";

export function cruzarHorarios(propio, otro) {
  if (!propio.periodo || propio.periodo !== otro.periodo) throw new Error(PERIODO);
  const ocupados = DIAS.map(() => []);
  const misNrc = validarSecciones(propio.secciones, ocupados);
  const susNrc = validarSecciones(otro.secciones, ocupados);
  const incompleto = [...propio.secciones, ...otro.secciones].some((s) => !s.reuniones.length);
  const juntos = [], otros = new Set(), materias = new Set(susNrc.values());
  for (const [nrc, codigo] of misNrc) {
    if (susNrc.has(nrc)) {
      if (susNrc.get(nrc) !== codigo) throw new Error("NRC inconsistente");
      juntos.push({ codigo, nrc });
    } else if (materias.has(codigo)) otros.add(codigo);
  }
  const mias = new Set(misNrc.values());
  for (const [nrc, codigo] of susNrc) {
    if (!misNrc.has(nrc) && mias.has(codigo)) otros.add(codigo);
  }
  for (const dia of ocupados) dia.sort(([a], [b]) => a - b);
  // Solo retenemos coincidencias propias y los intervalos necesarios para cambiar el filtro.
  return { juntos, otros: [...otros], ocupados, incompleto };
}

export function tiempoComun({ ocupados, incompleto }, { desde, hasta, minimo, finSemana }) {
  const inicio = minutos(desde), fin = minutos(hasta);
  if (incompleto || fin <= inicio || !Number.isInteger(minimo) || minimo < 1) throw new Error("Franja inválida");
  return ocupados.slice(0, finSemana ? 7 : 5).map((dia) => {
    let cursor = inicio;
    const libres = [];
    const agregar = (limite) => {
      if (limite - cursor >= minimo) libres.push(hora(cursor) + "–" + hora(limite));
    };
    for (const [a, b] of dia) {
      if (a >= fin) break;
      agregar(a);
      cursor = Math.max(cursor, b); // Unión de reuniones, incluidas las contiguas o contenidas.
    }
    agregar(fin);
    return libres;
  });
}

function presentar(resultado, datos) {
  const { juntos, otros, incompleto } = datos;
  resultado.innerHTML = `<h3>Secciones en común · ${juntos.length}</h3>
    ${juntos.length ? `<ul class="amigos-etiquetas">${juntos.map(({ codigo, nrc }) =>
      `<li><b>${esc(codigo)}</b> · NRC ${esc(nrc)}</li>`).join("")}</ul>`
    : '<p class="small muted">No comparten ningún NRC en este período.</p>'}
    ${otros.length ? `<p class="small">Misma materia con alguna sección distinta · ${esc(otros.join(", "))}</p>` : ""}
    <h3>Tiempo libre en común</h3>
    ${incompleto ? '<p class="notice">Hay secciones sin horario publicado. No podemos determinar los intervalos libres.</p>' : `
      <p class="small muted">Semana habitual de clases. Los intervalos no incluyen traslados ni compromisos personales.</p>
      <div class="amigos-franja">
        <label class="field">Desde<input type="time" id="amigo-desde" value="08:00" required></label>
        <label class="field">Hasta<input type="time" id="amigo-hasta" value="18:00" required></label>
        <label class="field">Duración mínima<select id="amigo-minimo">
          ${[15, 30, 45, 60, 90, 120].map((n) => `<option value="${n}" ${n === 30 ? "selected" : ""}>${n} min</option>`).join("")}
        </select></label>
      </div>
      <label class="check"><input type="checkbox" id="amigo-fin-semana"> Incluir sábado y domingo</label>
      <div id="amigo-huecos" role="status"></div>`}`;
  if (incompleto) return;
  const campo = (nombre) => resultado.querySelector("#amigo-" + nombre);
  const pintar = () => {
    const zona = campo("huecos");
    try {
      const dias = tiempoComun(datos, { desde: campo("desde").value, hasta: campo("hasta").value,
        minimo: Number(campo("minimo").value), finSemana: campo("fin-semana").checked });
      zona.innerHTML = dias.some((dia) => dia.length)
        ? `<dl>${dias.map((dia, i) => `<div><dt>${DIAS[i]}</dt><dd>${dia.length
          ? dia.map((r) => `<span>${r}</span>`).join("") : "Sin intervalos"}</dd></div>`).join("")}</dl>`
        : '<p class="small">No hay tiempo en común con esta duración. Prueba otra franja.</p>';
    } catch {
      zona.textContent = "Indica una hora final posterior a la de inicio.";
    }
  };
  resultado.querySelectorAll("input,select").forEach((el) => el.addEventListener("input", pintar));
  pintar();
}

export function compararConAmigo(contenedor, horario) {
  if (!contenedor || horario.historico || horario.simulacion || !horario.detalle?.secciones?.length) return;
  const panel = document.createElement("details");
  panel.className = "amigos no-print";
  panel.innerHTML = `<summary>Comparar con un amigo</summary>
    <p class="small muted">Usa un enlace que te hayan compartido para buscar clases y horas en común.
      La comparación se hace en esta pestaña y se borra al cerrar este apartado.</p>
    <form autocomplete="off">
      <label class="field">Enlace del horario de tu amigo
        <input id="amigo-enlace" type="text" inputmode="url" autocomplete="off" autocapitalize="none"
          spellcheck="false" required placeholder="Pega aquí el enlace de lectura">
      </label>
      <div class="row">
        <button class="btn btn-sm btn-red" type="submit" id="amigo-comparar">Comparar</button>
        <button class="btn btn-sm btn-ghost" type="button" id="amigo-borrar">Borrar comparación</button>
      </div>
    </form>
    <p id="amigo-estado" class="small" role="status"></p>
    <div id="amigo-resultado"></div>`;
  contenedor.append(panel);
  const campo = panel.querySelector("#amigo-enlace");
  const boton = panel.querySelector("#amigo-comparar");
  const estado = panel.querySelector("#amigo-estado");
  const resultado = panel.querySelector("#amigo-resultado");
  let consulta;
  function limpiarResultado() {
    consulta?.abort();
    consulta = null;
    estado.textContent = "";
    resultado.replaceChildren();
    boton.disabled = false;
  }
  function borrar() {
    limpiarResultado();
    campo.value = "";
  }
  function proteger() {
    consulta = new AbortController();
    const { signal } = consulta;
    window.addEventListener("pagehide", borrar, { signal });
    window.addEventListener("hashchange", borrar, { signal });
    return signal;
  }
  panel.querySelector("#amigo-borrar").addEventListener("click", () => { borrar(); campo.focus(); });
  // También se descarta un enlace pegado que aún no se haya enviado.
  campo.addEventListener("input", () => {
    if (!consulta || estado.textContent) {
      limpiarResultado();
      proteger();
    }
  });
  panel.addEventListener("toggle", () => {
    if (!panel.open) borrar();
  });
  panel.querySelector("form").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const token = tokenCompartido(campo.value, location);
    borrar();
    if (!token) {
      estado.textContent = "Usa un enlace de lectura completo creado en este sitio.";
      campo.focus();
      return;
    }
    const signal = proteger();
    boton.disabled = true;
    estado.textContent = "Consultando el enlace…";
    try {
      const respuesta = await fetch("/api/v1/shared-schedules", {
        method: "POST", mode: "same-origin", credentials: "omit", cache: "no-store", redirect: "error",
        referrerPolicy: "origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }), signal,
      });
      if (signal.aborted || !panel.open || !panel.isConnected) return;
      if (!respuesta.ok) {
        estado.textContent = respuesta.status === 404
          ? "El enlace es inválido, ha caducado o se ha revocado."
          : "No pudimos consultar el enlace. Inténtalo más tarde.";
        return;
      }
      const datos = await respuesta.json();
      if (signal.aborted || !panel.open || !panel.isConnected) return;
      const cruce = cruzarHorarios({ periodo: horario.periodo, secciones: horario.detalle.secciones }, datos);
      presentar(resultado, cruce);
      estado.textContent = "Comparación lista. Solo se han usado las clases del período compartido.";
    } catch (e) {
      if (!signal.aborted) estado.textContent = e.message === PERIODO ? PERIODO : "No se pudo comparar. Revisa el enlace e inténtalo de nuevo.";
    } finally {
      if (!signal.aborted) boton.disabled = false;
    }
  });
}
