# Seguridad de USFQ Schedule v4.0

La revisión defensiva cubre controles del código, permisos previstos y pruebas reproducibles.
El estado efectivo de Vercel y Supabase se comprueba por despliegue mediante la
[guía de operación](despliegue.md). Las comprobaciones locales no acreditan por sí solas el estado
de la configuración alojada ni una certificación de seguridad.

## 1. Modelo de amenazas

| Activo | Riesgo | Controles |
|---|---|---|
| Cuentas y sesiones | Suplantación, intentos repetidos, CSRF o reutilización de sesión | C1–C5 |
| Historial, GPA, escenarios y horarios | Acceso cruzado, importación accidental o persistencia excesiva | C6, C17, C20, C21 |
| Catálogo y PostgreSQL | Escritura con credenciales de lectura, acceso desde la Data API o SQL inyectado | C7, C9, C13, C14 |
| Infraestructura | Escrituras desde preview, fuga de secretos y dependencia vulnerable | C11, C16, C24 |
| Navegador | Inyección de contenido, incrustación no autorizada o caché de datos privados | C8, C12, C21 |
| Motor y asistente | Agotamiento de recursos, instrucciones maliciosas o acceso a otros perfiles | C6, C10, C15, C19 |
| Horario compartido | Reenvío de una credencial de lectura o exposición de datos no necesarios | C22 |
| Reportes, administración y métricas | Exposición de texto libre, acceso indebido al panel o seguimiento individual | C18, C23 |

## 2. Controles

| Código | Implementación | Comprobación |
|---|---|---|
| C1 | Argon2id con coste de tiempo 2, memoria 19 456 KiB y paralelismo 1. Contraseñas de 10 a 128 caracteres. Verificación ficticia si falla la búsqueda del usuario | `integration_tests/test_u3_auth.py` |
| C2 | Token aleatorio de sesión de 32 bytes. En base se guarda su SHA-256. Cookie de 12 horas con HttpOnly, Secure y SameSite=Lax | `api/app.py` y pruebas de autenticación |
| C3 | Cierre de sesión y revocación de otras sesiones. Cambiar la clave revoca todas. La recuperación requiere códigos verificados, de un solo uso y almacenados como hashes. Recuperar abre una sesión nueva | `integration_tests/test_cuentas_api.py` |
| C4 | Origin HTTPS exacto para POST, PUT, PATCH y DELETE. Las operaciones con identidad de sesión comprueban además X-CSRF-Token mediante comparación de tiempo constante | `tests/aceptacion/test_api_http.py` |
| C5 | Límite de 10 fallos de acceso por usuario, 100 por IP y 30 registros por IP en un minuto. Huellas HMAC y bloqueos transaccionales compartidos entre instancias | `integration_tests/test_u3_auth.py` |
| C6 | Identidad derivada de la sesión, consultas por propietario e identificador. Un recurso ajeno da 404. El asistente reconstruye el contexto académico autorizado en el servidor | `integration_tests/test_u4_academic.py` |
| C7 | Parámetros de SQLAlchemy y selección de columnas mediante un mapa fijo. Las funciones administrativas validan el rol del actor y fijan el esquema al crearse | `api/app.py`, `0007_plataforma.py` |
| C8 | Renderizado mediante texto o HTML escapado. Gastón restringe fuentes externas y destinos internos, incluidas las vistas de Mi plan permitidas | `tests/e2e/test_asistente.py` |
| C9 | Modelos de entrada cerrados, tamaños máximos y validación de catálogo, procedencia y privacidad. Perfiles de visita y mensajes no admiten identidad suministrada por el cliente | `integration_tests/test_plataforma_v3.py` |
| C10 | Límites de frecuencia, dos plazas de generación o de Gastón por instancia y presupuesto del motor de 400 000 nodos | `integration_tests/test_u4_academic.py` y [motor](motor_v3.md) |
| C11 | Selección de entorno de preview y transacciones de solo lectura si falta una base independiente o coincide su hostname y ruta | `api/entorno.py` y `integration_tests/test_infra_bloque1.py` |
| C12 | CSP de mismo origen sin scripts en línea ni eval, bloqueo de marcos, nosniff, HSTS, política de referencias, permisos, COOP y CORP | `api/seguridad_http.py`, `vercel.json` y `deploy/nginx.conf` |
| C13 | RLS, esquema privado y retirada de permisos de la Data API. Las dos tablas de 0008 restringen su política a los roles de aplicación | Migraciones 0005, 0007 y 0008 |
| C14 | Roles separados de ejecución, importación, operación administrativa y MCP | [Roles de PostgreSQL](#roles-de-postgresql) |
| C15 | Error de conexión con 503 y error inesperado con 500. El cliente no recibe trazas SQL | `api/app.py` |
| C16 | Secretos y respaldos fuera de Git. Datos de prueba sintéticos. La autorización para mostrar docentes en el catálogo funcional no permite redistribuirlos en pruebas o capturas | [Privacidad de docentes](privacidad_docentes.md) |
| C17 | HMAC de cuenta, publicación, NRC y puntaje de un horario generado. Guardar también vuelve a validar el horario | `integration_tests/test_u4_academic.py` |
| C18 | Registro de aplicación con campos permitidos, identificador de solicitud, plantilla de ruta, código y duración. No se incluyen cuerpos, credenciales ni mensajes de Gastón | `api/observabilidad.py` |
| C19 | MCP con esquemas cerrados, solo lectura, concurrencia acotada, resumen local voluntario y transporte remoto deshabilitado. Gastón usa reglas locales y rechaza suplantaciones | [MCP](mcp.md), `tests/test_asistente_v3.py` |
| C20 | Importación de aprobadas aditiva e idempotente, con bloqueo de perfil, validación de carrera y exclusión de casillas y equivalencias | `integration_tests/test_historial_v3.py` |
| C21 | Visita en memoria sin credenciales. Notas y CSV procesados localmente. La PWA excluye las rutas de la API de su caché | `tests/e2e/test_estudios_v3.py`, `tests/e2e/test_motor_v3.py`, `public/sw.js` |
| C22 | Enlaces de lectura revocables con rotación, caducidad, comprobación de propietario y proyección mínima de datos | `integration_tests/test_plataforma_v3.py` |
| C23 | Rol administrativo verificado por el backend, informes agregados, contadores diarios sin identidad y auditoría separada de acciones administrativas | `api/admin.py`, `api/actividad.py`, `integration_tests/test_admin.py` |
| C24 | Gitleaks con salida redactada y comprobación de dependencias directas y transitivas con pip-audit | [Flujo de seguridad](../.github/workflows/seguridad.yml) |

### Roles de PostgreSQL

| Contexto | Acceso previsto |
|---|---|
| Dueño del esquema | Migraciones en línea y gestión de permisos en una conexión distinta de la API |
| Aplicación alojada | `usfq_schedule_api` en `usfq_schedule_private`. Lee catálogo y roles. Gestiona los recursos de cuenta, enlaces y contadores. Puede agregar registros de auditoría, sin editarlos ni asignar roles |
| Pruebas en esquema genérico | `usfq_api` con el script de pruebas para `public`. Se verifica con `integration_tests/test_rol_api.py` |
| Importación | Rol separado con permisos sobre el catálogo y control de carreras en uso. El script genérico `rol_importador.sql` configura `usfq_importador` para el esquema de prueba |
| MCP | `usfq_mcp_lectura` con SELECT exclusivamente en `catalog_snapshot` y `curriculum_snapshot`, limitado por RLS a versiones publicadas y sus mallas |
| Data API | `anon` y `authenticated` deben carecer de acceso a las tablas de Schedule |

El aislamiento entre estudiantes lo aplica FastAPI con controles de sesión y propiedad. RLS protege
frente a roles ajenos a la aplicación, sin identificar al estudiante dentro de cada transacción. Los
permisos que se otorgan al rol web importan incluso cuando las políticas están activas. Verifica
membresías, privilegios heredados, propietarios, acceso de PUBLIC y políticas sobre el esquema real.
No expongas el esquema privado en la Data API de Supabase.

Las funciones `usfq_publicar_snapshot` y `usfq_admin_fallos_importacion` son SECURITY DEFINER.
La revisión 0007 retira su ejecución pública. La API usa la identidad de sesión para comprobar el
rol y para invocarlas. Revisa [los permisos adicionales de 0007](../persistence/sql/plataforma_privada.sql)
y [los controles de 0008](despliegue.md#roles-de-mínimo-privilegio) en la base de destino.

### Privacidad de los datos y retención

| Dato | Dónde se procesa y hasta cuándo |
|---|---|
| Visita | Perfil y horarios temporales en la pestaña hasta recargarla, cerrarla o salir. Las simulaciones envían solo el perfil académico necesario y la solicitud. Se aplican límites de frecuencia |
| GPA y CSV | El simulador calcula notas en el navegador. Cambiar de ruta o limpiar las notas retira también las respuestas locales del chat. Del CSV confirmado solo se envían códigos y carrera para agregar aprobadas |
| Cuenta | Al eliminarla se borran en cascada perfiles, progreso, horarios, enlaces asociados y planes. Los reportes pierden la referencia al usuario. Su texto se conserva. La auditoría puede conservar el nombre del administrador |
| Enlaces | Un enlace por horario, vigente durante siete días o hasta ser reemplazado o revocado. El servidor comprueba la expiración en cada lectura |
| Sesiones e intentos | Las sesiones caducan a las 12 horas. La purga elimina sesiones vencidas e intentos de más de 24 horas |
| Métricas | Una fila por tipo y día UTC, con recuento, duración acumulada y errores 5xx. Se conservan 30 días UTC si la purga se ejecuta. El panel resume siete días |
| Cron | `/api/v1/internal/maintenance/purge` exige un secreto de al menos 32 caracteres. Rechaza llamadas no autorizadas con 404. En modo de lectura no purga datos |

Los archivos de exportación, los calendarios importados y el resumen MCP quedan bajo control del
estudiante. El borrado de la cuenta no retira esas copias externas. Las alertas de agenda, el tema y
otras preferencias locales de interfaz pueden persistir en el dispositivo. Verifica la retención de
copias de seguridad y registros del proveedor por separado.

### Enlaces compartidos

El propietario crea o revoca mediante sesión y CSRF. La rotación, la revocación y el borrado de un
horario se serializan por id en PostgreSQL. La base conserva la huella SHA-256 del token aleatorio de
32 bytes. La web usa un fragmento para transportar el enlace y envía el token mediante POST sin
incluirlo en la ruta HTTP. Un fragmento puede permanecer en el historial del navegador o el
portapapeles. Trátalo como credencial privada.

La lectura devuelve solo período, materias, NRC, componentes y bloques horarios. El titular del
enlace podría inferir rutinas personales o reenviarlo. Si el enlace se divulga, revócalo o emite uno
nuevo. Las capturas y copias que ya existan pueden seguir circulando.

### Asistente y automatización

El asistente trata fuentes, conversación y resultados como datos. No hay acceso directo a SQL ni
herramientas de inscripción. Guardar un horario requiere confirmación del estudiante. Para preguntas
distintas de la consulta local de GPA, el texto puede viajar al servidor. Nunca introduzcas credenciales
o notas en el chat. El MCP verifica tamaño, esquema y permisos del resumen local. La autorización
voluntaria mediante archivo da acceso a su contenido a un cliente stdio de confianza hasta terminar
el proceso. Se rechazan perfiles alternativos, versiones de malla incompatibles y enlaces simbólicos
en la ruta final. [Configuración y límites](mcp.md#resumen-personal-voluntario-en-un-proceso-dedicado).

### Disponibilidad y varias instancias

- La API admite 5 solicitudes de generación por cuenta o por IP de visita por minuto y hasta 30
  consultas a Gastón por usuario o IP. Las operaciones de visita comparten una ventana de 60 por IP.
  La lectura compartida admite 60 por IP y la creación de enlaces 15 por cuenta.
- Los límites normales usan PostgreSQL. El semáforo de dos plazas y la caché del catálogo son por
  proceso. Los previews de solo lectura usan límites académicos en memoria por instancia.
- Solo se confía en `x-vercel-forwarded-for` dentro del adaptador de Vercel y si representa una IP válida.
  La CSP permite estilos en atributos para la disposición del calendario. Los scripts siguen limitados
  al mismo origen.

## 3. Verificación y antecedentes

El flujo de seguridad ejecuta Gitleaks sobre el directorio de trabajo y pip-audit sobre las listas
de dependencias configuradas. El [informe de infraestructura](infraestructura_v3.md) documenta el
hallazgo en Pillow y la retirada de esa dependencia de benchmarks. Revisa siempre el resultado del
SHA candidato. Un escaneo del árbol actual no cubre todo el historial de Git.

La [validación de MCP](mcp.md) incluye pruebas locales sobre PostgreSQL 16 con la revisión 0008,
aislamiento del rol, equivalencia de herramientas y concurrencia. Los casos de enlace comprueban
caducidad, rotación, revocación, denegación a otro propietario y campos de la respuesta. Las pruebas
web verifican la privacidad del GPA y el archivo mínimo exportado. Utiliza solo fixtures sintéticos
en los flujos de escritura. Consulta [las comprobaciones de promoción](despliegue.md#promoción-y-reversión).

### Antecedentes de v2 del 13 de diciembre de 2026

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

- El recuento de carreras agrupa en «otras» las que tienen menos de cinco perfiles. El total de ese
  grupo puede ser pequeño. El umbral no se aplica a todos los indicadores del panel. Restringe su
  acceso administrativo y evita publicar desgloses sensibles.
- Las sesiones vigentes y la bienvenida incompleta tras 24 horas son aproximaciones. Los contadores
  pueden omitir solicitudes si hay contención o fallos en la escritura de la métrica.
- Los reportes contienen texto libre. Omitir el identificador no elimina datos personales escritos
  por el remitente. Evita incluirlos en reportes, capturas o tickets.
- Los límites por dirección de red y por cuenta no constituyen protección completa frente a tráfico
  distribuido. La capacidad local medida no garantiza el mismo rendimiento en producción.
- Distintos hostnames pueden resolver a la misma base. Confirma el destino de los previews por proyecto
  y rama antes de habilitar escrituras. Revisa acceso de colaboradores a secretos y respaldos.
- Si la tarea programada carece del secreto o deja de ejecutarse, se acumularán registros caducados.
  Comprueba por separado ejecución y retención.

## 5. Limitaciones de esta revisión

La revisión abarca la implementación, ensayos locales y procedimientos de verificación. No sustituye una
prueba de penetración, una auditoría independiente de privacidad, una revisión contractual del proveedor
ni una prueba de carga sobre producción. La configuración desplegada se acredita con la evidencia del
entorno correspondiente.

## 6. Cómo reportar un problema

Usa el canal privado del equipo para incidencias de seguridad. Incluye resultado esperado, resultado
observado, fecha, entorno e identificador de solicitud si lo tienes. Omite credenciales, enlaces privados,
documentos, datos de estudiantes y capturas que los incluyan.

## 7. Revisión v1.0 (3 de diciembre de 2026), resumen

Escaneo de secretos en 276 revisiones (0 reales), `pip-audit` con 6 avisos de Starlette 0.50.0
corregidos con FastAPI 0.135.4 y Starlette 1.10.0, rol `usfq_api` 3/3, MCP 14/14 contra PostgreSQL,
integración 28/28 y aceptación 13/13. Detalle en el historial de Git de este archivo.

## Privacidad de Mi semestre

La migración 0010 protege `semester_workspace` con RLS y concede lectura, inserción y actualización
solo al rol previsto de la aplicación. La API filtra por la identidad de la sesión en cada lectura y escritura.
No se acepta un identificador de otra cuenta. La clave foránea elimina los registros al cerrar definitivamente
la cuenta. El documento completo se devuelve únicamente en la agenda privada y la exportación del titular.
Las respuestas privadas quedan fuera del service worker. Una escritura desactualizada devuelve 409.

Los datos de una visita se mantienen en memoria. La copia a una cuenta nueva requiere consentimiento,
verificación de la identidad y lectura posterior. El respaldo descargado incluye la agenda si existe.
Los enlaces de amigos se validan en el navegador y se leen por POST sin cookies. Los enlaces y la
suscripción pública de grado excluyen notas, asistencia y eventos personales. El archivo de pendientes
contiene títulos, materias, fechas y avisos. El estudiante elige dónde guardarlo o importarlo.
