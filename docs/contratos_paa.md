# Contratos PAA entre la web (I1) y el backend (I2)

Propuesta de I1 (Soaks2112) para que I2 (Le0Padill4) la implemente en FastAPI + PostgreSQL. Extiende las rutas de `docs/CONTRATOS_INTEGRACION.md` (§ «REST y aceptación») sin cambiar sus nombres. Hasta que I2 la acepte en un PR es **una propuesta**: la web la consume a través de `public/js/api.js`, y en desarrollo se usa el adaptador de prueba `scripts/dev/servidor_dev.py`.

## Principios

1. **Fuente de las reglas.** Las reglas académicas salen de `services.ServicioAcademico`. La API solo valida la entrada, identifica al usuario y llama al servicio. La web no calcula elegibilidad, vinculaciones ni horarios.
2. **Sesión.**
   - Va en una cookie `HttpOnly; Secure; SameSite=Lax` emitida por la API. La web nunca ve ni guarda contraseñas ni tokens, y no usa `localStorage` para la sesión.
   - Las peticiones que modifican datos llevan la cabecera `X-CSRF-Token`, con el valor que devuelve `GET /auth/session`.
3. **Aislamiento.** Toda ruta `/me/...` deriva el usuario de la sesión y nunca de un parámetro. Un recurso de otro usuario responde **404** (no 403, para no revelar que existe).
4. **Cuentas.** Las de la demo PAA son sintéticas. La API no pide credenciales institucionales de la USFQ.
5. **Errores.** Siempre en el formato `{"error": {"codigo": "...", "mensaje": "..."}}`. Los códigos de `ErrorServicio` se pasan tal cual, con su `estado_http`.

## Autenticación (I2)

| Método | Ruta | Cuerpo | Respuesta |
|---|---|---|---|
| POST | `/api/v1/auth/register` | `{usuario, password, nickname}` | 201 `{usuario, nickname}` + cookie de sesión |
| POST | `/api/v1/auth/login` | `{usuario, password}` | 200 `{usuario, nickname}` + cookie · 401 `INVALID_CREDENTIALS` |
| POST | `/api/v1/auth/logout` | — | 204, borra la cookie |
| GET | `/api/v1/auth/session` | — | 200 `{usuario, nickname, csrf}` · 401 `NO_SESSION` |

Reglas de las cuentas:
- `usuario`: 3–40 caracteres de `[a-z0-9._-]`.
- `password`: al menos 10 caracteres, guardada con un hash lento (argon2id o scrypt).
- `nickname`: 3–20 caracteres.
- Límite de 10 intentos de inicio de sesión por minuto por IP y por usuario.

## Perfil y progreso (I2 guarda, I1 define)

| Método | Ruta | Cuerpo / respuesta |
|---|---|---|
| GET | `/api/v1/me/profile` | `Perfil` |
| PATCH | `/api/v1/me/profile` | campos parciales de `Perfil` → `Perfil` |
| GET | `/api/v1/me/passed-courses` | `{aprobadas: [codigo], equivalencias: {codigo: texto}}` |
| PUT | `/api/v1/me/passed-courses` | mismo cuerpo → mismo cuerpo. Rechaza códigos que no están en la malla de la carrera (`UNKNOWN_COURSE`). |
| GET | `/api/v1/me/eligibility?term=202620` | `ServicioAcademico.elegibilidad(...)` con los datos del perfil |
| GET | `/api/v1/me/preferences` | `Preferencias` |
| PUT | `/api/v1/me/preferences` | `Preferencias` → `Preferencias` |
| GET | `/api/v1/me/schedules` | `[HorarioGuardado]` (sin `detalle`) |
| POST | `/api/v1/me/schedules` | `{nombre, periodo, nrcs, origen, puntaje?}` → 201 `HorarioGuardado`. Antes de guardar se valida con `validar_horario`; si no es válido responde 422 `INVALID_SCHEDULE` con los problemas. |
| GET | `/api/v1/me/schedules/{id}` | `HorarioGuardado` con `detalle` (= `validar_horario` actual) |
| DELETE | `/api/v1/me/schedules/{id}` | 204 |

```text
Perfil = {
  nickname: str, carrera: "1CMP" | "1MAC" | null, version_malla: str | null,
  ingles_exonerado: 0..7, exoneracion_posgrado: bool,
  nivel: str | null,            # texto de Banner, p. ej. "Segundo Año, Semestre 3"
  onboarding_completo: bool
}
Preferencias = {
  free_day: 0..6 | null, minimize_days: bool, minimize_gaps: bool,
  preferred_ranges: [{dia, inicio, fin}], avoided_ranges: [{dia, inicio, fin}],
  dias_bloqueados: [0..6], profesores_preferidos: [str], profesores_evitar: [str],
  creditos_min: 12..16, creditos_max: 12..16, k: 1..50
}
HorarioGuardado = {id, nombre, periodo, nrcs: [str], origen: "manual" | "generado",
                   puntaje: int | null, creado: ISO-8601, detalle?: {...}}
```

Al cambiar de carrera (`PATCH carrera`), la API borra los códigos aprobados que no existen en la nueva malla y los devuelve en `ignoradas`.

## Catálogo y reglas (lectura, sin sesión)

| Método | Ruta | Servicio |
|---|---|---|
| GET | `/api/v1/careers` | `carreras()` |
| GET | `/api/v1/careers/{id}/curriculum` | `malla(id)` |
| GET | `/api/v1/careers/{id}/courses/{codigo}/prerequisites` | `prerrequisitos(id, codigo)` |
| GET | `/api/v1/offerings?term=&course_code=&career=&instructor=` | `oferta(...)` |
| GET | `/api/v1/instructors?term=&q=&course_code=` | `profesores(...)` |
| GET | `/api/v1/offerings/{term}/{nrc}/components?career=&selected=` | `componentes(...)` (`selected` separado por comas) |

## Horarios (con sesión: usan el progreso del perfil)

| Método | Ruta | Servicio |
|---|---|---|
| POST | `/api/v1/schedules/validate` | `{periodo, nrcs}` → `validar_horario(...)` |
| POST | `/api/v1/schedules/generate` | `SolicitudGeneracion` → `generar_horarios(...)` |

```text
SolicitudGeneracion = {
  periodo, requeridas: [codigo], opcionales: [[codigo, prioridad]], fijados: [nrc],
  metodo: "branch_and_bound" | "backtracking", incluir_llenas: bool,
  ...Preferencias          # si falta un campo, se usa el de /me/preferences
}
```

La respuesta incluye `estado` (`optimo` | `parcial`) y `estado_descripcion`. La web muestra los resultados parciales como «válidos, pero puede haber mejores».

## Esquema PostgreSQL sugerido (I2)

```sql
-- Cuentas: las gestiona el módulo de autenticación de I2.
create table profiles (
  user_id uuid primary key references users(id) on delete cascade,
  nickname text not null, career_id text, curriculum_version text,
  english_exempt_level smallint not null default 0 check (english_exempt_level between 0 and 7),
  postgrad_exemption boolean not null default false, class_standing text,
  onboarding_completed boolean not null default false, updated_at timestamptz not null default now());
create table passed_courses (user_id uuid references users(id) on delete cascade, course_code text not null,
  primary key (user_id, course_code));
create table course_equivalences (user_id uuid references users(id) on delete cascade, course_code text not null,
  description text not null, primary key (user_id, course_code));
create table schedule_preferences (user_id uuid primary key references users(id) on delete cascade,
  data jsonb not null);
create table saved_schedules (id uuid primary key, user_id uuid not null references users(id) on delete cascade,
  name text not null, term text not null, origin text not null check (origin in ('manual','generado')),
  score integer, created_at timestamptz not null default now());
create table saved_schedule_sections (schedule_id uuid references saved_schedules(id) on delete cascade,
  nrc text not null, primary key (schedule_id, nrc));

-- Oferta importada (scripts/oferta/normalizar_oferta.py).
create table import_runs (id bigserial primary key, term text not null, source text not null,
  started_at timestamptz not null, finished_at timestamptz not null, sections integer not null);
create table sections (term text not null, nrc text not null, course_code text not null, catalog_code text,
  title text not null, kind text not null, section text not null, credits smallint not null,
  capacity integer not null, enrolled integer not null, place text, link_raw text not null default '',
  import_run bigint references import_runs(id), primary key (term, nrc));
create table section_meetings (term text, nrc text, day smallint check (day between 0 and 6),
  start_minute smallint, end_minute smallint, foreign key (term, nrc) references sections(term, nrc));
create table section_instructors (term text, nrc text, position smallint, name text not null,
  primary key (term, nrc, position), foreign key (term, nrc) references sections(term, nrc));
create table section_links (term text, nrc text, code text, position smallint,
  primary key (term, nrc, code), foreign key (term, nrc) references sections(term, nrc));
create index section_links_code on section_links (term, code);
create table section_restrictions (term text, nrc text, kind text, value text,
  foreign key (term, nrc) references sections(term, nrc));
```

Notas sobre el esquema:
- `section_instructors` guarda solo nombres; nunca correo ni ID Banner. Una sección sin filas es una sección sin docente asignado.
- `section_links` conserva los códigos y su orden; `sections.link_raw` conserva el texto original.

## Asistente académico (propuesta adicional)

Los endpoints `/api/v1/assistant/faq` y `/api/v1/assistant/messages`, las fuentes, el contexto, los errores y la integración futura con un modelo o MCP están en `docs/contratos_asistente.md`.

## Aceptación conjunta

Antes de dar la integración por terminada hay que comprobar contra la API real de I2 lo siguiente:
- `tests/e2e/test_web_cuentas.py`, con `USFQ_API_BASE` apuntando a esa API.
- Dos usuarios no pueden leer ni modificar el progreso ni los horarios del otro: debe responder 404.
- Recargar la página conserva la sesión, la carrera, las materias aprobadas y los horarios guardados.

**Hasta hoy solo se ha comprobado contra el adaptador de prueba.**
