Feature: Reglas curriculares explicitas para 1CMP y 1MAC
  Scenario: AND de grupos OR sin convertir alternativas en obligaciones
    Given que SYN3 exige (SYN0 o SYN1) y SYN2
    When estan aprobadas SYN1 y SYN2
    Then SYN3 esta habilitada si sus requisitos son conocidos

  Scenario: Materia compartida y requisito desconocido
    Given una materia compartida entre 1CMP y 1MAC sin reglas completas
    When se consulta cualquiera de las dos mallas
    Then la materia permanece bloqueada hasta verificar sus reglas

  Scenario: Correquisito pendiente de acuerdo
    Given una materia con un correquisito explicito
    When se consultan materias habilitadas
    Then se bloquea con motivo UNSUPPORTED_COREQUISITE
    And no se interpreta como una arista de prerrequisito ni como disponibilidad
