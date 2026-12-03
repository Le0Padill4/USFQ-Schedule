Feature: Backend persistente de PAA
  Scenario: La identidad de red solo procede de un proxy configurado
    Given una solicitud directa con cabeceras reenviadas manipuladas
    Then el límite de autenticación usa la IP de la conexión
    Given una solicitud servida por la integración configurada de Vercel
    Then el límite utiliza la IP validada que proporciona Vercel

  Scenario: Conservar el puntaje del horario generado por el asistente
    Given un usuario autenticado obtiene horarios mediante el asistente
    When confirma guardar uno con el comprobante emitido para su sesión
    Then el horario guardado conserva el puntaje calculado

  Scenario: Registrar otra cuenta después de cerrar sesión
    Given un usuario cierra sesión y aparece el formulario de inicio de sesión
    When abre el registro y completa el formulario de la nueva cuenta
    Then la nueva cuenta llega al onboarding con su usuario completo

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

  Scenario: Importación idempotente y publicación atómica
    Given un catálogo sintético válido publicado para un período
    When se importa otra vez el mismo contenido
    Then no se duplican las instantáneas ni sus ofertas
    When una nueva importación contiene un error
    Then la versión publicada anteriormente permanece disponible

  Scenario: Docentes no sintéticos rechazados
    Given un archivo declarado como catálogo sintético
    When cualquier etiqueta de docente no cumple el formato sintético autorizado
    Then la importación falla antes de guardar el contenido

  Scenario: Unicidad frente a importaciones simultáneas
    Given dos importaciones concurrentes para el mismo período
    When ambas terminan
    Then solo una instantánea queda publicada

  Scenario: Rechazar catálogos parciales
    Given cantidades esperadas definidas antes de la importación
    When las materias o las ofertas no coinciden con esos conteos
    Then no se publica la versión recibida

  Scenario: Registrar una importación rechazada sin datos sensibles
    Given un catálogo publicado y una importación inválida
    When la importación se rechaza
    Then se registra únicamente una categoría segura de fallo
    And el catálogo publicado permanece sin cambios

  Scenario: Servicios académicos equivalentes sobre JSON y PostgreSQL
    Given una malla y una oferta completamente sintéticas con componentes y cero créditos
    When las consultas y la generación usan la misma versión desde JSON y PostgreSQL
    Then los resultados académicos, validación y Top-K coinciden

  Scenario: Rechazar códigos de vinculación inconsistentes
    Given una oferta con texto de agrupación y códigos normalizados
    When los códigos no corresponden al texto original
    Then se rechaza la importación sin cambiar la versión publicada
  Scenario: Revocar una sesión persistente
    Given un usuario sintético registrado con contraseña segura
    When inicia sesión y después cierra sesión con el token CSRF
    Then la sesión deja de permitir el acceso al perfil

  Scenario: Impedir escritura sin token CSRF
    Given una sesión autenticada
    When modifica su perfil sin el token CSRF de esa sesión
    Then recibe 403 y el perfil no cambia

  Scenario: CSRF malformado no provoca error interno
    Given una sesión válida
    When se envía un token CSRF con caracteres no ASCII
    Then la solicitud recibe 403 y los datos no cambian

  Scenario: Cambiar contraseña revoca sesiones anteriores
    Given un usuario con dos sesiones activas
    When cambia su contraseña con la contraseña anterior y CSRF válidos
    Then las sesiones anteriores dejan de ser válidas

  Scenario: Guardar únicamente un horario validado para la sesión
    Given dos usuarios autenticados y una oferta publicada
    When uno intenta guardar un horario inválido
    Then la API lo rechaza y no crea un horario
    When consulta el horario del otro usuario
    Then recibe 404

  Scenario: Limitar generación intensiva por sesión
    Given un usuario autenticado con catálogo publicado
    When excede el límite de solicitudes de generación
    Then la API responde 429 sin iniciar otra búsqueda

  Scenario: Rechazar datos personales en campos libres
    Given una importación declarada sintética con un correo o identificador sensible en metadatos
    When se intenta publicar
    Then se rechaza sin guardar el contenido ni alterar la versión publicada

  Scenario: El puntaje guardado procede de una generación del usuario
    Given un usuario autenticado genera un horario válido
    When guarda el resultado con su comprobante intacto
    Then el puntaje guardado coincide con el calculado por el motor
    And un comprobante alterado o de otro usuario no autoriza guardar ese puntaje
