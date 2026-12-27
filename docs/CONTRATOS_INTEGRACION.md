# Contratos de integración

> **Estado en v1.0 (3 de diciembre de 2026).** Los contratos vigentes del producto integrado son:
> - [`api.md`](api.md): rutas REST de FastAPI, con cuerpos, límites y errores;
> - [`contratos_paa.md`](contratos_paa.md): contrato web/API acordado entre I1 e I2 en PAA;
> - [`contratos_asistente.md`](contratos_asistente.md): Gastón, incluido el campo `conversacion`;
> - [`mcp.md`](mcp.md): las 12 herramientas MCP y sus esquemas;
> - [`u2_importacion.md`](u2_importacion.md): formato y validaciones del importador, y los modos `synthetic` y `authorized`.
>
> El motor de dominio (`domain/`) conserva las firmas acordadas en Estructuras de Datos que se describen abajo; PAA no las modificó. El resto de este documento es la propuesta v0.3 de Estructuras de Datos y se conserva como historial.

## Horario principal y navegación móvil

`GET /api/v1/me/primary-schedule` devuelve `{"id": null}` o el UUID de un horario propio.
`PUT` recibe la misma forma, requiere sesión y CSRF y rechaza con 404 un UUID inexistente
o ajeno. Quitar la elección se expresa con un valor nulo. Al borrar el horario se retira
también su selección. La preferencia privada `horario_principal` se incluye en la exportación.
La API de preferencias del motor conserva su contrato y no modifica esta selección.
En visita se mantiene en memoria. Los borradores y las posiciones solo viven en la pestaña.
La salida de sesión los descarta.

## Segunda carrera del perfil

`GET /api/v1/me/second-career` y `PUT /api/v1/me/second-career` usan la sesión actual. Devuelven
`{carrera, segunda_carrera, aprobadas_segunda, revision}`. PUT exige CSRF, la principal esperada,
el código de la segunda o null y la última revisión. Sin la lista opcional de aprobadas de la segunda
se recupera el avance de esa pareja. Una edición obsoleta devuelve 409. Cambiar la principal desactiva
la segunda. El avance se conserva por pareja y no modifica los horarios guardados.

En la elegibilidad doble, `progreso_segunda` es el informe individual de la segunda malla con sus
créditos, materias y restricciones. Las aprobaciones directas comunes compatibles se reflejan desde
la principal. Se declaran aparte únicamente las materias concretas exclusivas de la segunda malla.

## Horario de doble carrera

El campo opcional `segunda_carrera` y la lista opcional `aprobadas_segunda` se admiten en generación, validación y guardado. Para conocer las materias de ambas mallas se usa `POST /api/v1/schedules/eligibility` con período y esos campos (en visita, `POST /api/v1/visitor/eligibility` con los campos al mismo nivel que `perfil`). Sin segunda carrera se mantiene el contrato normal.

El servicio calcula la elegibilidad de cada malla por separado. Se devuelve una lista única de `materias`, cada una con `carreras` (lista de códigos). Los códigos coincidentes se cuentan una vez. Las aprobadas adicionales solo pueden ser materias concretas exclusivas de la segunda malla. El servidor aplica las mismas comprobaciones al validar y guardar. El contexto se guarda con el horario privado. Nunca cambia la carrera ni las aprobadas del perfil, ni se publica en enlaces compartidos.

## Cambios del bloque 2: mallas multicarrera (propuesta, 2026-12-13)

Compatibles hacia atrás. Las firmas no cambian; solo se amplía el conjunto de carreras válidas.

| Interfaz | Antes (v1.0) | Ahora |
|---|---|---|
| Código de carrera (`career_id`, `CourseRule.careers`, `CourseData.careers`) | Solo `1CMP` o `1MAC` (constantes `CAREERS` / `SUPPORTED_CAREERS`) | Formato `^[0-9][A-Z0-9]{2,5}$` (`domain/carreras.py::es_codigo_carrera`). La **pertenencia** la decide el catálogo cargado: `CurriculumRules.careers` es la unión de las carreras de sus registros y `for_career` rechaza las ajenas con `CAREER_NOT_SUPPORTED` |
| `build_problem(request, eligible)` | Validaba contra `SUPPORTED_CAREERS` | `build_problem(request, eligible, careers=None)`: valida el formato y, si se pasa `careers`, la pertenencia. `SUPPORTED_CAREERS` queda como alias de `VERIFICADAS_V1` solo por compatibilidad |
| `SyntheticCatalog` | 1CMP/1MAC implícitas | `careers()` devuelve las carreras de sus entradas; `eligible_courses` valida contra ellas |
| `GET /api/v1/careers` | `id, titulo, modalidad, materias, semestres, version` | + `colegio`, `verificacion` (`verificada_manualmente` \| `extraida_automaticamente`), `reglas_desconocidas` |
| `GET /api/v1/careers/{id}/curriculum` | materias con `requisito` | + `colegio`, `fuente`, `consultado`, `verificacion`, `creditos_totales_publicados`, `guia_especializacion`, `avisos`; cada materia + `estado_requisito`, `notas_minimas`, `creditos_publicados`, `ajuste_regla` |
| `GET /api/v1/me/eligibility` | estados `aprobada/habilitada/bloqueada` | + estado `desconocida` (regla publicada no interpretable o no consultada: **nunca** se trata como «sin requisitos») con `motivo`; `notas_minimas` y `ajuste_regla` cuando existen |
| `PATCH /api/v1/me/profile` (cambio de carrera, modo authorized) | Borraba las aprobadas ajenas a la nueva malla | Las **conserva**; `ignoradas` lista las que no aplican y `GET /me/passed-courses` las devuelve en `historial`. No se infieren equivalencias. Volver a la carrera anterior las recupera |
| `GET /offerings/{term}/{nrc}/components` sin sesión | `career` opcional, por defecto `1CMP` | `career` obligatorio sin sesión (`422 UNKNOWN_CAREER`); con sesión se usa la del perfil |
| Restricciones «carreras incluidas/excluidas» | Nombres Banner fijos de 1CMP/1MAC | `nombre_banner` de la malla. Solo excluye si el nombre está confirmado (aparece en alguna restricción del período o es v1.0); si no, la restricción queda en `sin_verificar` |
| Importador | Exigía 1CMP y 1MAC en modo authorized | Exige que **ninguna carrera en uso** por un perfil desaparezca (`CARRERA_EN_USO`); `--reutilizar-oferta-publicada` republica solo las mallas |

## Cambios del bloque 3: generador personalizado (propuesta, 2026-12-13)

Compatibles hacia atrás: todos los campos nuevos son opcionales y, si no se envían, el generador se comporta igual que en v1.0 (mismos nodos y mismos horarios; ver [`benchmarks_generador_b3.md`](benchmarks_generador_b3.md)).

| Interfaz | Antes | Ahora |
|---|---|---|
| `Preferences` (dominio) | Pesos de día libre, días, huecos, rangos y prioridad | + `preferred_nrcs`, `avoided_nrcs` (`frozenset[str]`), `w_teacher`, `w_avoided_teacher` (enteros, 50 por defecto). Los términos `preferred_teacher` y `avoided_teacher` **solo** aparecen en la explicación si el conjunto no está vacío. B&B incluye su cota (`teacher_suf`) y la referencia los calcula igual; probado contra fuerza bruta |
| `POST /schedules/generate`, cuerpo | — | + `hora_entrada`, `hora_salida` (`HH:MM`), `modo_horario` (`obligatorio` \| `preferencia`), `modo_profesores` (`{preferidos, evitar}`, cada uno `obligatorio` \| `preferencia`; por defecto `obligatorio`, como en v1.0), `diversidad` (bool), `tiempo_maximo_ms` (500–10000, 8000 por defecto) |
| `POST /schedules/generate`, respuesta | `estado`, `estado_descripcion`, `horarios`… | + `motivo_parcial` (`nodos` \| `tiempo` \| `null`), `duracion_ms`, `modos`, `ventana`, `diversidad` (`null` o `{candidatos, umbral, descripcion}`), `sugerencias` y `sugerencias_completas`. Cada horario + `resumen` (`dias`, `dias_libres`, `primera_hora`, `ultima_hora`, `huecos_minutos`, `minutos_de_clase`), `profesores_evitados` y, con diversidad, `posicion_por_puntaje` |
| Sugerencias de infactibilidad | Texto fijo en la interfaz | Lista de `{id, descripcion, cambios, vista_previa}`. Cada una cambia **una** condición y se comprobó que así hay horarios. **Nunca se aplican solas**: el cliente vuelve a pedir con `cambios` solo cuando el usuario elige una |
| `POST /schedules/validate` y detalle de horarios guardados | `problemas`, `secciones`, `creditos` | + `resumen` y `alternativas`: por materia con cruce, sin cupo, restricción o vínculos incorrectos, hasta 3 combinaciones de la misma materia (con cupo, vinculadas, sin restricción) que no se cruzan con el resto. Solo se proponen |

## Cambios del bloque 4: Gastón multicarrera (propuesta, 2026-12-13)

Compatibles hacia atrás. El detalle está en [`contratos_asistente.md`](contratos_asistente.md#cambios-del-bloque-4-2026-12-13).

| Interfaz | Antes | Ahora |
|---|---|---|
| `Respuesta.intencion` | Intenciones de v1.0 | + `carreras` e `info_carrera` |
| `Respuesta.datos` en `prerrequisitos` sin sesión | Requisito de una malla | + `por_carrera: {carrera: requisito legible}` cuando el requisito cambia entre carreras |
| `Conversacion` | `ultima_materia`, `ultima_intencion`, `ultimo_profesor`, `ultimo_horario`, `variantes` | + `ultima_carrera`, validada en el servidor con `^[0-9][A-Z][A-Z0-9]{1,4}$`. Solo es una referencia y nunca reemplaza a la carrera de la sesión |
| `generar` desde Gastón | Días bloqueados y preferencias | + hora de entrada y salida, modo, diversidad y secciones sin cupo (`planificador.leer`). Las sugerencias del B3 se convierten en acciones `preguntar` (`planificador.escribir`); ninguna se aplica sin clic |
| `POST /assistant/messages` | `extra='forbid'` | Sin cambios. Se añadió una prueba de que un `contexto` forjado en el cuerpo da 422 |

## Bloque 5: interfaz (2026-12-13)

**Sin cambios de contrato.** «Oferta y docentes» usa endpoints existentes:
- `GET /offerings?term=`, sin `career`, para toda la oferta;
- `GET /instructors?term=&q=` para buscar docentes.

El `.ics` se genera en el navegador a partir del detalle del horario guardado; no hay endpoint nuevo.

## Propuesta coordinada v0.3 (Estructuras de Datos, histórico)

**Estado: propuesta coordinada para I1/I2/I3.** Las reglas #27, el adaptador
#17 y la corrección de período #28, incorporada mediante #19, están en main.
La propuesta del motor #26 y su aceptación colectiva siguen pendientes de
revisión; la presencia de componentes en main no demuestra el motor completo.
Las firmas se contrastaron con el código de scheduling de #18/#19.

## Responsabilidades y contexto

- I1 entrega elegibilidad desde reglas explícitas de una versión curricular.
- I2 aporta registros de materia, pertenencia verificada, créditos y ofertas
  con procedencia; administra los índices. No se deduce carrera por prefijo.
- I3 consume EligibleCourse ya preparados, genera y puntúa sin acceder a BD,
  red ni frontend. El generador no importa mallas ni decide prerrequisitos.
- El llamador conserva período, carrera y versión curricular coherentes en
  toda la consulta. La versión no es un campo de ScheduleRequest ni de CourseData.

Solo se admiten 1CMP y 1MAC (v0.3; ampliado en el bloque 2, ver arriba). Una materia puede pertenecer a ambas, incluidos
Colegio General, inglés, laboratorios, ejercicios, optativas y electivas cuando
su pertenencia esté verificada. Los fixtures SYN son sintéticos y no acreditan
reglas institucionales.

## Mallas y reglas: respuesta de I1

La pertenencia no se modela como un único Course.career_id autoritativo.
CurriculumEntry(career_id, course_code, kind) conserva la asociación explícita
en los fixtures de I3. Para el consumo del adaptador, la propuesta I2 #26 usa
CourseData(credits, careers), donde careers es un frozenset no vacío de las
carreras admitidas. El importador de I2 acuerda procedencia y versión antes de
usar datos reales; aquí no se crea un scraper ni una migración.

Las reglas I1 integradas en #27 definen:

- CourseRule(code, careers, groups=(), known=False, corequisites=()).
- CurriculumRules(version, records), con registros inmutables.
- rules.for_career(career_id).eligible_courses(passed_codes), vista que cumple
  el protocolo del adaptador grafo–AVL #17.

groups es una tupla de grupos OR; todos los grupos son obligatorios:
para cada grupo debe existir al menos una alternativa aprobada. Un grupo
unitario expresa un prerrequisito AND. Grupos vacíos solo significan
ausencia conocida de prerrequisitos cuando known=True fue declarado.
known=False bloquea la materia, incluso cuando no hay aristas.

Se reutiliza el grafo propio para las aristas potenciales de todas las
alternativas. Su unión debe ser acíclica: esta política conservadora rechaza
también ciclos que otra alternativa pudiera evitar. Las dependencias
potenciales no se presentan como cursos todos obligatorios. La API AND original
de CourseGraph se conserva; no deben aplanarse grupos OR a aristas AND.

Los correquisitos se conservan explícitamente pero permanecen fuera del alcance
inmediato: estado UNSUPPORTED_COREQUISITE, materia bloqueada. La matrícula
simultánea debe acordarse con I3 y verificarse con reglas institucionales.
No se interpreta un correquisito desconocido como una materia disponible.

## Índices y preparación de elegibles

CourseIndex usa código exacto. eligible_course_records devuelve pares
(código, registro), en el orden de elegibilidad; un registro habilitado ausente
produce KeyError. Los errores del progreso se propagan desde el grafo. Los
registros se devuelven como referencias, no copias; la consulta no escribe ni
garantiza sincronización global. La API original CourseGraph usa AND. El
adaptador no implementa OR: puede consumir una vista por carrera de I1 que
evalúa las reglas AND/OR antes de entregar códigos.

NRCIndex usa (term, nrc) como cadenas exactas y conserva ceros iniciales.
Un mismo NRC puede aparecer en distintos períodos. La clave del índice debe
coincidir con el term/nrc de la Offering almacenada.

La propuesta #26 expone prepare_scheduling y generate_integrated con
graph/view, course_index, passed_codes, offerings y request. La vista de I1
debe corresponder a request.career_id y a la versión seleccionada por la
aplicación. CourseData declara créditos y pertenencia; EligibleCourse contiene
course_code, credits y sus ofertas del período consultado.

La preparación reconstruye el índice NRC de la instantánea suministrada y
verifica reuniones conocidas. Este costo cuenta en el análisis del motor.
No promete transacciones concurrentes entre grafo, índice y persistencia.

## Reuniones y ofertas

Meeting(day, start_minute, end_minute): enteros estrictos, día 0=lunes a
6=domingo y 0 <= inicio < fin <= 1440. Los intervalos son semiabiertos
[inicio, fin); las clases consecutivas no se cruzan.

Offering(term, nrc, course_code, section, instructor_label, meetings, source,
retrieved_at) conserva identidad exacta y reuniones no vacías. Una reunión
desconocida no equivale a disponibilidad. La preparación I2 exige objetos
Meeting y rechaza reuniones solapadas dentro de una misma oferta.
Los cursos de modalidades sin reunión conocida requieren otro contrato;
no se convierten en una oferta vacía para que parezcan combinables.

## Solicitud Python real de I3

ScheduleRequest contiene:

| Campo | Tipo / valor por defecto |
| --- | --- |
| term | str exacto del período |
| career_id | str: código de carrera del catálogo (v0.3: 1CMP o 1MAC) |
| required_courses | tuple[str, ...] = () |
| optional_courses | tuple[tuple[str, int], ...] = (); prioridad entera >= 1 |
| pinned | tuple[tuple[str, str], ...] = (); (materia, NRC) |
| constraints | instancia de Constraints mediante default_factory |
| preferences | instancia de Preferences mediante default_factory |
| max_results | int >= 1; por defecto 10 |

passed_codes **no es un campo de ScheduleRequest**. Lo recibe la capa de
aplicación para calcular elegibilidad antes de llamar al generador.
pinned es una tupla de pares, no un dict. No se repite materia requerida,
opcional ni fijada, ni se solicita una materia a la vez requerida y opcional.

Constraints: max_credits=None, min_credits=0, blocked_days=frozenset(),
blocked_ranges=(). Los rangos bloqueados son objetos Meeting. Cuando se fija
max_credits debe ser entero >= 1; min_credits es entero >= 0 y no lo excede.

Preferences: free_day=None, minimize_days=False, **minimize_gaps=False**,
preferred_ranges=(), avoided_ranges=(), con objetos Meeting en sus rangos.
Los pesos son campos enteros, no un dict llamado weights:
w_free_day=100, w_days=10, w_gaps=1, w_preferred=2, w_avoided=3,
w_priority=10. El código permite pesos enteros de ambos signos; no se documenta
una restricción adicional que el dominio no aplica.

## Generación, resultados y período

La función implementada es generate_schedules(request, eligible,
generator="backtracking", selector="heap"), no una clase ScheduleGenerator.
Los candidatos y selectores disponibles dependen de la revisión I3 integrada.
best_schedules(..., method="branch_and_bound") corresponde a la ampliación #21.

ScheduleResult(nrcs, score, explanations) usa tupla de NRC ordenados y
ScoreTerm(name, raw_value, weight, points), con points = raw_value * weight.
score es la suma entera de puntos. El orden total es (-score, nrcs), idéntico
para candidatos de una misma operación. Una solicitud sin cursos o sin horario
factible devuelve []; no se incluye el horario vacío.

**Política de período incorporada por #28 en #19:** request.term debe
ser string no vacío y sin espacios externos. Se filtra off.term == request.term
antes de detectar duplicados NRC del período, validar pinned, generar y puntuar.
Un NRC repetido entre períodos distintos es válido; un duplicado del período
consultado produce DUPLICATE_NRC. Un pin que solo existe en otro período
produce UNKNOWN_NRC. Una materia requerida sin ofertas del período no produce
horario. El catálogo del llamador no se modifica.
La implementación y referencia de generación de #19 filtran por período;
las pruebas del motor completo deben continuar comprobando esta frontera.

## Capa de servicios (propuesta U1, post-entrega)

`services/` es el único punto de entrada para la API, el MCP y la web. No
reimplementa reglas: llama a `CurriculumRules.report` (I1), `CourseIndex`,
`NRCIndex`, `prepare_scheduling` y `conflicts` (I2), y a `build_problem`,
`best_schedules_bnb`, `generate_backtracking` y `top_k_heap` (I3). Las
respuestas son diccionarios JSON; detalle en `docs/servicios.md`.

Decisiones que tocan los contratos de arriba y que deben revisar sus dueños:

- **Expresiones de la malla pública.** Se convierten a grupos Y de alternativas O
  por distribución; una prueba compara el resultado con la expresión original.
  `ESLEXO>=n` y `GREXO>=1` se registran como códigos de condición. Las
  alternativas de otras carreras (p. ej. `MAT 1301`) entran como cursos con
  `known=False`, sin inventar sus reglas.
- **Componentes.** Teoría, Ejercicios y Laboratorio de una misma materia forman
  una sola `Offering` compuesta con NRC `"4090+4097"`. La oferta pública no
  indica qué paralelos van juntos, así que se permite cualquier combinación sin
  cruce (*superado*: ahora se usa «Agrupado con», ver `docs/vinculos_componentes.md`).
  Los paralelos con el mismo horario se agrupan y se usa el de más cupo;
  los demás se devuelven como `equivalentes`.
- **Créditos.** El horario debe sumar entre 12 y 16 créditos. Es una política
  de USFQ Schedule, no una norma verificada de la USFQ. `EligibleCourse` exige
  `credits >= 1`; las materias de 0 créditos (niveles de inglés `ESL 000x`) se
  generan con créditos escalados, sin tocar el dominio. Ver
  `docs/generador_cero_creditos.md`.
- **Presupuesto de búsqueda.** El branch and bound no poda empates, que son la
  regla para el desempate determinista por NRC. Con la oferta real hay muchos
  empates, y una búsqueda amplia se vuelve lenta. Medido en el entorno de
  desarrollo:
  - 6 opcionales sin preferencias: unos 20 s;
  - 9 opcionales: 340 s.

  Por eso el servicio cuenta los nodos con `Stats` y corta en 400 000 nodos con
  `SEARCH_LIMIT`, y limita una búsqueda a 8 materias. **Pendiente de I3:**
  mejorar la cota o el manejo de empates en `domain/scheduling/optimize.py`.

## Errores y límites entre capas

- I1 usa GraphError con código para progreso inválido, cursos desconocidos,
  ciclos y reglas mal formadas.
- I2 propaga ValueError por claves/duplicados inválidos y KeyError por un
  registro ausente; no se traduce ausencia en disponibilidad.
- I3 usa ScheduleError/ErrorCode: CAREER_NOT_SUPPORTED, NOT_ELIGIBLE,
  UNKNOWN_NRC, DUPLICATE_NRC e INVALID_RANGE, entre los códigos definidos.
- La aplicación debe acordar una traducción de errores a REST. No se afirma
  que estas tres familias de excepciones ya formen una respuesta HTTP uniforme.

Validación I3 con #28: carrera, max_results, período, catálogo elegible,
restricciones/preferencias, listas, elegibilidad y paralelos fijados.
Las restricciones duras se validan antes de puntuar preferencias.

## REST y aceptación de la integración

La propuesta detallada de la web con cuentas (autenticación, perfil, progreso, horarios guardados, componentes vinculados, profesores y esquema PostgreSQL) está en `docs/contratos_paa.md`.


Se conservan estas rutas propuestas:

```text
POST /api/v1/auth/register
POST /api/v1/auth/login
GET /api/v1/careers
GET /api/v1/careers/{id}/curriculum
PUT /api/v1/me/passed-courses
GET /api/v1/offerings?term=&course_code=&instructor=
POST /api/v1/schedules/generate
```

Esta lista no acredita endpoints de autenticación/persistencia/generación
implementados. La conversión JSON a los modelos Python corresponde a I2 y
requiere sus pruebas y contratos de API; no se cambia unilateralmente aquí.

Antes de declarar el contrato integrado: revisión de I1/I2/I3, integración del
motor #26, pruebas con NRC repetido entre períodos y
fijado extranjero, pertenencia compartida, desconocidos y reglas OR. El
diferencial del motor completo debe ejecutar sus >= 10.000 operaciones sin
omitir la clase por dependencias ausentes. Los tests de fixtures, módulos o
empaquetado no sustituyen esa validación.


## Publicación funcional de la oferta

FastAPI y el MCP leen la versión publicada del período configurado por medio
de `CatalogRepository`. La ausencia de un snapshot autorizado en el entorno
funcional devuelve `CATALOG_NOT_READY`. `GET /me/schedules` añade `historico`.
El detalle de una selección histórica en el entorno funcional conserva sus
NRC y deja `detalle` en `null`. `GET /me/passed-courses` puede incluir
`historial` para códigos conservados que requieren revisión en la malla
vigente. La oferta conserva `codigo_catalogo` cuando difiere del código de
malla, y publica ubicación por reunión y modalidad cuando existen. Los cupos
desconocidos se representan con `null`.

## Versión 3 · extensión compatible

El visitante simula con POST /api/v1/visitor/{eligibility,projection,validate,generate} y un perfil explícito
efímero. No se aceptan identificadores de usuario. POST y DELETE /api/v1/me/schedules/{id}/share requieren
sesión del propietario y CSRF. POST /api/v1/shared-schedules resuelve un token opaco sin credenciales.
La respuesta solo lleva período y bloques públicos. La medición agregada de actividad está reservada al
administrador. Las métricas no contienen textos, identificadores ni direcciones. El contrato de producción
mantiene la oferta histórica y la separación de las bases de preview.

## v3 · Simulaciones, Gastón y MCP

- La generación admite dos campos opcionales para una búsqueda. `excluidos` contiene como máximo 30 NRC
  del período que se simulan retirados. `franjas_bloqueadas` admite hasta 28 intervalos no vacíos
  `{dia: 0..6, inicio: "HH:MM", fin: "HH:MM"}`. El motivo personal nunca sale del navegador.
  No se omiten componentes después de filtrar secciones. Un conjunto de NRC fijados debe caber
  en la misma combinación de la materia. La primera recomendación es la principal y las demás son
  alternativas ordenadas. El desglose por puntaje y la vigencia histórica acompañan la respuesta.
- Gastón usa las rutas permitidas `#/plan?ver=` para GPA, carreras, auditoría, grafo e historial. El
  promedio calculado solo se lee en la pestaña del estudiante. Las simulaciones de carrera se basan
  en coincidencias de códigos concretos entre mallas, sin homologación implícita.
- MCP mantiene las ocho operaciones anteriores y añade `get_progress`, `audit_graduation`,
  `compare_schedules` y `plan_semesters`. Un perfil real solo se habilita si el estudiante entrega
  explícitamente un archivo local mínimo al iniciar un proceso stdio dedicado. Ninguna herramienta
  acepta identificadores, rutas, acceso a estados de otros usuarios ni operaciones de escritura.

## v3 · Importación voluntaria de materias aprobadas

El cliente lee un CSV en memoria y presenta las filas editables. Tras la confirmación, envía solo
`{carrera, aprobadas}` a `PATCH /api/v1/me/passed-courses` (sesión, origen y CSRF). Esta operación
es aditiva e idempotente. No sustituye el PUT de edición manual. La API verifica bajo bloqueo del
perfil que la carrera siga activa y que todos los códigos sean materias concretas de su malla.
Deja intactas las equivalencias y devuelve `{agregadas: número}`. Sin notas, identificadores de
usuarios, archivos ni instrucciones. Un código no válido impide el lote completo. El simulador
de GPA usa solo el DOM de la página. Nunca envía notas ni el GPA a la API.

## v3 · Consulta curricular por año de ingreso

- Se añade `GET /api/v1/careers/{career}/curriculum/cohorts/{year}` público de lectura. Año de cuatro
  cifras, 1900 a 2199. La respuesta trae `carrera`, `ingreso`, `estado`, `malla` y los datos de la
  fuente si hay correspondencia. Una carrera conocida sin correspondencia devuelve
  `estado: "sin_confirmar"` y `malla: null`. No se deduce la cohorte de la fecha de descarga.
- Las carreras admiten `cohortes`, diccionario opcional por año con `version` (`actual` o SHA-256 del
  snapshot curricular), `fuente` oficial y `consultado` (AAAA-MM-DD). Solo el importador autorizado
  define estas asociaciones. El servidor permite versiones del mismo origen, período y carrera.
  El vínculo que rige cada consulta es el del catálogo publicado. Ningún perfil cambia por consultar.
- Los archivos sin esta extensión siguen siendo importables. Las réplicas y la auditoría reutilizan
  `curriculum_snapshot`, `catalog_snapshot`, `import_run` e `import_failure`.
- `GET /api/v1/careers/coverage?term=…` devuelve `periodo` y una lista `carreras` con
  `id`, `titulo`, `materias` (sin casillas), `con_oferta` y `nrc` históricos. La respuesta es
  agregada y no requiere cuenta. No consulta fuentes externas.

## v3.1 · Escenarios de cupo

POST /api/v1/me/schedules admite el booleano opcional `simulacion`. Por defecto se exige
una selección válida. Solo se admite una hipótesis explícita cuando la lista completa de
problemas contiene exclusivamente `sin_cupo`. La respuesta, el detalle y la exportación
conservan la marca. No se convierte en una selección válida ni admite enlaces públicos.
Un 429 SERVER_BUSY devuelve Retry-After. El límite por identidad continúa vigente.

### v4.0 · Registro privado del semestre

`GET /api/v1/me/semesters/{periodo}` devuelve revision, eventos, asistencias y metas.
Sin registros devuelve revisión cero y listas vacías. `PUT` exige sesión, CSRF, período
publicado y el documento completo con la última revisión leída. Guarda de forma atómica,
incrementa la revisión y devuelve el documento. Un 409 obliga a recargar antes de otro intento.
Se exporta en `semestres` por período y se elimina con la cuenta. Ni los enlaces ni Gastón lo leen.
Los registros de visita permanecen en memoria hasta una transferencia explícita a una cuenta nueva.
