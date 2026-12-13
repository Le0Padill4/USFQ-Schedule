# Matriz de cumplimiento — Programación Asistida de Aplicaciones

**Fecha:** 8 de diciembre de 2026. **Versión evaluada:** `main` en `dad7611`, tras la fusión de #62.

> **Fuente.** Desde el 8 de diciembre la matriz está contrastada con el enunciado oficial `Proyecto_Final.pdf` (Programación Asistida de Aplicaciones, semestre 2026-10, Prof. Jose David Vega Sánchez), secciones 3, 4, 7, 8, 10 y 11. Los siete criterios y sus pesos coinciden con la sección 10. La versión del 3 de diciembre se hizo sin el PDF, a partir del encargo de cierre. **No es una calificación:** el estado solo indica si existe evidencia verificable.

**Leyenda:**
- **Cumple:** hay evidencia verificable.
- **Parcial:** la evidencia es incompleta o tiene una limitación documentada.
- **Pendiente (humano):** requiere una acción o aprobación humana.

## 1. Ciclo de vida y proceso — 20 %

| Requisito | Evidencia | Archivo | PR | Commit | Prueba realizada | Estado |
|---|---|---|---|---|---|---|
| `AGENTS.md` con reglas para agentes | Reglas de datos, docentes, ramas, BDD, MCP y dependencias | `AGENTS.md` | inicial, #60 | `bc13726`, `ff4aa5d` | Revisión de su contenido | Cumple |
| SDD: especificación antes del código | `spec/spec.md` (R1–R27) creado el 24 de noviembre, antes del primer código de producto | `spec/spec.md` | inicial | `bc13726` | Fecha del commit frente a la del primer código (`88867c3`, 1 de diciembre) | Cumple |
| BDD | 109 escenarios en 20 archivos `.feature`, incluidos MCP (8) y asistente (7) | `spec/features/` | #38–#45, #48 | `88867c3` | Conteo con `Escenario` y `Scenario` | Parcial: la capa social de Gastón (#59) se cubrió con pruebas unitarias y no con escenarios `.feature` nuevos |
| Ramas pequeñas, PR y sin push a `main` | Todo el trabajo de PAA entró por PR (#38–#61) | Historial de GitHub | #38–#61 | — | `main` no recibió commits directos durante PAA | Cumple |
| Propuesta de una página | Problema, usuarios, MVP, fuera de alcance, datos, tecnología y equipo | `docs/propuesta.md` | este PR | — | Revisión de su contenido frente a la sección 5 del enunciado | Cumple |
| Revisiones cruzadas | I1 revisó o aprobó #47–#49, #52, #53, #58 y #61; I2 aprobó #38, #55, #56, #59, #60 y #62, y aprobó #54 tras pedir cambios; también pidió cambios en #41 y #45 | `docs/DIVISION_TRABAJO.md` | — | — | Reviews de GitHub (consultadas el 8 de diciembre) | Cumple |
| Protección de `main` | La API de GitHub devuelve `protected: true`, con un único check obligatorio: `docs` (workflow `validate`). Se exige una revisión aprobada: un PR sin aprobar queda en `REVIEW_REQUIRED` y `BLOCKED` (#63) | — | #63 | `dad7611` | `gh api repos/Le0Padill4/USFQ-Schedule/branches/main` y `gh pr view 63 --json reviewDecision,mergeStateStatus` (ver `evidencias/README.md`) | Parcial: el enunciado pide fusionar solo con el CI en verde, y hoy no se exigen los checks de pruebas |
| Bitácora de IA | 42 entradas con uso de agentes, decisiones y errores | `docs/bitacora_ia.md` | todos | `00e42a0` | Revisión de su contenido | Cumple |
| Al menos tres errores reales de agentes | Más de 20 documentados con cómo se detectaron y corrigieron (vinculaciones teoría-ejercicio, concurrencia del MCP, normalización de Gastón, E2E, linter y otros) | `docs/bitacora_ia.md`, `docs/retrospectiva.md` | #40, #54, #59 | `aa4cf90` y otros | Cada corrección tiene su prueba de regresión | Cumple |
| Retrospectiva | Decisiones, problemas, errores, aprendizajes, vibe coding frente a agentic engineering | `docs/retrospectiva.md` | `release/v1.0` | — | — | Cumple; las reflexiones individuales están **pendientes de confirmar** |

## 2. Producto funcional y arquitectura — 20 %

| Requisito | Evidencia | Archivo | PR | Commit | Prueba realizada | Estado |
|---|---|---|---|---|---|---|
| Arquitectura documentada | Diagrama de capas, relaciones y decisiones justificadas | `docs/arquitectura.md` | `release/v1.0` | — | — | Cumple |
| Patrón (MVVM o equivalente) y pila justificada | Backend en capas con Service Layer y Repository; frontend equivalente a MVVM sin framework (`api.js`, estado `E`, vistas `vista*`); decisión «web app en lugar de Flutter» | `docs/arquitectura.md` | este PR | — | Revisión contra `public/js/` y `persistence/repository.py` | Cumple |
| Sin datos personales reales (secciones 3 y 8) | Estudiantes, cuentas y fixtures sintéticos. Los docentes aparecen con su nombre real en el catálogo funcional autorizado, por solicitud del profesor | `docs/privacidad_docentes.md` | #60, #61 | — | Escaneo y validación del importador en modo sintético | Parcial: el repositorio no tiene una constancia escrita de la solicitud del profesor |
| Persistencia | PostgreSQL 16, Alembic y snapshots del catálogo; cuentas, progreso, preferencias y horarios | `persistence/` | #47, #48, #52, #61 | `9c62237` | `integration_tests` 28/28; `test_restart_real.py` en CI (persistencia tras reiniciar) | Cumple |
| Flujo completo | Registro → carrera → aprobadas → malla → componentes → generación → guardado → Gastón | `public/`, `api/` | #41, #52, #58, #59, #61 | `1bf66c8` | `test_web_cuentas.py` y `test_asistente.py` contra FastAPI + PostgreSQL (local y en CI) | Cumple |
| Catálogo real | 202620: 1.181 NRC, 352 docentes y 645 NRC proyectados, documentados por I2 | `docs/fuentes_academicas.md` | #61 | `9c62237` | I1 verificó la ruta de datos con un catálogo autorizado local; **no** tuvo acceso al archivo privado | Parcial: las cifras se verifican contra la evidencia documentada, no contra el archivo; falta el histórico de 1.164 NRC |
| Restricciones, componentes ligados y 0 créditos | `services/vinculos.py`, `restricciones_seccion.py` y el escalado de créditos | `services/` | #40, #42 | — | `test_i1_reglas_y_vinculos.py`, `test_i1_cero_creditos.py` | Cumple |
| Generador | CSP con branch and bound y heap Top-K, con presupuesto y estado óptimo o parcial | `domain/scheduling/` | Estructuras de Datos, #42 | — | `test_i3_*`, pruebas diferenciales | Cumple |

## 3. Calidad y automatización — 15 %

| Requisito | Evidencia | Archivo | PR | Commit | Prueba realizada | Estado |
|---|---|---|---|---|---|---|
| CI | 11 workflows: `artefacto`, `ci`, `i1-contract-docs`, `i1-periodo`, `i2-python-tests`, `i3-web`, `mcp`, `paa-calidad`, `python-all`, `u2-postgres`, `u4-e2e-real` | `.github/workflows/` | varios | `dad7611` | #62: 13/13 checks en verde; en `main`, los 5 workflows que corren con push, en verde | Cumple |
| Artefacto generado por el pipeline (APK o build web) | El workflow `artefacto.yml` ejecuta `scripts/entrega/empaquetar.sh` en cada PR, verifica la suma SHA-256 y los archivos clave, y sube el ZIP. Con un tag `v*` lo adjunta al release | `.github/workflows/artefacto.yml` | #64 | `c142dee` | [Run 48122811268](https://github.com/Le0Padill4/USFQ-Schedule/actions/runs/48122811268) en verde: artefacto `usfq-schedule-v1.0-db611c822cf0` (4,9 MB) | Cumple; la subida al release se comprueba al crear el tag `v1.0` |
| Capturas del CI en `evidencias/` | Índice con los runs de `main`, los checks de #62 y la protección de `main`, y enlaces a las demás evidencias | `evidencias/README.md` | este PR | — | Consultas a la API de GitHub del 8 de diciembre | Parcial: faltan las capturas de pantalla de Actions, de la protección y del release |
| Linter | Ruff con la configuración del repositorio | `ruff.toml` | #45 | `f3978ad` | `ruff check .`: sin errores | Cumple |
| Cobertura | Cobertura de ramas sobre `services`, `scripts/dev`, `scripts/oferta`, `scripts/auditoria` y los scripts del skill, con umbral del 80 % | `.github/workflows/paa-calidad.yml` | #45 | `cb28492` | **80,0 %** local en `release/v1.0`. Exclusiones: `domain/` (cubierto por las pruebas de Estructuras de Datos), `api/` y `persistence/` (cubiertos por `integration_tests` y los E2E, fuera de la medición); `verificar_publicacion.py` da 0 % porque solo se ejecuta con el catálogo privado | Cumple, justo en el umbral |
| Pruebas automatizadas | 263 en la suite estricta, 28 de integración con PostgreSQL, 13 de aceptación HTTP, 6 E2E de Playwright y 14 del protocolo MCP | `tests/`, `integration_tests/` | todos | — | Ver `release_v1.0.md` | Cumple |
| Dependencias verificadas | `pip-audit`: 0 vulnerabilidades conocidas tras actualizar Starlette | `requirements*.txt` | `release/v1.0` | `c44f9ee` | `pip-audit -r` en los 4 archivos | Cumple |

## 4. MCP y bloque avanzado — 15 %

| Requisito | Evidencia | Archivo | PR | Commit | Prueba realizada | Estado |
|---|---|---|---|---|---|---|
| Servidor MCP | SDK oficial, 8 herramientas de solo lectura, stdio | `servidor_mcp/` | #54 | `aa4cf90` | Protocolo con cliente real: 14/14 contra PostgreSQL | Cumple |
| Seguridad del MCP | Rol de solo lectura sobre 2 tablas, sin SQL arbitrario ni identidad, HTTP remoto deshabilitado | `servidor_mcp/sql/rol_lectura.sql` | #54 | — | Las tablas de usuario dan `permission denied` | Cumple |
| Concurrencia del MCP | Cupos contabilizados hasta que termina el hilo | `servidor_mcp/servidor.py` | #54 | `aa4cf90` | `test_concurrencia_mcp.py` 5/5, estable | Cumple; re-revisión de I2 pendiente |
| Demostración con un agente | 10 invocaciones reales | `docs/evidencias/mcp/` | #54 | — | Registro JSONL | Parcial: Claude Code y Codex como clientes no se verificaron |
| Agent Skill | `usfq-catalog-validator` con `SKILL.md`, scripts, fixtures, pruebas y evidencias | `.claude/skills/usfq-catalog-validator/` | #45 | — | `test_skill_validador.py` 7/7; `evaluar.py` | Cumple |
| Comparación con y sin el skill | Con el skill: 19/19, 0 falsos positivos, 34,5 s. Sin el skill: 18/19, 2 falsos positivos, 55,3 s. **Una ejecución por condición** | `.claude/skills/.../evidencias/comparacion.md` | #45 | — | Ejecución registrada | Cumple, con la limitación estadística declarada |
| Prueba de que el skill se activa | En la comparación se indicó al agente que leyera `SKILL.md` | `.claude/skills/.../evidencias/comparacion.md` | #45 | — | — | Parcial: no se midió la activación automática por la `description` |

## 5. Seguridad — 10 %

| Requisito | Evidencia | Archivo | PR | Commit | Prueba realizada | Estado |
|---|---|---|---|---|---|---|
| Autenticación y sesión | Argon2id, cookie segura, CSRF, Origin y límites de intentos | `api/app.py` | #49, #52 | — | `test_u3_auth.py`; aceptación 13/13 | Cumple |
| Aislamiento y validación | Identidad de la sesión, 404 para recursos ajenos, `extra='forbid'`, consultas parametrizadas | `api/` | #52 | — | `test_u4_academic.py` | Cumple |
| XSS | Siempre `textContent`; enlaces y rutas en lista permitida | `public/js/` | #41, #59 | — | E2E con mensaje malicioso | Cumple |
| Permisos mínimos de PostgreSQL | Rol del MCP (#54) y rol `usfq_api` para la API | `persistence/sql/rol_api.sql` | `release/v1.0` | `ef01fd7` | `test_rol_api.py` 3/3; aceptación y E2E conectados como `usfq_api` | Parcial: listo y probado; adopción en Compose y producción pendiente de I2 |
| Secretos fuera de Git | `.gitignore`, `.env.example` sin valores | — | — | — | Escaneo de las 276 revisiones: 0 secretos | Cumple |
| Documento de seguridad | Amenazas, controles, pruebas y riesgos | `docs/seguridad.md` | `release/v1.0` | — | — | Cumple |

## 6. Investigación — 10 %

| Requisito | Evidencia | Archivo | PR | Estado |
|---|---|---|---|---|
| Temas con fuentes, aplicación, resultados y limitaciones | Playwright y navegación asíncrona; MCP con el SDK oficial y concurrencia; Agent Skill; Gastón sin modelo de lenguaje; PostgreSQL y autenticación | `docs/investigacion.md` | #45, #54, #56, #59 | Cumple |

## 7. Documentación y defensa — 10 %

| Requisito | Evidencia | Archivo | Estado |
|---|---|---|---|
| README definitivo | Producto, instalación, variables, pruebas, MCP, skill, integrantes, limitaciones y licencia | `README.md` | Cumple |
| Estructura mínima del repositorio (sección 7) | Todos los documentos de `docs/` que pide el enunciado existen. El código está en `api/`, `services/`, `domain/`, `persistence/`, `servidor_mcp/` y `public/` en lugar de `src/`; las pruebas, en `tests/` e `integration_tests/` en lugar de `test/` | raíz | Cumple con equivalencias; `evidencias/` existe desde este PR |
| Documentación técnica | Arquitectura, API, MCP, asistente, seguridad, contratos, estado y plan | `docs/` | Cumple |
| Licencia | MIT propuesta para el código propio | `LICENSE` | Pendiente (humano): aprobación de Le0Padill4, Soaks2112 y josef3883 |
| Créditos | Autores, exclusiones, dependencias y marcas | `NOTICE.md`, `docs/licencias_y_procedencia.md` | Cumple; la procedencia del GIF de Gastón está **sin documentar** |
| Artefacto | ZIP reproducible del commit con su suma SHA-256, generado por `artefacto.yml` | `docs/entrega/release_v1.0.md`, `.github/workflows/artefacto.yml` | Cumple; el workflow lo adjunta al release al crear el tag |
| Release | Fusionado en `main` (#62) con el CI en verde; notas preparadas | `docs/entrega/release_v1.0.md` | Pendiente (humano): no hay tag `v1.0` ni release en GitHub (consultado el 8 de diciembre) |
| Demo | Guion de 17 pasos y preguntas técnicas | `docs/guion_demo.md`, `docs/defensa_preguntas.md` | Cumple |
| Video de respaldo | Procedimiento exacto de grabación | `docs/guion_demo.md` | **Pendiente (humano): el video no existe** |

## Lista de comprobación del enunciado (sección 11)

| Ítem | Estado | Nota |
|---|---|---|
| Repositorio público (o con acceso del profesor) y `main` protegida | Parcial | Público. `main` exige PR con revisión aprobada, pero solo el check `docs` |
| README con descripción, instalación, ejecución y capturas | Cumple | `README.md` |
| `spec/` con requisitos, criterios de aceptación y escenarios | Cumple | R1–R27 y 109 escenarios |
| `docs/arquitectura.md` con diagrama y decisiones | Cumple | Incluye el patrón y la decisión frente a Flutter |
| Pruebas automatizadas y CI en verde; artefacto generado | Cumple | CI en verde; `artefacto.yml` genera el ZIP en cada PR (#64) |
| Al menos un servidor MCP usado o construido, en `docs/mcp.md` | Cumple | `servidor_mcp/` |
| Un elemento del bloque avanzado con evidencia | Cumple | Agent Skill; activación automática sin medir |
| `docs/seguridad.md` y ningún secreto en el historial | Cumple | Escaneo de 276 revisiones |
| `docs/investigacion.md` con fuentes, aplicación y resultados | Cumple | — |
| `docs/bitacora_ia.md` con al menos tres errores del agente | Cumple | Más de 20 |
| Commits y PR de ambos integrantes | Cumple | PR creados: 25 de Soaks2112 y 23 de Le0Padill4, con revisiones de ambos (8 de diciembre) |
| Release v1.0 publicado | Pendiente (humano) | Sin tag ni release |

## Resumen de pendientes humanos

1. **I2 (administrador del repositorio):**
   - exigir en la protección de `main` los checks de pruebas, además de `docs`;
   - adoptar el rol `usfq_api`;
   - terminar Vercel;
   - escribir su reflexión individual en la retrospectiva.
2. **Ambos:**
   - aprobar `LICENSE` y `NOTICE.md` (con josef3883);
   - crear el tag `v1.0` y publicar el release; `artefacto.yml` le adjunta el ZIP y su `.sha256`.
3. **Equipo:**
   - guardar en el repositorio la constancia escrita de la solicitud del profesor sobre los nombres de los docentes;
   - documentar el autor del GIF de Gastón;
   - grabar el video de respaldo;
   - añadir a `evidencias/` las capturas de Actions, de la protección de `main` y del release;
   - medir la activación automática del skill en una sesión nueva;
   - confirmar las reflexiones individuales de la retrospectiva.
