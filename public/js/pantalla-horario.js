// Consulta local del patrón semanal. Cada pestaña recuerda solo los tonos elegidos explícitamente.
import {DIAS, DIAS_CORTOS, docentesTexto, esc} from "./ui.js";
import {fechas} from "./fechas.js";
import {fechaQuito, sumarDias} from "./semestre-calculos.js";

const PALETA = ["Azul", "Coral", "Verde", "Violeta", "Ámbar", "Turquesa"];
const tonosElegidos = new Map();
if (typeof window !== "undefined") {
  window.addEventListener("usfq:salir", () => {
    tonosElegidos.clear();
    document.querySelector("#pantalla-horario[open]")?.close();
  });
}
const horaValida = /^(?:[01]\d|2[0-3]):[0-5]\d$/;
const fechaValida = d => /^\d{4}-\d\d-\d\d$/.test(d) && Number.isFinite(Date.parse(d)) && sumarDias(d, 0) === d;
const minutos = hora => Number(hora.slice(0, 2)) * 60 + Number(hora.slice(3));
const dos = n => String(n).padStart(2, "0");
const regular = {
  desde: fechas.find(([,nombre]) => nombre === "Inicio de clases")?.[0],
  hasta: fechas.find(([,nombre]) => nombre === "Último día de clases")?.[0],
};

// No deducir un calendario de una sola fecha, un módulo o un período desconocido.
function rango(b, seccion, periodo) {
  const desde = b.fecha_inicio, hasta = b.fecha_fin;
  if (desde || hasta) return fechaValida(desde) && fechaValida(hasta) && desde <= hasta ? {desde,hasta} : null;
  return (seccion.periodo || periodo) === "202620" &&
    (!seccion.sesion || /^(semestre )?regular$/i.test(seccion.sesion)) ? regular : null;
}

export function prepararSemana(secciones, periodo) {
  const bloques = [], sinHora = [];
  for (const seccion of secciones) {
    const n = bloques.length;
    const publicados = seccion.bloques_publicados;
    for (const b of publicados?.length ? publicados : seccion.reuniones || []) {
      if (!horaValida.test(b.inicio) || !(horaValida.test(b.fin) || b.fin === "24:00") || b.inicio >= b.fin) continue;
      const dias = publicados?.length ? [...String(b.dias || "")].map(letra => DIAS_CORTOS.indexOf(letra)) : [b.dia];
      const lugar = [b.campus, b.edificio, b.aula && "Aula " + b.aula].filter(Boolean).join(" · ") || seccion.lugar;
      for (const dia of dias) {
        if (!Number.isInteger(dia) || dia < 0 || dia > 6) continue;
        bloques.push({seccion, dia, inicio:b.inicio, fin:b.fin, lugar, rango:rango(b,seccion,periodo),
          ini:minutos(b.inicio), finMin:minutos(b.fin)});
      }
    }
    if (n === bloques.length) sinHora.push(seccion);
  }
  bloques.sort((a,b) => a.dia - b.dia || a.ini - b.ini || a.finMin - b.finMin);
  const desde = bloques.length ? Math.floor(Math.min(...bloques.map(b => b.ini)) / 60) * 60 : 0;
  const hasta = bloques.length ? Math.ceil(Math.max(...bloques.map(b => b.finMin)) / 60) * 60 : 0;
  return {bloques, desde, hasta, sinHora};
}

export function relojQuito({bloques, desde, hasta}, ahora = new Date()) {
  const fecha = fechaQuito(ahora);
  const dia = (new Date(fecha + "T12:00Z").getUTCDay() + 6) % 7;
  const minuto = Math.floor((+ahora - Date.parse(fecha + "T00:00-05:00")) / 60000);
  const hora = dos(Math.floor(minuto / 60)) + ":" + dos(minuto % 60);
  const linea = minuto >= desde && minuto < hasta && bloques.some(b =>
    b.dia === dia && b.rango?.desde <= fecha && fecha <= b.rango.hasta);
  return {dia, hora, minuto, linea};
}

const proporcion = (m, semana) => (m - semana.desde) * 100 / (semana.hasta - semana.desde);
const etiqueta = b => [DIAS[b.dia], b.inicio + "–" + b.fin, b.seccion.codigo, b.seccion.nombre,
  b.seccion.componente, "NRC " + b.seccion.nrc, b.lugar, docentesTexto(b.seccion)].filter(Boolean).join(" · ");

function cuadrante(semana, colores) {
  const {bloques, desde, hasta} = semana;
  const dias = DIAS.slice(0, Math.max(5, ...bloques.map(b => b.dia + 1)));
  const horas = (hasta - desde) / 60;
  const escala = Array.from({length:horas + 1}, (_,i) =>
    `<span style="top:${i * 100 / horas}%">${dos(desde / 60 + i)}:00</span>`).join("");
  // Las secciones de una selección aún sin validar pueden coincidir. Conservar cada acceso.
  let ancho = 48;
  const columnas = dias.map((dia, d) => {
    const clases = bloques.filter(b => b.dia === d);
    const finales = [];
    const carriles = clases.map(b => {
      const libre = finales.findIndex(fin => fin <= b.ini);
      const indice = libre < 0 ? finales.length : libre;
      finales[indice] = b.finMin;
      return indice;
    });
    const total = finales.length;
    ancho = Math.max(ancho, total * 48);
    return `<div class="ph-col">
      ${clases.map((b,i) => {
        const s = b.seccion;
        const alto = (b.finMin - b.ini) * 100 / (hasta - desde);
        return `<button class="ph-bloque" data-ph-codigo="${esc(s.codigo)}" data-ph-clase="${d}" data-ph-indice="${i}"
          data-tono="${colores.get(s.codigo)}" title="${esc(etiqueta(b))}"
          style="top:${proporcion(b.ini,semana)}%;height:${alto}%;left:${100*carriles[i]/total}%;width:${100/total}%">
          <span class="ph-tinta"><b>${esc(s.codigo).replace(" ", "<i> </i>")}</b><span>${b.inicio}<i>–${b.fin}</i></span>
          <span>${esc(s.nombre)}</span><span>${esc(b.lugar)}</span></span></button>`;
      }).join("")}
    </div>`;
  });
  const breve = Math.min(...bloques.map(b => b.finMin - b.ini));
  const alto = horas * Math.max(60, Math.ceil(48 * 60 / breve));
  return `<div class="ph-semana" style="--ph-dias:${dias.length};--ph-ancho:${ancho}px;--ph-alto:${alto}px;--ph-paso:${100/horas}%">
    <div class="ph-eje" aria-hidden="true">Hora</div>${dias.map((dia,d) =>
      `<button class="ph-cab-dia" data-ph-clase="${d}" aria-label="${dia.slice(0,3)} · Ver ${dia.toLowerCase()}">${dia.slice(0,3)}</button>`).join("")}
    <div class="ph-horas" aria-hidden="true">${escala}</div>${columnas.join("")}</div>`;
}

function agenda(semana, colores, dia, fechaElegida) {
  const bloques = semana.bloques.filter(b => b.dia === dia &&
    (!fechaElegida || !b.rango || (b.rango.desde <= fechaElegida && fechaElegida <= b.rango.hasta)));
  const fecha = d => d.split("-").reverse().join("/");
  return `<div class="ph-elegir" role="group" aria-label="Día de la semana">${DIAS.map((nombre,i) =>
    `<button data-ph-dia="${i}" aria-pressed="${i === dia}" aria-label="${nombre.slice(0,3)} · ${nombre}">${nombre.slice(0,3)}</button>`).join("")}</div>
    <div class="ph-agenda"><h3 tabindex="-1">${DIAS[dia]}${fechaElegida ? " · " + fecha(fechaElegida) : ""}</h3>
    ${bloques.length ? bloques.map(b => {
      const s = b.seccion;
      return `<article tabindex="-1" class="ph-reunion" data-tono="${colores.get(s.codigo)}" data-ph-codigo="${esc(s.codigo)}">
        <div><strong>${b.inicio} – ${b.fin}</strong><b>${esc(s.codigo)}</b></div>
        <h4>${esc(s.nombre)}</h4>
        <p>${esc([s.componente, "NRC " + s.nrc, s.modalidad].filter(Boolean).join(" · "))}</p>
        <p>${esc(docentesTexto(s))}</p><p>${esc(b.lugar || "Lugar por confirmar")}</p>
        <small>${b.rango && b.rango !== regular ? `Del ${fecha(b.rango.desde)} al ${fecha(b.rango.hasta)}` :
          b.rango ? "Referencia del semestre regular" : "Patrón semanal sin fechas completas"}</small>
      </article>`;
    }).join("") : "<p>Sin reuniones con horario para este día.</p>"}</div>`;
}

function paleta(colores) {
  return `<div class="ph-paleta"><h3>Colores por materia</h3>
    <p>Se aplican a todos los horarios de esta pestaña hasta salir o recargar.</p>
    ${[...colores].map(([codigo, tono],i) => `<fieldset><legend>${esc(codigo)}</legend>
      ${PALETA.map((nombre,j) => `<label data-tono="${j}" title="${nombre}">
        <input type="radio" name="ph-${i}" value="${j}" aria-label="${nombre}" ${j === tono ? "checked" : ""}>
        <span aria-hidden="true"></span></label>`).join("")}</fieldset>`).join("")}</div>`;
}

export function abrirHorarioCompleto(secciones, opciones = {}) {
  if (document.querySelector("#pantalla-horario[open]")) return;
  const {titulo, periodo, origen = document.activeElement} = opciones;
  const semana = prepararSemana(secciones, periodo);
  const colores = new Map();
  for (const {seccion} of semana.bloques) {
    if (!colores.has(seccion.codigo)) {
      colores.set(seccion.codigo, tonosElegidos.get(seccion.codigo) ?? colores.size % PALETA.length);
    }
  }
  const dialogo = document.createElement("dialog");
  dialogo.id = "pantalla-horario";
  dialogo.setAttribute("aria-labelledby", "ph-titulo");
  dialogo.setAttribute("aria-describedby", "ph-aviso");
  dialogo.innerHTML = `<div class="ph-barra">
    <div class="ph-nombre"><span>${periodo ? "Período " + esc(periodo) : "Plan semanal"}</span>
      <h2 id="ph-titulo">${esc(titulo || "Mi horario")}</h2></div>
    <button data-ph-salir aria-label="Cerrar horario ampliado" autofocus>
      <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"
        stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg></button>
    <div class="ph-modos" ${colores.size ? "" : "hidden"}>
      <div role="group" aria-label="Vista del horario"><button data-ph-vista="semana">Semana</button>
        <button data-ph-vista="dia">Día</button></div>
      <button data-ph-colores aria-controls="ph-contenido">
        <span aria-hidden="true"></span><span>Colores</span></button>
    </div></div>
    <div id="ph-contenido" tabindex="0" role="region" aria-label="Horario"></div>
    <div class="ph-pie"><span>Quito · <time></time></span><span id="ph-aviso">Plan semanal · No confirma inscripción</span></div>`;
  const caja = dialogo.querySelector("#ph-contenido");
  const botonColores = dialogo.querySelector("[data-ph-colores]");
  const marca = document.createElement("span");
  marca.setAttribute("aria-hidden", "true");
  let modo = opciones.hoy || opciones.porDia ? "dia" : "semana", pintar = false, temporizador;
  const ahora = new Date(), hoy = relojQuito(semana, ahora).dia;
  // Solo «Ver hoy» limita los bloques a una fecha civil. Los controles de día
  // y semana siguen permitiendo consultar el patrón completo.
  let fechaElegida = opciones.hoy ? fechaQuito(ahora) : null;
  let dia = fechaElegida || semana.bloques.some(b => b.dia === hoy) ? hoy : semana.bloques[0]?.dia ?? hoy;
  if (!fechaElegida && Number.isInteger(opciones.dia) && DIAS[opciones.dia]) dia = opciones.dia;

  function actualizarReloj() {
    clearTimeout(temporizador);
    const reloj = relojQuito(semana);
    dialogo.querySelector("time").textContent = reloj.hora;
    const columna = caja.querySelectorAll(".ph-col")[reloj.dia];
    if (reloj.linea && columna) {
      marca.dataset.phAhora = reloj.dia;
      marca.style.top = proporcion(reloj.minuto,semana) + "%";
      if (marca.parentElement !== columna) columna.append(marca);
    } else marca.remove();
    temporizador = setTimeout(actualizarReloj, 60010 - Date.now() % 60000);
  }

  function mostrar() {
    for (const boton of dialogo.querySelectorAll("[data-ph-vista]"))
      boton.setAttribute("aria-pressed", String(!pintar && modo === boton.dataset.phVista));
    botonColores.setAttribute("aria-expanded", String(pintar));
    botonColores.lastElementChild.textContent = pintar ? "Listo" : "Colores";
    const sinHora = semana.sinHora.length ? `<p class="ph-aviso">Sin horario publicado · ${semana.sinHora.map(s =>
      esc(s.codigo) + " (NRC " + esc(s.nrc) + ")").join(", ")}</p>` : "";
    caja.innerHTML = !colores.size ? sinHora || '<p class="ph-aviso">Sin secciones para mostrar.</p>' :
      pintar ? paleta(colores) : (modo === "semana" ? cuadrante(semana,colores) : agenda(semana,colores,dia,fechaElegida)) + sinHora;
    caja.scrollTo(0,0);
    actualizarReloj();
  }

  dialogo.addEventListener("click", e => {
    const boton = e.target.closest("button");
    if (!boton) return;
    const datos = boton.dataset;
    if ("phSalir" in datos) return dialogo.close();
    pintar = "phColores" in datos && !pintar;
    if (datos.phVista || "phDia" in datos || "phClase" in datos) fechaElegida = null;
    if (datos.phVista) modo = datos.phVista;
    if ("phDia" in datos || "phClase" in datos) {
      dia = Number(datos.phDia ?? datos.phClase);
      modo = "dia";
    }
    mostrar();
    if ("phDia" in datos) caja.querySelector(`[data-ph-dia="${dia}"]`).focus();
    if ("phIndice" in datos) {
      const ficha = caja.querySelectorAll(".ph-reunion")[Number(datos.phIndice)];
      ficha.focus({preventScroll:true});
      ficha.scrollIntoView({block:"nearest"});
    } else if ("phClase" in datos) caja.querySelector("h3").focus({preventScroll:true});
  });
  caja.addEventListener("change", e => {
    const radio = e.target;
    if (radio.matches('input[type="radio"]')) {
      const codigo = radio.closest("fieldset").querySelector("legend").textContent;
      colores.set(codigo, Number(radio.value));
      tonosElegidos.set(codigo, Number(radio.value));
    }
  });
  const ruta = () => dialogo.close();
  dialogo.addEventListener("close", () => {
    clearTimeout(temporizador);
    window.removeEventListener("hashchange", ruta);
    document.removeEventListener("visibilitychange", actualizarReloj);
    dialogo.remove();
    if (origen?.isConnected) origen.focus({preventScroll:true});
  }, {once:true});
  window.addEventListener("hashchange", ruta);
  document.addEventListener("visibilitychange", actualizarReloj);
  document.body.append(dialogo);
  mostrar();
  dialogo.showModal();
}

// El patrón ocupa el mismo eje horario en cada día. Sin información completa
// una columna vacía podría sugerir que el estudiante tiene el día libre.
export function miniSemana(semana, {desde = semana.desde, hasta = semana.hasta, porDia = false} = {}) {
  const {bloques, sinHora} = semana;
  if (sinHora.length || !bloques.length) return "";
  const dias = DIAS.map((_, d) => bloques.filter(b => b.dia === d));
  const etiquetas = dias.map((bs, d) => bs.length
    ? DIAS[d] + " " + bs.map(b => b.inicio + "–" + b.fin).join(", ") : "");
  const escala = min => (100 * min / (hasta - desde)).toFixed(3) + "%";
  const columnas = dias.map((bs, d) => {
    const contenido = `<span class="mini-horas">${bs.map(b =>
      `<i style="top:${escala(b.ini - desde)};height:${escala(b.finMin - b.ini)}"></i>`).join("")}</span>
      ${porDia ? DIAS[d].slice(0,3) : DIAS_CORTOS[d]}`;
    if (!porDia) return `<span class="mini-dia">${contenido}</span>`;
    const nombre = etiquetas[d] || DIAS[d] + " sin clases programadas";
    return `<button type="button" class="mini-dia" data-mini-dia="${d}"
      aria-label="${DIAS[d].slice(0,3)} · ${esc(nombre)} · Ver día" title="Ver ${DIAS[d].toLowerCase()}">${contenido}</button>`;
  });
  const etiqueta = porDia ? "Abrir un día del horario" : "Patrón semanal de clases. " + etiquetas.filter(Boolean).join(". ");
  return `<div class="mini-semana" role="${porDia ? "group" : "img"}" aria-label="${esc(etiqueta)}">
    <span class="mini-eje" aria-hidden="true"><span>${dos(desde / 60)}:00</span><span>${dos(hasta / 60)}:00</span></span>
    ${columnas.join("")}
  </div>`;
}
