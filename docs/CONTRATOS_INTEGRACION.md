# Contratos de integración

Estado: propuesta inicial; cambios mediante PR coordinado antes de modificar consumidores.

## Modelos

- `Course(code, title, credits, career_id)`.
- `PrerequisiteEdge(prerequisite_code, course_code)`; malla acíclica.
- `PassedCourse(user_id, course_code)`; identificador de prueba, sin expediente real.
- `Offering(term, nrc, course_code, section, instructor_label, meetings, source, retrieved_at)`.
- `Meeting(day, start_minute, end_minute)`; intervalo semiabierto para evitar falsos cruces en clases consecutivas.
- `ScheduleRequest(term, passed_codes, constraints, preferences, max_results)`.
- `ScheduleResult(nrcs, score, explanations)`.

## REST v1

- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`.
- `GET /api/v1/careers`, `GET /api/v1/careers/{id}/curriculum`.
- `PUT /api/v1/me/passed-courses`.
- `GET /api/v1/offerings?term=&course_code=&instructor=`.
- `POST /api/v1/schedules/generate` con `ScheduleRequest`; devuelve lista ordenada de `ScheduleResult` y errores de validación explícitos.

La API no devuelve cupos o NRC inventados. Fechas, zona horaria, paginación y origen se documentan antes de integrar una fuente real.

## Contratos internos

`CourseGraph` valida aristas y produce habilitadas/orden topológico. `CourseAVL` indexa código y rangos. `ScheduleGenerator` solo consume candidatos cuyos prerrequisitos se cumplan y entrega combinaciones sin conflictos. MCP llama casos de uso de consulta; no escribe datos ni ejecuta consultas arbitrarias.

## Propuesta de adaptador grafo–índice (pendiente de acuerdo)

`eligible_course_records(graph, index, passed_codes)` combina los códigos
habilitados por `CourseGraph` con sus registros en `CourseIndex`, en el orden
que devuelve el grafo. Conserva las reglas AND y la exclusión conservadora de
requisitos desconocidos. Si una materia habilitada no está en el índice, falla
con `KeyError` en lugar de omitirla. Los errores de códigos aprobados se
propagan desde el grafo. Devuelve pares `(code, record)`; los registros son
referencias, no copias. Es una consulta sin escrituras, no una garantía de
sincronización global entre estructuras, ni implementa OR, correquisitos,
versiones, ofertas o el generador. El equipo debe acordar el modelo final de
`EligibleCourse` y la política de transacciones antes de conectar consumidores.

## Propuesta I2 de preparación para scheduling por periodo

`CourseData(credits, careers)` aporta créditos y pertenencia explícita a una o
ambas carreras admitidas; `careers` no se infiere del prefijo. `prepare_scheduling`
combina `eligible_course_records` con un `NRCIndex` construido sobre las ofertas
suministradas, rechaza identidades duplicadas `(term, nrc)`, y recupera por el
índice únicamente las ofertas del periodo exacto solicitado. Rechaza reuniones
vacías o inválidas y reuniones solapadas dentro de una misma oferta.
`generate_integrated` entrega esos candidatos al generador y comprueba cada
resultado con la detección de cruces de I2.

Es una propuesta para revisión de I1 e I3: el grafo actual solo implementa AND;
no representa OR ni correquisitos. El filtro de este adaptador no corrige la API
directa del generador I3; la corrección solicitada en #19 sigue pendiente. El
índice de ofertas se reconstruye por solicitud y su costo debe contarse al medir;
no se afirma sincronización transaccional ni importación de datos institucionales.
