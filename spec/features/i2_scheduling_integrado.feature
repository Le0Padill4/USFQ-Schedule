Feature: Adaptador de elegibilidad y ofertas por periodo
  Scenario: El mismo NRC puede aparecer en dos periodos
    Given dos ofertas sintéticas con NRC 001 en periodos diferentes
    When se genera para uno de los periodos
    Then solo se considera la oferta del periodo solicitado y NRC conserva sus ceros
  Scenario: Una materia fuera de la malla no es elegible
    Given una materia habilitada en el grafo pero fuera de la carrera solicitada
    When se solicita la materia
    Then el generador la rechaza como no elegible
  Scenario: No hay disponibilidad para horarios desconocidos
    Given una oferta sin reuniones conocidas
    Then no se puede usar para generar un horario
