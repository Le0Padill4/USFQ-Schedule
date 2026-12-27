// Usa solo el snapshot del período. La consulta de ingreso no cambia el plan ni almacena el año.
import { api } from "./api.js";
import { esc } from "./ui.js";

function resumen(con, total, nrc) {
  const porcentaje = total ? ` (${Math.round(100 * con / total)} %)` : "";
  return `${con} de ${total} materias con secciones${porcentaje} · ${nrc} NRC`;
}

function pendientes(malla) {
  const notas = [];
  for (const m of malla.materias) {
    if (["no_interpretable", "no_consultado"].includes(m.estado_requisito))
      notas.push(`${m.codigo} · Prerrequisito por confirmar con coordinación.`);
    if (m.ajuste_regla) notas.push(`${m.codigo} · ${m.ajuste_regla}`);
    if (m.creditos_publicados) notas.push(`${m.codigo} · Créditos por confirmar (${m.creditos_publicados}).`);
  }
  for (const aviso of malla.avisos || []) {
    if (!notas.some((texto) => aviso.startsWith(texto.split(" · ")[0] + ":"))) notas.push(aviso);
  }
  const total = malla.materias.reduce((suma, m) => suma + m.creditos, 0);
  if (Number.isInteger(malla.creditos_totales_publicados) && total !== malla.creditos_totales_publicados)
    notas.push(`La malla suma ${total} créditos. La fuente publica ${malla.creditos_totales_publicados}. Confirma la diferencia con coordinación.`);
  return notas;
}

export function coberturaMalla(malla, eleg, periodo, secundaria = false) {
  if (!malla || !eleg || malla.carrera !== eleg.carrera || malla.version !== eleg.version)
    return '<p class="notice">Actualiza la malla para comprobar la cobertura de esta versión.</p>';
  const reales = eleg.materias.filter((m) => !m.marcador);
  const conDatos = reales.every((m) => Number.isInteger(m.secciones_en_periodo));
  const sin = reales.filter((m) => m.secciones_en_periodo === 0);
  const nrc = reales.reduce((suma, m) => suma + m.secciones_en_periodo, 0);
  const revisar = pendientes(malla);
  const notas = malla.materias.filter((m) => Object.keys(m.notas_minimas || {}).length);
  return `<details class="ficha-malla blocked" data-cobertura="${esc(malla.carrera)}" data-periodo="${esc(periodo)}">
    <summary><span>${secundaria ? "Oferta y versión de la malla" : "Herramientas y oferta histórica"}</span>
      ${revisar.length ? ` <span class="tag tag-aviso">Por verificar · ${revisar.length}</span>` : ""}</summary>
    <div class="md-datos">
      ${secundaria ? "" : `<div class="row herramientas-malla">
        <a class="btn btn-ghost" href="#/plan?ver=grafo" aria-label="Explorar prerrequisitos y rutas">Explorar prerrequisitos y rutas</a>
        <a class="btn btn-ghost" href="#/plan?ver=historial" aria-label="Importar aprobadas">Importar aprobadas</a></div>`}
      <p><strong>Oferta histórica · ${esc(malla.carrera)} · ${esc(periodo)}</strong>
      ${conDatos ? resumen(reales.length - sin.length, reales.length, nrc) : "Cobertura sin datos"}</p>
      <p class="small muted">Los NRC y cupos son históricos. Solo contamos las materias con código propio.
      Que falte una sección aquí no significa que la universidad no la ofrezca.</p>
    ${sin.length ? `<details><summary>Materias sin secciones cargadas (${sin.length})</summary>
      <ul>${sin.map((m) => `<li>${esc(m.codigo)} · ${esc(m.nombre)}</li>`).join("")}</ul></details>` : ""}
    ${revisar.length ? `<ul class="notice md-notas">${revisar.map((texto) => `<li>${esc(texto)}</li>`).join("")}</ul>` : ""}
    ${notas.length ? `<details><summary>Notas mínimas por verificar (${notas.length})</summary>
      <ul>${notas.map((m) => `<li>${esc(m.codigo)} · ${Object.entries(m.notas_minimas)
        .map(([codigo, nota]) => `${esc(codigo)} (${esc(nota)})`).join(", ")}</li>`).join("")}</ul></details>` : ""}
    <div class="md-comparar"><button class="btn btn-ghost" type="button" data-comparar-carreras aria-label="Comparar carreras">Comparar carreras</button>
      <div data-selector></div><p data-resultado-cobertura role="status"></p></div>
    <form class="filtros">
      <label class="field">Año de ingreso<input type="text" inputmode="numeric" pattern="(19|20|21)[0-9]{2}"
        name="ingreso" minlength="4" maxlength="4" autocomplete="off" required></label>
      <button class="btn" type="submit" aria-label="Consultar versión">Consultar versión</button>
    </form>
    <p class="small muted">Consulta voluntaria. Tu malla y tu progreso se mantienen.</p>
    <div data-resultado-cohorte role="status"></div></div>
  </details>`;
}

function version(datos) {
  if (datos.estado !== "documentada" || !datos.malla)
    return `La versión de ingreso ${esc(datos.ingreso)} sigue sin confirmar. Consulta con coordinación.`;
  const url = new URL(datos.fuente);
  const fuente = url.protocol === "https:" && ["usfq.edu.ec", "www.usfq.edu.ec", "wsexternal.usfq.edu.ec"].includes(url.hostname)
    ? `<a href="${esc(url.href)}" target="_blank" rel="noopener noreferrer">Fuente de la cohorte</a>` : "";
  return `<p>Ingreso ${esc(datos.ingreso)} · ${esc(datos.malla.titulo)} · Versión ${esc(datos.version.slice(0, 12))}
    · ${fuente} (consulta del ${esc(datos.consultado)})</p>
    <details><summary>Ver materias de esta versión</summary><ol>
    ${datos.malla.materias.map((m) => `<li>${esc(m.semestre)} · ${esc(m.codigo)} · ${esc(m.nombre)} ·
      ${esc(m.creditos_publicados || m.creditos)} créditos
      ${["no_interpretable", "no_consultado"].includes(m.estado_requisito)
        ? "· Requisito por confirmar" : m.requisito ? "· Requiere " + esc(m.requisito) : ""}</li>`).join("")}
    </ol></details>`;
}

export function instalarCohortes(app) {
  const caja = app.querySelector("[data-cobertura]");
  if (!caja || caja.dataset.iniciada) return;
  caja.dataset.iniciada = "1";
  const form = caja.querySelector("form");
  const salida = caja.querySelector("[data-resultado-cohorte]");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const campo = form.elements.ingreso;
    const boton = form.querySelector("button");
    if (boton.disabled) return;
    boton.disabled = campo.disabled = true;
    salida.textContent = "Consultando versión…";
    try {
      salida.innerHTML = version(await api.cohorte(caja.dataset.cobertura, campo.value));
    } catch {
      salida.textContent = "No se pudo consultar la versión. Inténtalo de nuevo.";
    } finally {
      boton.disabled = campo.disabled = false;
    }
  });
  form.elements.ingreso.addEventListener("input", () => { salida.textContent = ""; });
  const comparar = caja.querySelector("[data-comparar-carreras]");
  comparar.addEventListener("click", async () => {
    const resultado = caja.querySelector("[data-resultado-cobertura]");
    comparar.disabled = true;
    resultado.textContent = "Consultando cobertura…";
    try {
      const { carreras } = await api.cobertura(caja.dataset.periodo);
      const otras = carreras.filter((c) => c.id !== caja.dataset.cobertura);
      if (!otras.length) { resultado.textContent = "No hay otras carreras publicadas."; return; }
      const selector = caja.querySelector("[data-selector]");
      selector.innerHTML = `<label class="field">Otra carrera<select>${otras.map((c) =>
        `<option value="${esc(c.id)}">${esc(c.id)} · ${esc(c.titulo)}</option>`).join("")}</select></label>`;
      const select = selector.querySelector("select");
      const actualizar = () => {
        const c = otras[select.selectedIndex];
        resultado.textContent = c.titulo + " · " + resumen(c.con_oferta, c.materias, c.nrc);
      };
      select.addEventListener("change", actualizar);
      comparar.hidden = true;
      actualizar();
      select.focus();
    } catch {
      comparar.disabled = false;
      resultado.textContent = "No se pudo comparar la cobertura. Inténtalo de nuevo.";
    }
  });
}
