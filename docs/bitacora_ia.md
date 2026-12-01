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

Añadir solo usos, errores observados y correcciones reales; nunca inventar casos para satisfacer el mínimo de la guía.
