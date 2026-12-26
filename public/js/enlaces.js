import { api } from "./api.js";
import { calendario, esc, horarioTexto } from "./ui.js";

export function enlacesHorario(elemento, id) {
  elemento.innerHTML = `<details class="enlace-horario"><summary>Compartir horario</summary>
    <p class="small">Quien tenga el enlace podrá ver las materias, NRC y horas durante 7 días.
      Crear otro enlace invalida el anterior. Puedes revocarlo antes.</p>
    <div class="row"><button class="btn btn-sm btn-red" data-enlace>Crear enlace</button>
      <button class="btn btn-sm btn-ghost" data-revocar>Revocar enlace</button></div>
    <label class="field" hidden>Enlace de lectura<input readonly></label><p role="status"></p></details>`;
  const campo = elemento.querySelector("input"), estado = elemento.querySelector("p[role]");
  elemento.addEventListener("click", async (e) => {
    if (!e.target.matches("button")) return;
    const crear = e.target.hasAttribute("data-enlace");
    const botones = elemento.querySelectorAll("button");
    botones.forEach((b) => { b.disabled = true; });
    estado.textContent = "Procesando…";
    try {
      campo.value = "";
      campo.parentElement.hidden = true;
      if (crear) {
        const { token } = await api.compartir(id);
        campo.value = location.origin + location.pathname + "#/compartido?t=" + token;
        campo.parentElement.hidden = false;
        campo.select();
        estado.textContent = "Copia el enlace y compártelo solo con personas de confianza.";
      } else {
        await api.revocar(id);
        estado.textContent = "Enlace revocado.";
      }
    } catch (error) { estado.textContent = error.message; }
    finally { botones.forEach((b) => { b.disabled = false; }); }
  });
}

export async function leerEnlace(app) {
  const token = new URLSearchParams(location.hash.split("?")[1]).get("t");
  if (!token || !/^[A-Za-z0-9_-]{43}$/.test(token)) throw new Error("Enlace inválido.");
  const { periodo, secciones } = await api.compartido(token);
  const bloques = secciones.map((s) => ({ titulo: s.codigo + " · " + s.nrc, detalle: s.componente, reuniones: s.reuniones }));
  app.innerHTML = `<section class="card"><h1>Horario compartido</h1>
    <p>Período ${esc(periodo)} · Oferta histórica para consulta.</p>
    <ul class="lista">${secciones.map((s) => `<li><b>${esc(s.codigo)}</b> · NRC ${esc(s.nrc)}
      · ${esc(s.componente)} · ${esc(horarioTexto(s.reuniones))}</li>`).join("")}</ul>
    ${calendario(bloques)}<a href="#/panel">Abrir mi planificador</a></section>`;
}
