# Seguridad — USFQ Schedule v2 (producto multicarrera)

Revisión defensiva del producto después de PAA. **No es una auditoría de penetración ni una certificación:**
que una herramienta no encuentre fallos no prueba que no existan.
- **Fecha:** 13 de diciembre de 2026, rama `evolucion/b1-infra-seguridad` (Bloque 1).
- **Autor:** I1, con asistencia de Claude. La revisión v1.0 (3 de diciembre) queda resumida en la sección 7.
- **Alcance:** código del repositorio, configuración de Vercel (`vercel.json`), migraciones y roles de
  PostgreSQL/Supabase. **No** se accedió al panel de Vercel ni al proyecto de Supabase de producción
  (los administra I2): lo que depende de ellos está marcado como «acción de I2».

## 1. Modelo de amenazas

| Activo | Amenaza | Actor | Controles (sección 2) |
|---|---|---|---|
| Cuentas y sesiones | Fuerza bruta, robo o fijación de sesión, CSRF | Atacante externo | C1–C5 |
| Progreso, preferencias y horarios | Acceso o modificación por otro usuario (IDOR) | Usuario autenticado | C6, C17 |
| Tablas de usuarios en Supabase | Lectura directa por la **Data API (PostgREST)** con la clave `anon` del proyecto | Atacante externo | **C13** |
| Datos de producción | Un **preview** de Vercel que escribe en la base de producción | Error de operación | **C11** |
| Catálogo publicado | Alteración desde la API; importación sin procedencia o con datos personales | Usuario, error de operación | C9, C14 |
| Base de datos | Inyección SQL; credencial de la API con privilegios de dueño | Atacante que compromete la API | C7, C14 |
| Navegador | XSS por respuestas de Gastón, nombres de horarios o datos del catálogo; *clickjacking* | Usuario o datos de la fuente | C8, **C12** |
| Disponibilidad | Generaciones costosas en paralelo; abuso de Gastón; varias instancias serverless | Usuario o bot | C10, C15 |
| Secretos y datos | Secretos o datos institucionales en Git o en los logs | Error humano o del agente | C16, **C18** |
| Agentes (MCP y Gastón) | Instrucciones para leer perfiles ajenos, ejecutar SQL o escribir | Agente o usuario | C6, C19 |

## 2. Controles

| # | Control | Implementación | Verificación |
|---|---|---|---|
| C1 | Contraseñas | **Argon2id** (`argon2-cffi`, `time_cost=2`, `memory_cost=19456`, `parallelism=1`); mínimo 10 caracteres; verificación contra un hash ficticio si el usuario no existe (tiempo uniforme) | `integration_tests/test_u3_auth.py` |
| C2 | Sesión | Token aleatorio de 32 bytes; en la base solo su SHA-256; cookie `HttpOnly; Secure; SameSite=Lax` de 12 h | `test_u3_auth.py` |
| C3 | Revocación | Logout borra la sesión; el cambio de contraseña revoca **todas** | `test_u3_auth.py` |
| C4 | CSRF y Origin | Token por sesión en `X-CSRF-Token` (`hmac.compare_digest`); toda escritura exige `Origin` igual al origen HTTPS configurado | Aceptación HTTP 13/13 |
| C5 | Límites de autenticación | 10 fallos/min por usuario, 100 por IP, 30 registros/min por IP; huellas HMAC y `pg_advisory_xact_lock`. **Compartidos entre instancias** porque viven en PostgreSQL (`login_attempt`) | `test_u3_auth.py` |
| C6 | Aislamiento entre usuarios | La identidad sale solo de la sesión; todas las consultas de usuario filtran por `user_id`; un recurso ajeno responde 404; Gastón arma el contexto en el servidor | `test_u3_auth.py::test_progress_preferences_and_user_isolation`, `test_u4_academic.py` |
| C7 | Consultas parametrizadas | SQLAlchemy `text()` con parámetros; los únicos nombres de columna dinámicos salen de un diccionario fijo | Revisión de `api/` y `persistence/` |
| C8 | XSS | El frontend escapa todo dato (`esc`) o usa `textContent`; Gastón solo acepta enlaces de dominios de la USFQ y rutas `#/[a-z]+` | E2E «mensaje malicioso» |
| C9 | Validación de entradas | Pydantic `extra='forbid'` con longitudes; `jsonschema` en el MCP; el importador valida formato, procedencia y privacidad | Pruebas de contrato |
| C10 | Límites de generación y Gastón | 5 generaciones/min por usuario y 30 mensajes/min (en PostgreSQL, compartidos); 2 generaciones simultáneas **por instancia** (`SERVER_BUSY`); presupuesto de 400.000 nodos por búsqueda | `test_u4_academic.py` |
| C11 | **Previews aislados (nuevo)** | `api/entorno.py`: en `VERCEL_ENV=preview` la API usa `USFQ_PREVIEW_DATABASE_URL`; si falta (o es la misma URL de producción), **todas** las transacciones empiezan con `SET TRANSACTION READ ONLY` y PostgreSQL rechaza cualquier escritura (`PREVIEW_READ_ONLY`, 503). Los límites de Gastón pasan a memoria en ese modo | `tests/test_infra_seguridad.py`, `integration_tests/test_infra_bloque1.py::PreviewSoloLecturaTest` |
| C12 | **Encabezados HTTP (nuevo)** | CSP sin scripts en línea ni `eval`, `frame-ancestors 'none'`, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP/CORP y HSTS. Iguales en FastAPI, `vercel.json` (CDN) y `deploy/nginx.conf`. Se quitó el único manejador en línea (`onerror` del logo) | `tests/test_infra_seguridad.py::EncabezadosTest` |
| C13 | **RLS y Data API de Supabase (nuevo)** | Migración `0005_rls_supabase`: RLS en todas las tablas, política que excluye a `anon` y `authenticated`, revocación de sus privilegios y de los privilegios por defecto. El acceso sigue decidido por los GRANT de cada rol | `test_infra_bloque1.py::RlsYRolesTest` |
| C14 | **Roles separados (ampliado)** | Ver tabla «Roles». Nuevo `usfq_importador`; rollback en `persistence/sql/rollback_roles.sql` | `test_rol_api.py`, `RlsYRolesTest` |
| C15 | Base no disponible | Error de conexión → 503 `DATABASE_NOT_READY` (antes 500); error inesperado → 500 `INTERNAL_ERROR` sin traza | Prueba de humo local (sección 3) |
| C16 | Secretos fuera de Git | `.env`, `data/privado/` y `data/cache/` ignorados; `.env.example` sin valores; CI con credenciales sintéticas | Sección 3 |
| C17 | Puntaje no falsificable | El puntaje de un horario generado se firma con HMAC | `test_u4_academic.py` |
| C18 | **Logs sin datos personales (nuevo)** | `api/observabilidad.py` registra solo campos de una lista blanca: plantilla de ruta (no la URL), estado, duración, código de error e ID de solicitud. Nunca usuario, IP, cookies, cuerpos, NRC elegidos ni texto de excepciones | `tests/test_infra_seguridad.py::ObservabilidadTest` |
| C19 | MCP de solo lectura | Rol `usfq_mcp_lectura`, stdio, `default_transaction_read_only`, sin HTTP remoto | `tests/mcp/` |

### Roles de PostgreSQL

| Uso | Rol | Puede | No puede |
|---|---|---|---|
| Migraciones (`alembic`) | Dueño del esquema (`postgres` en Supabase) | DDL | — (se usa solo al migrar) |
| Importador académico | **`usfq_importador`** (`persistence/sql/rol_importador.sql`, nuevo) | Leer y escribir el catálogo, registrar importaciones y fallos; leer **solo** la columna `user_profile.career_code` (bloque 2: rechaza catálogos que quiten una carrera en uso) | Usuarios, sesiones, progreso, otras columnas del perfil, DDL, `TRUNCATE` |
| FastAPI | **`usfq_api`** (`persistence/sql/rol_api.sql`) | Leer el catálogo; DML en las 9 tablas de usuario | DDL, `TRUNCATE`, catálogo, importaciones, `alembic_version` |
| MCP | `usfq_mcp_lectura` (`servidor_mcp/sql/rol_lectura.sql`) | `SELECT` en `catalog_snapshot` y `curriculum_snapshot`, solo lectura | Todo lo demás |
| Data API de Supabase | `anon`, `authenticated` | **Nada** tras `0005_rls_supabase` | — |

**¿Usa producción el rol `usfq_api`?** No se pudo comprobar desde el repositorio: no hay acceso al panel
de Vercel ni a Supabase. La consulta para comprobarlo y el procedimiento de adopción y rollback están en
[`despliegue.md`](despliegue.md#roles-de-mínimo-privilegio) (acción de I2). Las pruebas de los tres roles
corren en CI contra PostgreSQL 16 aislado.

### RLS: qué se adoptó y qué no

- **Adoptado:** RLS como barrera contra la Data API de Supabase (C13). Es la amenaza concreta de este
  despliegue: PostgREST expone `public` a la clave `anon`, que es pública por diseño en Supabase.
- **Evaluado y no adoptado (todavía):** políticas por usuario (`user_id = current_setting('app.user_id')`).
  Exigirían fijar la identidad en cada transacción (`SET LOCAL`) antes de leer la sesión, que es justo la
  consulta que determina la identidad; con `NullPool` y el pooler en modo transacción es viable, pero
  cambia todas las consultas de usuario. El aislamiento sigue garantizado por el backend (C6) y probado.
  Queda como mejora con su propio PR y pruebas.

### Varias instancias en Vercel

Vercel puede ejecutar varias instancias de la función a la vez. Los límites de C5 y C10 que viven en
PostgreSQL **ya son compartidos**. El semáforo de 2 generaciones simultáneas es por instancia: acota CPU y
memoria de cada instancia, que es su propósito; el límite global por usuario lo da la ventana de 5
generaciones por minuto en PostgreSQL. La caché de catálogos (Bloque 2) es por instancia y solo guarda
snapshots publicados, que son inmutables y no contienen datos de usuarios.

## 3. Pruebas y revisiones de esta versión (13 de diciembre de 2026)

| Revisión | Resultado |
|---|---|
| `pip-audit` (2.x) sobre `requirements.txt`, `-u2`, `-u3` y `-mcp` | 0 vulnerabilidades conocidas |
| Suite unitaria (`scripts/run_unittest_ci.py`) | Base de regresión: 263/263 en `main` antes de los cambios; resultados del bloque en el PR |
| Prueba de humo local de la capa HTTP con la base inaccesible | `/health` 200 con CSP e `X-Request-ID`; `/ready` y `/api/v1/careers` → 503 `DATABASE_NOT_READY`; escritura con `Origin` ajeno → 403; purga sin secreto → 404; logs con plantilla de ruta (`/api/v1/me/schedules/{schedule_id}`) |
| Integración con PostgreSQL (RLS, roles, preview, caché, consultas) | En CI (`u2-postgres.yml`); el entorno local no tiene PostgreSQL ni Docker |
| B3 · límites del generador | `tiempo_maximo_ms` acotado a 500–10000 por Pydantic. Presupuesto de nodos y tiempo (`_Presupuesto`), sugerencias con tope total de 4 s. Los límites de concurrencia y frecuencia de v1.0 no cambian |
| B4 · contexto de Gastón | El contexto personal sale de la sesión. `conversacion.ultima_carrera` se valida por formato y lo inválido se descarta (`tests/test_b4_gaston.py`). Un `contexto` forjado en el cuerpo da 422 (`integration_tests/test_u4_academic.py`, en CI). Ninguna sugerencia ni guardado se aplica sin clic y confirmación |
| B5 · interfaz | Sin manejadores en línea, compatible con la CSP (`tests/test_b5_diseno.py`). Los enlaces externos llevan `rel="noopener noreferrer"`. El `.ics` se genera en el navegador, sin enviar el horario a terceros. Las fechas del período las escribe el estudiante |

## 4. Riesgos residuales

| Riesgo | Mitigación | Estado |
|---|---|---|
| Producción podría seguir usando la credencial del dueño para la API | `usfq_api` listo, probado y documentado | Adopción: acción de I2 |
| La migración `0005` no está aplicada en producción | Procedimiento y verificación en `despliegue.md` | Acción de I2 |
| Previews sin base propia no permiten probar flujos con cuenta | Solo lectura por diseño; crear una base/rama de Supabase para previews | Acción de I2 (opcional) |
| Límites por IP detrás de un proxy que no sea Vercel | Solo se confía en `x-vercel-forwarded-for` en Vercel | Aceptado |
| Ataques distribuidos de fuerza bruta | Límites por usuario e IP; Argon2id | Fuera del alcance |
| Filtros de privacidad del importador incompletos | Revisión humana; modo autorizado exige procedencia | Aceptado |
| Dependencias con avisos nuevos | Versiones fijas; `pip-audit` antes de cada release | Recurrente |

## 5. Limitaciones de esta revisión

- Sin pruebas de penetración ni de carga contra producción; solo se ejecutaron pruebas defensivas en
  entornos propios (máquina local y CI).
- No se revisaron la configuración del panel de Vercel (protección de previews, variables por entorno)
  ni la de Supabase (plan, backups, red): se documentan las comprobaciones para I2.
- No se usó un escáner de secretos dedicado; el escaneo de la v1.0 cubrió todo el historial con
  expresiones regulares.

## 6. Cómo reportar un problema

Abrir un *issue* privado o escribir a los integrantes; no publicar datos de usuarios ni secretos en el issue.

## 7. Revisión v1.0 (3 de diciembre de 2026), resumen

Escaneo de secretos en 276 revisiones (0 reales), `pip-audit` con 6 avisos de Starlette 0.50.0
corregidos con FastAPI 0.135.4 y Starlette 1.10.0, rol `usfq_api` 3/3, MCP 14/14 contra PostgreSQL,
integración 28/28 y aceptación 13/13. Detalle en el historial de Git de este archivo.
