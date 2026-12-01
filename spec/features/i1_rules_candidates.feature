Feature: Comparar elegibilidad sin convertir OR en AND
  Scenario: Aprobar y retirar alternativas del mismo grupo
    Given reglas versionadas con grupos AND de alternativas OR
    When un perfil aprueba ambas alternativas y después retira solo una
    Then la materia sigue habilitada en barrido y contadores

  Scenario: Preparar horarios con los candidatos por carrera
    Given una instantánea sintética con pertenencia compartida y reglas desconocidas
    When se prepara una solicitud de 1CMP o 1MAC
    Then ambos candidatos entregan los mismos elegibles que las reglas de I1
    And los desconocidos y correquisitos no verificados permanecen bloqueados

  Scenario: Cambiar versión de malla
    Given perfiles construidos sobre una instantánea inmutable
    When se construye otra versión de reglas
    Then se reconstruyen los perfiles para esa versión
    And los perfiles anteriores conservan sus resultados
