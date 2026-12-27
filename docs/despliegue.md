# Despliegue y operación de USFQ Schedule v4.0

El destino es [USFQ Schedule](https://usfq-schedule.vercel.app) en Vercel, con PostgreSQL administrado
en Supabase. El frontend estático y la función Python comparten origen. El despliegue de código,
la migración de la base, la publicación del catálogo y la configuración del cron son operaciones
independientes. Registra cada resultado junto al SHA, el entorno y la fecha de la comprobación.

## Entornos

| Entorno | Ejecución | Base y permisos |
|---|---|---|
| Desarrollo | Adaptador en memoria o FastAPI local | Datos sintéticos. El adaptador no valida RLS ni migraciones |
| Pruebas | GitHub Actions y Compose opcional | PostgreSQL efímero, archivos de prueba y certificados locales |
| Preview | Despliegue del PR | Escritura solo con una base de pruebas aislada. En caso contrario, transacciones de solo lectura |
| Producción | Despliegue de `main` en Vercel | Supabase con esquema `usfq_schedule_private` y rol de aplicación `usfq_schedule_api` |

`api/entorno.py` fuerza el entorno de preview cuando Vercel lo indica. Si falta
`USFQ_PREVIEW_DATABASE_URL` o la candidata tiene el mismo hostname y ruta que la URL base,
cada transacción comienza con `SET TRANSACTION READ ONLY`. Las escrituras bloqueadas devuelven
503 `PREVIEW_READ_ONLY`. Esta comparación no identifica dos alias distintos de la misma base.
Comprueba el proyecto y la rama reales antes de habilitar escritura. Mantén aislados los secretos
y evita conceder credenciales de producción a compilaciones de terceros.

### Variables de entorno en Vercel

| Variable | Configuración |
|---|---|
| `USFQ_DATABASE_URL` | URL `postgresql+psycopg` del rol de aplicación, con el esquema privado como esquema efectivo. Nunca uses el dueño para servir tráfico |
| `USFQ_PREVIEW_DATABASE_URL` | Solo para preview con una base independiente, datos sintéticos y rol propio |
| `USFQ_ALLOWED_ORIGIN` | `https://usfq-schedule.vercel.app` sin barra final. En preview el punto de entrada `main.py` usa el hostname validado de `VERCEL_URL` |
| `USFQ_RATE_SECRET` | Al menos 32 bytes aleatorios. Un valor distinto por entorno. Rotarlo invalida comprobantes de puntaje anteriores y cambia las claves de límites |
| `USFQ_CATALOG_MODE` | `authorized` para el catálogo funcional. `synthetic` para fixtures de prueba |
| `USFQ_ACADEMIC_TERM` | Período publicado que se quiere servir. El valor predeterminado es `202620` |
| `CRON_SECRET` | Secreto exclusivo del cron, de al menos 32 caracteres. Si falta, la purga no funciona |
| `USFQ_LOG_LEVEL` | `INFO` por defecto. Verifica retención y acceso a los registros por entorno |

Conserva las credenciales en el gestor de secretos. No copies valores a tickets, PR, argumentos de
procesos, capturas ni historiales de terminal. Tras cambiar variables, despliega y verifica la revisión
correcta. La aplicación no proporciona un endpoint para revelar la configuración sensible.

### Conexiones serverless

En Vercel se usa `NullPool`, `connect_timeout=10` y `prepare_threshold=None` para el pooler de
Supabase en modo transacción. Configura el esquema predeterminado del rol y comprueba qué esquema
resuelve una conexión nueva. Evita depender de un cambio de sesión que el pooler podría no conservar.
La caché de cada proceso contiene hasta dos catálogos por conexión, id y huella. La publicación se
consulta de nuevo por petición. Los límites y las mediciones se detallan en
[infraestructura v3](infraestructura_v3.md).

## Migraciones

**La revisión objetivo es `0012_perfil_doble`.** Vercel no ejecuta Alembic. Aplica las revisiones
autorizadas antes de promover el código que usa las tablas nuevas. Usa una conexión administrativa
directa o el pooler en modo sesión, desde un entorno controlado. El rol de ejecución web sigue separado.

| Revisión | Cambio y comprobación |
|---|---|
| `0005_rls_supabase` | RLS sobre tablas de la aplicación y cierre del acceso de `anon` y `authenticated` |
| `0006_oferta_equivalente` | Agrega `catalog_snapshot.offer_digest` y su índice. El esquema mínimo de `/ready` comprueba esta capacidad |
| `0007_plataforma` | Recuperación, planes, reportes, roles, auditoría y funciones administrativas. Las funciones fijan el esquema activo y `pg_temp`. Verifica los permisos específicos del esquema privado |
| `0008_enlaces_actividad` | Crea `schedule_share` y `daily_activity` con RLS. Añade ocho índices sobre sesiones, horarios, secciones guardadas, perfil, auditoría, caducidad de enlaces e intentos |
| `0009_simulaciones` | Marca simulaciones privadas con `schedule_simulation` y permite solo lectura e inserción al rol de la API |
| `0010_semestre` | Crea `semester_workspace` por usuario y período con RLS, revisión y borrado en cascada |
| `0011_horario_doble` | Crea `schedule_dual` con RLS y borrado en cascada al eliminar el horario. La API solo lee e inserta. Aplicar antes de desplegar el listado y la exportación de horarios |
| `0012_perfil_doble` | Crea `profile_dual` con RLS, revisión e historial por pareja y borrado en cascada junto a la cuenta. La API puede leer, insertar y actualizar |

### Preparación

1. Comprueba autorización de I2, proyecto, base, esquema y revisión de destino. Verifica el respaldo
   y la restauración aislada antes de modificar datos. Anota la versión anterior del código y de la base.
2. Prueba primero en una copia aislada con los roles equivalentes. La creación de índices de 0008
   es transaccional y puede bloquear escrituras. Estima el tiempo en la copia y elige una ventana segura.
3. Inyecta la URL de administración únicamente en el proceso de migración. Asegura que el
   `search_path` efectivo de esa misma conexión resuelva primero `usfq_schedule_private`.
   Verifica el nombre de esquema antes de leer la versión. Si el esquema o el historial no coinciden,
   detén el cambio y revisa la configuración. Evita inicializar un segundo historial en `public`.

```sql
SELECT current_schema(), current_setting('search_path');
SELECT version_num FROM usfq_schedule_private.alembic_version;
```

Desde la revisión del repositorio que se va a publicar, compara la cabeza de Alembic con la versión en
línea. El siguiente bloque solo consulta el estado.

```bash
alembic heads
alembic current
```

### Aplicación y validación

- Si la base parte de 0006, ejecuta la revisión 0007 en línea y aplica los permisos de
  [plataforma_privada.sql](../persistence/sql/plataforma_privada.sql) en la misma transacción
  administrativa. El script usa `SET LOCAL` y requiere el rol `usfq_schedule_api` ya aprovisionado.
  Si parte de 0007, revisa las concesiones antes de avanzar. El SQL generado fuera de línea para 0007
  supone `public` y resulta inadecuado para esta instalación.
- Con el rol de la API presente y la revisión previa comprobada, el objetivo explícito es
  `alembic upgrade 0012_perfil_doble` en la conexión autorizada. Las revisiones conceden acceso a las
  nuevas tablas a los roles de API presentes al ejecutar la migración. Si un rol se creó después,
  comprueba y corrige sus permisos antes de la promoción.
- Vuelve a consultar `alembic current`, la tabla de versión calificada por esquema, la presencia de
  las relaciones y la cobertura de RLS. Contrasta el resultado con la [migración](../persistence/migrations/versions/0008_enlaces_actividad.py).
  Deben existir las seis tablas, todas con RLS, y los ocho índices indicados.

```sql
SELECT c.relname, c.relrowsecurity
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'usfq_schedule_private'
  AND c.relname IN ('schedule_share', 'daily_activity', 'schedule_simulation', 'semester_workspace', 'schedule_dual', 'profile_dual') AND c.relkind = 'r';

SELECT indexname FROM pg_indexes
WHERE schemaname = 'usfq_schedule_private' AND indexname IN
  ('session_user_expiry', 'schedule_user_created', 'schedule_snapshot',
   'schedule_offering_fk', 'profile_curriculum', 'audit_actor',
   'share_expiry', 'attempt_retention')
ORDER BY indexname;
```

`/ready` puede devolver 200 sin las revisiones 0008 a 0012. El campo `plataforma` detecta dos tablas de 0007,
con reintento de hasta 30 segundos tras una comprobación negativa. Los enlaces dependen de las dos
operaciones de migración y los agregados de siete días dependen de `daily_activity`.
La [API](api.md) documenta qué verificar en cada caso.

## Roles de mínimo privilegio

El esquema privado de Supabase tiene permisos propios. Los scripts genéricos para `public` en
`persistence/sql/` corresponden a instalaciones de prueba con otros roles. No los ejecutes sobre
el proyecto alojado para corregir una incidencia de permisos.

- El dueño aplica DDL. Solo una intervención administrativa autorizada y con identidad verificada
  puede conceder o retirar el rol de administrador en `app_role`. La web no asigna roles.
- `usfq_schedule_api` necesita DML de aplicación, lectura de roles, escritura aditiva de auditoría y
  ejecución de las funciones administrativas. La publicación comprueba al administrador en la función.
- Una cuenta de importación separada valida y publica el catálogo autorizado. Sigue
  [el procedimiento de catálogo](catalogo_v3.md) para reutilizar la oferta y preservar las versiones.
- Si se habilita el MCP local, usa `usfq_mcp_lectura` con RLS para publicaciones vigentes.
  No le concedas acceso a las tablas de perfiles ni a los enlaces.

Verifica privilegios efectivos, incluidas membresías y concesiones a PUBLIC. Esta consulta de lectura
debe devolver cuatro permisos verdaderos por tabla para la API, y las dos capacidades finales deben
ser falsas.

```sql
SELECT t, has_table_privilege('usfq_schedule_api', t, 'SELECT') AS lectura,
       has_table_privilege('usfq_schedule_api', t, 'INSERT') AS alta,
       has_table_privilege('usfq_schedule_api', t, 'UPDATE') AS cambio,
       has_table_privilege('usfq_schedule_api', t, 'DELETE') AS baja
FROM (VALUES ('usfq_schedule_private.schedule_share'),
             ('usfq_schedule_private.daily_activity')) AS tablas(t);

SELECT has_table_privilege('usfq_schedule_api', 'usfq_schedule_private.app_role', 'INSERT') AS asigna_rol,
       has_table_privilege('usfq_schedule_api', 'usfq_schedule_private.admin_audit', 'UPDATE') AS altera_auditoria;
```

Comprueba por separado que `usfq_schedule_api` tenga solo `SELECT` e `INSERT` en
`usfq_schedule_private.schedule_dual` y que `anon`, `authenticated` y `PUBLIC` carezcan de acceso.
Si hay que revertir la aplicación, conserva la tabla aditiva. Un descenso de esquema eliminaría
el contexto de los horarios dobles.

En `usfq_schedule_private.profile_dual` revisa que solo se concedan a la API `SELECT`, `INSERT`
y `UPDATE`. Confirma el aislamiento entre cuentas, la revisión al guardar y la ausencia de permisos
públicos. Conserva también esta tabla al revertir la aplicación para preservar el historial de las parejas.

## Respaldos y restauración

Comprueba en el proyecto los respaldos disponibles y su retención. No presupongas un plan de pago.
Usa una copia en formato personalizado de PostgreSQL con cifrado y acceso restringido fuera de Git.
Para la copia lógica limita el alcance al esquema de la aplicación. Conserva también el inventario de
roles y permisos y la versión de PostgreSQL. Protege la clave de descifrado por separado.

Ensaya la restauración en una base nueva y aislada. Verifica la revisión de Alembic, las huellas
publicadas y los recuentos de perfiles, progreso, horarios, planes y demás tablas persistentes antes
y después. Una restauración sin propietario ni privilegios requiere reponer y verificar los roles
en el entorno de ensayo. Registra solo resultados agregados. Consulta el [ensayo cifrado de 0007](infraestructura_v3.md)
y el [ensayo de catálogo y 0008](evidencias/catalogo_v3_2026-12-26.md). Cada ensayo cubre sus propios datos.

## Promoción y reversión

1. Comprueba que los flujos obligatorios estén en verde para el SHA del PR. Verifica pruebas con
   PostgreSQL, Playwright, controles de seguridad y restauración. Conserva los fallos y omisiones.
2. Prueba en preview con base aislada los flujos de cuenta, visitante, planificación, compartir,
   revocar y rechazo de otro propietario. Con preview de solo lectura prueba únicamente lecturas
   y simulaciones compatibles.
3. Después de verificar migraciones y permisos, fusiona por PR dentro de las autorizaciones vigentes.
   Comprueba en Vercel el SHA de `main` asociado al dominio de producción y el estado del despliegue.
4. Consulta [salud](https://usfq-schedule.vercel.app/health), [disponibilidad](https://usfq-schedule.vercel.app/ready)
   y [cobertura](https://usfq-schedule.vercel.app/api/v1/careers/coverage). Comprueba origen, CSP,
   `entorno`, `solo_lectura`, fuente, período, publicación y `plataforma`. Contrasta la malla esperada
   y las vistas en un navegador con recursos actualizados. Revisa errores de red y de consola.
5. Para flujos que cambian datos usa solo la cuenta y el entorno autorizados. Verifica que los enlaces
   muestren exclusivamente el resumen, que la revocación responda 404 al consultar el enlace anterior
   y que el panel muestre las métricas disponibles. Conserva evidencia sin datos personales ni tokens.
6. Si se detecta una regresión crítica, detén la promoción. Recupera el último despliegue compatible
   y conserva las tablas aditivas. Para problemas de catálogo restaura la versión aprobada anterior
   mediante el procedimiento auditado. Una reversión de Alembic de 0008 elimina enlaces y agregados.
   Ensaya cambios destructivos exclusivamente con datos de prueba y conserva el respaldo.

## Mantenimiento programado

`vercel.json` programa un GET diario a las **09:00 UTC** en `/api/v1/internal/maintenance/purge`.
La llamada requiere el portador configurado en `CRON_SECRET`. Ante secreto ausente, corto o incorrecto
la respuesta es 404. En solo lectura no se eliminan registros. Verifica la ejecución real y su resultado
en los registros del entorno sin revelar el secreto.

La purga elimina sesiones vencidas, intentos de más de 24 horas y enlaces expirados. Conserva
el día UTC actual y los 29 anteriores en `daily_activity`. Los enlaces vencidos dejan de funcionar
aunque el cron no se ejecute. Una respuesta con recuentos de sesiones e intentos no es un recuento
de enlaces purgados.

## Observabilidad

`api/observabilidad.py` usa campos permitidos para registrar eventos JSON. Vincula incidencias con
`X-Request-ID` y usa `Server-Timing` para observar latencia. Revisa `solicitud`, `generacion`,
`catalogo`, `disponibilidad`, `base_de_datos_no_disponible`, `error_no_controlado`, `mantenimiento`
y `metrica_no_disponible`. Este último indica que un contador falló y puede haber subregistro.
No guardes cuerpos de peticiones, historiales, cookies, URL privadas ni texto de excepciones al escalar
una incidencia. Verifica por separado los registros y la retención de los proveedores.

## Docker Compose (opcional)

`compose.u4.yml` se utiliza para desarrollo y pruebas con PostgreSQL y HTTPS locales.
La configuración de Compose no sustituye la comprobación de Vercel y Supabase.
