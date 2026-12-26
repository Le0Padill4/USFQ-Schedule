# language: es
Característica: Conservar una visita en una cuenta nueva
  Escenario: El visitante decide si conserva su trabajo
    Dado que he elegido una carrera y guardado aprobadas, preferencias y horarios en esta pestaña
    Cuando abro Crear cuenta y conservar
    Entonces veo lo que se copiará y debo consentir antes de enviar el registro
    Y puedo regresar a la visita sin perder cambios

  Escenario: Registro rechazado o sesión cambiada
    Cuando el nombre ya existe o la sesión no corresponde al registro confirmado
    Entonces no se envía información académica a esa otra cuenta
    Y conservo el contenido de la visita en memoria

  Escenario: Se interrumpe la respuesta después de guardar un horario
    Dado que ya confirmé mi cuenta nueva y se copiaron las aprobadas
    Cuando el servidor guarda un horario pero la red se interrumpe
    Entonces puedo reintentar sin volver a registrarme
    Y el horario se guarda una vez sin importar el puntaje de la visita
    Y se verifican los datos antes de abandonar la visita

  Escenario: Un horario dejó de ser compatible
    Cuando el servidor rechaza un horario por sus reglas vigentes
    Entonces se conservan los horarios compatibles
    Y se muestran nombre y NRC de los pendientes
    Y puedo descargar la copia privada, reintentar o terminar tras una confirmación

  Escenario: Las preferencias inválidas no impiden trasladar la agenda
    Dado que guardé preferencias válidas durante la visita
    Cuando intento guardar una carga mínima mayor a la máxima
    Entonces recibo un aviso y se conservan las preferencias válidas anteriores
    Y puedo crear mi cuenta con esas preferencias y mi agenda

  Escenario: Una simulación recupera cupo antes de llegar a la cuenta
    Dado que el servidor aceptó como horario ordinario una simulación de la visita
    Cuando reintento la copia después de perder la respuesta
    Entonces se reconoce el horario ordinario sin duplicar la sección
    Y una simulación no reemplaza un horario ordinario esperado
