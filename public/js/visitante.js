// Toda la visita vive en esta pestaña. Solo se envían parámetros mínimos al motor HTTP.
export function nuevaVisita(pedir) {
  const datos = { carrera: null, nivel: null, ingles_exonerado: 0, exoneracion_posgrado: false,
    nickname: "Visitante", onboarding_completo: false };
  let aprobadas = [], preferencias = {};
  const horarios = new Map();
  const simular = (operacion, extra = {}, signal) => {
    const { carrera, nivel, ingles_exonerado, exoneracion_posgrado } = datos;
    return pedir("POST", "/api/v1/visitor/" + operacion,
      { perfil: { carrera, nivel, ingles_exonerado, exoneracion_posgrado, aprobadas }, ...extra }, { signal });
  };
  const validar = (periodo, nrcs) => simular("validate", { seleccion: { periodo, nrcs } });
  const progresar = (materias) => {
    aprobadas = [...new Set(materias)];
    return { aprobadas: [...aprobadas], equivalencias: {} };
  };
  return {
    sesion: async () => ({ usuario: "visitante", nickname: datos.nickname, visitante: true }),
    perfil: async () => ({ ...datos }),
    guardarPerfil: async (cambios) => {
      if (cambios.carrera && cambios.carrera !== datos.carrera) {
        aprobadas = []; horarios.clear();
      }
      Object.assign(datos, cambios);
      return { ...datos };
    },
    aprobadas: async () => progresar(aprobadas),
    guardarAprobadas: async (materias) => progresar(materias),
    agregarAprobadas: async (carrera, materias) => {
      if (carrera !== datos.carrera) throw new Error("Revisa tu carrera.");
      const antes = aprobadas.length;
      progresar([...aprobadas, ...materias]);
      return { agregadas: aprobadas.length - antes };
    },
    elegibilidad: () => simular("eligibility"),
    proyectarPlan: (parametros) => simular("projection", { parametros }),
    generar: (solicitud, signal) => simular("generate", { solicitud }, signal),
    validar,
    planes: async () => ({ disponible: false, planes: [] }),
    adminEstado: async () => ({ admin: false }),
    preferencias: async () => preferencias,
    guardarPreferencias: async (p) => { preferencias = p; return p; },
    horarios: async () => [...horarios.values()].reverse(),
    guardarHorario: async (h) => {
      const detalle = await validar(h.periodo, h.nrcs);
      const simulacion = h.simulacion === true && detalle.problemas.length > 0 &&
        detalle.problemas.every((p) => p.tipo === "sin_cupo");
      if (!detalle.valido && !simulacion) throw new Error("Revisa los conflictos del horario.");
      const item = { ...h, simulacion, id: crypto.randomUUID(), creado: new Date().toISOString(), historico: false };
      horarios.set(item.id, item);
      return item;
    },
    horario: async (id) => {
      const h = horarios.get(id);
      if (!h) throw new Error("Este horario ya no está en la visita.");
      return { ...h, detalle: await validar(h.periodo, h.nrcs) };
    },
    borrarHorario: async (id) => horarios.delete(id),
  };
}
