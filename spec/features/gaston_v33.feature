# language: es
Característica: Gastón explica escenarios sin alterar el perfil
  Escenario: Una materia ambigua requiere elección
    Dado que el estudiante de 1CMP pregunta qué pasa si reprueba Cálculo II
    Cuando varias materias de su malla contienen Cálculo
    Entonces se pide el código y se muestran las coincidencias sin suponer una equivalencia

  Esquema del escenario: Reorganizar una materia
    Dado que la proyección ubica una asignatura de la carrera
    Cuando el estudiante decide <accion> esa asignatura
    Entonces se recalcula la malla sin dar por aprobada esa materia en el semestre previsto
    Y se comparan la base y el escenario sin modificar las aprobadas
    Y un plan incompleto no anuncia una fecha ni una demora de graduación
    Ejemplos:
      | accion |
      | reprobar |
      | retirar |
      | posponer |

  Escenario: Carga y disponibilidad para trabajar
    Cuando el estudiante pide trabajar por las tardes y mantener 15 créditos
    Entonces solo se ofrecen horarios históricos de 15 créditos que terminen como máximo al mediodía
    Y se explica el supuesto horario y se ofrecen ajustes que requieren un clic

  Escenario: Comparar rutas de estudio
    Cuando el estudiante solicita los próximos cinco semestres o compara dos cargas
    Entonces Gastón muestra las materias de cada tramo y sus créditos
    Y comunica la incertidumbre sin asignar dificultad subjetiva

  Escenario: Prioridades por habilitación inmediata
    Dado el conjunto de materias actualmente habilitadas
    Cuando pregunto qué materia me desbloquea más asignaturas
    Entonces se simula aprobar cada candidata por separado
    Y se muestran solo las materias que pasan a estar habilitadas

  Escenario: Cambio de carrera sin equivalencias supuestas
    Cuando la carrera de origen corresponde a mi malla y el destino está publicado
    Entonces puedo abrir el comparador con el destino seleccionado sin cambiar de carrera
    Y si el destino no se encuentra o es ambiguo se pide su código
