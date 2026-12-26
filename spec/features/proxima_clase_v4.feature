# language: es
Característica: Consultar el siguiente bloque de un horario guardado
  Escenario: Varios horarios del mismo período
    Dados dos horarios guardados, uno histórico y una simulación
    Cuando cambio la selección en el panel
    Entonces solo se considera el horario elegible que elegí
    Y se indica que el horario es una planificación y no confirma inscripción

  Escenario: Horas en Quito
    Dado un bloque semanal con fecha inicial y final publicadas
    Cuando se abre el panel antes, durante o después de la clase
    Entonces veo la siguiente reunión o la reunión en curso dentro de esas fechas
    Y no se inventa otra reunión después de la última fecha

  Escenario: Información parcial
    Dada una sección sin fechas publicadas ni calendario regular conocido
    Cuando se consulta su patrón semanal
    Entonces se identifica el día y las horas como referencia sin asignar una fecha
