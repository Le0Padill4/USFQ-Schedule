# language: es
# Bloque 3 (2026-12-13). Pruebas: tests/test_b3_generador_dominio.py, tests/test_b3_generador_servicio.py,
# tests/test_i3_differential.py, tests/test_i1_reglas_y_vinculos.py, tests/e2e/test_generador_b3.py.
Característica: Generador de horarios personalizado y honesto

  Escenario: La hora de salida obligatoria excluye las clases que terminan después
    Dado un estudiante con cinco materias obligatorias
    Cuando pide horarios con hora de salida 16:00 como obligatoria
    Entonces ningún horario termina después de las 16:00

  Escenario: La hora de entrada como preferencia se paga en el puntaje
    Dado que toda la oferta de una materia empieza a las 07:00
    Cuando el estudiante pide entrar a las 07:30 como preferencia
    Entonces hay horarios
    Y su explicación muestra los minutos en horario a evitar con peso negativo

  Escenario: Un docente preferido como preferencia no vuelve infactible la búsqueda
    Dado que el único paralelo del docente preferido termina después de la hora de salida
    Cuando el docente preferido es obligatorio
    Entonces no hay horarios
    Y se sugiere tratar los profesores preferidos como preferencia
    Cuando el docente preferido es una preferencia
    Entonces hay horarios
    Y los horarios con ese docente suman puntos en «Materias con profesor preferido»

  Escenario: Las sugerencias de infactibilidad se verifican y no se aplican solas
    Dado una búsqueda sin horarios por la hora de entrada
    Cuando el generador responde
    Entonces cada sugerencia cambia una sola condición
    Y aplicar sus cambios produce al menos un horario
    Y el formulario no cambia hasta que el estudiante elige «Aplicar y buscar»

  Escenario: Sin relajación de una sola condición que alcance no se inventan sugerencias
    Dado martes y jueves bloqueados y una materia que solo se dicta esos días
    Cuando el generador responde
    Entonces no hay horarios ni sugerencias
    Y la interfaz recomienda menos materias obligatorias o más días

  Escenario: Horarios variados lo dicen
    Cuando el estudiante pide horarios variados
    Entonces se conserva el de mayor puntaje
    Y la respuesta explica que no son necesariamente los K de mayor puntaje
    Y cada horario indica su posición por puntaje

  Escenario: El límite de tiempo produce resultados parciales honestos
    Dado una búsqueda grande con tiempo máximo de 500 ms
    Cuando se alcanza el tiempo
    Entonces el estado es «parcial» con motivo «tiempo»
    Y la descripción dice que puede haber mejores horarios

  Escenario: Cancelar la búsqueda desde la interfaz
    Dado una búsqueda en curso que muestra el tiempo transcurrido sin porcentaje
    Cuando el estudiante pulsa «Cancelar»
    Entonces la interfaz dice «Búsqueda cancelada» y no muestra ni guarda resultados

  Escenario: El constructor manual propone secciones que encajan
    Dado una selección manual con un cruce entre dos materias
    Cuando el servidor la valida
    Entonces informa el cruce
    Y propone para cada materia afectada hasta tres combinaciones con cupo que no se cruzan con el resto
    Y no propone la combinación actual ni secciones llenas

  Escenario: Branch and bound sigue siendo exacto con preferencias de docentes
    Dado problemas pequeños aleatorios con docentes preferidos y evitados
    Cuando se comparan branch and bound, «todos + Top-K» y la enumeración de referencia
    Entonces los tres devuelven los mismos horarios, puntajes y explicaciones
