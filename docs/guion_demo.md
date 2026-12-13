# Guion de defensa: USFQ Schedule (PAA)

**Versión:** v1.0, rama `release/v1.0`. La demo funcional usa el **catálogo real autorizado 202620**: en producción (<https://usfq-schedule.vercel.app/>, que administra I2) o en el entorno privado de I2 con el catálogo cargado mediante `--catalog-mode authorized`. Las cuentas son **siempre sintéticas**.

**Duración:** la base es de **15 minutos** de exposición y demostración. Al final hay una tabla para recortar a 10 o ampliar a 20. **Hay que confirmar la duración que indique el profesor**; el repositorio no la registra.

**Reparto entre I1 (Soaks2112) e I2 (Le0Padill4):** es una propuesta de I1 y hay que acordarla con I2.

Las cuentas y los perfiles son **sintéticos**. Los docentes, NRC, aulas y horarios son los **reales** del catálogo autorizado, como pidió el profesor. Si el entorno de la defensa no tiene el catálogo autorizado, la API responde `CATALOG_NOT_READY`; el plan B es el adaptador con el catálogo sintético del repositorio, y hay que decirlo.

Las preguntas probables y sus respuestas, con referencias al código, están en `docs/defensa_preguntas.md`.

## Estado verificado (3 de diciembre de 2026; actualizar el día de la defensa)

| Tema | Estado | Evidencia |
|---|---|---|
| Producto completo | **Verificado** en `release/v1.0`: cuentas, onboarding, malla y prerrequisitos, componentes ligados, 0 créditos, generador Top-K, horarios guardados con puntaje firmado, preferencias y Gastón | `docs/entrega/release_v1.0.md` |
| Backend real | Aceptación HTTP 13/13; `test_web_cuentas` y `test_asistente` contra FastAPI + PostgreSQL 16 en modo autorizado y con la API conectada como `usfq_api` | `docs/seguridad.md`, `docs/aceptacion_backend_real.md` |
| Persistencia tras reiniciar | Verificada en CI (`test_restart_real.py`) y por I1 e I2 en #49 y #52 | `u4-e2e-real.yml` |
| Catálogo real | 1.181 NRC, 352 docentes y 645 NRC proyectados, según la evidencia de I2 (#61). I1 no tuvo acceso al archivo privado | `docs/fuentes_academicas.md` |
| MCP | Protocolo 14/14 contra PostgreSQL, 17 casos de conformidad, concurrencia 5/5 y contenedor en CI | `docs/mcp.md` |
| Gastón | 25 pruebas unitarias y 2 E2E; corrección de I2 al cerrar sesión (`1bf66c8`) | `docs/asistente.md` |
| Agent Skill | 19/19 sin falsos positivos frente a 18/19 con 2 falsos positivos sin el skill (una ejecución por condición) | `.claude/skills/usfq-catalog-validator/evidencias/` |
| Despliegue | Producción en Vercel administrada por I2; **I2 está terminando la actualización con el catálogo real** | — |
| Release v1.0 | Preparado, **no publicado** | `docs/entrega/release_v1.0.md` |
| Video de respaldo | **No existe todavía** | Procedimiento abajo |

**Limitaciones que hay que decir en voz alta:**
- **Créditos:** el rango de 12–16 créditos es de la aplicación, no de la USFQ.
- **«Agrupado con»:** la regla se deduce del catálogo; no es una norma oficial.
- **Requisitos no acreditados:** los correquisitos y equivalencias que no están en las fuentes no se acreditan, y las materias sin requisitos publicados aparecen habilitadas.
- **MCP:** `generate_schedules` no recibe preferencias, y no tiene HTTP remoto por falta de autenticación.
- **Cotejo histórico:** falta el archivo histórico de 1.164 NRC para cotejarlo por NRC.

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

## Guion (15 minutos, 17 pasos)

| Min | Quién | Paso | Qué se muestra o se dice |
|---|---|---|---|
| 0:00–0:45 | I1 | **Problema** (introducción) | Malla con prerrequisitos Y/O, inglés de 0 créditos, NRC vinculados por «Agrupado con», restricciones. Un error se paga en la matrícula. |
| 0:45–1:30 | I2 | **1. Registro y login** | Cuenta sintética nueva, cierre de sesión e inicio de sesión. Cookie `HttpOnly; Secure`, CSRF y Argon2id. No usar credenciales institucionales. |
| 1:30–2:00 | I2 | **2. Selección de carrera** | Onboarding: 1CMP y aprobadas ESL 0001–0003. Recargar: el progreso sigue. |
| 2:00–2:45 | I1 | **3. Materias reales** | Malla 1CMP con los nombres oficiales; estados aprobada, habilitada y bloqueada. |
| 2:45–3:30 | I1 | **4. Prerrequisitos** | Inglés 5 bloqueado con su motivo; un requisito O (MAT 1202). |
| 3:30–4:15 | I1 | **5. NRC y docentes reales** | «Clases y NRC»: buscar una materia y filtrar por docente. Los nombres son los publicados (solicitud del profesor, #60 y #61). |
| 4:15–4:45 | I1 | **6. Ubicaciones y horarios** | Campus, edificio, aula y bloques de un NRC; «cupos por confirmar» cuando la fuente no los da. |
| 4:45–5:30 | I1 | **7. Componentes vinculados** | Elegir una teoría: solo se ofrecen los ejercicios o laboratorios con el mismo código «Agrupado con». |
| 5:30–6:45 | I1 | **8. Generación automática** | Sin viernes y con un nivel de inglés de 0 créditos: «Óptimos verificados». Explicar CSP, branch and bound con cota, heap Top-K y presupuesto («parcial»). |
| 6:45–7:15 | I2 | **9. Horarios guardados** | Guardar el #1 (con confirmación), recargar y abrirlo en «Mis horarios». El puntaje va firmado con HMAC. |
| 7:15–9:00 | I1 | **10. Gastón** | Ver «Demo de Gastón». |
| 9:00–10:00 | I1 | **11. MCP** (terminal) | `listar` muestra 8 herramientas; `generate_schedules` sin viernes; `user_id` da `INVALID_TOOL_ARGS`; mostrar el rol de solo lectura y la corrección de concurrencia. |
| 10:00–10:40 | I1 | **12. Agent Skill** | `validar_catalogo.py` sobre el fixture con defectos (código 1); `evaluar.py` da 19/19; la comparación con y sin el skill y su límite (una ejecución). |
| 10:40–11:20 | I1 / I2 | **13. Investigación** | Playwright y la navegación asíncrona; MCP y anyio; Gastón sin LLM; PostgreSQL y autenticación (`docs/investigacion.md`). |
| 11:20–12:10 | I2 | **14. Arquitectura** | Diagrama de `docs/arquitectura.md`: web → FastAPI → `ServicioAcademico` → `domain/`; repositorio → PostgreSQL con snapshots; MCP y Gastón sobre el mismo snapshot. SDD (R1–R27) y BDD (109 escenarios). |
| 12:10–12:50 | I2 | **15. CI/CD** | 11 workflows; `artefacto` genera el ZIP del release; `u4-e2e-real` levanta Compose, ejecuta la aceptación, los E2E y el reinicio; `paa-calidad` (cobertura ≥ 80 %); `mcp`. |
| 12:50–13:30 | I1 | **16. Seguridad** | Origin, CSRF, límites, aislamiento, `textContent`, rol MCP de lectura, rol `usfq_api` (`SQLSTATE 42501`) y `pip-audit` sin avisos. |
| 13:30–14:30 | Ambos | **17. Errores reales corregidos** | Teoría y ejercicio libres antes de «Agrupado con»; MCP con 8 generaciones activas sobre un límite de 2; vista vieja activa en la transición de rutas (sin subir el timeout); adaptador permisivo (13/13 frente a 4/13); catálogo sintético en producción y su restauración (#61). |
| 14:30–15:00 | Ambos | **Cierre** | Qué está verificado, qué falta (aprobaciones, video) y quién hizo qué. |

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
| **10 min** | Pasos 1 y 2 juntos (1 min); pasos 3, 4 y 5 en una sola pasada por la malla y la oferta (1,5 min); pasos 6 y 7 en 45 s; Gastón en 1 min (saludo, inglés, horario sin viernes); MCP y skill en 1 min; arquitectura, CI y seguridad en 1,5 min; errores en 1 min. |
| **20 min** | Agregar el cambio de carrera y la publicación de un catálogo nuevo con conservación del progreso (#61). Mostrar el JSONL de la demo MCP. Agregar 1,5 min para el benchmark de B&B frente a CSP más heap (`docs/benchmarks_generador.md`) y 1 min para las revisiones cruzadas (#52, #54, #61). |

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

1. **Entorno.** Producción (Vercel) cuando I2 confirme la versión definitiva, o el Compose privado de I2 con el catálogo autorizado. Usar solo cuentas sintéticas creadas para la grabación y una ventana del navegador limpia, sin otras pestañas, marcadores ni sesiones institucionales.
2. **Orden.** Los 17 pasos de la tabla. La terminal del MCP y del skill se graba en un segundo tramo.
   - **Comandos del MCP:**
     - `python scripts/mcp/cliente_registro.py /tmp/demo.jsonl listar`
     - `python scripts/mcp/cliente_registro.py /tmp/demo.jsonl llamar generate_schedules '{"perfil":{"sintetico":true,"carrera":"1CMP","aprobadas":["ESL 0001","ESL 0002","ESL 0003"]},"requeridas":["ESP 1001","CMP 1001","MAT 1201","ECN 1001","MAT 1401"],"dias_bloqueados":[4],"k":5}'` (los mismos argumentos de `docs/evidencias/mcp/demo_agente_20261202.jsonl`)
   - **Comandos del skill:**
     - `python .claude/skills/usfq-catalog-validator/scripts/validar_catalogo.py .claude/skills/usfq-catalog-validator/fixtures/oferta_errores.json`
     - `python .claude/skills/usfq-catalog-validator/scripts/evaluar.py --script`
3. **Herramientas.**
   - **Web reproducible:** Playwright con `new_context(record_video_dir=…)` sobre los E2E (`test_asistente.py` y `test_gaston.py` ya recorren la demo de Gastón).
   - **Narración:** OBS o el grabador del sistema, a 1080p y 30 fps.
   - **Terminal:** `asciinema`.
4. **Revisión antes de compartir.** Que no aparezcan tokens, cookies, contraseñas, correos ni datos reales de estudiantes. Que se oiga y que dure lo acordado.
5. **Registro.** Guardar el video fuera del repositorio, en una carpeta compartida del equipo. Anotar en `docs/bitacora_ia.md` la fecha, los commits y el entorno. **Hasta entonces, no decir que el video existe.**

## Evidencias de contribución individual
- **Detalle:** `docs/DIVISION_TRABAJO.md` (contribuciones finales y revisiones cruzadas) y `docs/entrega/integracion_final.md` (PR #38–#61 con su autor y estado).
- **Integración sanitizada:** el commit `88867c3` figura a nombre de I2, pero trae unas 10 500 líneas de I1 (`Co-authored-by: Soaks2112`, ver R2 en `docs/revision_i1_pr47_48_49.md`).

## Antes de la defensa
1. Confirmar la duración con el profesor y ajustar la tabla de recortes.
2. Acordar el reparto con I2.
3. Comprobar que el entorno de la defensa responde `/ready` con el catálogo autorizado, y repetir `docs/aceptacion_backend_real.md` contra él.
4. Confirmar que `release/v1.0` se fusionó en `main` y que el release v1.0 está publicado; si no, decirlo.
5. Confirmar con el equipo quién creó el GIF de la mascota y completar `docs/licencias_y_procedencia.md`.
6. Grabar el video de respaldo con el procedimiento de arriba, o decir que no existe.
