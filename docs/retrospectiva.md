# Retrospectiva — USFQ Schedule (PAA)

**Alcance:** del 24 de noviembre al 3 de diciembre de 2026.
**Fuentes:** solo hechos verificables en el historial de Git, los PR, `docs/bitacora_ia.md` y las pruebas.
**Autoría:** la redacta I1 con asistencia de Claude. Las reflexiones individuales que necesitan confirmación humana están marcadas como **[pendiente de confirmar por …]**; no se inventan testimonios de I2.

## 1. Cómo evolucionó el producto

| Etapa | Qué existía | PR |
|---|---|---|
| Estructuras de Datos | Motor en `domain/`: grafo curricular, AVL e índice de NRC, CSP con branch and bound y heap Top-K, más una web estática con reglas en el navegador | Historial de `main` (#1–#37) |
| Servicios | `ServicioAcademico` sobre `domain/`, con la oferta real 202620, vinculaciones «Agrupado con», restricciones y materias de 0 créditos | #38–#42 |
| Web con cuentas | Las reglas salen del navegador y pasan a la API; contrato `contratos_paa.md`; adaptador en memoria para desarrollar | #41, #43, #44 |
| Backend real | PostgreSQL con snapshots, importador transaccional, Argon2id y sesiones, API FastAPI y Compose aislado | #47–#49, #51, #52 |
| Integración y E2E | Aceptación HTTP de 13 escenarios, E2E contra FastAPI + PostgreSQL, persistencia tras reiniciar | #50, #52, #53, #55 |
| Bloque avanzado | Agent Skill, servidor MCP con SDK oficial, Gastón | #45, #54, #59 |
| Catálogo real | Nombres de docentes autorizados y restauración del catálogo funcional con conservación de usuarios | #60, #61 |
| Cierre | Rol `usfq_api`, dependencias sin vulnerabilidades conocidas, documentación y entrega | `release/v1.0` |

## 2. Decisiones acertadas

- **Las reglas en un solo lugar.** La web, Gastón y el MCP delegan en `ServicioAcademico`. Cuando se corrigió una regla (vinculaciones, 0 créditos), la corrección llegó a todos los consumidores a la vez, y el MCP pudo probarse con **equivalencia exacta** contra el servicio.
- **Snapshots inmutables del catálogo.** Restaurar el catálogo real (#61) no rompió cuentas ni horarios: los horarios anteriores quedan como históricos y el progreso fuera de la malla nueva se conserva como `historial`.
- **Probar contra el backend real y no solo contra el adaptador.** La aceptación HTTP (`tests/aceptacion/`) y los E2E con `USFQ_WEB_URL` encontraron defectos que el adaptador ocultaba (sección 3.5).
- **Fixtures sintéticos separados del catálogo funcional.** El modo `synthetic` es para CI y pruebas; el `authorized` exige procedencia oficial. El repositorio público no lleva datos institucionales con docentes.
- **Gastón sin modelo de lenguaje.** Es determinista, comprobable con semillas, no envía datos a terceros y no inventa políticas.
- **Revisión cruzada con reproducción.** Cada hallazgo se reprodujo antes de reportarlo: H1 en #52 por HTTP y en PostgreSQL; las 8 generaciones activas en #54 con un script.

## 3. Problemas encontrados, cómo se detectaron y cómo se corrigieron

### 3.1 Combinaciones incorrectas de teoría y ejercicios
- **Error del agente (1 de diciembre):** combinó libremente la teoría y los ejercicios de una misma materia, porque supuso que la oferta no decía qué paralelos iban juntos. El catálogo sí lo publica en el campo `liga` («Agrupado con»), que se descartó en la primera importación. Resultado: horarios inválidos, como MAT 1201 teoría 4348 con ejercicios 4356.
- **Detección:** al contrastar los horarios con el catálogo.
- **Corrección:** `services/vinculos.py` exige una vinculación publicada (#40), y el importador rechaza discordancias entre `liga` y `vinculos`. También se corrigió que «Práctica» y «Servicios» se trataran como «Teoría».

### 3.2 Exclusión de materias de 0 créditos
- **Problema:** el motor de Estructuras de Datos exige `credits >= 1`, así que los niveles de inglés (ESL, 0 créditos) no podían entrar al generador.
- **Corrección (#42):** sin modificar `domain/`, `ServicioAcademico` escala los créditos (×100, con 1 por cada materia de 0 créditos). Así el rango de 12 a 16 créditos reales sigue siendo exacto (`docs/generador_cero_creditos.md`), y se verificó con pruebas diferenciales y benchmarks.

### 3.3 Navegación asíncrona
- **Síntoma:** el E2E del flujo U4 de #52 fallaba de forma intermitente.
- **Causa raíz (reproducida de forma determinista por I1):** la vista de login seguía activa mientras `enrutar()` esperaba `/auth/session`, y el texto se escribía en la vista vieja.
- **Corrección:** I2 sincronizó el E2E de registro (#53). I1 corrigió la web: `enrutar()` desactiva la vista anterior antes de pintar la nueva (#55, con `test_transicion_rutas.py`, que falla sin la corrección). **No se arregló subiendo el timeout.**

### 3.4 Errores en las pruebas E2E
- **Mayúsculas:** se comparó el texto con `inner_text`, que devuelve mayúsculas por `text-transform`.
- **Navegación:** se usó `page.goto` para un cambio que solo afectaba al `#`.
- **Animación:** se midió el panel móvil durante la animación de apertura.
- **Catálogo equivocado:** la prueba de contexto de Gastón usaba MAT 1202, que no tiene NRC en el catálogo sintético del CI. Se detectó leyendo `scripts/synthetic_e2e_catalog.py` antes de subir, y se cambió a MAT 1201.
- **Conteo mal hecho:** un conteo de escenarios BDD contaba solo `Scenario` y no `Escenario`, y dio 50 en vez de 104.

### 3.5 Adaptador en memoria demasiado permisivo
- **El problema:** el adaptador de desarrollo (`scripts/dev/servidor_dev.py`) pasaba los 13 escenarios de aceptación, mientras que FastAPI (#49) pasaba 4. El adaptador:
  - aceptaba créditos mínimos mayores que los máximos;
  - normalizaba el usuario a minúsculas al iniciar sesión, lo que ocultaba que la web no lo hacía.
- **Lección:** que una prueba pase contra el adaptador no demuestra que funcione con el backend real. Desde entonces, los E2E de cuentas y de Gastón también corren contra FastAPI + PostgreSQL en el CI (`u4-e2e-real.yml`).

### 3.6 Concurrencia incorrecta del MCP
- **Error del agente (#54):** con `anyio.to_thread.run_sync(..., abandon_on_cancel=True)`, el `TIMEOUT` liberaba el cupo del `CapacityLimiter` mientras el hilo seguía generando.
- **Detección:** I2, en la revisión de #54, reprodujo 8 generaciones activas con un límite de 2. Antes de eso, el mismo agente había reutilizado el limitador de forma que anyio prohíbe, y toda llamada respondía `INTERNAL`.
- **Corrección:** `Cupos` y `_Trabajo` contabilizan el cupo hasta que termina el hilo; la espera está acotada. Hay 5 pruebas deterministas con `threading.Event`.

### 3.7 Catálogo sintético usado en la aplicación funcional
- **Contexto:** el 1 de diciembre se aplicó la regla de privacidad y la demo pública pasó a usar un catálogo sintético con docentes «Docente Sintético NNN» (#43). El despliegue en Vercel (#58) mostraba la franja «oferta y docentes sintéticos».
- **El error:** un catálogo pensado para pruebas terminó sirviendo a usuarios: los NRC, aulas y docentes no correspondían a la oferta real.
- **Corrección:** el profesor pidió los nombres reales asociados a las clases. Se separaron los modos: #60 agregó la importación opcional de docentes autorizados, y #61 hizo que el modo por defecto sea `authorized` y bloqueó `/data/` en FastAPI y nginx.

### 3.8 Restauración del catálogo real
- **Qué hizo I2 en #61:** restauró el catálogo autorizado del período 202620 (1.181 NRC, 352 docentes y 645 NRC proyectados a las dos mallas), conservando cuentas, progreso, preferencias y horarios mediante la publicación de un snapshot nuevo.
- **Verificación de I1:** con un catálogo autorizado local y en modo autorizado, la API respondió `/ready` y pasaron la aceptación 13/13 y los E2E.
- **Corrección adicional:** un defecto real de Gastón al cerrar sesión con una respuesta en curso (`1bf66c8`).

### 3.9 Otros errores de los agentes con impacto real
- **Gastón:**
  - «está» (verbo) se tomaba como el pronombre «esta» y respondía sobre la materia anterior;
  - el docente se resolvía por prefijo;
  - «olas» se normalizaba como saludo.
- **Mascota:** el primer recorte dejó blanco el hueco del rizo de la cola.
- **Linter:** `ruff --fix` modificó pruebas históricas de Estructuras de Datos de otros autores. Se revirtió.
- **Privacidad:** un comando imprimió fragmentos de nombres en el registro de la sesión. No se escribió en ningún archivo y quedó documentado.

Todos están en `docs/bitacora_ia.md`, con cómo se detectaron y cómo se corrigieron.

## 4. Qué aprendimos técnicamente

- **Datos de entrada:** los datos de la fuente tienen semántica implícita («Agrupado con», tipos de componente). Hay que modelarla explícitamente y validarla en el importador, no en la interfaz.
- **Hilos en async:** cancelar una tarea asíncrona no detiene un hilo. Si el trabajo corre en un hilo, los recursos deben contabilizarse hasta que termine.
- **Diseño de pruebas:** una prueba que falla sin la corrección (`test_transicion_rutas.py`, `test_concurrencia_mcp.py`) vale más que una que solo pasa con ella.
- **Snapshots versionados:** separan publicar de servir, y con eso los datos de usuario sobreviven a cambios de catálogo.
- **Permisos mínimos:** se pueden verificar con pruebas (`SQLSTATE 42501`), no solo declararse.
- **Dependencias:** un aviso de seguridad en una dependencia transitiva (Starlette) puede corregirse con una actualización mínima, si la suite completa vuelve a pasar.

## 5. Vibe coding frente a agentic engineering

En este proyecto la diferencia fue práctica:

| Vibe coding | Agentic engineering, como lo aplicamos |
|---|---|
| Aceptar lo que el agente produce si «parece funcionar» | Especificación primero (`spec/spec.md`, 109 escenarios BDD) y pruebas antes de declarar terminado |
| Probar contra lo que es fácil (el adaptador) | Probar contra el sistema real (FastAPI + PostgreSQL, Playwright, cliente MCP real) |
| Arreglar el síntoma (subir un timeout) | Reproducir la causa raíz de forma determinista y escribir la regresión |
| Confiar en las cifras del agente | Contrastar las cifras: el conteo BDD, las 8 generaciones activas y el 13/13 contra 4/13 se reprodujeron |
| El agente decide sobre datos y privacidad | Las reglas en `AGENTS.md`, las decisiones humanas registradas y los errores del agente documentados con evidencia |
| Un solo agente se autoaprueba | Revisión cruzada entre integrantes; nadie aprobó sus propios PR |

Los agentes (Claude en I1 y Codex en I2) aceleraron la implementación, pero los defectos más caros los encontraron **pruebas contra el sistema real y revisiones humanas**, no el agente que los introdujo.

## 6. Limitaciones que permanecen

- **Cotejo histórico:** falta el archivo de 1.164 NRC del 1 de diciembre para cotejarlo por NRC.
- **Requisitos no acreditados:** los correquisitos y equivalencias que no figuran en las fuentes revisadas no se acreditan; «Agrupado con» se interpreta de forma empírica.
- **Gastón:** usa reglas, así que no entiende negaciones complejas ni varias consultas en un mismo mensaje.
- **MCP:** no recibe preferencias en `generate_schedules`, y el HTTP remoto está deshabilitado.
- **Rol de la API:** el rol `usfq_api` está listo, pero falta adoptarlo en Compose y en producción (I2).
- **Operación:** la purga de sesiones no está programada.
- **Agente como cliente:** la conexión de Claude Code y Codex como clientes MCP no se verificó.

## 7. Reflexiones individuales

- **I1 (Soaks2112):** **[pendiente de confirmar por I1]**. Propuesta basada en hechos:
  - la mayor fuente de defectos fue suponer el comportamiento de la fuente de datos y del backend sin verificarlo;
  - lo más útil fue reproducir cada fallo antes de corregirlo.
- **I2 (Le0Padill4):** **[pendiente de que lo escriba I2]**.
