// «Mi plan de carrera»: proyección orientativa de los semestres que faltan. La calcula la API con el grafo
// curricular; aquí solo se eligen los parámetros (carga, cargas por semestre, materias en curso o fijadas)
// y se guardan escenarios. Un escenario guarda solo parámetros: siempre se recalcula con el progreso actual.
import { menuPlan, mostrarEstudios } from "./estudios.js";
import { api } from "./api.js";
import { confirmar, errorHtml, esc, toast } from "./ui.js";

const vacios = () => ({ creditos_max: null, cargas: {}, fijadas: {}, en_curso: [] });

export async function vistaPlan(app, contexto) {
  const { eleg } = contexto;
  const vista = new URLSearchParams(location.hash.split("?")[1]).get("ver");
  if (vista && contexto.malla && mostrarEstudios(app, contexto, vista)) return;
  const ruta = location.hash;
  let revision = 0;
  const estado = { parametros: vacios(), plan: null, planes: [], disponible: false, activo: null, nombre: "" };
  const habilitables = (eleg?.materias || []).filter((m) => m.estado !== "aprobada" && m.estado !== "exonerada");
  try {
    const r = await api.planes();
    estado.planes = r.planes;
    estado.disponible = r.disponible;
  } catch (e) {
    if (e.estado === 401) throw e;
  }

  if (location.hash !== ruta) return;

  async function calcular() {
    const solicitud = ++revision;
    const zona = app.querySelector("#plan-resultado");
    zona.setAttribute("aria-busy", "true");
    try {
      const resultado = await api.proyectarPlan(estado.parametros);
      if (solicitud !== revision || !zona.isConnected) return;
      estado.plan = resultado;
      const carga = app.querySelector("#plan-carga");
      if (carga && !carga.value) carga.value = estado.plan.parametros.creditos_max; // la sugerida por la malla
      pintarResultado();
    } catch (e) {
      if (solicitud === revision) zona.innerHTML = errorHtml(e);
    } finally {
      if (solicitud === revision) zona.removeAttribute("aria-busy");
    }
  }

  function pintar() {
    const p = estado.parametros;
    app.innerHTML = `${menuPlan("proyeccion")}<section class="card plan-cabecera">
      <h1>Mi plan de carrera</h1>
      <p class="muted">Una proyección de los semestres que te faltan, calculada con los prerrequisitos de tu malla
        y lo que ya aprobaste. Ajusta la carga, marca lo que cursas ahora y fija materias en un semestre.</p>
      <div class="notice" role="note" id="plan-aviso">Proyección orientativa: no garantiza que las materias se ofrezcan
        en esos semestres ni una fecha de graduación. Confirma tu plan con tu coordinación.</div>
      <form id="f-plan" class="plan-controles">
        <label>Créditos por semestre
          <input type="number" id="plan-carga" min="3" max="24" step="1" value="${esc(p.creditos_max ?? "")}"
            placeholder="Según la malla"></label>
        <details><summary>Materias que estás cursando (<span id="plan-n-curso">${p.en_curso.length}</span>)</summary>
          <div class="plan-checks">${habilitables.map((m) => `<label class="check"><input type="checkbox"
            name="en-curso" value="${esc(m.codigo)}" ${p.en_curso.includes(m.codigo) ? "checked" : ""}>
            <span><b>${esc(m.codigo)}</b> ${esc(m.nombre)}</span></label>`).join("")}</div>
        </details>
        <div class="row"><button class="btn btn-red">Recalcular</button>
          <button type="button" class="btn btn-ghost" id="plan-reiniciar">Restablecer</button></div>
      </form>
    </section>
    <section class="card" id="plan-guardados">${guardadosHtml()}</section>
    <div id="plan-resultado" aria-live="polite"></div>`;
    app.querySelector("#f-plan").addEventListener("submit", (ev) => {
      ev.preventDefault();
      const carga = app.querySelector("#plan-carga").value;
      p.creditos_max = carga ? Number(carga) : null;
      p.en_curso = [...app.querySelectorAll('input[name="en-curso"]:checked')].map((x) => x.value);
      for (const c of p.en_curso) delete p.fijadas[c];
      calcular();
    });
    app.querySelectorAll('input[name="en-curso"]').forEach((x) => x.addEventListener("change", () => {
      app.querySelector("#plan-n-curso").textContent = app.querySelectorAll('input[name="en-curso"]:checked').length;
    }));
    app.querySelector("#plan-reiniciar").addEventListener("click", () => {
      estado.parametros = vacios();
      estado.activo = null;
      pintar();
      calcular();
    });
    enlazarGuardados();
  }

  function guardadosHtml() {
    if (!estado.disponible) {
      return `<h2>Escenarios guardados</h2><p class="muted">Guardar escenarios todavía no está disponible.
        Puedes seguir calculando tu plan.</p>`;
    }
    const lista = estado.planes.map((x) => `<li class="${x.id === estado.activo ? "on" : ""}">
      <button type="button" class="link" data-abrir="${esc(x.id)}">${esc(x.nombre)}</button>
      <span class="small muted">${esc(x.parametros.creditos_max ?? "carga de la malla")} créditos</span>
      <button type="button" class="btn btn-sm btn-ghost" data-duplicar="${esc(x.id)}">Duplicar</button>
      <button type="button" class="btn btn-sm btn-ghost" data-borrar="${esc(x.id)}">Borrar</button></li>`).join("");
    const actual = estado.planes.find((x) => x.id === estado.activo);
    return `<h2>Escenarios guardados</h2>
      ${lista ? `<ul class="lista plan-lista">${lista}</ul>` : '<p class="muted">Aún no guardas escenarios.</p>'}
      <form id="f-guardar" class="form-inline">
        <label>Nombre del escenario<input id="plan-nombre" maxlength="60" required
          value="${esc(actual?.nombre || "")}" placeholder="Ej.: Ritmo normal"></label>
        <button class="btn btn-red">${actual ? "Guardar cambios" : "Guardar escenario"}</button>
        ${actual ? '<button type="button" class="btn btn-ghost" id="plan-nuevo">Guardar como nuevo</button>' : ""}
      </form>`;
  }

  function enlazarGuardados() {
    const caja = app.querySelector("#plan-guardados");
    const repintar = () => { caja.innerHTML = guardadosHtml(); enlazarGuardados(); };
    const guardar = async (nuevo) => {
      const nombre = caja.querySelector("#plan-nombre").value.trim();
      if (!nombre) return;
      const cuerpo = { nombre, parametros: estado.parametros };
      try {
        const r = nuevo || !estado.activo ? await api.crearPlan(cuerpo) : await api.actualizarPlan(estado.activo, cuerpo);
        estado.planes = [r, ...estado.planes.filter((x) => x.id !== r.id)];
        estado.activo = r.id;
        toast("Escenario guardado");
        repintar();
      } catch (e) {
        toast(e.mensaje || "No se pudo guardar", "error");
      }
    };
    caja.querySelector("#f-guardar")?.addEventListener("submit", (ev) => { ev.preventDefault(); guardar(false); });
    caja.querySelector("#plan-nuevo")?.addEventListener("click", () => guardar(true));
    caja.querySelectorAll("[data-abrir]").forEach((b) => b.addEventListener("click", () => {
      const x = estado.planes.find((y) => y.id === b.dataset.abrir);
      estado.parametros = { ...vacios(), ...structuredClone(x.parametros) };
      estado.activo = x.id;
      pintar();
      calcular();
    }));
    caja.querySelectorAll("[data-duplicar]").forEach((b) => b.addEventListener("click", async () => {
      const x = estado.planes.find((y) => y.id === b.dataset.duplicar);
      try {
        const r = await api.crearPlan({ nombre: `${x.nombre} (copia)`.slice(0, 60), parametros: x.parametros,
          notas: x.notas });
        estado.planes = [r, ...estado.planes];
        toast("Escenario duplicado");
        repintar();
      } catch (e) {
        toast(e.mensaje || "No se pudo duplicar", "error");
      }
    }));
    caja.querySelectorAll("[data-borrar]").forEach((b) => b.addEventListener("click", async () => {
      const x = estado.planes.find((y) => y.id === b.dataset.borrar);
      if (!await confirmar(`¿Borrar el escenario «${x.nombre}»?`, "Borrar")) return;
      try {
        await api.borrarPlan(x.id);
        estado.planes = estado.planes.filter((y) => y.id !== x.id);
        if (estado.activo === x.id) estado.activo = null;
        repintar();
      } catch (e) {
        toast(e.mensaje || "No se pudo borrar", "error");
      }
    }));
  }

  function pintarResultado() {
    const r = estado.plan;
    const c = r.creditos;
    const opciones = (actual) => `<option value="">Automático</option>` + r.semestres.map((s) =>
      `<option value="${s.numero}" ${actual === s.numero ? "selected" : ""}>Semestre ${s.numero}</option>`).join("");
    const zona = app.querySelector("#plan-resultado");
    zona.innerHTML = `<section class="card">
      <h2>Resumen</h2>
      <div class="stats plan-stats">
        <div class="stat"><b>${c.aprobados}</b>Créditos aprobados</div>
        <div class="stat"><b>${c.en_curso}</b>En curso</div>
        <div class="stat stat-red"><b>${c.pendientes}</b>Pendientes de ${c.total_malla}</div>
        <div class="stat"><b>${r.semestres_restantes}</b>Semestres proyectados</div>
      </div>
      <p class="small muted">Carga usada: ${esc(r.parametros.creditos_max)} créditos por semestre.
        ${r.materias.requisito_por_verificar ? `${r.materias.requisito_por_verificar} materias tienen un requisito
        que no se pudo interpretar: se ubican sin asumir que no lo tienen.` : ""}</p>
      ${r.avisos.map((a) => `<p class="notice">${esc(a)}</p>`).join("")}
    </section>
    ${r.criticas.length ? `<section class="card"><h2>Prioriza estas materias</h2>
      <p class="muted">Aparecen en cadenas largas de prerrequisitos. Puede haber vías alternativas.
        <a href="#/plan?ver=grafo">Explorar la ruta crítica</a></p>
      <ol class="plan-criticas">${r.criticas.slice(0, 6).map((m) => `<li><b>${esc(m.codigo)}</b> ${esc(m.nombre)}
        <span class="small muted">— se relaciona con ${m.desbloquea} ${m.desbloquea === 1 ? "materia" : "materias"}</span>
        </li>`).join("")}</ol></section>` : ""}
    ${r.en_curso.length ? `<section class="card"><h2>En curso</h2><ul class="plan-materias">${r.en_curso.map((m) =>
      `<li class="en-curso"><span><b>${esc(m.codigo)}</b> ${esc(m.nombre)}</span>
        <span class="plan-etiquetas"><span class="tag">${m.creditos} cr</span><span class="tag">En curso</span></span></li>`)
      .join("")}</ul></section>` : ""}
    <section class="plan-semestres">${r.semestres.map((s) => `<article class="card plan-semestre">
      <div class="row between"><h3>Semestre ${s.numero}</h3>
        <label class="small">Tope <input type="number" class="plan-tope" data-sem="${s.numero}" min="3" max="24"
          value="${esc(r.parametros.cargas[s.numero] ?? "")}" placeholder="${s.tope}" aria-label="Tope de créditos del semestre ${s.numero}"></label></div>
      <p class="small muted">${s.creditos} créditos · planificadas</p>
      <ul class="plan-materias">${s.materias.map((m) => `<li class="${m.critica ? "critica" : ""}">
        <span><b>${esc(m.codigo)}</b> ${esc(m.nombre)}</span>
        <span class="plan-etiquetas"><span class="tag">${m.creditos} cr</span>
          ${m.critica ? '<span class="tag tag-red">Prioridad</span>' : ""}
          ${m.fijada ? '<span class="tag tag-black">Fijada</span>' : ""}
          ${m.requisito_por_verificar ? '<span class="tag tag-aviso">Requisito por verificar</span>' : ""}</span>
        <select class="plan-fijar" data-codigo="${esc(m.codigo)}" aria-label="Semestre para ${esc(m.codigo)}">
          ${opciones(r.parametros.fijadas[m.codigo])}</select></li>`).join("")}</ul></article>`).join("")}</section>
    ${r.sin_ubicar.length ? `<section class="card"><h2>Sin ubicar</h2><ul class="plan-materias">${r.sin_ubicar.map((m) =>
      `<li><b>${esc(m.codigo)}</b> ${esc(m.nombre)}<br><span class="small muted">${esc(m.motivo)}</span></li>`)
      .join("")}</ul></section>` : ""}
    <section class="card"><h2>Requisitos de graduación</h2>
      ${r.graduacion.publicado.creditos_totales_publicados ? `<p>La malla publica
        <b>${esc(r.graduacion.publicado.creditos_totales_publicados)}</b> créditos en total${
        r.graduacion.publicado.titulos_otorgados ? ` para el título de ${esc(r.graduacion.publicado.titulos_otorgados.join(" / "))}` : ""}.</p>` : ""}
      <p class="muted">${esc(r.graduacion.nota)}</p></section>`;
    zona.querySelectorAll(".plan-fijar").forEach((sel) => sel.addEventListener("change", () => {
      const f = estado.parametros.fijadas;
      if (sel.value) f[sel.dataset.codigo] = Number(sel.value);
      else delete f[sel.dataset.codigo];
      calcular();
    }));
    zona.querySelectorAll(".plan-tope").forEach((inp) => inp.addEventListener("change", () => {
      const cargas = estado.parametros.cargas;
      const v = Number(inp.value);
      if (inp.value && v >= 3 && v <= 24) cargas[inp.dataset.sem] = v;
      else delete cargas[inp.dataset.sem];
      calcular();
    }));
  }

  pintar();
  await calcular();
}
