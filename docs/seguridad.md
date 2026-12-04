# Seguridad — USFQ Schedule v1.0

Revisión final, centrada en los requisitos de PAA y en los riesgos reales del proyecto. **No es una auditoría de seguridad de producción.**
- **Fecha y versión:** 3 de diciembre de 2026, sobre la rama `release/v1.0`.
- **Autor:** I1, con asistencia de Claude.

## 1. Modelo de amenazas

| Activo | Amenaza | Actor |
|---|---|---|
| Cuentas y sesiones | Fuerza bruta, robo de sesión, CSRF, fijación | Atacante externo |
| Progreso, preferencias y horarios de un usuario | Acceso o modificación por otro usuario (IDOR) | Usuario autenticado malicioso |
| Catálogo publicado | Alteración de la oferta o de la malla por la API; importación con datos personales o sin procedencia | Usuario o error de operación |
| Base de datos | Inyección SQL; credencial de la API con privilegios de dueño | Atacante que compromete la API |
| Navegador | XSS por respuestas de Gastón, nombres de horarios o datos del catálogo | Usuario malicioso o datos de la fuente |
| Disponibilidad | Generaciones costosas en paralelo; abuso del asistente; trabajos del MCP que siguen corriendo tras un timeout | Usuario o agente |
| Secretos y datos | Secretos o datos institucionales en Git; datos enviados a terceros | Error humano o del agente |
| Agentes (MCP y Gastón) | Instrucciones maliciosas para leer perfiles ajenos, ejecutar SQL o escribir | Agente o usuario |

## 2. Controles implementados

| Control | Implementación | Verificación |
|---|---|---|
| Contraseñas | **Argon2id** (`argon2-cffi`, `time_cost=2`, `memory_cost=19456`, `parallelism=1`), con un mínimo de 10 caracteres | `integration_tests/test_u3_auth.py` |
| Sesión | Token aleatorio de 32 bytes; en la base se guarda solo su SHA-256. Cookie `HttpOnly; Secure; SameSite=Lax` de 12 h. Logout y cambio de contraseña revocan sesiones | `test_u3_auth.py`, aceptación 13/13 |
| CSRF | Token por sesión en `X-CSRF-Token`, comparado con `hmac.compare_digest` y con formato validado | Aceptación HTTP, `test_u4_academic.py::test_assistant_length_and_csrf` |
| Origin | Toda escritura exige `Origin` igual al origen HTTPS configurado. La app no arranca sin un origen `https` válido y un secreto de al menos 32 bytes | Aceptación HTTP |
| Aislamiento entre usuarios | La identidad sale de la sesión; un recurso ajeno responde 404; el contexto de Gastón se arma en el servidor | `test_u4_academic.py::test_generate_save_owner_and_catalog_version`, aislamiento en `test_i1_asistente.py` |
| Validación de entradas | Pydantic con `extra='forbid'` y longitudes máximas; `jsonschema` (Draft 2020-12) en el MCP; el importador valida procedencia, formato y privacidad | Pruebas de contrato, 17 casos MCP |
| Consultas parametrizadas | SQLAlchemy `text()` con parámetros enlazados; no hay SQL concatenado con datos del usuario | Revisión de `api/` y `persistence/` |
| XSS | El frontend escribe datos con `textContent`; los enlaces de fuentes de Gastón solo se aceptan de dominios de la USFQ; sus acciones solo aceptan rutas `#/[a-z]+` | E2E «mensaje malicioso» en `test_asistente.py` |
| Límites de autenticación | 10 fallos por minuto por usuario y 100 por IP; 30 registros por minuto por IP. Usa huellas HMAC y bloqueo transaccional (`pg_advisory_xact_lock`) | `test_u3_auth.py`, escenario 13 de aceptación |
| Límites de generación y asistente | 5 generaciones por minuto por usuario y 2 simultáneas por proceso (`SERVER_BUSY`); 30 mensajes por minuto en el asistente | `test_u4_academic.py::test_generation_rate_limit` |
| Puntaje no falsificable | El puntaje de un horario generado se firma con HMAC; un puntaje alterado da 422 | `test_u4_academic.py` |
| Concurrencia del MCP | `Cupos` y `_Trabajo` mantienen el cupo ocupado hasta que el hilo termina de verdad, también tras un `TIMEOUT`; la espera está acotada (10 s, 16 en cola) y responde `SERVER_BUSY` | `tests/mcp/test_concurrencia_mcp.py` (5/5, estable) |
| MCP de solo lectura | Rol `usfq_mcp_lectura`: `SELECT` en 2 tablas, `default_transaction_read_only`, `statement_timeout` de 10 s y 8 conexiones. stdio por defecto; HTTP solo en loopback con un indicador de pruebas | `test_protocolo_mcp.py` (14/14); lectura de 6 tablas de usuario denegada |
| **Permisos mínimos de la API (nuevo en v1.0)** | Rol `usfq_api` (`persistence/sql/rol_api.sql`): `SELECT` en el catálogo y DML solo en las 9 tablas de usuario. Sin DDL, sin `TRUNCATE` y sin acceso a importaciones ni a `alembic_version` | `integration_tests/test_rol_api.py`; aceptación 13/13 y E2E con la API conectada como `usfq_api` |
| Errores controlados | Códigos uniformes sin trazas; `hide_parameters=True` en SQLAlchemy | Pruebas de contrato |
| Gastón | Sin modelo de lenguaje ni servicios externos; rechaza pedidos de contraseñas, tokens, SQL y perfiles ajenos; no guarda nada sin confirmación | `test_i1_asistente.py`, `test_i1_gaston.py` |
| Secretos fuera de Git | `.env` y `data/privado/` ignorados; `.env.example` sin valores; el CI usa credenciales sintéticas de un solo uso | Escaneo de la sección 3 |
| Datos institucionales | El catálogo con docentes vive fuera de Git; el modo autorizado exige procedencia oficial; `/data/` está bloqueado en FastAPI y nginx | `integration_tests/test_catalogo_funcional.py` |

### Roles de PostgreSQL

| Uso | Rol | Privilegios |
|---|---|---|
| Migraciones (`alembic`) e importador | Dueño del esquema (`usfq` en Compose) | DDL y escritura del catálogo; se ejecuta una vez por despliegue o importación |
| FastAPI | **`usfq_api`** (recomendado) | Lectura del catálogo y DML de usuario |
| MCP | `usfq_mcp_lectura` | `SELECT` en `catalog_snapshot` y `curriculum_snapshot`, solo lectura |

**Pendiente de I2.** `compose.u4.yml` y producción todavía conectan la API con la misma URL que las migraciones. Para adoptar el rol hay que:
1. ejecutar `psql "$ADMIN_URL" -v clave=… -f persistence/sql/rol_api.sql` después de cada `alembic upgrade head`;
2. dar a la API una URL con `usfq_api`.

No se cambió la configuración de Compose ni de Vercel, para no interferir con el despliegue que administra I2.

## 3. Pruebas y revisiones realizadas (3 de diciembre de 2026)

| Revisión | Resultado |
|---|---|
| Escaneo de secretos en las 276 revisiones de todas las ramas (llaves privadas; tokens de GitHub, AWS, OpenAI, Anthropic, Slack y Google; JWT; URL de base de datos con contraseña) | 0 secretos reales. Solo aparecen marcadores (`<clave>`, `schedule:schedule`) y contraseñas sintéticas de CI. No hay archivos `.env`, `.pem` ni `.key` versionados |
| `pip-audit` sobre `requirements.txt`, `-u2`, `-u3` y `-mcp` | Antes: 6 avisos de **Starlette 0.50.0** (GHSA-86qp-5c8j-p5mr, GHSA-jp82-jpqv-5vv3, GHSA-82w8-qh3p-5jfq, GHSA-wqp7-x3pw-xc5r, GHSA-x746-7m8f-x49c y el duplicado PYSEC). Impacto bajo, porque la app no usa formularios, `HTTPEndpoint` ni `StaticFiles` en Windows. **Corregido** con FastAPI 0.135.4 y Starlette 1.10.0: 0 vulnerabilidades conocidas |
| Rol de la API | 3/3 en `test_rol_api.py`: atributos del rol, flujo completo y 10 operaciones prohibidas con SQLSTATE 42501 |
| Rol del MCP | 14/14 en el protocolo contra PostgreSQL; `app_user`, `user_session`, `user_profile`, `user_passed_course`, `saved_schedule` y `login_attempt` responden `permission denied` |
| Integración PostgreSQL con las dependencias nuevas | 28/28 en una base limpia |
| Aceptación HTTP y E2E con FastAPI + PostgreSQL | 13/13, `test_web_cuentas` y `test_asistente` OK, tanto en modo autorizado como conectado como `usfq_api` |

## 4. Riesgos residuales

| Riesgo | Mitigación actual | Estado |
|---|---|---|
| Producción y Compose usan la credencial del dueño para la API | El rol `usfq_api` está listo y probado | Adopción pendiente de I2 |
| Los límites por IP detrás de un proxy no-Vercel se comparten por la IP del proxy | No se confía en `X-Forwarded-For`, salvo en Vercel | Aceptado |
| La purga de sesiones e intentos vencidos no está programada | `python -m api.maintenance` existe | Operación manual |
| Ataques distribuidos de fuerza bruta | Límites por usuario e IP; Argon2id | Fuera del alcance |
| Los filtros de privacidad del importador no detectan todo dato personal | Revisión humana de las fuentes; el modo autorizado exige procedencia | Aceptado y documentado |
| El HTTP del MCP no tiene autenticación | Deshabilitado salvo en loopback con un indicador de pruebas | Aceptado |
| Las dependencias pueden recibir avisos nuevos | Versiones fijas; `pip-audit` documentado | Revisar antes de cada release |

## 5. Limitaciones de esta revisión

- **Herramientas:** no se usó un escáner de secretos dedicado (gitleaks), porque la descarga del binario no estaba permitida en el entorno. Se usó un escaneo por expresiones regulares sobre todo el historial, con los patrones de la tabla.
- **Infraestructura de producción:** no se revisaron Vercel, Supabase ni el homelab; los administra I2.
- **Alcance de las pruebas:** no hubo pruebas de carga ni de penetración.
