# Guion de defensa: USFQ Schedule (PAA)

Para la presentación funcional prepara el entorno privado con el período 202620 publicado y una cuenta de prueba. Muestra las mallas 1CMP y 1MAC, busca una materia, confirma los docentes y el lugar del NRC, selecciona una teoría con un componente vinculado, genera un horario y compáralo con Gastón y MCP. Señala que la oferta funcional tiene 1.181 NRC de 19 áreas, con 645 NRC en la proyección para ambas mallas y optativas específicas. Los cupos corresponden a la consulta del 3 de diciembre; si la sección tiene reservas, la cifra disponible corresponde a cupos abiertos. Las métricas históricas de 1.164 NRC describen la consulta anterior de esas áreas. El entorno de pruebas del guion sirve para demostrar la automatización y los casos controlados.


**Duración:** la base es de **15 minutos** de exposición y demostración. Al final hay una tabla para recortar a 10 o ampliar a 20. **Hay que confirmar la duración que indique el profesor**; el repositorio no la registra.

**Reparto entre I1 (Soaks2112) e I2 (Le0Padill4):** es una propuesta de I1 y hay que acordarla con I2.

Todo usa **cuentas y perfiles sintéticos**. El catálogo 202620 del repositorio usa **docentes seudónimos**; si el día de la defensa se carga el catálogo funcional autorizado con nombres reales (#60, por solicitud del profesor), decirlo al mostrar «Clases y NRC».

Las preguntas probables y sus respuestas, con referencias al código, están en `docs/defensa_preguntas.md`.

## Estado verificado (actualizar el día de la defensa)

| Tema | Estado | Evidencia |
|---|---|---|
| Funcionalidades del producto | **Verificadas:** cuentas, onboarding, malla y prerrequisitos (inglés en secuencia), componentes ligados, 0 créditos, generador Top-K, horarios guardados con puntaje firmado, preferencias y asistente | `spec/spec.md` (R1–R27); pruebas citadas abajo |
| Pruebas HTTP reales | **13/13 contra FastAPI #52 con PostgreSQL**, ejecutadas por I2 y repetidas por I1 el 2026-12-02 | `tests/aceptacion/test_api_http.py`, revisión de I1 en #52 |
| Persistencia tras reiniciar | **Verificada:** I1 lo comprobó contra #49 (perfil, progreso y preferencias) e I2 contra #52, incluido el horario | `tests/aceptacion/reinicio.py`, PR #49 y #52 |
| E2E local | **OK** con el adaptador (cuentas, asistente, carrera de navegación y transición de rutas) | `tests/e2e/*.py`, #53, #55 |
| E2E remoto (CI `browser-postgres`) | **Falló en #52** (`f6ef1ec`). Está **en verde en #53 y #54**. La causa raíz en la web se corrige en **#55** | `docs/estado/e2e_transicion_rutas_i1_20261202.md` |
| MCP | **Verificado:** protocolo real 14/14 contra PostgreSQL con el rol de solo lectura, 17 casos de conformidad, contenedor en CI y 10 invocaciones reales. El defecto de concurrencia (trabajos abandonados por `abandon_on_cancel` que seguían ocupando el motor) está corregido en `aa4cf90`: como máximo 2 generaciones activas, con 5 pruebas de regresión deterministas | `docs/mcp.md`, `docs/evidencias/mcp/`, `tests/mcp/test_concurrencia_mcp.py`, #54 |
| Gastón | **Verificado:** 25 pruebas unitarias, 2 E2E con el adaptador (3 ejecuciones seguidas) y `test_asistente.py` contra uvicorn + PostgreSQL 16 local con el catálogo sintético del CI | `docs/asistente.md`, #59 |
| Docentes reales | Importación opcional con `--docentes-autorizados`; integración 24/24 contra PostgreSQL | `docs/privacidad_docentes.md`, #60 |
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

**Plan B:** la grabación de respaldo, **si se graba** (ver abajo; a la fecha no existe), y las capturas `docs/capturas/01–17`, generadas con datos sintéticos.

## Guion (15 minutos, 14 temas)

| Min | Quién | Tema | Qué se muestra o se dice |
|---|---|---|---|
| 0:00–1:00 | I1 | **1. Problema** | Armar un horario exige cruzar malla, prerrequisitos Y/O, inglés en secuencia, oferta con NRC y «Agrupado con», materias de 0 créditos y restricciones. La solución: el progreso del estudiante, la elegibilidad explicada, el Top-K de horarios y Gastón con fuentes. |
| 1:00–2:15 | I2 | **2. Arquitectura** | La web (sin reglas) llama a FastAPI (`api/`), que usa `ServicioAcademico` (`services/`) sobre `domain/` (estructuras de Estructuras de Datos) y PostgreSQL (snapshots publicados y datos de usuario). El MCP de solo lectura (`servidor_mcp/`) y Gastón reutilizan el mismo servicio. SDD/BDD: `spec/spec.md` (R1–R27) y 104 escenarios. |
| 2:15–3:00 | I2 | **3. Registro e inicio de sesión (demo)** | Registro con cuenta sintética, cookie `HttpOnly; Secure`, CSRF, cierre de sesión e inicio de sesión. Recordar: no usar credenciales institucionales. |
| 3:00–3:45 | I2 | **4. Progreso persistente (demo)** | Onboarding: carrera 1CMP y aprobadas ESL 0001–0003. Recargar la página: el progreso sigue ahí. Contar la prueba de reinicio de PostgreSQL y la API (#52). |
| 3:45–5:00 | I1 | **5. Prerrequisitos y estructuras** | En la malla, Inglés 5 aparece bloqueado con su motivo. En el editor: grafo curricular (DAG, orden topológico), AVL e índice de NRC (20 s cada uno; ver la tabla de estructuras). |
| 5:00–6:00 | I1 | **6. Profesores y componentes (demo)** | En «Clases y NRC», filtrar por docente. La teoría 4348 se añade con el ejercicio 4355 (comparten un código «Agrupado con»). |
| 6:00–7:15 | I1 | **7. Generación (demo)** | Sin viernes, con ESL 0004 (0 créditos): «Óptimos verificados». Explicar CSP, branch and bound con cota y heap Top-K, y el presupuesto que marca «parcial». |
| 7:15–7:45 | I2 | **8. Horarios guardados (demo)** | Guardar el horario #1, recargar y verlo en «Mis horarios». El puntaje va firmado con HMAC. |
| 7:45–9:30 | I1 | **9. Gastón (demo)** | Ver «Demo de Gastón» abajo. |
| 9:30–10:45 | I1 | **10. MCP (demo en terminal)** | `listar` muestra 8 herramientas. `get_eligible_courses` con el perfil sintético muestra ESL 0004 habilitada. `generate_schedules` con k = 5 y sin viernes da «optimo». Un `user_id` da `INVALID_TOOL_ARGS` y `run_sql` da error de protocolo. Mostrar `rol_lectura.sql` (2 tablas legibles) y contar la corrección de concurrencia. |
| 10:45–11:30 | I1 | **11. Agent Skill (demo)** | `validar_catalogo.py public/data/oferta.json`: 0 errores. Fixture con defectos: código de salida 1. `evaluar.py --script`: 19/19. Comparación con y sin el skill, y sus límites estadísticos (muestra pequeña, sin réplicas independientes). |
| 11:30–12:15 | I1 / I2 | **12. Investigación** | I1: Playwright (incluida la carrera de navegación reproducida de forma determinista), MCP con el SDK v2 y concurrencia en anyio, y el diseño de la mascota inspirado en Codex Pet. I2: PostgreSQL, Compose aislado y autenticación. |
| 12:15–13:00 | I2 | **13. CI/CD y seguridad** | Workflows: Python, calidad con cobertura ≥ 80 %, `browser-postgres` (E2E contra FastAPI + PostgreSQL), `u2-postgres`, `i3-web` (incluye `test_gaston.py`) y `mcp`. Seguridad: Argon2id, CSRF, Origin, límites por fallos, MCP de solo lectura, texto plano en Gastón y confirmación antes de guardar. |
| 13:00–14:15 | Ambos | **14. Errores reales y limitaciones** | Tres casos de `docs/bitacora_ia.md`: las vinculaciones libres antes de usar «Agrupado con»; los hilos abandonados del MCP que superaban el límite de concurrencia; la vista vieja activa en la transición de rutas, que no se arregló subiendo el timeout. Leer las limitaciones de arriba. |
| 14:15–15:00 | Ambos | **Cierre y preguntas** | Qué quedó verificado, qué queda pendiente y quién hizo qué. |

### Demo de Gastón (≈ 1:45)

1. **Mascota flotante.** Señalar a Gastón abajo a la derecha: sin círculo, con fondo transparente. Pasar el cursor (se inclina) y abrirlo.
2. **Saludo.** Escribir «hola Gastón»: responde con el nickname de la cuenta sintética y la animación original.
3. **Inglés.** «¿Qué inglés me toca?»: «Puedes tomar Inglés Nivel 4. Inglés Nivel 5 permanece bloqueado…», con fuentes.
4. **Materia bloqueada.** «¿Por qué no puedo tomar MAT 1202?»: el motivo exacto del motor. Luego «¿y qué profesores la dan?», para mostrar el contexto ligero.
5. **Horario.** «Hazme un horario sin viernes»: 3 opciones. Pulsar «Guardar #1» y mostrar la **confirmación**; aquí se puede cancelar.
6. **Agradecimiento.** «¡Gracias, Gastón!»: respuesta breve y la mascota celebra.
7. **Cierre.** Minimizar (la conversación se conserva), mostrar el aviso rojo y, si hay tiempo, «Ocultar a Gastón».

**Qué decir:**
- No hay un modelo de lenguaje: son reglas deterministas sobre `ServicioAcademico` y una base de 22 preguntas con fuentes.
- Sin sesión, Gastón invita a iniciar sesión en lugar de inventar.
- Respeta `prefers-reduced-motion`.

### Recortes y ampliación

| Duración | Cambios |
|---|---|
| **10 min** | Unir problema y arquitectura (1,5 min). Registro, progreso y guardado en una sola demo (2 min). Estructuras en 1 min (grafo, B&B y heap). Gastón en 1 min: pasos 2, 3, 5 y 6. MCP en 1 min (listar y `generate_schedules`). Skill solo con `evaluar.py` (30 s). Errores y limitaciones en 30 s. |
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

## Grabación de respaldo (procedimiento; **todavía no se grabó**)

1. **Entorno.** El Compose local de I2 o, si no está disponible, el adaptador. Usar solo cuentas sintéticas (`demo.ana`) y una ventana del navegador limpia, sin otras pestañas ni marcadores personales.
2. **Orden.** El mismo de la tabla de 15 minutos. La terminal del MCP y del skill se graba en un segundo tramo.
3. **Herramientas.**
   - **Web reproducible:** Playwright con `new_context(record_video_dir=…)` sobre los E2E (`test_asistente.py` y `test_gaston.py` ya recorren la demo de Gastón).
   - **Narración:** OBS o el grabador del sistema, a 1080p y 30 fps.
   - **Terminal:** `asciinema`.
4. **Revisión antes de compartir.** Que no aparezcan tokens, cookies, contraseñas, correos ni datos reales de estudiantes. Que se oiga y que dure lo acordado.
5. **Registro.** Guardar el video fuera del repositorio, en una carpeta compartida del equipo. Anotar en `docs/bitacora_ia.md` la fecha, los commits y el entorno. **Hasta entonces, no decir que el video existe.**

## Evidencias de contribución individual
- **PR por autor en el repositorio** (2026-12-02): Soaks2112 21, Le0Padill4 20, josef3883 10.
- **Commits sin merge en la rama integrada** (#55 sobre #53): Leonardo (Le0Padill4) 43, Soaks2112 22, Jose Francisco Diaz o josef3883 7.
  - El commit de integración sanitizada `88867c3` está a nombre de I2, pero trae unas 10 500 líneas de I1. Figura `Co-authored-by: Soaks2112` (ver R2 en `docs/revision_i1_pr47_48_49.md`).
- **I1:** servicios académicos, importación de la oferta, web, asistente y Gastón (#59), Agent Skill, aceptación, MCP (#54) y su corrección de concurrencia, corrección del E2E (#55), docentes autorizados (#60), revisiones de #47–#49 y #52, y la documentación de calidad e investigación.
- **I2:** PostgreSQL y migraciones, importador, cuentas y sesiones, API académica, Compose, integración sanitizada, diagnóstico del E2E (#53) y homelab.
- **Revisiones cruzadas en GitHub:** las de I1 están en #47, #48, #49 y #52.

## Antes de la defensa
1. Confirmar la duración con el profesor y ajustar la tabla de recortes.
2. Acordar el reparto con I2.
3. Repetir lo que indica `docs/aceptacion_backend_real.md` y `tests/mcp/test_protocolo_mcp.py` contra el entorno de la defensa, y actualizar la tabla de estado.
4. Confirmar qué PR se fusionaron y que la rama final no tenga datos reales: `git grep`, el validador del skill y el escaneo de `docs/privacidad_docentes.md`.
5. Confirmar con el equipo quién creó el GIF de la mascota y completar `docs/licencias_y_procedencia.md`.
6. Si se carga el catálogo con nombres reales, ajustar la banda «docentes sintéticos» de la página (#58) y decirlo en la demo.
