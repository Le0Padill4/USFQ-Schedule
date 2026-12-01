Feature: Comparar el flujo académico en una sola secuencia reproducible
  Scenario: Mezclar cambios y consultas de los tres módulos
    Given reglas sintéticas AND/OR para 1CMP y 1MAC e índices de materias y NRC
    When se ejecutan 10000 pasos con altas bajas progreso dependencias y solicitudes
    Then cada respuesta y estado observable se compara con listas
    And cada solicitud compara tres generadores dos selectores y dos métodos de mejores K
    And se comprueban NRC repetidos entre períodos y paralelos fijados
    And ninguna dependencia ausente puede omitir la prueba
