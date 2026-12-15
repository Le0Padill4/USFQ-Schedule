# API REST — USFQ Schedule v1.0

**Formato.** La base es `/api/v1`, y todo es JSON. Los errores tienen la forma `{"error": {"codigo", "mensaje", ...}}`. FastAPI genera además el esquema OpenAPI en `/openapi.json`.

**Reglas comunes:**
- **Escrituras:** toda petición `POST`, `PATCH`, `PUT` o `DELETE` exige que `Origin` sea igual a `USFQ_ALLOWED_ORIGIN` (si no, 403 `ORIGIN`). Con sesión, además exige `X-CSRF-Token`, que se obtiene de `GET /auth/session` (si no, 403 `CSRF`).
- **Sesión:** la cookie es `HttpOnly; Secure; SameSite=Lax` y dura 12 h. En la base se guarda solo el SHA-256 del token.
- **Validación:** Pydantic con `extra='forbid'`. Un campo desconocido o un tipo inválido responde 422 `INVALID_INPUT`.
- **Identidad:** las rutas `/me/*` usan la identidad de la sesión, nunca un identificador enviado por el cliente. El recurso de otro usuario responde 404.

## Salud

| Método | Ruta | Respuesta |
|---|---|---|
| GET | `/health` | Proceso vivo |
| GET | `/ready` | 200 si hay un snapshot publicado para la fuente y el período; 503 `CATALOG_NOT_READY` si no, `SCHEMA_NOT_READY` si falta una migración que el código necesita (p. ej. `0006`) |

## Autenticación

| Método | Ruta | Cuerpo | Notas |
|---|---|---|---|
| POST | `/auth/register` | `usuario` (3–40), `password` (10–128), `nickname` (3–20) | 201 y abre sesión. Límite: 30 registros por minuto por IP |
| POST | `/auth/login` | `usuario`, `password` | Límite: 10 fallos por minuto por usuario y 100 por IP (429 `TOO_MANY_ATTEMPTS`) |
| POST | `/auth/logout` | — | Revoca la sesión |
| GET | `/auth/session` | — | `usuario`, `nickname`, `csrf`; 401 `NO_SESSION` sin sesión |
| POST | `/auth/change-password` | `actual`, `nueva` | Verifica la contraseña anterior y revoca todas las sesiones |

## Catálogo (público, del snapshot publicado)

| Método | Ruta | Respuesta |
|---|---|---|
| GET | `/careers` | Carreras de todas las mallas cargadas (66 en el catálogo del repositorio), ordenadas por colegio y título, con `colegio`, `verificacion` y `reglas_desconocidas` |
| GET | `/careers/{career}/curriculum` | Malla con semestres, créditos y requisitos; procedencia (`fuente`, `consultado`, `verificacion`) y, por materia, `estado_requisito` (`verificado`, `publicado`, `sin_requisitos`, `casilla`, `no_interpretable`, `no_consultado`), `notas_minimas` y `ajuste_regla` |
| GET | `/careers/{career}/courses/{code}/prerequisites` | Grupos Y/O del requisito |
| GET | `/offerings?term=&course_code=&career=&instructor=` | Secciones con horario, lugar, docentes, cupos y vínculos |
| GET | `/offerings/{term}/{nrc}/components` | Componentes compatibles según «Agrupado con». Sin sesión exige `career` (422 `UNKNOWN_CAREER`); con sesión usa la carrera del perfil |
| GET | `/instructors?term=&q=&course_code=` | Docentes de la oferta y sus NRC |

## Perfil y progreso (con sesión)

| Método | Ruta | Cuerpo y respuesta |
|---|---|---|
| GET / PATCH | `/me/profile` | `carrera`, `nickname`, `ingles_exonerado`, `exoneracion_posgrado`, `nivel` |
| GET / PUT | `/me/passed-courses` | `aprobadas` (≤ 300) y `equivalencias`. Con un catálogo nuevo **o al cambiar de carrera**, los códigos fuera de la malla vigente vuelven en `historial` y no se borran (no se infieren equivalencias) |
| GET / PUT | `/me/preferences` | Día libre, créditos, rangos preferidos y a evitar, días bloqueados, docentes preferidos y a evitar |
| GET | `/me/eligibility` | Estado de cada materia con su motivo |

## Horarios

| Método | Ruta | Notas |
|---|---|---|
| POST | `/schedules/validate` | Cruces, vínculos, restricciones, habilitación y créditos. Devuelve `resumen` (días, días libres, primera y última hora, huecos) y `alternativas`: para cada materia con problemas, hasta 3 combinaciones de la misma materia que encajan con el resto. No se aplican solas |
| POST | `/schedules/generate` | Top-K con `estado` `optimo` o `parcial` (`motivo_parcial`: `nodos` o `tiempo`). Límite: 5 por minuto por usuario y 2 a la vez por proceso (429 `SERVER_BUSY`). Cada horario lleva `comprobante_puntaje` (HMAC) y `resumen`. Opcionales: `hora_entrada`/`hora_salida` (`HH:MM`) con `modo_horario`; `modo_profesores` `{preferidos, evitar}` (`obligatorio` o `preferencia`); `diversidad`; `tiempo_maximo_ms` (500–10000). Sin horarios, devuelve `sugerencias` verificadas que el cliente aplica solo si el usuario elige una. Detalle en [`CONTRATOS_INTEGRACION.md`](CONTRATOS_INTEGRACION.md#cambios-del-bloque-3-generador-personalizado-propuesta-2026-12-13) |
| GET / POST | `/me/schedules` | Guardar exige un horario válido. El puntaje solo se conserva si coincide con su comprobante |
| GET / DELETE | `/me/schedules/{id}` | Solo del propietario. Los de un snapshot anterior vuelven con `historico: true` |

## Gastón

| Método | Ruta | Notas |
|---|---|---|
| GET | `/assistant/faq` | 22 preguntas frecuentes |
| POST | `/assistant/messages` | `mensaje` (1–500) y `conversacion` opcional (≤ 4000 bytes). Límite: 30 por minuto por usuario o IP. Con sesión exige CSRF. Contrato en [`contratos_asistente.md`](contratos_asistente.md) |

## Evolución 2 (diciembre de 2026)

Las rutas que dependen de la migración `0007_plataforma` responden `503 FEATURE_NOT_READY` mientras no esté
aplicada; el resto de la app sigue funcionando (`/ready` informa `"plataforma": true|false`).

| Método | Ruta | Notas |
|---|---|---|
| GET | `/me/sessions` | Sesiones activas (creada, expira) con un id derivado del hash; marca la actual |
| DELETE | `/me/sessions/{id}` | Cierra una sesión propia |
| POST | `/me/sessions/revoke-others` | Cierra todas menos la actual |
| GET | `/me/export` | Descarga en JSON los datos propios (cuenta, perfil, progreso, preferencias, horarios y, con 0007, planes, reportes y estado de recuperación); sin hashes ni tokens; 5 por minuto |
| POST | `/me/account/delete` | `password` y `confirmacion` (el propio usuario, si no `422 CONFIRMATION_MISMATCH`); borra la cuenta y sus datos en cascada y cierra la sesión |
| GET | `/me/recovery` | Estado de los códigos de recuperación (0007) |
| POST | `/me/recovery/codes` | Genera 10 códigos de un solo uso (se muestran una vez; se guarda solo su hash) (0007) |
| POST | `/me/recovery/confirm` | Confirma que se guardaron los códigos (0007) |
| POST | `/auth/recover` | `usuario`, `codigo`, `nueva`: cambia la contraseña con un código y revoca todas las sesiones; con límite de intentos (0007) |
| POST | `/me/plan/projection` | Proyección orientativa de «Mi plan de carrera» (no necesita 0007) |
| GET/POST | `/me/plans` | Escenarios guardados (máximo 10, `409 PLAN_LIMIT`) (0007) |
| PUT/DELETE | `/me/plans/{id}` | Edita o borra un escenario propio (0007) |
| POST/GET | `/me/reports` | Reportes del estudiante (materia, requisito, horario, experiencia, otro) (0007) |
| GET | `/admin/status` | `{"admin": bool}` para mostrar u ocultar el panel |
| GET | `/admin/overview` | Snapshots, períodos, métricas agregadas (k-anonimato 5), `CRON_SECRET` configurado (sí/no), fallos de importación |
| GET/PATCH | `/admin/reports`, `/admin/reports/{id}` | Bandeja de reportes sin datos del usuario; el cambio de estado queda auditado |
| GET | `/admin/audit` | Últimos 100 eventos de auditoría |
| POST | `/admin/snapshots/{id}/publish` | Vuelve a publicar un snapshot validado (`usfq_publicar_snapshot`); `409 SNAPSHOT_NO_PUBLICABLE` / `CARRERA_EN_USO` |
| POST | `/admin/imports/validate` | Validación en seco de `mallas` + `oferta` (no escribe nada) |

Las rutas `/admin/*` responden `403 FORBIDDEN` a quien no tenga el rol `admin` en `app_role`.

| Código | HTTP | Significado |
|---|---|---|
| `FEATURE_NOT_READY` | 503 | Falta aplicar la migración `0007_plataforma` |
| `FORBIDDEN` | 403 | Se requiere el rol de administración |
| `PLAN_LIMIT` | 409 | Ya hay 10 escenarios guardados |
| `SNAPSHOT_NO_PUBLICABLE` | 409 | Ese snapshot no se puede publicar |
| `CARRERA_EN_USO` | 409 | La publicación dejaría sin malla a una carrera con estudiantes |

## Códigos de error frecuentes

| Código | HTTP | Significado |
|---|---|---|
| `INVALID_INPUT` | 400 / 422 | Entrada inválida |
| `ORIGIN` | 403 | Origen no autorizado |
| `CSRF` | 403 | Token CSRF ausente o incorrecto |
| `NO_SESSION` | 401 | Se requiere sesión |
| `NOT_FOUND` | 404 | Recurso inexistente o de otro usuario |
| `INVALID_SCHEDULE` | 422 | Horario con problemas; el detalle va en `problemas` |
| `TOO_MANY_ATTEMPTS` | 429 | Límite de intentos superado |
| `SERVER_BUSY` | 429 | Sin cupo de generación |
| `CATALOG_NOT_READY` | 503 | No hay catálogo publicado para el período |
| `MESSAGE_TOO_LONG` | 413 | Mensaje del asistente de más de 500 caracteres |

Las pruebas del contrato son `tests/test_i1_api_contrato.py` (con el adaptador), `tests/aceptacion/test_api_http.py` (13 escenarios contra FastAPI y PostgreSQL) e `integration_tests/` (28 pruebas con PostgreSQL).
