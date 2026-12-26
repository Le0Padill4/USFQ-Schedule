# Gastón 3.3 · Simulación académica

Estas consultas se hacen en el chat con una sesión iniciada. Las respuestas usan la malla, las aprobadas, las exoneraciones y las equivalencias declaradas en el perfil activo. El plan se vuelve a calcular para cada consulta. El chat no modifica el perfil ni incorpora cambios locales de un escenario que se esté editando en «Mi plan».

| Consulta de ejemplo | Cómo leer el resultado |
| --- | --- |
| Si repruebo Cálculo II, ¿cuánto se retrasa mi graduación? | Elige el código cuando haya varias coincidencias. Gastón compara el plan inicial y una segunda ruta, señala las materias desplazadas y permite simular también un retiro o aplazamiento. |
| Organízame los próximos cinco semestres | Abre el desglose por semestre. El resumen indica la duración total estimada y la lista muestra hasta cinco semestres. Se pueden pedir entre 1 y 16. |
| Compara rutas de 12 y 15 créditos | Son máximos por semestre, entre 3 y 24 para la proyección. El chat informa la diferencia de duración solo cuando logra ubicar todas las materias en ambas rutas. |
| ¿Qué tan difíciles son los próximos cinco semestres? | Identifica la mayor carga del tramo por créditos y número de materias. La malla no permite inferir dificultad personal, horas de estudio o riesgo de reprobar. |
| Quiero trabajar por las tardes y mantener 15 créditos | El generador busca exactamente 15 créditos en la oferta histórica, con salida a más tardar a las 12:00. Para otra hora, indica «Trabajo desde las 14:00». Los ajustes sugeridos requieren clic. Los horarios admiten de 12 a 16 créditos. |
| ¿Qué materias debería priorizar para desbloquear más asignaturas? | Muestra hasta cinco candidatas concretas. Para cada una vuelve a calcular la elegibilidad al aprobarla sola y cuenta las asignaturas que se habilitan de inmediato. |
| ¿Qué pasa si cambio de Computación a Inteligencia Artificial? | Verifica el origen contra el perfil y busca la malla de destino en el catálogo cargado. Ante un destino ambiguo o ausente solicita su código. Una coincidencia de códigos exige confirmación oficial de equivalencia. |

## Supuestos de las rutas

El módulo `services/asistente/escenarios.py` llama al mismo planificador de carrera que la web. La simulación ubica primero la asignatura en la proyección de referencia y vuelve a evaluar la malla semestre a semestre con un único cambio.

- **Reprobar** conserva la carga de ese intento. La materia queda pendiente y sus créditos se suman al avance solo al aprobarla después.
- **Retirar** descuenta la carga del curso sin reemplazarlo retroactivamente.
- **Posponer** deja el lugar disponible para otra asignatura elegible.

Las tres alternativas vuelven a considerar la materia desde el semestre siguiente. Las fechas de oferta, cupos, calificaciones y reglas de repetición quedan fuera de esta proyección. Los requisitos sin verificar llevan un asterisco y cualquier materia sin ubicar deja la duración indeterminada. El cálculo es orientativo y puede haber otras distribuciones de la carga.

El contrato de mensajes se conserva. En el campo opcional `datos`, cada elemento de `rutas` incluye su tope, duración, semestres, materias sin ubicar y carga máxima del tramo. Una simulación añade `materia`, `evento`, `desplazadas` y `diferencia`. El cliente genera texto y botones con el DOM y valida las rutas antes de abrirlas. La carrera de destino se vuelve a comprobar contra las opciones disponibles en la vista.

## Verificación local

- `python -m unittest tests.test_gaston_v33` cubre 12 casos con perfiles sintéticos, incluidas consultas ambiguas, entradas incompatibles, cadenas de requisitos y semestres vacíos.
- `python tests/e2e/test_gaston_v33.py /tmp/capturas` recorre las cinco preguntas principales en Chromium móvil y genera `gaston-ruta-movil.png`.
- Las regresiones de `test_gaston.py`, `test_gaston_b4.py`, `test_motor_v3.py` y `test_estudios_v3.py` en `tests/e2e/` pasaron en Chromium local. `node --test tests/estudios_v3.mjs` pasó las nueve pruebas y `python -m ruff check .` pasó sin errores.
- La ejecución local de `scripts/run_unittest_ci.py` con Coverage y el alcance de `paa-calidad.yml` pasó las 423 pruebas. El informe con ramas registró 82 % global y 96 % en `services/asistente/escenarios.py`.
