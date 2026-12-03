# Investigación aplicada

## Tema principal: pruebas de extremo a extremo con Playwright

**Por qué Playwright.** No se estudió en clase. El problema era concreto: comprobar en un navegador real que la web con cuentas, la malla, el constructor, el generador y el asistente funcionan juntos. Las pruebas unitarias de Python no ven la interfaz, y la entrega anterior solo tenía pruebas de lógica en `node:test`.

### Fuentes oficiales consultadas (2026-12-01)
- Playwright, «Auto-waiting / Actionability»: https://playwright.dev/python/docs/actionability. Antes de cada acción comprueba que el elemento esté listo, y sus aserciones se reintentan hasta cumplirse.
- Playwright, `Page` y `BrowserContext`: https://playwright.dev/python/docs/api/class-page. Contextos aislados, intercepción de red con `page.route` y emulación.
- Página principal de Playwright: https://playwright.dev/. Un mismo API para Chromium, Firefox y WebKit; contexto nuevo e independiente por prueba. Ofrece además un CLI y un MCP para agentes de código (no se usaron).
- Paquete `playwright` para Python (PyPI), versión 1.63.0, fijada en `.github/workflows/i3-web.yml`; licencia Apache-2.0 (repositorio `microsoft/playwright-python`).

### Decisiones
| Decisión | Motivo |
|---|---|
| API síncrona de Python y scripts autónomos (`tests/e2e/*.py`), sin pytest | El repositorio ya usa `unittest` sin dependencias; los scripts levantan el adaptador de prueba en un puerto libre y se pueden apuntar a otra web con `USFQ_WEB_URL`. |
| Aserciones `expect(...)` con reintento en vez de `sleep` | Las animaciones del asistente y la API asíncrona hacen frágiles las esperas fijas. |
| Un contexto por escenario (`new_context`) | Aísla sesiones: dos usuarios, móvil (`viewport` 390×844, `is_mobile`, `has_touch`) y movimiento reducido (`reduced_motion="reduce"`). |
| `page.route(...).abort()` | Simula backend caído sin apagar el servidor. |
| `page.on("pageerror")`, `page.on("dialog")` | Hace fallar la prueba ante cualquier error de JavaScript o diálogo nativo. |
| Solo Chromium en CI | Equilibra cobertura y tiempo. Firefox y WebKit quedan como trabajo futuro. |
| Playwright solo en CI y desarrollo | No es una dependencia del producto; se instala en el workflow con `--with-deps chromium`. |

### Aplicación real y resultados
| Prueba | Qué cubre | Resultado | PR |
|---|---|---|---|
| `tests/e2e/test_web_cuentas.py` | Registro, onboarding, malla (Inglés 4 disponible, Inglés 5 bloqueado con motivo), constructor con componente vinculado, generador sin viernes, guardado, recarga, aislamiento entre usuarios, móvil, consola sin errores | OK local; OK en CI (job `web-e2e`) en #41, #42, #43 y #44 | #41–#44 |
| `tests/e2e/test_asistente.py` | Apertura y cierre, GIF durante la respuesta, preguntas frecuentes con fuentes, inyección de HTML, teclado, respuestas personalizadas, guardar con confirmación, backend caído, cierre de sesión, movimiento reducido (comprueba que el GIF ni se descarga), móvil | OK local; OK en CI (job `web-e2e`) en #44 | #44 |

**Errores reales que las pruebas detectaron.** Están en `docs/bitacora_ia.md`:
- un panel que nunca se ocultaba, porque el CSS anulaba el atributo `hidden`;
- la navegación móvil se desbordaba;
- el patrón de intención de inglés tenía prioridad sobre el de materia bloqueada.

Las pruebas también tuvieron errores propios: medir durante una animación, el texto en mayúsculas por `text-transform` y una navegación solo por `#`. Se corrigieron usando esperas por estado (`data-estado`) y `text_content()`.

**Capturas:** `docs/capturas/01–13`. Las genera la misma prueba, con cuentas sintéticas y docentes seudónimos.

**Actualización 2026-12-02: e2e contra el backend real y una carrera de navegación.**
- **Backend real:** #51–#53 (I2) ejecutan `test_web_cuentas.py` y `test_asistente.py` contra FastAPI y PostgreSQL por HTTPS (`USFQ_WEB_URL`), en el workflow `browser-postgres`.
- **Fallo de #52:** se debió a una carrera real. Con `page.goto("#/registro")` solo cambia el hash, y Playwright escribía en el formulario de login mientras el router esperaba `/auth/session`.
  - `tests/e2e/test_transicion_rutas.py` (#55) la reproduce **de forma determinista**: un `add_init_script` envuelve `fetch` y retrasa esa respuesta 1,5 s. No se resolvió subiendo los tiempos de espera.
  - Lección de Playwright: el *auto-waiting* espera a que el elemento sea accionable, no a que la aplicación termine de enrutar. Por eso conviene limitar los selectores al formulario esperado (#53) y que la web no deje vistas viejas activas (#55).

### Limitaciones
- Hasta #50, las pruebas corrían contra el **adaptador de prueba**. Desde #51–#53 también corren contra FastAPI en el CI de I2; localmente requieren `USFQ_WEB_URL`.
- No hay pruebas visuales por comparación de imagen: las capturas se revisan a mano.
- No se midió cobertura de JavaScript.

## Tema complementario: asistente académico con recuperación verificable

- **Arquitectura.** Está en `docs/asistente.md`: base de conocimiento con 22 entradas y fuentes oficiales de la USFQ, recuperación léxica BM25 con umbral, y consultas al motor con el contexto de la sesión. La interfaz para un modelo de lenguaje con 8 herramientas de solo lectura existe, pero **no está activada**.
- **No es un sistema RAG completo.** No hay embeddings, segmentación de documentos ni un modelo generativo. Es recuperación de respuestas redactadas y verificadas a mano, más plantillas sobre resultados del motor.
- **Fuentes oficiales:**
  - Calendario Académico 202620, Manual del Estudiante de Grado 2023-2024, formularios de Registro, página OASA y mallas públicas;
  - URLs y fecha de consulta en `services/asistente/conocimiento.json`.
- **Resultados:** `tests/test_i1_asistente.py`, de 15 pruebas, todas OK:
  - 22 formulaciones distintas reconocidas;
  - las 22 preguntas frecuentes reconocidas;
  - preguntas desconocidas rechazadas;
  - respuestas personalizadas iguales a lo que calcula el motor;
  - aislamiento entre usuarios.
- **Limitaciones:** el Manual citado es de 2023-2024. No se encontró la tabla de créditos vigente, así que el asistente no da cifras de carga académica. El reconocimiento de preguntas depende de las variantes redactadas.

## Tema complementario: Gastón, una mascota conversacional sin modelo de lenguaje (2026-12-02)

- **Pregunta:** ¿se puede tener un asistente cercano (saludos, variantes, contexto) sin un modelo generativo, sin enviar datos a terceros y sin inventar?
- **Decisiones:**
  1. **Capa social determinista.** Primero se normaliza el texto (sin tildes ni signos, letras repetidas reducidas) y luego se aplican patrones por intención, con 3 a 5 variantes que no se repiten seguidas. La aleatoriedad usa un `random.Random(semilla)` inyectable, así que las pruebas son reproducibles.
  2. **Prioridad académica:** si un mensaje combina un saludo con una consulta, se responde la consulta. Esto evita el defecto típico de los bots de reglas: contestar «¡Hola!» a una pregunta real.
  3. **Contexto ligero sin estado en el servidor:** la referencia a la materia anterior viaja con la petición y el servidor la valida. Así no se agrega una tabla ni una memoria permanente, y el contexto no puede declarar progreso.
  4. **Mascota al estilo Codex Pet:** un personaje flotante con fondo transparente en vez de un botón circular. Las imágenes de referencia no llegaron, así que solo se tomó esa idea general.
     - El recorte se hace con un relleno por inundación más «color a alfa», sin redibujar.
     - La máquina de estados solo usa los fotogramas reales del GIF para hablar y saludar. Lo demás es CSS discreto.
     - Con `prefers-reduced-motion` no se anima ni se descarga la animación.
- **Resultados:** ver `docs/asistente.md`.
  - 25 pruebas de unidad, 2 E2E y una ejecución contra FastAPI + PostgreSQL.
  - El recorrido de las frases del encargo encontró 3 errores de reglas: «está» tomado como pronombre, el docente reconocido por prefijo y «olas» tomado como saludo. Los 3 se corrigieron con su prueba (`docs/bitacora_ia.md`).
- **Limitaciones:** las reglas no entienden negaciones ni varias consultas en un mismo mensaje, y un nombre genérico pide aclaración. Es el costo de no usar un modelo, y es intencional.

## Tema complementario: Model Context Protocol con el SDK oficial (2026-12-02)

**Problema.** Exponer el motor a agentes (Claude Code, Codex) sin abrir la base de datos ni duplicar reglas.

**Fuentes oficiales consultadas (2026-12-02):**
- Repositorio `modelcontextprotocol/python-sdk` (https://github.com/modelcontextprotocol/python-sdk):
  - la v2 es la línea estable, para la especificación 2026-07-28;
  - `pip install mcp` instala la 2.x, y para seguir en la v1 hay que fijar `mcp>=1.28,<2`.
- Documentación del SDK, «Low-level server» (https://py.sdk.modelcontextprotocol.io/advanced/low-level-server/):
  - los manejadores `on_list_tools` y `on_call_tool` reciben `(ctx, params)`;
  - **nada valida `arguments` contra `input_schema`**: lo valida el servidor;
  - `CallToolResult(is_error=True)` permite que el modelo se recupere;
  - `structured_content` debe coincidir con `output_schema`.
- PyPI: `mcp` 2.3.0, con licencia MIT y Python ≥ 3.10. Las dependencias se comprobaron con `pip check` en un entorno limpio.
- Código del paquete instalado (`mcp/server/lowlevel/server.py`, `transport_security.py`, `stdio.py`): `streamable_http_app(host="127.0.0.1")` activa por sí solo la protección contra DNS rebinding. Responde 421 a un `Host` inválido y 403 a un `Origin` inválido.

**Decisiones** (`docs/mcp.md`):

| Decisión | Motivo |
|---|---|
| Servidor de **bajo nivel** en vez de `MCPServer` con decoradores | Publica exactamente los esquemas JSON de `HERRAMIENTAS`, con `additionalProperties: false`, sin reescribirlos como firmas de Python. |
| Validación propia con `jsonschema` antes de `ejecutar` | El SDK no la hace. Así se rechazan parámetros desconocidos y `user_id` con un error legible para el modelo. |
| Perfil sintético explícito, sin identidad | Todavía no hay autorización por usuario acordada con I2. Un dato que da el agente no es prueba de identidad. |
| Rol PostgreSQL propio con `SELECT` en 2 tablas, y transacciones de solo lectura | Permisos mínimos verificables con `information_schema` y consultas reales. |
| stdio por defecto; HTTP solo en loopback con un indicador de pruebas | No hay autenticación remota todavía. |

**Aplicación real:**
- `tests/mcp/test_protocolo_mcp.py`, con un cliente MCP real por stdio y HTTP: **14/14 contra PostgreSQL 16** con el rol de solo lectura, localmente y en CI (`mcp.yml`, #54).
- Contenedor `--read-only` y `--cap-drop ALL`, verificado en CI.
- Demostración: 10 invocaciones reales (`docs/evidencias/mcp/`).

**Limitaciones:**
- El agente de la demo fue Claude en la sesión de I1, a través del cliente del SDK. El Claude Code anidado no pudo autenticarse.
- `generate_schedules` no recibe preferencias.
- Falta la autenticación para el HTTP remoto.

## Agent Skill propio (bloque avanzado)

`.claude/skills/usfq-catalog-validator/` valida ofertas y mallas antes de subirlas. La comparación de un agente con y sin el skill sobre los mismos 19 defectos sembrados está en `evidencias/comparacion.md`:
- **Con skill:** 19 de 19 sin falsos positivos, en 34,5 s.
- **Sin skill:** 18 de 19 con 2 falsos positivos, en 55,3 s.

Fue una sola ejecución por condición, así que no es una muestra estadística.
