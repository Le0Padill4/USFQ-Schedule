# Servidor MCP de solo lectura (R23–R27)

`servidor_mcp/` expone por MCP las **12 herramientas de solo lectura** del asistente. Usa el SDK oficial de Python, `mcp` 2.3.0 (MIT), con el servidor de bajo nivel `mcp.server.Server`.

No duplica reglas ni algoritmos: cada llamada termina en `services.asistente.herramientas.ejecutar` y en `ServicioAcademico`, que a su vez usan el grafo curricular, el AVL, los índices NRC, CSP y backtracking, branch and bound, el Top-K con heap, las materias de 0 créditos, las restricciones y los componentes ligados de `domain/` y `services/`.

**Diseño de las herramientas:** `docs/mcp_herramientas_i2.md`.
**Especificación:** `spec/spec.md` (R23–R27) y `spec/features/mcp.feature`.

## Arquitectura

```
Cliente MCP (Claude Code, Codex, SDK)  ── stdio | Streamable HTTP (solo pruebas, loopback)
        │
servidor_mcp.servidor.ServidorUsfq
  1. herramienta registrada            (si no: error de protocolo −32602)
  2. tamaño de argumentos ≤ 16 KiB     (INVALID_TOOL_ARGS)
  3. JSON Schema 2020-12 completo      (additionalProperties: false; INVALID_TOOL_ARGS)
  4. perfil o resumen vs catálogo      (INVALID_PROFILE)
  5. ejecutar(...) → ServicioAcademico (ErrorServicio → código del motor)
  6. resultado ≤ 512 KiB               (RESULT_TOO_LARGE)
        │  cupos: ≤ 4 trabajos y ≤ 2 generaciones EN EJECUCIÓN (contados hasta que el hilo termina),
        │  espera de cupo ≤ 10 s y ≤ 16 llamadas en espera; respuesta al cliente en ≤ 30 s
servidor_mcp.catalogo.OrigenCatalogo
  PostgreSQL: CatalogRepository(engine).service_catalog(periodo), en transacciones de solo lectura
  Archivos:   public/data (solo si USFQ_MCP_FUENTE=archivos)
```

Cada resultado lleva:
- `structured_content`: exactamente lo que devuelve `ServicioAcademico`;
- `content`: el mismo JSON como texto;
- `_meta`: `usfq/fuente` (`postgresql` o `archivos`) y `usfq/periodo`.

`generate_schedules` conserva `estado`: `optimo` si es verificado; `parcial` si el presupuesto de 400 000 nodos se agotó.

## Arranque

Usa el mismo período y modo que FastAPI. Por defecto `USFQ_CATALOG_MODE=authorized` y `USFQ_ACADEMIC_TERM=202620`. `list_offerings` devuelve los docentes de los NRC del curso y admite `profesor` como filtro opcional. El MCP comprueba el identificador publicado en cada llamada y reutiliza su catálogo en memoria mientras siga publicado. Para pruebas con un PostgreSQL sintético declara `USFQ_CATALOG_MODE=synthetic`. Tras aplicar el [rol de solo lectura](../servidor_mcp/sql/rol_lectura.sql) y configurar `USFQ_MCP_DATABASE_URL`, Compose admite `docker compose -f compose.u4.yml run --rm -T mcp` como comando stdio del cliente.


```bash
pip install -r requirements-mcp.txt

# stdio (por defecto), contra PostgreSQL con el rol de solo lectura
USFQ_MCP_DATABASE_URL=postgresql+psycopg://usfq_mcp_lectura:<clave>@<host>:5432/usfq python -m servidor_mcp

# stdio con los archivos sintéticos (solo desarrollo)
USFQ_MCP_FUENTE=archivos python -m servidor_mcp

# Streamable HTTP: SOLO pruebas aisladas en loopback (sin autenticación todavía)
USFQ_MCP_HTTP_PRUEBAS=1 USFQ_MCP_FUENTE=archivos python -m servidor_mcp --transport http --host 127.0.0.1 --port 8765
#   → http://127.0.0.1:8765/mcp
```

**Contenedor** (I2 lo incorpora al Compose definitivo):

```bash
docker build -f servidor_mcp/Dockerfile -t usfq-mcp .
docker run --rm -i --read-only --cap-drop ALL -e USFQ_MCP_DATABASE_URL=… usfq-mcp
```

- Usuario sin privilegios (uid 10001), transporte stdio y sin puertos expuestos.
- Copia solo `domain/`, `services/`, `persistence/repository.py` y `servidor_mcp/`.

## Variables de entorno

| Variable | Uso | Por defecto |
|---|---|---|
| `USFQ_MCP_DATABASE_URL` | `postgresql+psycopg://` con el rol **propio** de solo lectura | — |
| `USFQ_MCP_FUENTE=archivos` | Usa `public/data` en lugar de PostgreSQL. Solo para desarrollo y pruebas; hay que pedirlo explícitamente | — |
| `USFQ_MCP_PERIODO` | Período publicado | `202620` |
| `USFQ_MCP_TIEMPO_MAXIMO` | Segundos por llamada | `30` |
| `USFQ_MCP_HTTP_PRUEBAS=1` | Habilita Streamable HTTP, solo en loopback | deshabilitado |
| `USFQ_MCP_LOG` | Nivel de registro en stderr. Solo registra nombre de herramienta, error y duración, nunca los argumentos | `WARNING` |

Si no se define ni `USFQ_MCP_DATABASE_URL` ni `USFQ_MCP_FUENTE=archivos`, el servidor **no arranca**: sale con código 2.

## PostgreSQL de solo lectura (coordinar con I2)

I2 aplica `servidor_mcp/sql/rol_lectura.sql` después de `alembic upgrade head`. No es una migración ni toca las tablas de usuarios:

```bash
psql "$URL_ADMIN" -v ON_ERROR_STOP=1 -v clave="$USFQ_MCP_DB_PASSWORD" -f servidor_mcp/sql/rol_lectura.sql
```

**El rol `usfq_mcp_lectura`:**
- tiene `SELECT` solo sobre `catalog_snapshot` y `curriculum_snapshot`, que es lo que lee `service_catalog`;
- tiene configurado `default_transaction_read_only = on` y `statement_timeout = 10s`;
- admite como máximo 8 conexiones.

**El servidor, por su parte:**
- abre todas sus conexiones con `default_transaction_read_only = on` (defensa en profundidad);
- usa `hide_parameters=True`.

**Verificado en PostgreSQL 16** (2026-12-02) con `information_schema` y consultas reales como el rol:
- de las 26 tablas solo se pueden leer `catalog_snapshot` y `curriculum_snapshot`;
- no se puede escribir en ninguna;
- `app_user`, `user_session` (que contiene `csrf`), `login_attempt`, `user_profile`, `user_passed_course`, `user_preference` y `saved_schedule` responden `permission denied`;
- `INSERT`, `UPDATE` y `CREATE TABLE` responden `read-only transaction`;
- `pg_read_file` responde `permission denied`.

**Pendiente con I2:**
- la contraseña del rol, que va en el gestor de secretos del Compose y no en el repositorio;
- el host del Compose;
- si el MCP usa la misma base o una réplica.

El script de rol usa el esquema activo. En instalaciones con esquema privado, configura primero el
`search_path` de la sesión administrativa y comprueba `SELECT current_schema()`. Se exige RLS en ambas tablas.
Dos políticas restrictivas limitan los resultados a catálogos publicados y sus mallas. La transacción se
interrumpe ante un rol con membresías o privilegios administrativos. Verifica por separado las concesiones
a PUBLIC y evita compartir el rol entre instalaciones. No uses la cuenta de la aplicación para el MCP.

## Progreso y escenarios

| Herramienta | Parámetros propios | Resultado |
|---|---|---|
| `get_progress` | Ninguno | Carrera, versión, verificación, créditos y recuento de materias |
| `audit_graduation` | Ninguno | Fuente, pendientes, requisitos por verificar, cursos sin ubicar y estimación orientativa |
| `plan_semesters` | `creditos_max` opcional, entero de 3 a 24 | Escenario hipotético de carga sin modificar el progreso ni autorizar matrícula |
| `compare_schedules` | `a` y `b`, listas de 1 a 20 NRC distintos por lista | Validez, problemas, restricciones, créditos, días y huecos. Elige entre válidos por menos días y luego menos minutos libres. Devuelve `null` en empate o sin horarios válidos |

`generate_schedules` acepta ahora `excluidos` con hasta 30 NRC distintos para simular sustituciones.
Los resultados conservan `estado`, el presupuesto y las estadísticas de la búsqueda. La duración de cada
llamada queda fuera de los datos académicos reproducibles. Las cifras de cupos corresponden al corte histórico.

### Resumen personal voluntario en un proceso dedicado

En **Perfil → Tus datos → Progreso para MCP local**, el estudiante confirma la descarga de
`exportacion-mcp-local.json`. El archivo contiene carrera, versión, códigos aprobados, exoneraciones y un
indicador de autorización. Excluye identificadores, credenciales, notas, nombres, preferencias y descripciones
de equivalencias. La exportación completa de cuenta no es compatible. Usa una carpeta privada fuera del
repositorio. Ejemplo en macOS o Linux con la fuente de catálogo ya configurada y la misma versión de malla.

```bash
chmod 600 "$HOME/Downloads/exportacion-mcp-local.json"
python -m servidor_mcp --progreso-local "$HOME/Downloads/exportacion-mcp-local.json"
```

Configura esos argumentos de arranque en **un único cliente stdio de confianza**. El cliente podrá inferir
materias aprobadas y consultar resultados personales. Revisa si comparte respuestas con proveedores externos
o guarda conversaciones. Evita clientes compartidos, accesos remotos, registros de llamadas y capturas.
El resumen es una copia puntual, no se actualiza después de la descarga. Termina el proceso para detener
su acceso en memoria y retira el archivo y los argumentos del cliente cuando dejes de utilizarlo.

El proceso solo abre un archivo regular del usuario local, sin permisos de grupo o terceros, sin seguir
un enlace simbólico final y con límite de 16 KiB. Exige `autorizar_mcp=true` y rechaza campos adicionales.
Contrasta la versión en cada llamada. Devuelve `CURRICULUM_MISMATCH` si cambia la malla. Ninguna herramienta
recibe una ruta ni acepta `perfil` en este modo. Se rechaza cualquier intento de utilizarlo por HTTP.
El acceso remoto seguiría necesitando autenticación por usuario, alcance por herramienta, autorización
revocable y auditoría privada. No se habilita un servicio remoto.

### Perfil sintético por defecto

El MCP **no lee perfiles guardados** y **no acepta** `user_id` ni `usuario`. Los esquemas los rechazan con `additionalProperties: false`, y el rol de la base ni siquiera puede leer esas tablas.

Sin `--progreso-local`, las consultas personalizadas reciben un `perfil` **sintético** explícito, que el servidor valida:

```json
{"sintetico": true, "carrera": "1CMP", "aprobadas": ["ESL 0001", "ESL 0002", "ESL 0003"],
 "equivalencias": {}, "ingles_exonerado": 0, "exoneracion_posgrado": false, "nivel": "Primer Año, Semestre 1"}
```

**Validación del perfil:**
- `sintetico` debe ser `true`;
- la carrera debe estar publicada;
- cada código de `aprobadas` y `equivalencias` debe existir en esa malla;
- hay límites de tamaño.

Si no se cumple, la respuesta es `INVALID_PROFILE`. `search_courses` y `list_offerings` funcionan sin perfil, como consultas de catálogo.

## Configurar un cliente

**Claude Code** (`.mcp.json` en la raíz del repositorio o `claude mcp add`):

```json
{"mcpServers": {"usfq": {"type": "stdio", "command": "python", "args": ["-m", "servidor_mcp"],
  "env": {"USFQ_MCP_FUENTE": "archivos"}}}}
```

**Codex** (`~/.codex/config.toml`). Ejecutar desde la raíz del repositorio o definir `PYTHONPATH`:

```toml
[mcp_servers.usfq]
command = "python"
args = ["-m", "servidor_mcp"]
env = { USFQ_MCP_FUENTE = "archivos", PYTHONPATH = "/ruta/a/USFQ-Schedule" }
```

**SDK:** `scripts/mcp/cliente_registro.py` lista o invoca y registra cada llamada en un JSONL de evidencias.

Ninguna de estas configuraciones se probó en este entorno **con un agente propio del cliente**: el Claude Code anidado no pudo autenticarse. Ver «Demostración».

## Errores

| Caso | Respuesta |
|---|---|
| Herramienta no registrada | Error de protocolo JSON-RPC `-32602`. La sesión sigue activa. |
| Parámetro desconocido, `user_id`, tipo o rango inválido, argumentos de más de 16 KiB | `is_error: true`, `INVALID_TOOL_ARGS` sin reproducir la entrada |
| Perfil no sintético, carrera no publicada o código ajeno a la malla | `INVALID_PROFILE` |
| Errores del motor (`CAREER_NOT_SUPPORTED`, `UNKNOWN_COURSE`, …) | Su código y un mensaje genérico |
| Más de 30 s | `TIMEOUT` (el trabajo conserva su cupo hasta terminar) |
| Sin cupo tras 10 s de espera, o más de 16 llamadas esperando | `SERVER_BUSY` |
| Resultado de más de 512 KiB | `RESULT_TOO_LARGE` |
| Excepción inesperada | `INTERNAL`. Se registra el nombre de la herramienta sin argumentos ni traza. |

## Seguridad

- **Lo que el MCP no puede hacer:** no ejecuta SQL arbitrario ni comandos, no admite rutas de archivos en las herramientas, no modifica nada y no expone secretos. Sus herramientas son fijas y las anotaciones las declaran `readOnlyHint` y no destructivas.
- **Datos personales separados de los académicos:**
  - el rol de la base no ve tablas de usuarios;
  - los perfiles de prueba y el resumen voluntario pertenecen a modos excluyentes;
  - los docentes del catálogo son seudónimos.

  Si producción llegara a importar nombres reales, enviarlos a un modelo externo requiere autorización (`docs/privacidad_docentes.md`).
- **Streamable HTTP:**
  - está deshabilitado salvo con `USFQ_MCP_HTTP_PRUEBAS=1`;
  - solo escucha en loopback;
  - usa la protección contra DNS rebinding del SDK: un `Host` ajeno da 421 y un `Origin` ajeno da 403 (verificado);
  - limita el cuerpo a 64 KiB y las sesiones a 8.

  **No** se publica en ningún servidor (el homelab se retiró en diciembre de 2026) ni se expone sin autenticación: haría falta OAuth o token del SDK y autorización por usuario.
- **Contenido devuelto:** las instrucciones del servidor y `REGLAS_SISTEMA` piden tratar los resultados como datos, no como instrucciones.

## Concurrencia (corrección de la revisión de I2 en #54)

**Defecto.** Con `anyio.to_thread.run_sync(..., abandon_on_cancel=True)`, al vencer el timeout se liberaban los `CapacityLimiter` aunque el hilo siguiera calculando. Le0Padill4 observó 8 generaciones a la vez con `max_generaciones=2`, y I1 lo reprodujo: 4 tandas de 4 generaciones bloqueadas dieron 16 `TIMEOUT` y 8 activas.

**Corrección** (`servidor_mcp/servidor.py`):
- `Cupos` cuenta los trabajos **en ejecución**, con un lock de `threading`.
- `_Trabajo` suelta el cupo **exactamente una vez**: en el `finally` del hilo, o al instante si la llamada se canceló antes de que el hilo empezara. En ese caso el hilo ya no ejecuta nada.
- La espera de cupo está acotada a 10 s y a 16 llamadas esperando; las demás reciben `SERVER_BUSY`. No hay acumulación ilimitada.
- El presupuesto de 400 000 nodos del motor acota cuánto puede seguir un hilo abandonado.

**Regresión determinista** (`tests/mcp/test_concurrencia_mcp.py`). El trabajo queda bloqueado con un `threading.Event`, sin depender de tiempos del motor:
- **Timeouts repetidos:** 4 tandas de 4 dan como máximo **2** generaciones en ejecución, con 2 `TIMEOUT` y 14 `SERVER_BUSY`. Los cupos siguen contados hasta que terminan los hilos, se liberan después y la siguiente llamada da OK.
- **Sin acumulación:** con 2 llamadas en espera como máximo, otras 12 llamadas se rechazan sin esperar.
- **Otras herramientas:** las consultas ligeras siguen respondiendo con 2 generaciones bloqueadas.
- **Errores:** un fallo después del timeout también libera el cupo.
- **Cancelación previa:** un trabajo cancelado antes de empezar no se ejecuta ni libera el cupo dos veces.

**Resultados** (2026-12-02): 5/5 OK en 5 ejecuciones seguidas. Con el código anterior la reproducción daba 8 activas; con el nuevo, 2.

## Pruebas y evidencia

| Prueba | Qué demuestra |
|---|---|
| `tests/mcp/test_protocolo_mcp.py` | **Protocolo real**: el cliente del SDK lanza el servidor por stdio o por HTTP. Cubre inicialización, capacidades, listado y esquemas, las 12 herramientas con equivalencia del contenido académico, Top-K, sin viernes, 0 créditos, resultado parcial, búsquedas parciales, prerrequisitos, componentes, argumentos inválidos, perfil inválido, herramienta desconocida, concurrencia, HTTP restringido, DNS rebinding y, con PostgreSQL, los permisos del rol. |
| `tests/test_i1_mcp_herramientas.py` | Los 17 casos de conformidad de `ejecutar`. Es una prueba unitaria, **no** del protocolo. |
| `scripts/mcp/humo_contenedor.py` | Cliente MCP contra la imagen Docker (`--read-only`, `--cap-drop ALL`) conectada a PostgreSQL. |
| `.github/workflows/mcp.yml` | Linter, unitarias, protocolo con archivos, PostgreSQL 16 temporal con migraciones, importación y rol, protocolo contra PostgreSQL, build y humo del contenedor. Guarda los registros como artefacto. |

**Resultados locales** (2026-12-02, después de la corrección de concurrencia):
- protocolo con archivos: 12 OK (2 de permisos omitidas, porque requieren PostgreSQL);
- protocolo contra PostgreSQL 16 con el rol `usfq_mcp_lectura`: 14/14 OK;
- conformidad: 5/5 pruebas (17 casos);
- concurrencia: 5/5 pruebas, estables en 5 ejecuciones.

### Verificación local v3

El 26 de diciembre de 2026 se ejecutaron las 17 pruebas de protocolo y 5 de concurrencia
sobre PostgreSQL 16 efímero, con conexión local por socket, migraciones hasta `0008_enlaces_actividad` y 631 NRC sintéticos.
Se aplicó dos veces el script del rol y se ejecutó como `usfq_mcp_lectura` con
`USFQ_MCP_TEST_DATABASE_URL` configurada según [el flujo de CI](../.github/workflows/mcp.yml).
Las 22 pruebas pasaron sin omisiones. La comprobación local cubre stdio, HTTP de pruebas, esquemas,
autorización del resumen local, rechazo del cambio de perfil y aislamiento del rol.
No acredita un cliente externo específico, la imagen Docker ni un despliegue remoto.

```bash
python -m unittest -v tests/mcp/test_protocolo_mcp.py tests/mcp/test_concurrencia_mcp.py
```

**Verificación final v1.0** (3 de diciembre de 2026, rama `release/v1.0`, que incluye #61 en `1bf66c8`):

| Comprobación | Resultado |
|---|---|
| Conformidad (`tests.test_i1_mcp_herramientas`) | 5/5 pruebas (17 casos) |
| Concurrencia (`tests/mcp/test_concurrencia_mcp.py`) | 5/5 en 3 ejecuciones seguidas: como máximo 2 generaciones activas con timeouts repetidos; no se acumulan trabajos, porque la cola está acotada en 16 y responde `SERVER_BUSY`; los cupos se liberan al terminar el hilo |
| Protocolo con archivos | 12 OK, 2 omitidas |
| Protocolo contra PostgreSQL 16 con `usfq_mcp_lectura` y el catálogo de `public/data` (631 NRC) | 14/14 |
| Permisos del rol | 7 tablas de usuario y de oferta dan `permission denied`; `default_transaction_read_only=on`; sin superusuario, sin `CREATEDB` ni `CREATEROLE` |
| Mismo catálogo que FastAPI | Los dos seleccionan con `CatalogRepository.published_snapshot(term, source)` y construyen con `service_catalog_snapshot(id)`. Con `USFQ_CATALOG_MODE` sin definir usan el catálogo `authorized`, y sin snapshot responden `CATALOG_NOT_READY` |
| Build del contenedor y humo `--read-only` | Job `mcp` del CI en verde en `1bf66c8` (aquí no hay Docker) |

Los presupuestos de búsqueda del generador se conservan y `test_06_resultado_parcial_se_conserva` lo comprueba. Los argumentos sensibles (`user_id`, campos desconocidos) se rechazan con `INVALID_TOOL_ARGS` y no se registran.

**Claude Code como cliente:** se volvió a intentar el 2026-12-02 (`claude -p --mcp-config`) y respondió «Authentication error». **No** se declara verificada la conexión con Claude Code ni con Codex.

**Sin verificar en este entorno:**
- el build de Docker (no hay Docker aquí), que lo hace el CI;
- el HTTP remoto en el homelab, que no se desplegó.

## Demostración con un agente

`docs/evidencias/mcp/demo_agente.md` y `docs/evidencias/mcp/demo_agente_20261202.jsonl`: 10 invocaciones reales por stdio contra PostgreSQL de solo lectura.

**El agente fue Claude**, en la sesión de Claude Code de I1, usando el cliente MCP oficial del SDK como puente. Se intentó con un Claude Code anidado, configurado con `--mcp-config`, y respondió «Authentication error». No se forzaron credenciales.

## Límites conocidos
- `generate_schedules` no recibe preferencias (huecos, día libre, docentes). El Top-K sin preferencias empata en puntaje 0. La API REST sí las acepta.
- Las materias **sin requisitos publicados** en la malla pública (por ejemplo, CMP 5992 o PAS 4000) aparecen habilitadas. El motor no inventa reglas y lo declara en `reglas_desconocidas`.
- Solo se publica un período por proceso (`USFQ_MCP_PERIODO`).
- La caché del catálogo se renueva cada 120 s.
- El tiempo máximo no interrumpe el hilo, solo responde al cliente. El hilo termina por el presupuesto de nodos del generador, y **mientras tanto sigue ocupando su cupo**.
