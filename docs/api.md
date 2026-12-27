# API REST de USFQ Schedule v4.0

La versión del producto es **v4.0**. La base HTTP se mantiene en **`/api/v1`**. Las rutas de las tablas
son relativas a esa base salvo las de salud y `/openapi.json`. FastAPI publica en ese esquema los parámetros
y los modelos de entrada. Las respuestas usan JSON excepto las de estado 204. Los errores tienen la forma
`{"error":{"codigo":"INVALID_INPUT","mensaje":"…"}}` y pueden incluir `problemas`.

- Toda petición POST, PUT, PATCH o DELETE requiere `Origin` igual al origen HTTPS configurado.
- Para operaciones que actúan sobre una sesión envía la cookie `usfq_session` y, en escrituras, el encabezado
  `X-CSRF-Token` obtenido con `GET /auth/session`. Gastón también exige este encabezado si hay sesión.
  El registro, inicio de sesión, recuperación, simulación de visitante y lectura por enlace no requieren CSRF.
- Los cuerpos tipados rechazan campos ajenos al modelo. El servidor determina la identidad en las rutas
  privadas. Un recurso ajeno devuelve 404. Las respuestas incluyen `Cache-Control: no-store`,
  `X-Request-ID` y `Server-Timing`. No incluyas tokens, archivos, calificaciones ni datos de cuenta en URLs.
- Los límites indicados se aplican en ventanas de un minuto. Las rutas académicas usan contadores
  compartidos en PostgreSQL y, en un preview de solo lectura, límites en memoria por instancia.

## Salud

| Método | Ruta absoluta | Respuesta |
|---|---|---|
| GET | `/health` | 200 con `status: ok` si el proceso responde |
| GET | `/ready` | 200 con `entorno`, `solo_lectura`, `periodo`, `snapshot`, `fuente` y `plataforma`. Devuelve 503 ante fallo de conexión, catálogo ausente o esquema mínimo incompatible |

`plataforma` comprueba la presencia de `career_plan` y `admin_audit` de 0007. **Una respuesta 200 no
acredita la revisión 0012** ni sus permisos. Verifica la versión en PostgreSQL y prueba enlaces y métricas
según [despliegue](despliegue.md#migraciones).

## Autenticación

| Método | Ruta | Cuerpo y resultado |
|---|---|---|
| POST | `/auth/register` | `usuario` (3–40), `password` (10–128), `nickname` (3–20). Crea sesión y devuelve 201. Hasta 30 por IP |
| POST | `/auth/login` | `usuario`, `password`. Hasta 10 fallos por usuario y 100 por IP |
| GET | `/auth/session` | `usuario`, `nickname`, `csrf`. Sin sesión devuelve 401 |
| POST | `/auth/logout` | Revoca la sesión actual y devuelve 204 |
| POST | `/auth/change-password` | `actual`, `nueva`. Revoca todas las sesiones |
| POST | `/auth/recover` | `usuario`, `codigo`, `nueva`. Consume un código verificado, revoca sesiones anteriores y abre otra |
| GET | `/me/recovery` | Disponibilidad, activación, verificación y códigos restantes |
| POST | `/me/recovery/codes` | `password`. Sustituye el juego anterior y entrega 10 códigos una sola vez |
| POST | `/me/recovery/confirm` | `codigo`. Confirma el canal sin consumir el código |
| GET | `/me/sessions` | Sesiones vigentes, identificador derivado, fechas y marca de sesión actual |
| DELETE | `/me/sessions/{sid}` | Cierra una sesión propia |
| POST | `/me/sessions/revoke-others` | Conserva solo la sesión actual |
| GET | `/me/export` | JSON de cuenta, perfil, progreso, preferencias y horarios. Con 0007 incluye planes, reportes y estado de recuperación. Sin claves ni tokens. Hasta 5 por usuario |
| POST | `/me/account/delete` | `password` y `confirmacion` con el usuario. Elimina la cuenta, sus sesiones y recursos en cascada. Los reportes conservan su texto y pierden el vínculo con la cuenta |

## Catálogo

Lectura pública de la publicación activa. El período configurado restringe las consultas a esa oferta.
Los cupos, fechas de consulta y horarios corresponden a **datos históricos**. La aplicación no inscribe
materias ni consulta disponibilidad en tiempo real.

| Método | Ruta | Datos y filtros |
|---|---|---|
| GET | `/careers` | Carreras, colegio, estado de verificación, reglas desconocidas y períodos |
| GET | `/careers/coverage` | `term` opcional. Por carrera devuelve `id`, `titulo`, `materias`, `con_oferta` y `nrc`. Excluye casillas del denominador |
| GET | `/careers/{career}/curriculum` | Malla, versión, procedencia, créditos, requisitos, notas mínimas publicadas y ajustes |
| GET | `/careers/{career}/curriculum/cohorts/{year}` | Año de ingreso de 1900 a 2199. `documentada` incluye versión, fuente, fecha y malla. `sin_confirmar` devuelve `malla: null`. Consultar no cambia el perfil |
| GET | `/careers/{career}/courses/{code}/prerequisites` | Grupos Y/O, estado de requisito y marca de verificación |
| GET | `/offerings` | Filtros opcionales `term`, `course_code`, `career`, `instructor`. Secciones con reuniones, docente, cupos históricos y vínculos |
| GET | `/offerings/{term}/{nrc}/components` | Componentes compatibles. Sin sesión exige `career`. Con sesión usa el perfil. `selected` permite hasta 100 NRC separados por coma |
| GET | `/instructors` | Docentes y NRC por `term`, `q` y `course_code` opcionales |

Los estados `no_interpretable` y `no_consultado` dejan el requisito pendiente de verificación.
La [revisión de las mallas](evidencias/catalogo_v3_2026-12-26.md) explica qué carreras tienen evidencia curricular.

## Perfil y progreso

Estas operaciones exigen sesión.

| Método | Ruta | Cuerpo y resultado |
|---|---|---|
| GET / PATCH | `/me/profile` | Carrera, versión de malla, nickname, exoneraciones, nivel e indicador de bienvenida completa |
| GET / PUT | `/me/passed-courses` | La escritura reemplaza el progreso vigente con `aprobadas` y `equivalencias`, hasta 300 entradas de cada tipo. La lectura de un catálogo autorizado separa los códigos ajenos en `historial` |
| PATCH | `/me/passed-courses` | Importación aditiva con `carrera` y de 1 a 300 códigos en `aprobadas`. Hasta 12 por usuario. Devuelve `agregadas` |
| GET / PUT | `/me/preferences` | Día libre, créditos, rangos, días bloqueados y preferencias de docentes |
| GET | `/me/eligibility` | Estado y motivo por materia. Acepta `term` opcional |
| POST | `/me/plan/projection` | Proyección orientativa con el progreso actual. Hasta 60 por usuario |
| GET / POST | `/me/plans` | Lista o crea un escenario con `nombre`, `parametros` y `notas` de texto opcionales. Hasta 10 por cuenta |
| PUT / DELETE | `/me/plans/{plan_id}` | Edita o borra un escenario propio |

El PATCH de progreso bloquea el perfil durante la transacción. Si cambia la carrera responde 409.
Los códigos desconocidos y casillas invalidan el lote. Los duplicados y códigos con equivalencia
existente no se vuelven a sumar. Ejemplo sintético de una importación confirmada en el navegador.

```json
{"carrera":"1CMP","aprobadas":["MAT 1201","CMP 1101"]}
```

La proyección acepta `creditos_max` de 3 a 24, `cargas` por semestre, `fijadas` por código y
`en_curso`. La simulación cubre hasta 16 semestres. Las cargas hipotéticas no autorizan una matrícula.
El CSV se procesa antes de enviar el PATCH. El GPA, la exploración del grafo y los escenarios
de cambio, doble carrera y minor se calculan en el navegador con los datos disponibles en
[Mi plan](estudios_v3.md). No hay un endpoint de calificaciones.

### Segunda carrera del perfil

`GET /me/second-career` devuelve `carrera`, `segunda_carrera` (puede ser null), `aprobadas_segunda`
y `revision`. Para activar o editar usa `PUT /me/second-career` con sesión, CSRF y los valores
de la principal y revisión recién consultados. El cuerpo para elegir una segunda carrera puede ser
`{"carrera":"1CMP","segunda_carrera":"1MAC","revision":0}`.

- Omitir `aprobadas_segunda` recupera el avance anterior de esa pareja. Enviar una lista sustituye
  sus aprobadas exclusivas vigentes. Usar `[]` las quita. Solo se aceptan materias concretas de esa malla.
- `segunda_carrera: null` desactiva la segunda. El historial privado se incluye en `perfil_doble` de
  `GET /me/export` y se elimina con la cuenta. Cambiar la principal desactiva la combinación anterior.
- Ante `409 SECOND_CAREER_CHANGED` hay que releer el estado. Si la tabla aún no existe, estas rutas
  responden con 503. Las consultas de elegibilidad doble incluyen `progreso_segunda`, el informe
  individual calculado con las coincidencias directas compatibles y las aprobadas adicionales.

## Horarios

### Preferencia de horario principal

`GET /api/v1/me/primary-schedule` devuelve `{"id": null}` si no hay elección o el UUID privado del
horario. `PUT` recibe únicamente `id`, que puede ser un UUID o un valor nulo para retirar la elección.
Ambas rutas exigen sesión y el cambio requiere CSRF. Se devuelve 404 si el horario no existe o es
ajeno, y 422 si el cuerpo es inválido. La elección es independiente de la validez del horario.
El Panel comprueba vigencia y validez al mostrar las clases y excluye las simulaciones.
Eliminar el horario borra la preferencia en la misma transacción.

### Operaciones de horarios

| Método | Ruta | Resultado |
|---|---|---|
| POST | `/schedules/eligibility` | Recibe `periodo`, `segunda_carrera` y opcionalmente `aprobadas_segunda`. Evalúa las dos mallas con el perfil de la sesión |
| POST | `/schedules/validate` | Recibe `periodo` y `nrcs` (hasta 100). Evalúa cruces, vínculos, restricciones, elegibilidad y créditos. Incluye resumen y hasta tres alternativas por materia con problemas |
| POST | `/schedules/generate` | Hasta 5 solicitudes por usuario. Ordena resultados y firma cada puntaje con un comprobante asociado a cuenta, publicación y NRC |
| GET / POST | `/me/schedules` | Lista o guarda un horario válido con `periodo`, `nrcs`, `nombre` y `origen` manual o generado. Guardar el puntaje requiere `comprobante_puntaje` válido |
| GET / DELETE | `/me/schedules/{schedule_id}` | Detalle o eliminación por el propietario. `historico` distingue oferta anterior de una republicación con la misma oferta |

La generación admite hasta ocho materias entre `requeridas` y `opcionales`. Cada opcional
es un par de código y prioridad. Los límites de créditos deben estar entre 12 y 16 y respetar el
orden mínimo y máximo. `k` admite 1 a 50. Ejemplo sintético de sustitución con un bloque personal.

```json
{
  "periodo": "202620",
  "requeridas": ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001"],
  "opcionales": [["MAT 1401", 3]],
  "excluidos": ["4348"],
  "franjas_bloqueadas": [{"dia": 4, "inicio": "08:00", "fin": "09:00"}],
  "minimize_days": true,
  "minimize_gaps": true,
  "k": 3
}
```

- `fijados` y `excluidos` admiten hasta 30 NRC cada uno y deben ser disjuntos. Las 28 franjas máximas
  usan día 0–6 de lunes a domingo y horas `HH:MM` del mismo día. El inicio precede al fin.
- También se admiten `hora_entrada`, `hora_salida`, `modo_horario`, `modo_profesores`, docentes
  preferidos o a evitar, `diversidad` y `tiempo_maximo_ms` de 500 a 10 000. Consulta [el motor](motor_v3.md).
- `estado` es `optimo` o `parcial`. En el segundo caso `motivo_parcial` identifica `nodos` o `tiempo`.
  Las sugerencias de relajación necesitan una nueva solicitud para aplicarse. El primer horario es
  el principal y los siguientes son alternativas. Sustituir no cambia el horario guardado.

### Horario de doble carrera

En `/schedules/eligibility`, `/schedules/generate`, `/schedules/validate` y al guardar en
`/me/schedules`, incluye los mismos campos. Por ejemplo, `"segunda_carrera": "1MAC"` y
`"aprobadas_segunda": ["MAT 2003"]` para una principal compatible como 1CMP. Se admiten hasta
300 códigos de materias concretas exclusivas de la segunda malla. Solo la sesión aporta la
carrera principal. Las materias combinadas indican `carreras`, con los códigos de las mallas
en las que aparecen. El límite de materias y los créditos se aplican al conjunto.

El comprobante de puntaje vincula también las carreras y las aprobadas adicionales.
La revisión `0011_horario_doble` conserva estos datos académicos junto al horario privado,
incluida su exportación. Si cambia la principal, el horario doble anterior figura como histórico.
Un enlace de lectura no incluye ese contexto, aunque las propias clases pueden sugerir una carrera.

## Visita sin cuenta

Los cuatro POST comparten un máximo de 60 solicitudes por IP. Usan un objeto `perfil` con `carrera`,
`aprobadas` (hasta 300), `ingles_exonerado` (0–7), `exoneracion_posgrado` y `nivel`. Solo `carrera`
es obligatoria dentro de `perfil`. La web omite credenciales y guarda el estado temporal en la pestaña.

| Método | Ruta | Cuerpo |
|---|---|---|
| POST | `/visitor/eligibility` | `perfil` y, para combinar, `segunda_carrera` y `aprobadas_segunda` al mismo nivel |
| POST | `/visitor/projection` | `perfil` y `parametros` opcionales de proyección |
| POST | `/visitor/validate` | `perfil` y `seleccion` con período y NRC |
| POST | `/visitor/generate` | `perfil` y `solicitud` con el modelo de generación. Límite adicional de 5 por IP. Sin comprobante de puntaje |

En visita, indica `segunda_carrera` y `aprobadas_segunda` dentro de `solicitud` al generar y de
`seleccion` al validar. El perfil permanece separado.

## Enlaces de lectura

| Método | Ruta | Permisos y resultado |
|---|---|---|
| POST | `/me/schedules/{sid}/share` | Propietario con CSRF. Hasta 15 por usuario. Devuelve 201 con `token` y `expira`. Cada creación sustituye el enlace anterior |
| DELETE | `/me/schedules/{sid}/share` | Propietario con CSRF. Revoca el enlace y devuelve 204 |
| POST | `/shared-schedules` | Sin sesión. Hasta 60 por IP. Recibe únicamente `token` de 43 caracteres. Devuelve `periodo` y `secciones` con código, NRC, componente y reuniones |

El enlace dura siete días. La web lo construye con el fragmento `#/compartido?t=…` y transmite el token
en el cuerpo del POST. Quien lo tenga podrá ver esos horarios. El nombre del horario, la identidad,
docentes, ubicación, progreso y puntaje quedan fuera de la respuesta. Un token bien formado pero
vencido, sustituido o revocado devuelve 404. Un formato inválido devuelve 422.

## Gastón

| Método | Ruta | Notas |
|---|---|---|
| GET | `/assistant/faq` | Preguntas frecuentes |
| POST | `/assistant/messages` | `mensaje` de 1 a 500 caracteres y `conversacion` opcional de hasta 4 000 caracteres JSON serializados. Hasta 30 por usuario o IP. Devuelve `respuesta` |

La sesión aporta datos personales. La conversación solo aporta referencias validadas. Las consultas
de GPA que reconoce la web se resuelven localmente. Las [12 herramientas MCP](mcp.md) funcionan por
separado y no constituyen rutas REST públicas.

## Administración y reportes

| Método | Ruta | Resultado |
|---|---|---|
| POST / GET | `/me/reports` | Crea un reporte con `tipo`, `mensaje` de 5 a 1 000 caracteres y contexto opcional. Hasta 3 por usuario. Lista hasta 50 propios |
| GET | `/admin/status` | Cualquier sesión puede consultar su propio estado `admin` y `disponible` |
| GET | `/admin/overview` | Configuración sin secretos, últimos 20 catálogos, períodos, métricas, actividad, reportes y fallos de importación |
| GET | `/admin/reports` | Hasta 200 reportes sin identificador de usuario. Filtro opcional `estado` |
| PATCH | `/admin/reports/{rid}` | Cambia `estado` y `nota` opcional. Se audita |
| GET | `/admin/audit` | Últimos 100 eventos administrativos |
| POST | `/admin/snapshots/{sid}/publish` | Publica una versión preparada o retirada con control de carreras en uso y auditoría |
| POST | `/admin/imports/validate` | Valida `mallas` y `oferta` en seco. No importa ni publica |

Salvo `/admin/status`, el panel exige una sesión con rol `admin`. El desglose `metricas.por_carrera`
agrupa bajo `otras` los programas con menos de cinco perfiles. La cobertura se solicita a `/careers/coverage`.

En `actividad`, `sesiones_activas` cuenta usuarios distintos con sesión vigente y `sin_terminar`
cuenta perfiles incompletos con más de 24 horas desde el registro. Son aproximaciones a actividad y
abandono. Con 0008 se agregan el día UTC actual y los seis anteriores. `generaciones`, `gaston`
y `proyecciones` cuentan solicitudes, incluidas las fallidas y las de visita cuando corresponda.
`errores` suma respuestas 5xx de la API. `media_ms` es la media ponderada de las tres operaciones,
o `null` sin datos. Los contadores son de mejor esfuerzo.

`GET /internal/maintenance/purge` es una operación interna excluida de OpenAPI. Requiere autorización
del cron y no debe utilizarse como prueba de salud. Consulta [mantenimiento](despliegue.md#mantenimiento-programado).

## Códigos de error frecuentes

| HTTP | Código | Condición |
|---|---|---|
| 400 / 422 | `INVALID_INPUT` | Entrada inválida |
| 400 | `UNKNOWN_COURSE` | Código no importable en el PATCH |
| 401 | `NO_SESSION`, `INVALID_CREDENTIALS`, `INVALID_RECOVERY` | Sesión o credenciales inválidas |
| 403 | `ORIGIN`, `CSRF`, `FORBIDDEN` | Origen, token de sesión o rol no autorizado |
| 404 | `NOT_FOUND`, `UNKNOWN_TERM`, `CAREER_NOT_SUPPORTED` | Recurso, enlace, período o carrera no disponible |
| 409 | `CURRICULUM_MISMATCH`, `NO_CAREER`, `PLAN_LIMIT` | Carrera incompatible o ausente, o límite de escenarios |
| 409 | `SNAPSHOT_NO_PUBLICABLE`, `CARRERA_EN_USO` | El catálogo no se puede publicar sin revisión |
| 413 | `MESSAGE_TOO_LONG` | Mensaje de Gastón por encima del límite |
| 422 | `INVALID_SCHEDULE`, `CONFIRMATION_MISMATCH`, `INVALID_YEAR` | Horario inválido, confirmación incorrecta o año fuera de formato |
| 429 | `TOO_MANY_ATTEMPTS`, `SERVER_BUSY` | Límite de frecuencia o concurrencia |
| 503 | `DATABASE_NOT_READY`, `CATALOG_NOT_READY`, `SCHEMA_NOT_READY` | Problema de conexión, publicación o esquema |
| 503 | `PREVIEW_READ_ONLY`, `FEATURE_NOT_READY` | Escritura bloqueada en preview o función dependiente de 0007 aún no disponible |

Los listados de planes, reportes, recuperación y estado administrativo pueden indicar
`disponible: false` si falta 0007. El acceso a los enlaces requiere 0008. Pruebas del contrato en
[`tests/aceptacion/`](../tests/aceptacion/) e [`integration_tests/`](../integration_tests/).

## Semestre privado, simulaciones y compatibilidad

Con la revisión 0010, `GET /me/semesters/{periodo}` devuelve un documento con `revision` (0 si está vacío)
y listas `eventos`, `asistencias` y `metas`. El período debe corresponder al catálogo publicado.
`PUT` reemplaza el documento con CSRF y la última revisión recibida, hasta 60 escrituras por minuto y cuenta.
La revisión aumenta en uno. `409 SEMESTER_CHANGED` indica conflicto. Vuelve a leer antes de aplicar cambios.
`422 INVALID_INPUT` rechaza campos ajenos, fechas inválidas, identificadores repetidos y ponderaciones
por encima del 100 %. La cuenta se toma de la sesión. La exportación incluye `semestres` por período.

| Lista | Límite | Campos de cada elemento |
|---|---:|---|
| eventos | 250 | id UUID, materia opcional de hasta 40 caracteres enviada como texto, título de 1 a 100, tipo tarea/examen/entrega/evento, fecha AAAA-MM-DD, hora HH:MM de Quito, aviso de 0 a 10080 minutos, hecho booleano, peso, nota o null |
| asistencias | 500 | id UUID, materia, fecha, estado presente/falta/justificada |
| metas | 30 | materia, objetivo y asistencia, un registro por materia |

Las claves del JSON van sin tildes. Los porcentajes y calificaciones van de 0 a 100 con hasta dos decimales.
Las fechas permitidas están entre 2000 y 2100, inclusive. Una nota o peso requiere materia.
La [validación compartida](../domain/semestre.py) se usa también en el adaptador de pruebas.

Desde 0009 se admite `simulacion: true` al guardar un horario. Solo permite conservar problemas
de tipo `sin_cupo`. Los demás conflictos se rechazan y un enlace para una simulación devuelve 409.
La comparación entre amigos reutiliza la lectura anónima de enlaces. La suscripción pública
`/grado-202620.ics` se sirve fuera de la API y contiene exclusivamente las seis fechas académicas.
