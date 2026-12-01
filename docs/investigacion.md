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

### Limitaciones
- Las pruebas corren contra el **adaptador de prueba**, no contra la API real de I2; integrarla requiere `USFQ_WEB_URL`.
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

## Agent Skill propio (bloque avanzado)

`.claude/skills/usfq-catalog-validator/` valida ofertas y mallas antes de subirlas. La comparación de un agente con y sin el skill sobre los mismos 19 defectos sembrados está en `evidencias/comparacion.md`:
- **Con skill:** 19 de 19 sin falsos positivos, en 34,5 s.
- **Sin skill:** 18 de 19 con 2 falsos positivos, en 55,3 s.

Fue una sola ejecución por condición, así que no es una muestra estadística.
