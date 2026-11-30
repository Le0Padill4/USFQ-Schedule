Feature: Todos los candidatos y la referencia respetan el periodo solicitado
  Scenario: NRC reutilizado entre periodos
    Given ofertas con el mismo NRC en ACTUAL y OTRO
    When se genera un horario para ACTUAL
    Then solo se elige y puntua la oferta ACTUAL
  Scenario: Paralelo extranjero fijado
    Given un NRC que solo existe en OTRO
    When se fija ese paralelo para ACTUAL
    Then se devuelve UNKNOWN_NRC
