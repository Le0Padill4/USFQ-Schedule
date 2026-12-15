# Importación de la oferta académica

> **Decisión definitiva (2026-12-13): no se vuelve a extraer la oferta.** La consulta descrita más abajo
> («Fuente», «Paso 1») es **histórica**: así se obtuvo el catálogo real 202620 que sigue publicado. No se debe
> repetir, ni automatizada ni a mano. Los NRC, docentes, horarios y lugares reales importados se conservan.

## Nuevos períodos: solo desde una fuente autorizada

Un período nuevo entra solo si llega un archivo de una fuente autorizada, por ejemplo una exportación oficial
entregada por la universidad o por el profesor del curso con autorización expresa. Nunca se obtiene consultando
el catálogo institucional.

1. **Normalizar** el archivo recibido al formato del importador (`scripts/oferta/normalizar_oferta.py`) en
   `data/privado/`, que está fuera del repositorio.
2. **Validar en seco** en el panel de administración (`#/admin` → «Validar una importación», o
   `POST /api/v1/admin/imports/validate`). No escribe nada: informa NRC, carreras, materias y el primer error,
   sin repetir los datos. También se puede usar `usfq-catalog-validator --catalogo-autorizado`.
3. **Importar** con `python -m persistence.import_cli`. Lo hace I2 con la URL de la base, según
   `docs/despliegue.md`. La importación es atómica: valida, guarda el snapshot y lo publica en una sola
   transacción, y retira el anterior.
4. **Volver atrás si hace falta:** desde el panel («Publicar» en un snapshot anterior) o con
   `usfq_publicar_snapshot`. Queda auditado y se rechaza (`CARRERA_EN_USO`) si dejaría sin malla a una carrera
   con estudiantes.
5. Cambiar `USFQ_ACADEMIC_TERM` en Vercel al nuevo período y verificar `/ready`.

Si el archivo trae errores, la app sigue sirviendo el período publicado: un error de la fuente nunca bloquea
el producto. **Hoy solo existe el período 202620**, así que la interfaz no muestra un selector de período: no
hay otro período real que elegir y no se inventa ninguno.


## Fuente

Catálogo de cursos USFQ (`https://catalogodecursos.usfq.edu.ec/dashboard/home`).

- Requiere iniciar sesión con la cuenta institucional del propio estudiante. La aplicación no pide ni guarda credenciales, cookies ni tokens: el estudiante inicia sesión en su navegador.
- La consulta es la misma que hace la página al buscar por área: `POST /Cursos?periodo=<periodo>` con el filtro `area`. Se hace con la acción `getCursos` de la propia página.
- Se espera **2 s** entre consultas.

## Paso 1: exportar en el navegador

Con la sesión abierta en la pestaña del catálogo, ejecuta en la consola el siguiente fragmento, que no guarda credenciales. Deja en `window.__export` los registros ya limpios: solo campos académicos y el **nombre** visible de los docentes. El correo y el ID Banner que devuelve el catálogo se descartan antes de guardar nada.

```js
const st = document.querySelector('#app').__vue_app__.config.globalProperties.$store;
const base = {search:'',colegio:'',area:'',campus:'',sesion:'',mallas:'',cursos_ingles:false,cursos_wi:false,
  cursos_con_cupo:false,filtro_lunes:false,filtro_martes:false,filtro_miercoles:false,filtro_jueves:false,
  filtro_viernes:false,filtro_sabado:false,filtro_domingo:false,semana:[]};
const areas = ['ADM','ARL','CMP','DEP','DIT','ECN','ESL','ESP','FIS','GST','ICV','IEE','IIN','ING','MAC','MAT','PAS','PRC','REL'];
const limpiar = (d) => ({periodo: d.periodo, nrc: d.nrc, code_numb: d.code_numb, nombre_curso: d.nombre_curso,
  tipo: d.tipo_curso?.tipocurso_desc ?? '', seq_num: d.seq_num, creditos: d.creditos,
  maximo_registrados: d.maximo_registrados, numero_registrados: d.numero_registrados, liga: d.liga,
  restricciones: d.restricciones,
  profesores: String(d.string_profesores || '').split(/<br\s*\/?>/i).map(s => s.replace(/<[^>]*>/g,'').trim()).filter(Boolean),
  reuniones: (d.info_reuniones || []).map(r => ({lunes:r.lunes, martes:r.martes, miercoles:r.miercoles,
    jueves:r.jueves, viernes:r.viernes, sabado:r.sabado, domingo:r.domingo, hora_inicio:r.hora_inicio,
    hora_fin:r.hora_fin, edificio:r.edificio, aula:r.aula}))});
window.__export = {periodo:'202620', inicio:new Date().toISOString(), areas:[], registros:{}};
for (const a of areas) {
  const data = await st.dispatch('getCursos', {periodo:'202620', body:{...base, area:a}});
  for (const d of data) if (d.periodo === '202620') window.__export.registros[d.nrc] = limpiar(d);
  window.__export.areas.push(a + ':' + data.length);
  await new Promise(r => setTimeout(r, 2000));
}
window.__export.fin = new Date().toISOString();
copy(JSON.stringify(window.__export));   // copia al portapapeles; pégalo en exportacion.json
```

Para la consulta del 3 de diciembre se leyeron las 19 áreas desde la interfaz autenticada. Los nombres se tomaron de la columna visible de docentes, y los campos estructurados de la misma respuesta de cursos que usa el importador. La captura autorizada incluye campus, sesión, modalidad visible, rangos de fechas por reunión y los campos publicados `cupos_abiertos`, `cupos_abiertos_usados`, `cupos_reservados` y `cupos_reservados_usados`. Los nombres son el único campo docente de la exportación privada.

## Paso 2: normalizar

```bash
python scripts/oferta/normalizar_oferta.py exportacion.json \
  --mallas public/data/mallas.json --salida public/data/oferta.json \
  --periodo-nombre "Segundo Semestre 2026/2027"
```

El normalizador:
- se queda con las materias de 1CMP y 1MAC y con las optativas de gestión de proyectos;
- trata las versiones en inglés (sufijo `E`) como la materia de la malla;
- convierte horarios y docentes;
- guarda la vinculación como texto original (`liga`) y como lista de códigos (`vinculos`);
- separa las restricciones en bloques `X_incluidos` / `X_excluidos`;
- **rechaza** la exportación si algún docente trae `@`, es decir, un correo.

Para la importación funcional utiliza `--docentes reales --alcance areas` y un destino privado fuera de Git. El alcance `areas` conserva todos los NRC del período en las áreas consultadas; `mallas` produce la proyección histórica. Los bloques con día y hora se proyectan al horario semanal para detectar cruces. `bloques_publicados` conserva las fechas, lugares y todos los bloques de la fuente, incluso cuando en el calendario semanal dos bloques comparten el mismo intervalo.

Escribe una sección por línea para que los diffs sean legibles. **No subas `exportacion.json` al repositorio.**

## Campos de `oferta.json`

| Campo | Significado |
|---|---|
| `nrc`, `codigo`, `codigo_catalogo` | NRC y código de la malla. `codigo_catalogo` solo aparece cuando el catálogo usa la versión en inglés. |
| `tipo` | Componente o tipo publicado: Teoría, Ejercicios, Laboratorio, Práctica, Servicios, Formación Integral… |
| `paralelo`, `creditos` | Paralelo y créditos de la sección (los ejercicios y laboratorios traen 0). |
| `cupos`, `inscritos` | Capacidad máxima de registro e inscritos al momento de la consulta. |
| `lugar`, `horarios` | Aula de la primera reunión y bloques `{dias, inicio, fin}` (`L M X J V S D`). |
| `docentes`, `docente` | En el repositorio, seudónimos «Docente Sintético NNN» (vacía si no hay docente asignado) y la misma lista unida con ` / `. Los nombres reales solo existen en importaciones privadas: ver `docs/privacidad_docentes.md`. |
| `liga`, `vinculos` | Texto «Agrupado con» original y sus códigos (ver `docs/vinculos_componentes.md`). |
| `restricciones` | `campus_incluidos`, `carreras_incluidos`, `clases_incluidos`/`clases_excluidos`, `colegios_incluidos`… con los valores originales. |

## Evidencia de la última importación

- **Fecha:** 2026-12-01, de 19:10 a 19:11 UTC, período 202620.
- **Consultas:** 19 áreas, 1164 NRC en total; quedaron 631 de las mallas.
- **Reproducibilidad:** al normalizar la exportación nueva con este script, los 631 NRC coinciden en código, tipo, paralelo, créditos, horarios, lugar, nombre y docente con la importación anterior. Solo cambiaron `inscritos` (87 NRC) y `cupos` (1 NRC), que reflejan el registro en curso.
- **Docentes:** 554 NRC con un docente, 3 con dos y 74 sin docente asignado.
