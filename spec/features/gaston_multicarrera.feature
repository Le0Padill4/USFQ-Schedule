# language: es
# Bloque 4 (2026-12-13). Pruebas: tests/test_b4_gaston.py, tests/test_b2_multicarrera.py, tests/test_i1_gaston.py,
# tests/e2e/test_gaston_b4.py, tests/e2e/test_gaston.py, tests/e2e/test_asistente.py.
Característica: Gastón responde sobre las 66 carreras y planifica sin decidir por el estudiante

  Escenario: Listar las carreras de un colegio
    Cuando un visitante pregunta «¿Qué carreras tiene el Colegio de Ciencias de la Salud?»
    Entonces Gastón lista 1MED Medicina entre ellas
    Y no confunde la palabra «ciencias» con una carrera

  Escenario: Materias de un semestre con su fuente y seguimiento
    Cuando un visitante pregunta «¿Qué materias tiene Psicología Clínica en primer semestre?»
    Entonces Gastón lista las materias del semestre 1 de 1PSC
    Y dice que la malla se extrajo automáticamente
    Y enlaza la malla digital pública de 1PSC como fuente
    Cuando pregunta «¿y en segundo semestre?»
    Entonces Gastón responde el semestre 2 de 1PSC

  Escenario: Carreras con el mismo nombre
    Cuando un visitante pregunta por los créditos de «Arquitectura»
    Entonces Gastón pregunta cuál de las dos carreras, con un botón por carrera
    Y no elige una en silencio

  Escenario: Créditos sin inventar
    Cuando un visitante pregunta qué es una carrera
    Entonces Gastón suma los créditos de sus materias y casillas
    Y solo dice que coincide con el total publicado cuando la malla publica ese mismo total

  Escenario: Un requisito que cambia según la carrera
    Dado una materia cuyo requisito difiere entre carreras
    Cuando un visitante pregunta sus prerrequisitos sin indicar carrera
    Entonces Gastón dice que depende de la carrera y muestra las variantes con sus carreras

  Escenario: Un nombre de materia en varias carreras
    Cuando un visitante pregunta por «Recursos Humanos»
    Entonces Gastón pide elegir entre ADM 3001 y HSP 3001

  Escenario: Plan infactible con sugerencias que el estudiante elige
    Dado una estudiante sintética de 1CMP con sesión
    Cuando pide «Hazme un horario sin viernes que termine antes de las 12»
    Entonces Gastón dice que no hay horarios y que no cambia nada por su cuenta
    Y ofrece como botones las sugerencias verificadas del generador
    Cuando la estudiante pulsa «Quitar la hora de salida»
    Entonces Gastón pide exactamente ese cambio y muestra horarios sin clases el viernes
    Y guardar uno exige confirmación; cancelar no guarda

  Escenario: La sesión es la única fuente del contexto personal
    Dado una conversación que trae «ultima_carrera» o «aprobadas» manipuladas
    Entonces la carrera y las aprobadas del estudiante salen de la sesión
    Y un código de carrera con formato inválido se descarta
