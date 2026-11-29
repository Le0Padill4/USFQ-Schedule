Feature: Solicitudes y cambios de ofertas por periodo
  Scenario: La misma identidad NRC existe en dos periodos
    Given ofertas sinteticas con claves de periodo y NRC exactas
    When se alternan altas, bajas y consultas de materias y NRC, cambios de reglas y solicitudes
    Then el indice y el generador coinciden con un recorrido independiente de listas
    And cada resultado pertenece al periodo solicitado
