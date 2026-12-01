Feature: Backend persistente de PAA
  Scenario: Recuperar los datos después de reiniciar PostgreSQL
    Given un usuario registrado con carrera, aprobadas y un horario válido guardados
    When se reinician la API y PostgreSQL conservando su volumen
    And el usuario inicia sesión
    Then recupera su carrera, aprobadas y horario

  Scenario: Aislar los horarios de otros usuarios
    Given dos usuarios con sesiones distintas
    When el segundo consulta o elimina un horario del primero
    Then recibe 404 y el horario del primero permanece intacto

  Scenario: Rechazar una modificación sin CSRF
    Given una sesión válida
    When solicita una modificación sin el token CSRF de esa sesión
    Then recibe 403 y los datos no cambian

  Scenario: Generar con componentes y cero créditos
    Given una materia habilitada de cero créditos y ofertas compatibles
    When el estudiante genera un horario que la incluye
    Then ocupa sus reuniones sin sumar créditos
    And las restricciones y los componentes se evalúan mediante el servicio académico

  Scenario: Identidad de NRC por instantánea y período
    Given dos períodos con el mismo NRC como texto y catálogos distintos
    When se guardan sus ofertas
    Then ambas se conservan incluyendo los ceros iniciales

  Scenario: Impedir reuniones y referencias inválidas
    Given una oferta de una instantánea
    When se intenta guardar una reunión con hora final anterior a la inicial
    Then PostgreSQL rechaza la operación
    And no puede asociarse la oferta a una instantánea de otro período
