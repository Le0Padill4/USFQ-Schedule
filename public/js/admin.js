// Panel de administración y reportes de estudiantes. La autorización la decide el backend (app_role): esta
// vista solo muestra lo que la API devuelve. Las métricas son agregadas y los reportes no muestran usuarios.
import { api } from "./api.js";
import { confirmar, errorHtml, esc, toast } from "./ui.js";
import { tomarErrorPendiente } from "./errores.js";

const ESTADOS = { abierto: "Abierto", en_revision: "En revisión", resuelto: "Resuelto", descartado: "Descartado" };
const TIPOS = { materia: "Materia", requisito: "Requisito", horario: "Horario", experiencia: "Experiencia", otro: "Otro" };
const fecha = (iso) => new Date(iso).toLocaleString("es-EC");
const siNo = (v) => `<span class="tag ${v ? "tag-black" : "tag-aviso"}">${v ? "Sí" : "No"}</span>`;

export async function vistaReportar(app, { perfil }) {
  let mios = { disponible: true, reportes: [] };
  const fallo = tomarErrorPendiente(); // solo si el estudiante eligió «Revisar reporte»
  try { mios = await api.misReportes(); } catch (e) { if (e.estado === 401) throw e; }
  const lista = () => mios.reportes.length ? `<ul class="lista">${mios.reportes.map((r) => `<li>
      <div class="row between"><b>${esc(TIPOS[r.tipo] || r.tipo)}${r.materia ? ` · ${esc(r.materia)}` : ""}${r.nrc ? ` · NRC ${esc(r.nrc)}` : ""}</b>
        <span class="tag">${esc(ESTADOS[r.estado] || r.estado)}</span></div>
      <span>${esc(r.mensaje)}</span>
      ${r.nota ? `<span class="small"><b>Respuesta:</b> ${esc(r.nota)}</span>` : ""}
      <span class="small muted">${esc(fecha(r.creado))}</span></li>`).join("")}</ul>`
    : '<p class="muted">Todavía no enviaste reportes.</p>';
  app.innerHTML = `<section class="card"><h1>Reportar un problema</h1>
    <p class="muted">¿Una materia, requisito u horario no coincide con lo publicado por la USFQ? Cuéntanos. Lo revisa el
      equipo del proyecto; no se envía a la universidad ni modifica tu inscripción.</p>
    ${mios.disponible ? `<form id="f-reporte" class="form">
      ${fallo ? '<p class="notice neutral small">Revisa el texto: se envía solo si pulsas «Enviar reporte».</p>' : ""}
      <label class="field">Tipo<select name="tipo">${Object.entries(TIPOS).map(([k, t]) => `<option value="${k}"${fallo && k === "otro" ? " selected" : ""}>${t}</option>`).join("")}</select></label>
      <div class="row">
        <label class="field">Código de materia (opcional)<input name="materia" maxlength="40" placeholder="Ej.: MAT 1201"></label>
        <label class="field">NRC (opcional)<input name="nrc" maxlength="40" inputmode="numeric"></label>
      </div>
      <label class="field">¿Qué pasa?<textarea name="mensaje" minlength="5" maxlength="1000" rows="4" required
        placeholder="Describe lo que ves y lo que esperabas. No incluyas contraseñas ni datos personales.">${fallo ? esc(`Error técnico en ${fallo.ruta}: ${fallo.mensaje}\nQué estaba haciendo: `) : ""}</textarea></label>
      <div class="form-error" role="alert"></div>
      <button class="btn btn-red">Enviar reporte</button>
    </form>` : '<p class="notice">Los reportes todavía no están disponibles. Intenta más tarde.</p>'}
  </section>
  <section class="card"><h2>Mis reportes</h2><div id="mis-reportes">${lista()}</div></section>`;
  app.querySelector("#f-reporte")?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = new FormData(ev.target);
    const error = ev.target.querySelector(".form-error");
    try {
      const r = await api.reportar({ tipo: f.get("tipo"), mensaje: String(f.get("mensaje")).trim(),
        materia: String(f.get("materia") || "").trim() || null, nrc: String(f.get("nrc") || "").trim() || null,
        carrera: perfil?.carrera || null });
      mios.reportes.unshift(r);
      app.querySelector("#mis-reportes").innerHTML = lista();
      ev.target.reset();
      error.textContent = "";
      toast("Reporte enviado. ¡Gracias!");
    } catch (e) { error.textContent = e.mensaje || e.message; }
  });
}

export async function vistaAdmin(app) {
  let r;
  try {
    r = await api.adminResumen();
  } catch (e) {
    if (e.estado === 401) throw e;
    app.innerHTML = e.estado === 403
      ? '<section class="card"><h1>Administración</h1><p class="notice">No tienes permiso para esta sección.</p></section>'
      : errorHtml(e);
    return;
  }
  const m = r.metricas;
  app.innerHTML = `<section class="card"><h1>Administración</h1>
      <p class="muted small">Entorno ${esc(r.entorno)}${r.version ? ` · versión ${esc(r.version)}` : ""} · período configurado
        ${esc(r.periodo_configurado || "el más reciente")} · fuente ${esc(r.fuente_catalogo)}</p>
      <div class="stats admin-stats">
        <div class="stat"><b>${m.usuarios}</b>Cuentas</div>
        <div class="stat"><b>${m.horarios_guardados}</b>Horarios guardados</div>
        <div class="stat"><b>${m.planes}</b>Planes de carrera</div>
        <div class="stat stat-red"><b>${r.reportes.abierto}</b>Reportes abiertos</div>
      </div>
      ${r.actividad ? `<h2>Actividad agregada</h2>
      <p>${esc(r.actividad.sesiones_activas)} cuentas con sesión vigente · ${esc(r.actividad.sin_terminar)} sin terminar la bienvenida tras 24 h.</p>
      <p class="small muted">La sesión vigente indica acceso reciente. Una bienvenida incompleta no confirma abandono.</p>
      ${r.actividad.generaciones == null ? "" : `<p>Últimos siete días UTC, incluido hoy</p>
      <div class="stats actividad-stats">
      <div class="stat"><b>${esc(r.actividad.generaciones)}</b>Solicitudes de horarios</div>
      <div class="stat"><b>${esc(r.actividad.gaston)}</b>Consultas a Gastón</div>
      <div class="stat"><b>${esc(r.actividad.proyecciones)}</b>Proyecciones</div>
      <div class="stat"><b>${esc(r.actividad.errores)}</b>Errores del servidor</div></div>
      <p class="small">Latencia media de las tres operaciones · ${r.actividad.media_ms == null ? "sin datos" : esc(r.actividad.media_ms)+" ms"}</p>`}` : ""}
      <h2>Configuración</h2>
      <table class="nrc" tabindex="0"><tbody>
        <tr><th scope="row">CRON_SECRET configurado</th><td>${siNo(r.configuracion.cron_secret)}</td></tr>
        <tr><th scope="row">Migración de plataforma (0007)</th><td>${siNo(r.configuracion.plataforma)}</td></tr>
      </tbody></table>
    </section>
    <section class="card"><h2>Períodos y catálogos</h2>
      <p class="small muted">Publicar un catálogo retirado lo restaura de forma segura: si algún estudiante perdiera su
        carrera, no se publica. Cada publicación queda en la auditoría.</p>
      <div class="tabla-desplazable" tabindex="0"><table class="nrc" id="tabla-snapshots"><thead><tr><th>Snapshot</th><th>Período</th>
        <th>Fuente</th><th>Estado</th><th>NRC</th><th>Carreras</th><th>Creado</th><th></th></tr></thead><tbody>
        ${r.snapshots.map((s) => `<tr><td class="num">${s.id}</td><td>${esc(s.periodo)}</td><td>${esc(s.fuente)}</td>
          <td><span class="tag ${s.estado === "published" ? "tag-black" : ""}">${esc({ published: "Publicado", retired: "Retirado", staged: "Preparado" }[s.estado] || s.estado)}</span></td>
          <td>${s.ofertas}</td><td>${s.carreras}</td><td class="small">${esc(fecha(s.creado))}</td>
          <td>${s.estado === "published" ? "" : `<button class="btn btn-sm btn-ghost" data-publicar="${s.id}">${s.estado === "retired" ? "Restaurar" : "Publicar"}</button>`}</td></tr>`).join("")}
      </tbody></table></div>
      ${r.actividad ? `<details id="admin-cobertura"><summary>Cobertura histórica por carrera</summary>
      <div role="status"></div></details>` : ""}
      <p class="small">Períodos: ${r.periodos.map((p) => `${esc(p.id)} (${p.snapshots} snapshot${p.snapshots === 1 ? "" : "s"}${p.publicado ? ", publicado" : ""})`).join(" · ")}</p>
    </section>
    <section class="card"><h2>Validar una importación</h2>
      <p class="small muted">Revisión en seco de <code>mallas.json</code> y <code>oferta.json</code> autorizados: no importa ni publica
        nada. La importación real se hace con la CLI autorizada.</p>
      <form id="f-validar" class="form-inline">
        <label>Mallas<input type="file" name="mallas" accept="application/json,.json" required></label>
        <label>Oferta<input type="file" name="oferta" accept="application/json,.json" required></label>
        <button class="btn btn-red">Validar</button>
      </form>
      <div id="resultado-validacion" aria-live="polite"></div>
    </section>
    <section class="card"><h2>Estudiantes por carrera</h2>
      <p class="small muted">Agregado: las carreras con menos de ${m.k_anonimato} estudiantes se agrupan en «otras».</p>
      ${m.por_carrera.length ? `<ul class="lista">${m.por_carrera.map((x) => `<li><span><b>${esc(x.carrera)}</b> · ${x.estudiantes}</span></li>`).join("")}</ul>` : '<p class="muted">Sin datos.</p>'}
      <h3>Fallos de importación</h3>
      ${r.fallos_importacion === null ? '<p class="muted small">No disponible.</p>' : r.fallos_importacion.length
        ? `<ul class="lista">${r.fallos_importacion.map((f) => `<li><span><b>${esc(f.categoria)}</b> · ${f.total} · último ${esc(fecha(f.ultimo))}</span></li>`).join("")}</ul>`
        : '<p class="muted small">Ninguno registrado.</p>'}
    </section>
    <section class="card"><div class="row between"><h2>Reportes de estudiantes</h2>
      <select id="filtro-reportes" aria-label="Filtrar por estado"><option value="">Todos</option>
        ${Object.entries(ESTADOS).map(([k, t]) => `<option value="${k}" ${k === "abierto" ? "selected" : ""}>${t}</option>`).join("")}</select></div>
      <div id="admin-reportes">Cargando…</div></section>
    <section class="card"><h2>Auditoría</h2><div id="admin-auditoria">Cargando…</div></section>`;

  async function cargarReportes() {
    const zona = app.querySelector("#admin-reportes");
    try {
      const { reportes } = await api.adminReportes(app.querySelector("#filtro-reportes").value || undefined);
      zona.innerHTML = reportes.length ? `<ul class="lista">${reportes.map((x) => `<li class="admin-reporte">
        <div class="row between"><b>#${x.id} · ${esc(TIPOS[x.tipo] || x.tipo)}${x.carrera ? ` · ${esc(x.carrera)}` : ""}${x.materia ? ` · ${esc(x.materia)}` : ""}${x.nrc ? ` · NRC ${esc(x.nrc)}` : ""}</b>
          <span class="small muted">${esc(fecha(x.creado))}</span></div>
        <span>${esc(x.mensaje)}</span>
        <form class="form-inline" data-reporte="${x.id}">
          <label>Estado<select name="estado">${Object.entries(ESTADOS).map(([k, t]) => `<option value="${k}" ${k === x.estado ? "selected" : ""}>${t}</option>`).join("")}</select></label>
          <label>Nota para el estudiante<input name="nota" maxlength="1000" value="${esc(x.nota || "")}"></label>
          <button class="btn btn-sm btn-ghost">Guardar</button></form></li>`).join("")}</ul>` : '<p class="muted">No hay reportes con ese estado.</p>';
      zona.querySelectorAll("[data-reporte]").forEach((f) => f.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const d = new FormData(f);
        try {
          await api.adminCambiarReporte(f.dataset.reporte, d.get("estado"), String(d.get("nota") || ""));
          toast("Reporte actualizado");
          cargarAuditoria();
        } catch (e) { toast(e.mensaje || e.message, "error"); }
      }));
    } catch (e) { zona.innerHTML = errorHtml(e); }
  }
  app.querySelector("#admin-cobertura")?.addEventListener("toggle", async (ev) => {
    const caja = ev.target;
    if (!caja.open || caja.dataset.lista) return;
    const salida = caja.querySelector("[role=status]");
    salida.textContent = "Consultando el catálogo…";
    try {
      const { periodo, carreras } = await api.cobertura(r.periodo_configurado);
      salida.innerHTML = `<p>Período ${esc(periodo)} · ${carreras.length} mallas</p>
        <ul class="lista">${carreras.map((c) => `<li>${esc(c.id)} · ${esc(c.titulo)}
        <span>${c.con_oferta} de ${c.materias} asignaturas con secciones · ${c.nrc} NRC</span></li>`).join("")}</ul>`;
      caja.dataset.lista = "si";
    } catch (e) { salida.textContent = e.message; }
  });
  async function cargarAuditoria() {
    const zona = app.querySelector("#admin-auditoria");
    try {
      const { eventos } = await api.adminAuditoria();
      zona.innerHTML = eventos.length ? `<ul class="lista">${eventos.map((e) => `<li><span><b>${esc(e.accion)}</b> · ${esc(e.objetivo || "")}
        · ${esc(e.actor || "cuenta eliminada")}</span><span class="small muted">${esc(fecha(e.fecha))} · ${esc(JSON.stringify(e.detalle || {}))}</span></li>`).join("")}</ul>`
        : '<p class="muted">Sin eventos.</p>';
    } catch (e) { zona.innerHTML = errorHtml(e); }
  }
  app.querySelector("#filtro-reportes").addEventListener("change", cargarReportes);
  app.querySelectorAll("[data-publicar]").forEach((b) => b.addEventListener("click", async () => {
    if (!await confirmar(`¿Publicar el snapshot ${b.dataset.publicar}? El catálogo publicado actual se retira.`, "Publicar")) return;
    try {
      const res = await api.adminPublicar(b.dataset.publicar);
      toast(`Snapshot ${res.publicado} publicado`);
      vistaAdmin(app);
    } catch (e) { toast(e.mensaje || e.message, "error"); }
  }));
  app.querySelector("#f-validar").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const zona = app.querySelector("#resultado-validacion");
    try {
      const leer = async (nombre) => JSON.parse(await ev.target.querySelector(`[name="${nombre}"]`).files[0].text());
      const v = await api.adminValidar(await leer("mallas"), await leer("oferta"));
      zona.innerHTML = v.valido ? `<div class="notice ok"><strong>Válido.</strong> Período ${esc(v.periodo)}: ${v.resumen.carreras} carreras,
          ${v.resumen.materias} materias, ${v.resumen.ofertas} NRC.<br>
          Carreras nuevas: ${esc(v.cambios.carreras_nuevas.join(", ") || "ninguna")}. Quitadas: ${esc(v.cambios.carreras_quitadas.join(", ") || "ninguna")}
          ${v.cambios.carreras_quitadas_en_uso ? `(<b>${v.cambios.carreras_quitadas_en_uso} en uso por estudiantes</b>)` : ""}.
          NRC nuevos: ${v.cambios.nrc_nuevos}; retirados: ${v.cambios.nrc_retirados}.<br><span class="small">${esc(v.aviso)}</span></div>`
        : `<div class="notice"><strong>No válido:</strong> ${esc(v.codigo)}. Revisa el archivo con el validador del catálogo.</div>`;
    } catch (e) {
      zona.innerHTML = `<div class="notice">${esc(e instanceof SyntaxError ? "Uno de los archivos no es JSON válido." : e.mensaje || e.message)}</div>`;
    }
  });
  cargarReportes();
  cargarAuditoria();
}
