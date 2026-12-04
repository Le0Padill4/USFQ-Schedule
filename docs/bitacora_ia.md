# Bitácora de IA

| Fecha | Uso | Evidencia/revisión |
|---|---|---|
| 2026-11-24 | Codex ayudó a interpretar los documentos y redactó el primer borrador de contratos, arquitectura, planificación y guías del repositorio. | El equipo aún debe revisar y aceptar/rechazar cada decisión mediante PR. No se registran pruebas ejecutadas ni errores del agente observados durante la implementación. |
| 2026-12-01 | Claude (Claude Code) importó la oferta 202620 del catálogo con la sesión de I3/I1, creó la capa `services/` (PR #38) y la web de horarios. | Pruebas ejecutadas en cada PR; evidencia en los PR #37, #38, #39 y en la rama `feat/i1-oferta-vinculos`. |
| 2026-12-01 | **Error del agente:** combinó libremente teoría y ejercicios de una misma materia, porque supuso que la oferta no decía qué paralelos iban juntos. El catálogo sí lo publica en el campo `liga` («Agrupado con»), que el agente descartó en la primera importación. Consecuencia: horarios inválidos (p. ej., MAT 1201 teoría 4348 con ejercicios 4356). | Corregido con `services/vinculos.py`, la reimportación con `vinculos` y las pruebas `tests/test_i1_reglas_y_vinculos.py`. El análisis de las 52 materias con varios componentes está en `docs/vinculos_componentes.md`. |
| 2026-12-01 | **Error del agente:** trató los tipos `Práctica` y `Servicios` como si fueran «Teoría». Con eso GST 2001 parecía tener un solo componente aunque el catálogo agrupa sus secciones. | Detectado al revisar los tipos con códigos de vinculación en las 1164 secciones. `Seccion.componente` ahora usa el tipo publicado. |
| 2026-12-01 | **Error del agente:** la primera versión de `restricciones_seccion.py` recorría `(("carreras_excluidos", "excluye"))`, que es una tupla de dos cadenas y no una tupla de pares. | Detectado en revisión antes de ejecutar; se reescribió sin el bucle. |
| 2026-12-01 | **Error del agente:** la prueba de resultados parciales asumió un presupuesto que provocaba `SEARCH_LIMIT` en vez de un resultado parcial. | Se midió el número de nodos por presupuesto (1–14). La prueba fija `OPCIONES_REDUCIDAS=1` y un presupuesto de 6 nodos. |
| 2026-12-01 | **Decisión del agente revertida por el usuario:** en la primera importación omitió los nombres de docentes por la regla de `AGENTS.md` sobre datos personales. | I1 aprobó guardarlos (PR #39) y luego decidió mantenerlos aunque el prompt de PAA pedía no publicarlos. La decisión y el riesgo están registrados en `docs/fuentes_academicas.md`. |
| 2026-12-01 | **Error del agente (web):** en móvil, la navegación se salía de la barra. `flex: 1` anulaba el `width: 100%` que debía mandarla a otra fila. | Visto en la captura de 390 px. Corregido con `flex: 0 0 100%`; la nueva captura está en `docs/capturas/10-movil-panel.png`. |
| 2026-12-01 | **Error del agente (prueba e2e):** comparó el texto de una etiqueta con `inner_text`, que devuelve el texto en mayúsculas por `text-transform`. Además navegó con `page.goto` a una URL que solo cambiaba el `#`, antes de que terminara la pantalla anterior. | Se usa `text_content()` y se espera el panel de Beto antes de cambiar `location.hash`. |
| 2026-12-01 | **Error del agente:** en `normalizar_oferta.py`, la variable `docentes` del bucle tapó el parámetro `docentes` de `normalizar()`. La primera ejecución falló con `ValueError`. | Se renombró el parámetro a `modo_docentes`. La prueba `test_seudonimos_conservan_la_estructura` cubre el modo por defecto. |
| 2026-12-01 | **Decisión revisada:** el agente había publicado nombres reales de docentes por pedido del usuario (PR #39). El prompt de PAA posterior exige datos sintéticos. | Se reemplazaron por seudónimos y se documentó la exposición sin reproducir los datos. La remediación propuesta (squash, cierre de #39, soporte de GitHub) está en `docs/privacidad_docentes.md`; no se reescribió el historial. |
| 2026-12-01 | **Hallazgo del agente:** el benchmark mostró 0 podas con «menos huecos» o sin preferencias. La cota de huecos del dominio es 0 y los empates no se podan. | Documentado en `docs/optimizacion_generador.md` como propuesta; `domain/` no se modificó. |
| 2026-12-01 | **Error del agente (asistente):** `.asis-panel { display: flex }` anulaba el atributo `hidden`, así que el panel nunca se cerraba ni se minimizaba. | Detectado por la prueba e2e (Escape no lo ocultaba). Corregido con `.asis-panel[hidden] { display: none }`. |
| 2026-12-01 | **Error del agente (asistente):** el patrón de intención «inglés» capturaba «¿por qué está bloqueada inglés 5?» antes que «por qué bloqueada». El motivo además salía en minúsculas («esl 0004»). | Se reordenaron las intenciones y se corrigió el formato. Lo cubren pruebas de formulaciones. |
| 2026-12-01 | **Error del agente (prueba e2e):** midió el ancho del panel móvil durante la animación de apertura (`scale(.97)`) y esperaba 6 mensajes donde había 5. | La espera ahora incluye `data-estado="reposo"`; se corrigió el conteo. |
| 2026-12-01 | **Error del agente (base de conocimiento):** «cuántas materias puedo tomar por semestre» se recuperaba como «materias disponibles». | Se añadió una desambiguación explícita (`FAQ_FORZADAS`) con su prueba. |
| 2026-12-01 | **Error del agente (skill):** el validador no detectaba un NRC duplicado en CSV. Al leer el CSV agrupaba las filas por NRC, así que dos materias distintas con el mismo NRC quedaban fusionadas. | Lo detectó `scripts/evaluar.py` contra `fixtures/esperado.json` (falso negativo). Ahora un NRC repetido con otro `codigo` es `NRC_DUPLICADO`. |
| 2026-12-01 | **Decisión revisada (skill):** un requisito con un código que no está en la malla ni en `names` era advertencia. | Se cambió a error porque deja la materia sin poder evaluarse. Lo cubre el fixture `malla_errores.json`. |
| 2026-12-01 | **Evaluación del skill con dos subagentes**, sin y con el skill y sobre los mismos 19 defectos. Sin el skill el agente no detectó un docente real (lo calificó como advertencia) y marcó 2 falsos positivos (9106 como COMPONENTE y 9107 como VINCULO). | `.claude/skills/usfq-catalog-validator/evidencias/comparacion.md`. Fue una ejecución por condición y la activación del skill fue indicada, no automática. |
| 2026-12-01 | **Error del agente (linter):** `ruff --fix` sobre `tests/test_i1_*.py` también modificó pruebas históricas de Estructuras de Datos de otros autores y `scripts/run_unittest_ci.py`. | Se revirtieron esos archivos antes de hacer commit. `ruff.toml` limita el alcance al código PAA de I1. Detalle en `docs/calidad.md`. |
| 2026-12-01 | **Hallazgo del linter:** 6 `B023` en el validador (la función de ciclos capturaba variables del bucle), 4 `zip` sin `strict` y 37 líneas largas. | Corregidos a mano y sin subir el límite. Después siguen OK las 229 pruebas y los 2 e2e. |
| 2026-12-01 | **Error del agente (CI):** el job `documentation` (`git diff --check`) fallaba en #42–#44 porque `benchmarks/generador_bnb.py` dejaba una línea en blanco al final de `docs/benchmarks_generador.md`. | Corregido en #42 y llevado a #43, #44 y al PR del skill con merges, sin `--force`. |
| 2026-12-01 | **Error del agente (documentación):** el borrador del guion de demostración suponía comportamientos del asistente sin haberlos verificado: un caso de Inglés 5 bloqueado con ESL 0004 ya aprobado, y «borra mi progreso». | Se ejecutaron las preguntas contra el asistente real y se ajustó el guion a sus respuestas. |
| 2026-12-01 | **Revisión cruzada de #47, #48 y #49:** Claude ejecutó las pruebas de I2 con PostgreSQL 16 local, comparó #48 contra #45 blob por blob y la equivalencia de servicios con el catálogo completo (63 consultas más 2 generaciones, 0 diferencias). También corrió una suite HTTP nueva contra FastAPI. | `docs/revision_i1_pr47_48_49.md` y `docs/aceptacion_backend_real.md`. |
| 2026-12-01 | **Error del adaptador de I1, encontrado por la suite de aceptación:** `PUT /me/preferences` aceptaba créditos mínimos mayores que los máximos, sin validar los rangos del contrato. | Ahora responde 422 `INVALID_PREFERENCES`. Lo cubre `test_10` de `tests/aceptacion/test_api_http.py`. |
| 2026-12-01 | **Error de la web de I1, encontrado al probar contra FastAPI:** pasaba el usuario a minúsculas al registrar, pero no al iniciar sesión. El adaptador lo normalizaba y ocultaba el problema; contra #49, «Demo.Ana» daba 401. | `public/js/app.js` ahora normaliza también en el login. |
| 2026-12-01 | **Error del agente (privacidad, procedimiento):** al revisar falsos positivos, un comando imprimió en el registro privado de la sesión los fragmentos de nombres del historial. No se escribió en ningún archivo, commit ni PR. Además, la primera comprobación unía varios docentes en una sola cadena y por eso era débil. | Se repitió separando cada docente y sin imprimir nada: 223 docentes, 0 coincidencias. El procedimiento correcto está en `docs/privacidad_docentes.md`. |
| 2026-12-01 | **Error del agente (revisión):** el borrador de la revisión afirmaba que las 8 generaciones del cotejo con PostgreSQL daban horarios no vacíos, sin haberlo comprobado. | Se ejecutaron dos generaciones de primer semestre contra PostgreSQL: 3 y 5 horarios idénticos. Se corrigió el texto. |
| 2026-12-02 | **Causa raíz del fallo E2E U4 (#52):** I1 lo reprodujo de forma determinista. La vista de login seguía activa mientras `enrutar()` esperaba `/auth/session`, y el usuario se escribía allí. El defecto lo tenía mi `enrutar()` original; la prueba solo lo exponía. | `docs/estado/e2e_transicion_rutas_i1_20261202.md`. La corrección en `app.js` complementa la de la prueba en #53, y `test_transicion_rutas.py` falla sin ella. |
| 2026-12-02 | **MCP (I1):** Claude implementó `servidor_mcp/` con el SDK oficial `mcp` 2.3.0, servidor de bajo nivel, delegando en `ejecutar` y `ServicioAcademico`. Consultó el repositorio y la documentación oficial de la v2 y leyó el código del paquete instalado para usar la API exacta (`Server`, `Client`, `stdio_server`, `streamable_http_app`). | `docs/mcp.md`. Protocolo contra PostgreSQL 16 con el rol de solo lectura: 14/14. |
| 2026-12-02 | **Error del agente (MCP):** usó el mismo `anyio.CapacityLimiter` en `async with` y como `limiter` del hilo de trabajo. anyio lo prohíbe y toda llamada respondía `INTERNAL`. | Lo detectó la primera prueba de humo con un cliente MCP real. Se separaron los límites: llamadas, generaciones e hilos. |
| 2026-12-02 | **Demostración con agente:** el Claude Code anidado (`claude -p --mcp-config`) respondió «Authentication error». No se forzaron credenciales. | La demo usa a Claude, de esta sesión, con el cliente oficial del SDK, y registra las invocaciones reales en `docs/evidencias/mcp/demo_agente_20261202.jsonl`. Así lo declara `docs/evidencias/mcp/demo_agente.md`. |
| 2026-12-02 | **Error del agente (documentación):** el guion de #50 decía «50 escenarios BDD». El conteo buscaba solo `Scenario` y dejaba fuera `Escenario`. | Recontado con las dos palabras: 104 escenarios en 19 archivos. Corregido en `docs/guion_demo.md`. |
| 2026-12-02 | **Revisión de #52 (I1):** aceptación 13/13 y puntaje firmado comprobados. Hallazgos verificados: H1, el 409 `CURRICULUM_MISMATCH` para usuarios existentes al publicar una malla nueva (reproducido por HTTP y en el navegador), y H2, la API comparte las credenciales del dueño del esquema. Se descartó un supuesto problema de rendimiento tras medirlo (unos 20 ms por petición). | Revisión publicada en GitHub (#52). |
| 2026-12-02 | **Error del agente (MCP, #54):** con `anyio.to_thread.run_sync(..., abandon_on_cancel=True)` el `TIMEOUT` liberaba el cupo del `CapacityLimiter` mientras el hilo seguía generando. Con timeouts repetidos hubo 8 generaciones activas con límite 2. | Reproducido con un script. Corregido en `aa4cf90` con `Cupos` y `_Trabajo`, que liberan el cupo cuando el hilo termina, y con espera acotada y `SERVER_BUSY`. Lo cubren 5 pruebas deterministas en `tests/mcp/test_concurrencia_mcp.py`, estables en 5 ejecuciones. |
| 2026-12-02 | **Gastón (I1, #59):** Claude implementó la capa conversacional determinista, el contexto ligero, la mascota transparente y la ventana nueva. No se usa un modelo de lenguaje. | `docs/asistente.md`; 25 pruebas en `tests/test_i1_gaston.py`; 2 E2E; `test_asistente.py` contra uvicorn + PostgreSQL 16 local. |
| 2026-12-02 | **Error del agente (Gastón):** la palabra «esta» se trataba como referencia a la materia anterior, pero en «¿Por qué está bloqueado mi inglés?» es el verbo «está» sin tilde. La respuesta hablaba de MAT 1202 en vez del inglés. | Detectado al recorrer las frases del encargo con y sin sesión. Las referencias se limitan a pronombres claros («esa materia», «la dan», «tomarla») y a seguimientos cortos; las preguntas por «mi inglés» van directo al inglés. |
| 2026-12-02 | **Error del agente (Gastón):** el docente se reconocía con dos palabras en común, así que «Docente Sintético 029» se resolvía como el primer «Docente Sintético». | Detectado en la misma exploración. Ahora gana el nombre completo, o el único con más palabras en común. Lo cubre `test_ultimo_profesor`. |
| 2026-12-02 | **Error del agente (Gastón):** al normalizar «olas» quedaba «holas», que es un saludo. | Lo detectó la prueba `test_sin_falsos_positivos_sociales`. Solo «ola» sin «s» se trata como saludo. |
| 2026-12-02 | **Error del agente (mascota):** el primer recorte dejó blanco el hueco del rizo de la cola, que está encerrado por la línea y no se conecta con el borde. | Visto al revisar el recorte sobre fondo oscuro. Los huecos casi blancos rodeados de línea negra también se tratan como fondo; el logotipo y los brillos no cambian. `--verificar` comprueba esquinas, halo y opacidad. |
| 2026-12-02 | **Error del agente (prueba E2E):** la nueva prueba de contexto usaba MAT 1202, que no tiene NRC en el catálogo sintético del flujo U4. Contra el backend real habría fallado aunque el producto estuviera bien. | Detectado al leer `scripts/synthetic_e2e_catalog.py` antes de subir. Se cambió a MAT 1201, que tiene NRC en los dos catálogos, y se ejecutó contra uvicorn + PostgreSQL con ese catálogo. |
| 2026-12-02 | **Decisión del usuario (docentes):** el profesor pidió nombres reales de docentes asociados a las clases. | #60: importación opcional `--docentes-autorizados`, sin reescribir el historial; el repositorio público conserva los seudónimos. Esto cierra la decisión que antes estaba abierta. |

Añadir solo usos, errores observados y correcciones reales; nunca inventar casos para satisfacer el mínimo de la guía.

### U3 — cambio de carrera desde el onboarding

El primer borrador de I2 rechazaba `carrera: null`, pero el frontend de Soaks lo
usa para volver a escoger carrera. Se detectó al contrastar `public/js/app.js`
con el adaptador y el contrato. Habría impedido regresar al selector de carrera.
Se corrigió para limpiar la selección y marcar onboarding incompleto sin borrar
silenciosamente el progreso; la prueba HTTP de perfil y progreso verifica el
caso. La prueba E2E de la interfaz contra la API real todavía está pendiente.

### U4 — integración real y correcciones detectadas

- Un CSRF con byte no ASCII producía `TypeError`; se reprodujo enviando bytes
  HTTP reales, se restringió el formato antes de comparar y ahora responde 403.
  El primer intento de prueba no llegó al servidor porque el cliente rechazó la
  cabecera; se corrigió la prueba antes de confirmar el defecto.
- La navegación de registro podía renderizar dos veces y perder texto. En el
  navegador conectado a la API se detectó un rechazo intermitente; se corrigió
  la llamada duplicada al enrutador y se repitieron los flujos.
- La función de restricciones omitía avisos de campus y claves desconocidas.
  La prueba de regresión falló antes del cambio y ahora las marca sin verificar.
- El primer Compose falló al interpretar archivos AppleDouble como migraciones;
  se excluyeron del contexto. Después el proxy sin red de borde no publicó su
  puerto y luego el certificado carecía de SNI predeterminado. Se corrigió la
  red de loopback y el SNI, y la prueba aislada de reinicio pasó. Estas pruebas
  no alteraron la base PostgreSQL de los demás servicios.
- La primera prueba de navegador tras reiniciar recargaba repetidamente antes de
  que la pantalla terminara su petición y no llegó a comprobar el resultado.
  Se corrigió la espera para observar el detalle y la repetición verificó sesión,
  progreso y horario tras reiniciar PostgreSQL y FastAPI en Compose descartable.
- La primera regla de detección de cédulas también rechazó un identificador
  sintético alfanumérico con diez dígitos consecutivos. La repetición PostgreSQL
  lo detectó; se ajustaron los límites de palabra y se añadieron pruebas para
  el identificador y para un número aislado. No es una revisión de privacidad
  exhaustiva.
- El workflow E2E real se rechazó antes de ejecutar jobs porque usaba el
  contexto `runner` dentro del entorno del job. Se trasladó la ruta temporal al
  paso de preparación mediante `GITHUB_ENV`. El resultado debe verificarse en
  el nuevo head; no se considera un E2E de CI hasta que ejecute.
- El CI posterior reveló otra carrera de enrutamiento: una respuesta de sesión
  iniciada en la vista anterior podía sustituir el formulario de registro. La
  prueba con respuesta retrasada falló en el head anterior y pasó después de
  ignorar respuestas de rutas obsoletas. Se conservaron los dos E2E originales.

### Integración de revisión #50 y aceptación HTTP real

- Se integraron los cambios de Soaks2112 del PR #50 sobre la rama basada en #48, manteniendo su autoría en el commit de incorporación. Los cambios U3/U4 verificados se preservaron.
- El catálogo de pruebas genera solo datos inventados; el identificador de período `202620` se usa por compatibilidad con las pruebas HTTP y no implica que el contenido sea una oferta real.
- En PostgreSQL descartable: 23 pruebas de integración aprobadas, incluidas regresiones de respuestas HTTP, usuarios normalizados, IP compartida y limpieza del progreso al eliminar la carrera. La limpieza de sesiones e intentos es explícita, no está programada.
- Con FastAPI, PostgreSQL y HTTPS locales: 13/13 escenarios HTTP de #50 y los recorridos de navegador de cuentas y asistente aprobados. La respuesta 404 observada en el E2E corresponde a la comprobación deliberada de aislamiento.
- El límite separa registro, fallos por usuario y fallos por IP; los inicios de sesión correctos no consumen el cupo de fallos. El proxy no confía en cabeceras de IP reenviadas; detrás de un proxy, la IP común es una limitación operativa.
- OCR de 13 capturas: ninguna coincidencia textual completa con 222 etiquetas comparadas. Esta comprobación no demuestra ausencia total de datos personales ni sustituye la revisión de historial, artefactos y texto libre.
- Pendiente: verificar el puntaje de horarios guardados (actualmente se descarta el valor suministrado), MCP de producción y cliente real, pruebas de reinicio sobre esta rama, Compose con MCP, auditoría completa de privacidad, revisión de PR antiguos y release. No fusionar ni desplegar permanentemente sin las autorizaciones indicadas.
- Verificación posterior: la prueba `reinicio.py` guardó un horario y recuperó perfil, progreso, preferencias y horario después de reiniciar tanto PostgreSQL como FastAPI. El estado temporal con credenciales sintéticas se eliminó.
- El motor firma el puntaje generado vinculándolo al usuario, snapshot y NRC; al guardar se valida el horario y se verifica el comprobante. Puntajes sin comprobante se descartan; comprobantes alterados o de otra cuenta se rechazan. El puntaje refleja las preferencias usadas durante la generación, no necesariamente las preferencias actuales.
