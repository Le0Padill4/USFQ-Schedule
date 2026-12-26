---
name: usfq-schedule-generator
description: Genera y compara horarios en USFQ Schedule, simula la sustitución de NRC vinculados y comprueba cambios del algoritmo frente a la referencia exhaustiva.
---

# Recomendación de horarios con respaldo

Usa la oferta ya importada y el corte del período solicitado. Los cupos son históricos. Consulta
`docs/motor_v3.md` desde la raíz del repositorio para los límites y criterios del generador.

1. Comprueba elegibilidad y restricciones. Distingue materias obligatorias, opcionales prioritarias
   y otras opcionales. Identifica qué restricciones son estrictas y qué preferencias admiten penalización.
2. En **Generar** configura días, bloques, créditos y docentes. Protege los motivos personales de cada
   bloque. El MCP `generate_schedules` admite un subconjunto de parámetros. Consulta su esquema antes
   de invocarlo. El perfil personal exige un cliente local autorizado según `docs/mcp.md`.
3. Comprueba la opción principal y los respaldos con `validate_schedule`. Conserva todos los componentes
   publicados para cada materia aunque los filtros retiren todos los laboratorios disponibles. Verifica
   los códigos compartidos de agrupación, los cruces y las restricciones sin verificar.
4. Para un cambio, conserva la misma carga y excluye el NRC retirado con **Sustituir** o `excluidos`.
   Un NRC excluido no puede quedar fijado. Revalida la combinación entera. Si faltan alternativas,
   explica qué filtro impide la solución y qué condición podría flexibilizar el estudiante.
5. Compara con `compare_schedules` por validez, días y huecos. Aclara si el puntaje prioriza otros
   factores. Informa créditos, componentes, días y minutos libres para cada opción y si la búsqueda
   terminó como `parcial`. Guardar un horario requiere la decisión del estudiante.

Si cambia el motor, contrasta las mismas entradas con backtracking y con el oráculo independiente.
Compara puntajes, validez, empates y límites antes de medir tiempo. Registra equipo, versión y repeticiones.

```bash
python -m unittest tests.test_motor_v3 tests.test_i1_cero_creditos tests.test_i3_bnb
python -m benchmarks.motor_v3
```
