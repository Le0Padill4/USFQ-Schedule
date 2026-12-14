# Despliegue y operación — Vercel + Supabase

Infraestructura definitiva: **Vercel** (web estática y FastAPI como función Python) y **Supabase**
(PostgreSQL). Docker Compose queda solo como herramienta opcional de desarrollo y pruebas. No se usa
homelab, Tailscale ni servidores personales (los archivos `compose.tailscale.yml` y
`deploy/Caddyfile.tailscale` se retiraron; siguen en el historial de Git).

## Entornos

| Entorno | Dónde | Base de datos | Escritura |
|---|---|---|---|
| `development` | Máquina local (`servidor_dev.py` en memoria, o `uvicorn api.main:app`) | Local o ninguna | Sí |
| `test` | CI (GitHub Actions) | PostgreSQL 16 desechable por job | Sí |
| `preview` | Vercel, cada PR | `USFQ_PREVIEW_DATABASE_URL` (base o rama propia) | Solo si hay base propia; si no, **solo lectura** |
| `production` | Vercel, `main` | Supabase de producción | Sí |

`api/entorno.py` deduce el entorno de `VERCEL_ENV` (o de `USFQ_ENVIRONMENT`). En un preview sin base propia
—o con la misma URL que producción— cada transacción abre con `SET TRANSACTION READ ONLY`: PostgreSQL
rechaza registros, sesiones, progreso y horarios (`503 PREVIEW_READ_ONLY`), pero el catálogo se puede leer.

### Variables de entorno en Vercel

| Variable | Production | Preview | Nota |
|---|---|---|---|
| `USFQ_DATABASE_URL` | URL del pooler de Supabase con `usfq_api` | (heredada o la misma) | `postgresql+psycopg://usfq_api.<ref>:<clave>@<pooler>:6543/postgres` |
| `USFQ_PREVIEW_DATABASE_URL` | — | URL de una base **distinta** | Opcional; sin ella el preview es de solo lectura |
| `USFQ_ALLOWED_ORIGIN` | `https://usfq-schedule.vercel.app` | Lo fija `main.py` con `VERCEL_URL` | |
| `USFQ_RATE_SECRET` | 32+ bytes aleatorios | Otro valor | Nunca el mismo en preview |
| `USFQ_CATALOG_MODE` / `USFQ_ACADEMIC_TERM` | `authorized` / `202620` | Igual | |
| `CRON_SECRET` | 32+ caracteres aleatorios | — | Habilita la purga diaria (ver abajo) |
| `USFQ_LOG_LEVEL` | `INFO` | `INFO` | Opcional |

### Conexiones serverless

- `NullPool`: cada invocación abre y cierra su conexión; no quedan conexiones ociosas entre invocaciones.
- Usar el **pooler de Supabase en modo transacción** (puerto 6543). Por eso `prepare_threshold=None`
  (psycopg no prepara sentencias, que no sobreviven a un pooler en modo transacción).
- `connect_timeout=10`; el rol `usfq_api` tiene `statement_timeout=30s` e
  `idle_in_transaction_session_timeout=60s`.
- El catálogo de servicio se construye una vez por snapshot y por instancia (caché LRU de 2 snapshots).

## Migraciones

Vercel **no** ejecuta migraciones al desplegar. Se aplican a mano, con el dueño del esquema, **antes** de
fusionar código que las necesite:

```bash
USFQ_DATABASE_URL='postgresql+psycopg://postgres:<clave>@db.<ref>.supabase.co:5432/postgres' alembic upgrade head
```

En PowerShell:

```powershell
$env:USFQ_DATABASE_URL='postgresql+psycopg://postgres:<clave>@db.<ref>.supabase.co:5432/postgres'; alembic upgrade head
```

**Antes de fusionar**, comprueba la migración en la base que usa producción. El `<ref>` está en
`USFQ_DATABASE_URL` de Vercel → Settings → Environment Variables → Production, y la comprobación se hace en el
editor SQL de **ese** proyecto de Supabase:

```sql
SELECT version_num FROM alembic_version;  -- la última migración que el código necesita
```

Al desplegar B2 a B5 (13 de diciembre de 2026), la base de producción seguía en `0004_users`. `/ready` respondió `503 SCHEMA_NOT_READY`, y la lista de horarios guardados falló hasta aplicar la 0006. `alembic upgrade head --sql` solo imprime el SQL; no lo aplica.

| Migración | Cambio | Riesgo en producción |
|---|---|---|
| `0005_rls_supabase` | RLS + política en todas las tablas; revoca `anon`/`authenticated` | Ninguno si la API usa el dueño o `usfq_api`. Ver «Comprobaciones» |
| `0006_oferta_equivalente` | Columna generada `catalog_snapshot.offer_digest` (md5 de la oferta) + índice | Reescribe `catalog_snapshot` (pocas filas, bloqueo breve). **Aplicar antes de desplegar el bloque 2**: sin ella `/ready` responde `SCHEMA_NOT_READY` y fallan los horarios guardados. Rollback: `alembic downgrade 0005_rls_supabase` |
| `0007_plataforma` | Tablas nuevas con RLS: códigos de recuperación, planes de carrera, reportes de estudiantes, `app_role` (administradores) y `admin_audit`. Funciones `SECURITY DEFINER` para publicar un snapshot ya validado y leer el conteo de fallos de importación, solo para administradores. Si `usfq_api` existe, recibe sus permisos | Solo crea tablas y funciones; no toca datos. **No bloquea el despliegue**: sin ella `/ready` sigue en 200 con `"plataforma": false`, y solo las funciones nuevas responden `503 FEATURE_NOT_READY`. Rollback: `alembic downgrade 0006_oferta_equivalente` (borra esas tablas y sus datos) |

### Aplicar la 0007 y nombrar administradores

```powershell
$env:USFQ_DATABASE_URL = '<URL del dueño, pooler en modo sesión (5432)>'
alembic current          # debe decir 0006_oferta_equivalente
alembic upgrade head     # 0007_plataforma
psql $env:ADMIN_URL -v ON_ERROR_STOP=1 -v clave="$env:USFQ_API_DB_PASSWORD" -f persistence/sql/rol_api.sql   # solo si la API usa usfq_api
```

Después, `https://usfq-schedule.vercel.app/ready` debe mostrar `"plataforma": true`, sin volver a desplegar.

**Administradores.** La aplicación no puede conceder administración, para que nadie se la dé a sí mismo. Se concede como dueño, con un usuario que ya exista:

```sql
INSERT INTO app_role(user_id, role) SELECT id, 'admin' FROM app_user WHERE username = '<usuario>';
-- Retirar: DELETE FROM app_role WHERE user_id = (SELECT id FROM app_user WHERE username = '<usuario>');
```

### Comprobaciones antes y después de `0005`

```sql
-- ¿Con qué rol se conecta hoy la API? (ejecutar mientras la app recibe tráfico)
SELECT usename, application_name, count(*) FROM pg_stat_activity WHERE datname = current_database() GROUP BY 1,2;
-- Después: todas las tablas con RLS y la política creada
SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' AND NOT relrowsecurity;  -- 0 filas
SELECT count(*) FROM pg_policies WHERE policyname = 'usfq_roles_de_aplicacion';
-- La Data API ya no ve usuarios (desde el editor SQL de Supabase)
SET ROLE anon; SELECT count(*) FROM app_user;  -- debe fallar con permission denied
RESET ROLE;
```

Rollback: `alembic downgrade 0004_users` (desactiva RLS y borra las políticas). No vuelve a conceder
privilegios a `anon`/`authenticated`, a propósito.

## Roles de mínimo privilegio

Orden de adopción (I2), sin cortar el servicio:

1. `alembic upgrade head` con el dueño.
2. Crear los roles (idempotente; contraseñas nuevas, fuera de Git):
   ```bash
   psql "$ADMIN_URL" -v ON_ERROR_STOP=1 -v clave="$USFQ_API_DB_PASSWORD" -f persistence/sql/rol_api.sql
   psql "$ADMIN_URL" -v ON_ERROR_STOP=1 -v clave="$USFQ_IMPORTER_DB_PASSWORD" -f persistence/sql/rol_importador.sql
   psql "$ADMIN_URL" -v ON_ERROR_STOP=1 -v clave="$USFQ_MCP_DB_PASSWORD" -f servidor_mcp/sql/rol_lectura.sql
   ```
3. Probar la URL de `usfq_api` desde la máquina de I2: `USFQ_DATABASE_URL=<url usfq_api> python -c "..."`
   o con un preview que tenga `USFQ_PREVIEW_DATABASE_URL` apuntando a una copia.
4. Cambiar `USFQ_DATABASE_URL` de Production en Vercel a la URL de `usfq_api` y volver a desplegar.
5. Verificar `GET /ready` (200, `snapshot` publicado) y un inicio de sesión.

Rollback: devolver `USFQ_DATABASE_URL` a la URL anterior, redeplegar y, si se quiere retirar los roles,
`psql "$ADMIN_URL" -f persistence/sql/rollback_roles.sql`.

## Respaldos y restauración

El plan de Supabase determina los backups automáticos y su retención (verificar en *Project Settings →
Database → Backups*; no se asume ninguno). Independientemente del plan, antes de cada migración o
importación:

```bash
pg_dump "$ADMIN_URL_LIBPQ" --format=custom --no-owner --no-privileges --file "usfq-$(date -u +%Y%m%dT%H%MZ).dump"
```

El archivo contiene hashes de contraseñas y progreso de estudiantes: guardarlo cifrado y fuera de Git.
Restauración de prueba (en un proyecto o base **distinta**, nunca sobre producción):

```bash
pg_restore --no-owner --no-privileges --dbname "$BASE_DE_PRUEBA" usfq-<fecha>.dump
USFQ_DATABASE_URL=<base de prueba> alembic current   # debe mostrar la revisión esperada
```

## Mantenimiento programado

`vercel.json` declara un cron diario (09:00 UTC) a `GET /api/v1/internal/maintenance/purge`. Vercel envía
`Authorization: Bearer $CRON_SECRET`; sin `CRON_SECRET` configurado (32+ caracteres) el endpoint responde
404. Borra sesiones vencidas e intentos de más de 24 h. En un preview de solo lectura no borra nada.

## Observabilidad

Cada solicitud escribe una línea JSON en los logs de la función (Vercel → *Logs*):

```json
{"evento":"solicitud","id_solicitud":"…","metodo":"POST","ruta":"/api/v1/schedules/generate","estado":200,"duracion_ms":812.4,"entorno":"production"}
```

| Evento | Para qué | Campos |
|---|---|---|
| `solicitud` | Errores de API y tiempos de respuesta | `ruta` (plantilla), `estado`, `duracion_ms`, `codigo` |
| `generacion` | Tiempo de generación de horarios | `duracion_ms`, `resultado` (`optimo`/`parcial`/`error`), `horarios`, `materias`, `nodos` |
| `catalogo` | Carga del catálogo por instancia | `snapshot`, `construccion_ms`, `carreras`, `secciones` |
| `disponibilidad` | Catálogo no publicado o base caída en `/ready` | `resultado`, `excepcion` (solo el tipo) |
| `base_de_datos_no_disponible` | Problemas de conexión | `excepcion` (solo el tipo) |
| `error_no_controlado` | Fallos inesperados | `ruta`, `excepcion` (solo el tipo) |

Los fallos de importación siguen en la tabla `import_failure` (solo la categoría). La respuesta lleva
`X-Request-ID` y `Server-Timing` para correlacionar un error reportado con su línea de log. Nunca se
registran usuarios, IP, cookies, cuerpos, NRC ni el texto de las excepciones.

## Docker Compose (opcional)

`compose.u4.yml` sigue sirviendo para pruebas locales y para el E2E del CI con PostgreSQL real. No es
infraestructura de producción.
