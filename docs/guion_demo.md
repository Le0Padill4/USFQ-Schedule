# Guion de defensa: USFQ Schedule (PAA)

**Duración:** la base es de **15 minutos** de exposición y demostración. Al final hay una tabla para recortar a 10 o ampliar a 20. **Hay que confirmar la duración que indique el profesor**; el repositorio no la registra.

**Reparto entre I1 (Soaks2112) e I2 (Le0Padill4):** es una propuesta de I1 y hay que acordarla con I2.

Todo usa **cuentas y perfiles sintéticos** y el catálogo 202620 con **docentes seudónimos**.

Las preguntas probables y sus respuestas, con referencias al código, están en `docs/defensa_preguntas.md`.

## Estado verificado (actualizar el día de la defensa)

| Tema | Estado | Evidencia |
|---|---|---|
| Funcionalidades del producto | **Verificadas:** cuentas, onboarding, malla y prerrequisitos (inglés en secuencia), componentes ligados, 0 créditos, generador Top-K, horarios guardados con puntaje firmado, preferencias y asistente | `spec/spec.md` (R1–R27); pruebas citadas abajo |
| Pruebas HTTP reales | **13/13 contra FastAPI #52 con PostgreSQL**, ejecutadas por I2 y repetidas por I1 el 2026-12-02 | `tests/aceptacion/test_api_http.py`, revisión de I1 en #52 |
| Persistencia tras reiniciar | **Verificada:** I1 lo comprobó contra #49 (perfil, progreso y preferencias) e I2 contra #52, incluido el horario | `tests/aceptacion/reinicio.py`, PR #49 y #52 |
| E2E local | **OK** con el adaptador (cuentas, asistente, carrera de navegación y transición de rutas) | `tests/e2e/*.py`, #53, #55 |
| E2E remoto (CI `browser-postgres`) | **Falló en #52** (`f6ef1ec`). Está **en verde en #53 y #54**. La causa raíz en la web se corrige en **#55** | `docs/estado/e2e_transicion_rutas_i1_20261202.md` |
| MCP | **Verificado:** protocolo real 14/14 contra PostgreSQL con el rol de solo lectura, contenedor en CI y 10 invocaciones reales | `docs/mcp.md`, `docs/evidencias/mcp/`, #54 |
| Agent Skill | **Verificado:** 19/19 sin falsos positivos; comparación con y sin el skill | `.claude/skills/usfq-catalog-validator/evidencias/` |
| Despliegue | **No comprobado por I1.** I2 informa una prueba en el homelab con un proyecto descartable (#51). No hay despliegue permanente ni release v1.0 | PR #51, #52 |

**Limitaciones que hay que decir en voz alta:**
- **Créditos:** el rango de 12–16 créditos es de la aplicación, no de la USFQ.
- **«Agrupado con»:** la regla se deduce del catálogo; no es una norma oficial.
- **Requisitos no publicados:** las materias sin requisitos en la malla pública aparecen habilitadas (por ejemplo, CMP 5992).
- **MCP:** `generate_schedules` no recibe preferencias, el MCP no usa perfiles persistentes y no tiene HTTP remoto por falta de autenticación.
- **Nueva versión de la malla:** deja a los usuarios existentes con 409 hasta que vuelvan a elegir su carrera (H1 en la revisión de I1 a #52).

## Preparación (antes de empezar)

```bash
# Producto: Compose de I2 en loopback (ver compose.u4.yml); si no está disponible, el adaptador local:
USFQ_DEV=1 python scripts/dev/servidor_dev.py --puerto 8780            # muestra «Modo desarrollo»: decirlo
# MCP (terminal 2), contra PostgreSQL con el rol de solo lectura o con archivos:
export USFQ_MCP_DATABASE_URL=postgresql+psycopg://usfq_mcp_lectura:…@127.0.0.1:5432/usfq   # o USFQ_MCP_FUENTE=archivos
python scripts/mcp/cliente_registro.py /tmp/demo.jsonl listar
```

**Cuenta:** `demo.ana`, con una contraseña sintética que escribe quien presenta, carrera 1CMP y aprobadas ESL 0001–0003.

**Plan B:** la grabación de respaldo (ver abajo) y las capturas `docs/capturas/01–13`, verificadas sin datos reales.

## Guion (15 minutos)

| Min | Quién | Bloque | Qué se muestra o se dice |
|---|---|---|---|
| 0:00–1:00 | I1 | **Problema y solución** | Armar un horario exige cruzar malla, prerrequisitos Y/O, inglés en secuencia, oferta con NRC y «Agrupado con», 0 créditos y restricciones. La solución: el progreso del estudiante, la elegibilidad explicada, el Top-K de horarios y un asistente con fuentes. |
| 1:00–2:30 | I2 | **Arquitectura** | La web (sin reglas) llama a FastAPI (`api/`, cuentas y API académica), que usa `ServicioAcademico` (`services/`, I1) sobre `domain/` (estructuras de Estructuras de Datos) y PostgreSQL (snapshots publicados y datos de usuario). El MCP de solo lectura (`servidor_mcp/`) reutiliza el mismo servicio. Integración sanitizada (#48). |
| 2:30–3:30 | I1 | **SDD y BDD** | `spec/spec.md`, del R1 al R27. Hay 104 escenarios en 19 archivos `.feature`, y los contratos están en `docs/contratos_paa.md`, `docs/contratos_asistente.md` y `docs/mcp_herramientas_i2.md`. El flujo es especificación, luego escenario, luego prueba, luego código. Ejemplo: R25 (perfil sintético en el MCP) tiene su escenario en `mcp.feature` y su prueba en `test_08`. |
| 3:30–6:00 | I1 + I2 | **Estructuras de datos** | Ver «Explicación de las estructuras» abajo. Mostrar `domain/` en el editor durante unos 20 s por estructura. |
| 6:00–7:30 | I1 | **Flujo académico (demo)** | En la malla, Inglés 5 aparece bloqueado con su motivo. La teoría 4348 se añade junto con el ejercicio 4355 (VJ/VK). En el generador: sin viernes y con ESL 0004 (0 créditos), resultado «Óptimos verificados». |
| 7:30–9:00 | I2 | **Login y persistencia (demo)** | Registro, cookie `HttpOnly; Secure`, CSRF, cierre de sesión e inicio de sesión. Guardar un horario y recargar la página. Explicar que el puntaje queda firmado con HMAC. Contar la prueba de reinicio de PostgreSQL y la API (#52). |
| 9:00–10:00 | I1 | **Asistente (demo)** | El cerdito, una pregunta frecuente con su fuente oficial, «¿Por qué no puedo tomar inglés 5?» y «genera un horario sin viernes», con la confirmación antes de guardar. Mostrar que `<img onerror>` aparece como texto. |
| 10:00–11:30 | I1 | **MCP (demo en terminal)** | `listar` muestra 8 herramientas. `get_eligible_courses` con el perfil sintético muestra ESL 0004 habilitada. `generate_schedules` con k = 5 y sin viernes da «optimo». Luego, un `user_id` da `INVALID_TOOL_ARGS` y `run_sql` da error de protocolo. Mostrar `rol_lectura.sql`: solo 2 tablas legibles. |
| 11:30–12:30 | I1 | **Agent Skill (demo)** | `validar_catalogo.py public/data/oferta.json`: 0 errores. Sobre el fixture con defectos, código de salida 1. `evaluar.py --script`: 19/19. Comparación con y sin el skill. |
| 12:30–13:15 | I1 / I2 | **Investigación** | I1: Playwright, incluida la carrera de navegación reproducida de forma determinista, y MCP con el SDK v2. I2: PostgreSQL, Compose aislado y autenticación. |
| 13:15–14:00 | I2 | **CI/CD y seguridad** | Los workflows (Python, calidad, `browser-postgres`, `u2-postgres`, `mcp` con el contenedor) y la seguridad: Argon2id, CSRF, Origin, límites por fallos, permisos mínimos del MCP y docentes seudónimos. |
| 14:00–14:30 | Ambos | **Errores reales de los agentes** | Tres casos de `docs/bitacora_ia.md`: las vinculaciones libres antes de usar «Agrupado con»; `CapacityLimiter` duplicado en el MCP, detectado por el cliente real; y la vista vieja activa en la transición de rutas, que no se arregló subiendo el timeout. |
| 14:30–15:00 | I2 | **Limitaciones y cierre** | Leer la lista de limitaciones de arriba y lo pendiente: release v1.0, el MCP dentro del Compose y la autorización por usuario en el MCP. |

### Recortes y ampliación

| Duración | Cambios |
|---|---|
| **10 min** | Unir problema y arquitectura (2 min). SDD/BDD en 30 s. Estructuras de datos en 1,5 min (grafo, AVL, B&B y heap). Una sola demo combinada de web (4 min: malla, componentes, generador, guardado). MCP en 1 min (listar y `generate_schedules`). El skill solo con `evaluar.py` (30 s). Errores y limitaciones en 30 s. |
| **20 min** | Agregar 2 min de demo de cambio de carrera y del caso H1. Mostrar el JSONL de la demo MCP. Agregar 1,5 min para el benchmark de B&B frente a CSP más heap (`docs/benchmarks_generador.md`) y 1 min para la revisión cruzada (#50, #52). |

## Explicación de las estructuras (código real)

| Estructura | Dónde | Qué decir |
|---|---|---|
| **Grafo curricular** (DAG) | `domain/curriculum_graph/graph.py` (`CourseGraph`: `add_prerequisite`, `bfs`, `dfs`, `topological_order`, `eligible_courses`) y `rules.py` | Las aristas van del prerrequisito al dependiente, y se rechazan los ciclos. Las reglas desconocidas bloquean, en lugar de habilitar. Los grupos O los evalúa `services/requisitos.py`. |
| **AVL** | `domain/course_index/avl.py` (`CourseAVL`: rotaciones, `get`, `range_items`) | Inserción y búsqueda en O(log n), con consultas por rango. `CourseIndex` lo usa con claves de código de materia. |
| **Índice de NRC** | `domain/course_index/nrc_index.py` (`NRCIndex`, sobre el AVL con clave `(periodo, NRC)`) | Rechaza duplicados sin sobrescribirlos y conserva los ceros a la izquierda. |
| **Conflictos de horario** | `domain/course_index/conflicts.py` | Intervalos semiabiertos `[inicio, fin)` por día; dos clases chocan si `overlaps` es verdadero. |
| **CSP y backtracking** | `domain/scheduling/generation.py` (`generate_backtracking`, `generate_csp` con forward checking y MRV) | Cada materia es una variable cuyo dominio son sus paralelos. Si una requerida se queda sin dominio, se corta la rama. |
| **Branch and bound** | `domain/scheduling/optimize.py` (`best_schedules_bnb`, `_build_bound`) | Usa una cota optimista por término del puntaje y poda cuando la cota es **estrictamente** menor que el peor puntaje del Top-K. Los hijos se exploran de mayor a menor cota. |
| **Heap Top-K** | `domain/scheduling/topk.py` (`BoundedHeap`, `top_k_heap`) | Un heap acotado a k que verifica su invariante: un hijo nunca es mejor que su padre. |
| **0 créditos** | `services/academico.py` (`ESCALA = 100`) | Una materia de c créditos entra como c·100 y una de 0 créditos como 1; el límite superior de créditos pasa a ser 16·100 + n_cero. Así el motor, que exige créditos ≥ 1, las acepta sin alterar el rango. Se verificó contra fuerza bruta en 200 instancias. |
| **Componentes ligados** | `services/vinculos.py` | Teoría y ejercicio o laboratorio son compatibles si comparten al menos un código «Agrupado con». No apareció ningún contraejemplo en 1164 NRC. |
| **Presupuesto** | `services/academico.py` (`PRESUPUESTO_NODOS = 400_000`, `OPCIONES_REDUCIDAS = 3`) | Si el presupuesto se agota, el resultado se marca «parcial» en vez de «óptimo». El MCP conserva esa distinción (`test_06`). |

## Grabación de respaldo (propuesta)
1. **Qué grabar.** Hacer la demo completa con el Compose local de I2, o con el adaptador si no está disponible, y la terminal del MCP y del skill. Solo cuentas sintéticas.
2. **Con qué grabar.**
   - **Web:** Playwright puede grabar video de los e2e con `new_context(record_video_dir=…)`, que es reproducible y se puede repetir.
   - **Presentación narrada:** OBS o el grabador del sistema.
   - **Terminal:** `asciinema` o una grabación de pantalla.
3. **Dónde guardarla.** Fuera del repositorio, por su tamaño, en una carpeta compartida del equipo. En `docs/bitacora_ia.md` registrar la fecha, los commits y el entorno.
4. **Antes de compartirla.** Revisar que no muestre tokens, cookies, contraseñas ni datos reales.

## Evidencias de contribución individual
- **PR por autor en el repositorio** (2026-12-02): Soaks2112 21, Le0Padill4 20, josef3883 10.
- **Commits sin merge en la rama integrada** (#55 sobre #53): Leonardo (Le0Padill4) 43, Soaks2112 22, Jose Francisco Diaz o josef3883 7.
  - El commit de integración sanitizada `88867c3` está a nombre de I2, pero trae unas 10 500 líneas de I1. Figura `Co-authored-by: Soaks2112` (ver R2 en `docs/revision_i1_pr47_48_49.md`).
- **I1:** servicios académicos, importación de la oferta, web, asistente, Agent Skill, aceptación, MCP (#54), corrección del E2E (#55), revisiones de #47–#49 y #52, y la documentación de calidad e investigación.
- **I2:** PostgreSQL y migraciones, importador, cuentas y sesiones, API académica, Compose, integración sanitizada, diagnóstico del E2E (#53) y homelab.
- **Revisiones cruzadas en GitHub:** las de I1 están en #47, #48, #49 y #52.

## Antes de la defensa
1. Confirmar la duración con el profesor y ajustar la tabla de recortes.
2. Acordar el reparto con I2.
3. Repetir lo que indica `docs/aceptacion_backend_real.md` y `tests/mcp/test_protocolo_mcp.py` contra el entorno de la defensa, y actualizar la tabla de estado.
4. Confirmar qué PR se fusionaron y que la rama final no tenga datos reales: `git grep`, el validador del skill y el escaneo de `docs/privacidad_docentes.md`.
5. Documentar la procedencia de la mascota (`docs/licencias_y_procedencia.md`).
