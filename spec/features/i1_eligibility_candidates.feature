Feature: Comparación experimental de materias habilitadas de I1
  # Candidatos aislados sobre una instantánea sintética AND, no una API nueva.
  Scenario: Consultas repetidas con cambios de aprobadas
    Given una instantánea de grafo con reglas conocidas y desconocidas
    And dos perfiles equivalentes, uno por barrido y otro con contadores
    When agrego o retiro materias aprobadas y consulto las habilitadas
    Then ambos devuelven la misma tupla ordenada que CourseGraph
    And ninguna regla desconocida se interpreta como ausencia de requisitos

  Scenario: Rechazar entradas sin modificar el perfil
    Given un perfil válido
    When recibe códigos inexistentes o colecciones de aprobadas inválidas
    Then devuelve un error explícito y conserva el estado previo

  Scenario: Mantener invariantes incrementales
    Given un perfil con contadores por materia
    When ejecuto 10000 operaciones sintéticas con semilla fija
    Then cada contador coincide con sus prerrequisitos aún no aprobados
    And cada respuesta coincide con la del grafo canónico

  Scenario: Aislar las versiones de malla
    Given una instantánea inmutable creada desde un grafo
    When el grafo de origen cambia después
    Then los perfiles siguen consultando explícitamente la instantánea anterior
    And para usar la nueva malla se debe construir otra instantánea y otro perfil
