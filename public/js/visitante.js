// Copia mínima para un horario. Nunca arrastra la revisión ni la identidad del perfil.
export function contextoDoble({segunda_carrera, aprobadas_segunda = []} = {}) {
  return segunda_carrera ? {segunda_carrera, aprobadas_segunda: [...aprobadas_segunda]} : {};
}

// Toda la visita vive en esta pestaña. Solo se envían parámetros mínimos al motor HTTP.
export function nuevaVisita(pedir) {
  const datos = { carrera: null, nivel: null, ingles_exonerado: 0, exoneracion_posgrado: false,
    nickname: "Visitante", onboarding_completo: false };
  let aprobadas = [], preferencias = {};
  let segunda = null, revision = 0, principal = null;
  const historial = new Map();
  const pareja = codigo => JSON.stringify([datos.carrera, codigo]);
  const segundaCarrera = () => ({carrera:datos.carrera, segunda_carrera:segunda, revision,
    aprobadas_segunda: segunda ? [...historial.get(pareja(segunda))] : []});
  const horarios = new Map(), semestres = new Map();
  const semestre = (t) => structuredClone(semestres.get(t) ?? {revision:0, eventos:[], asistencias:[], metas:[]});
  const simular = (operacion, extra = {}, signal) => {
    const { carrera, nivel, ingles_exonerado, exoneracion_posgrado } = datos;
    return pedir("POST", "/api/v1/visitor/" + operacion,
      { perfil: { carrera, nivel, ingles_exonerado, exoneracion_posgrado, aprobadas }, ...extra }, { signal });
  };
  const validar = (periodo, nrcs, contexto) =>
    simular("validate", { seleccion: { periodo, nrcs, ...contextoDoble(contexto) } });
  const progresar = (materias) => {
    aprobadas = [...new Set(materias)];
    return { aprobadas: [...aprobadas], equivalencias: {} };
  };
  return {
    // Una copia sin credenciales, identificadores, puntajes ni campos del formulario de registro.
    copia() {
      const { carrera, nivel, ingles_exonerado, exoneracion_posgrado } = datos;
      return {
        perfil: { carrera, nivel, ingles_exonerado, exoneracion_posgrado, onboarding_completo: true },
        ...(segunda ? {perfil_doble:{carrera, ...contextoDoble(segundaCarrera())}} : {}),
        aprobadas: [...aprobadas], preferencias: structuredClone(preferencias),
        ...(semestres.size ? {semestres:structuredClone(Object.fromEntries(semestres))} : {}),
        ...(principal ? {indicePrincipal:[...horarios.keys()].indexOf(principal)} : {}),
        horarios: [...horarios.values()].map(({ nombre, origen, periodo, nrcs, simulacion, ...otros }) =>
          ({ nombre: nombre.trim(), origen, periodo, nrcs: [...nrcs], ...contextoDoble(otros), ...(simulacion ? { simulacion: true } : {}) })),
      };
    },
    sesion: async () => ({ usuario: "visitante", nickname: datos.nickname, visitante: true }),
    perfil: async () => ({ ...datos }),
    guardarPerfil: async (cambios) => {
      if (cambios.carrera && cambios.carrera !== datos.carrera) {
        aprobadas = []; horarios.clear(); principal = null;
        if (datos.carrera) revision++;
        segunda = null;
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
    segundaCarrera: async () => segundaCarrera(),
    guardarSegunda: async (cambio) => {
      const vigente = () => {
        if (!datos.carrera || cambio.carrera !== datos.carrera || cambio.revision !== revision) {
          throw new Error("El perfil cambió. Vuelve a abrirlo antes de guardar.");
        }
      };
      vigente();
      const id = cambio.segunda_carrera;
      if (id !== null) {
        if (!id || id === datos.carrera) throw new Error("Elige otra segunda carrera.");
        const codigos = cambio.aprobadas_segunda ?? historial.get(pareja(id)) ?? [];
        const estado = await simular("eligibility", {segunda_carrera:id, aprobadas_segunda:[...codigos]});
        vigente();
        if (estado.carrera !== datos.carrera || estado.segunda_carrera !== id) {
          throw new Error("No se pudo confirmar la combinación.");
        }
        historial.set(pareja(id), [...estado.aprobadas_segunda]);
      }
      segunda = id;
      revision++;
      return segundaCarrera();
    },
    elegibilidad: () => simular("eligibility"),
    elegibilidadDoble: (_periodo, segunda_carrera, aprobadas_segunda = []) =>
      simular("eligibility", {segunda_carrera, aprobadas_segunda}),
    proyectarPlan: (parametros) => simular("projection", { parametros }),
    generar: (solicitud, signal) => simular("generate", { solicitud }, signal),
    validar,
    planes: async () => ({ disponible: false, planes: [] }),
    adminEstado: async () => ({ admin: false }),
    preferencias: async () => preferencias,
    guardarPreferencias: async (p) => {
      const { creditos_min: min = 12, creditos_max: max = 16, k = 5 } = p;
      if (!Number.isInteger(min) || !Number.isInteger(max) || min < 12 || max > 16 || min > max) {
        throw new Error("Revisa el rango de créditos. Elige entre 12 y 16, con el mínimo menor o igual al máximo.");
      }
      if (!Number.isInteger(k) || k < 1 || k > 20) throw new Error("Elige entre 1 y 20 horarios.");
      for (const lista of [p.profesores_preferidos ?? [], p.profesores_evitar ?? []]) {
        if (lista.length > 50 || lista.some((nombre) => [...nombre].length > 120)) {
          throw new Error("Usa hasta 50 docentes por lista y 120 caracteres por nombre.");
        }
      }
      preferencias = structuredClone(p);
      return p;
    },
    semestre: async (t) => semestre(t),
    guardarSemestre: async (t, datos) => {
      if (datos.revision !== semestre(t).revision) throw Object.assign(new Error("Revisa el semestre."), {estado:409});
      semestres.set(t, structuredClone({...datos, revision:datos.revision + 1}));
      return semestre(t);
    },
    horarioPrincipal: async () => ({id: principal}),
    fijarHorarioPrincipal: async id => {
      if (id !== null && !horarios.has(id)) throw new Error("Este horario ya no está en la visita.");
      principal = id;
      return {id};
    },
    horarios: async () => [...horarios.values()].reverse(),
    guardarHorario: async (h) => {
      const detalle = await validar(h.periodo, h.nrcs, h);
      const simulacion = h.simulacion === true && detalle.problemas.length > 0 &&
        detalle.problemas.every((p) => p.tipo === "sin_cupo");
      if (!detalle.valido && !simulacion) throw new Error("Revisa los conflictos del horario.");
      const item = { ...h, ...(h.segunda_carrera ? {carrera:datos.carrera, ...contextoDoble(h)} : {}),
        simulacion, id: crypto.randomUUID(), creado: new Date().toISOString(), historico: false };
      horarios.set(item.id, item);
      return item;
    },
    horario: async (id) => {
      const h = horarios.get(id);
      if (!h) throw new Error("Este horario ya no está en la visita.");
      return { ...h, detalle: await validar(h.periodo, h.nrcs, h) };
    },
    borrarHorario: async (id) => {
      if (principal === id) principal = null;
      return horarios.delete(id);
    },
  };
}

// Los horarios guardados pueden tener el mismo nombre e incluso los mismos NRC.
// Consumir una coincidencia por entrada mantiene la multiplicidad al reintentar.
export function horariosPendientes(origen, guardados, admitirCupo = true) {
  return emparejar(origen, guardados, admitirCupo).faltan;
}

function emparejar(origen, guardados, admitirCupo = true) {
  const firma = (h, simulacion) => JSON.stringify([
    h.periodo, h.nombre, h.origen, [...h.nrcs].map(String).sort(), simulacion,
    h.segunda_carrera || null, [...(h.aprobadas_segunda || [])].sort(),
  ]);
  const disponibles = guardados.map(h => firma(h, Boolean(h.simulacion)));
  const destinos = new Map();
  const consumir = (h, simulacion) => {
    const indice = disponibles.indexOf(firma(h, simulacion));
    if (indice < 0) return false;
    disponibles[indice] = null;
    destinos.set(h, guardados[indice]);
    return true;
  };
  // Primero se reservan todas las coincidencias exactas. Si la oferta cambió,
  // la API puede guardar una simulación como horario normal al recuperar cupo.
  const pendientes = origen.filter(h => !consumir(h, Boolean(h.simulacion)));
  const faltan = admitirCupo ? pendientes.filter(h => !h.simulacion || !consumir(h, false)) : pendientes;
  return {faltan, destinos};
}

function contiene(real, esperado) {
  if (esperado === null || typeof esperado !== "object") return real === esperado;
  if (!real || typeof real !== "object") return false;
  if (Array.isArray(esperado) && (!Array.isArray(real) || real.length !== esperado.length)) return false;
  return Object.entries(esperado).every(([k, v]) => contiene(real[k], v));
}

// Solo opera con el canal autenticado de la cuenta recién creada. La API vuelve a
// validar las reglas antes de aceptar cada horario. Nunca se acredita el puntaje temporal.
export async function copiarVisita(estado, enviar, omitir = false) {
  const { perfil, aprobadas, preferencias, horarios } = estado.datos;
  const leer = (recurso) => enviar("GET", recurso);
  if (!estado.perfilListo) {
    await enviar("PATCH", "profile", perfil);
    estado.perfilListo = true;
  }
  if (!contiene(await leer("profile"), perfil)) throw new Error("Revisa el perfil de la cuenta nueva.");
  if (aprobadas.length && !estado.progresoListo) {
    await enviar("PATCH", "passed-courses", { carrera: perfil.carrera, aprobadas });
    estado.progresoListo = true;
  }
  const progreso = await leer("passed-courses");
  if (aprobadas.some((c) => !progreso.aprobadas.includes(c))) throw new Error("Faltan materias por confirmar.");
  if (estado.datos.perfil_doble) {
    const par = estado.datos.perfil_doble;
    const actual = await leer("second-career");
    // No sobrescribir una edición posterior si la respuesta del primer PUT se perdió.
    if (!actual.revision && actual.carrera === par.carrera && !actual.segunda_carrera) {
      await enviar("PUT", "second-career", {...par, revision:actual.revision});
    }
    if (!contiene(await leer("second-career"), par)) {
      throw new Error("La segunda carrera cambió. Comprueba el progreso de la cuenta antes de continuar.");
    }
  }
  if (Object.keys(preferencias).length) {
    if (!estado.preferenciasListas) {
      await enviar("PUT", "preferences", preferencias);
      estado.preferenciasListas = true;
    }
    if (!contiene(await leer("preferences"), preferencias)) throw new Error("Revisa las preferencias de la cuenta nueva.");
  }
  for (const [t, documento] of Object.entries(estado.datos.semestres ?? {})) {
    const recurso = "semesters/" + encodeURIComponent(t);
    const {eventos, asistencias, metas} = documento;
    const agenda = {eventos, asistencias, metas};
    if (!(await leer(recurso)).revision) await enviar("PUT", recurso, {...agenda, revision:0});
    if (!contiene(await leer(recurso), agenda)) throw new Error("La agenda de la cuenta cambió. Conserva tu respaldo.");
  }
  if (horarios.length) {
    const faltantes = async () => horariosPendientes(horarios, await leer("schedules"));
    const pendientes = await faltantes();
    if (!omitir) {
      estado.incompatibles = [];
      for (const h of pendientes) {
        try { await enviar("POST", "schedules", h); }
        catch (e) {
          if (e.estado !== 422 && e.codigo !== "INVALID_SCHEDULE") throw e;
          estado.incompatibles.push(h);
        }
      }
    }
    const {faltan:restantes, destinos} = emparejar(horarios, await leer("schedules"));
    if (horariosPendientes(restantes, estado.incompatibles, false).length) {
      throw new Error("Faltan horarios por confirmar. Vuelve a intentarlo.");
    }
    if (restantes.length && !omitir) throw new Error("Revisa los horarios que el catálogo actual no permite guardar.");
    // Sólo se usa el UUID devuelto por la cuenta, nunca el temporal de la visita.
    const elegido = destinos.get(horarios[estado.datos.indicePrincipal]);
    if (elegido?.id) {
      await enviar("PUT", "primary-schedule", {id:elegido.id});
      if ((await leer("primary-schedule"))?.id !== elegido.id) {
        throw new Error("No se pudo verificar tu horario principal.");
      }
    }
    return horarios.length - restantes.length;
  }
  return 0;
}
