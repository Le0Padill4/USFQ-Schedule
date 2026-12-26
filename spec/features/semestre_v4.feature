# language: es
Característica: Organizar el semestre con datos propios
  Escenario: Preparar la semana
    Dado un estudiante con actividades de distintas materias y horas de Quito
    Cuando abre el panel o filtra la agenda
    Entonces distingue pendientes, atrasadas y completadas
    Y puede navegar el calendario, editar, completar, reabrir y borrar tras confirmar

  Escenario: Revisar una meta de nota
    Dada una evaluación con peso 40 y nota 80 sobre 100
    Cuando el estudiante fija como meta un 85 sobre 100
    Entonces se muestran 32 puntos acumulados y un promedio necesario de 88,34 sobre el 60 por ciento restante
    Y el cálculo avisa si falta asignar peso, la meta es inalcanzable o no queda peso sin calificar
    Y nunca se confunde una nota cero con una nota sin registrar

  Escenario: Controlar la asistencia sin inferir reglas institucionales
    Dadas dos asistencias, una falta y una ausencia justificada
    Cuando reviso la materia
    Entonces veo dos de tres clases computadas y una justificación aparte
    Y puedo corregir el registro y la meta personal

  Escenario: Generar un recordatorio privado
    Dadas actividades pendientes con aviso y otras completadas
    Cuando exporto el calendario de pendientes
    Entonces se genera un evento por pendiente con su hora local de Quito
    Y solo los avisos seleccionados añaden alarmas sin exportar notas ni asistencia

  Escenario: Otra pestaña guardó antes
    Cuando el servidor rechaza mi revisión
    Entonces la interfaz me avisa sin sobrescribir la otra versión
    Y puedo revisar mi entrada y volver a cargar los datos

  Escenario: Visita sin cuenta
    Cuando preparo una entrega en una visita
    Entonces veo el aviso de persistencia temporal
    Y al recargar la página se descarta el contenido de esa visita

  Escenario: Seguir el calendario público desde otra aplicación
    Dado el calendario de grado del período regular 202620
    Cuando copio la URL para suscribirme desde otro calendario
    Entonces recibo únicamente las seis fechas públicas de grado
    Y no se incluyen mis tareas, materias, identificadores ni horarios

  Escenario: Trasladar títulos con espacios copiados y emojis a una cuenta
    Dada una visita con una actividad cuyo título se copió de una página
    Cuando confirmo la transferencia a una cuenta nueva
    Entonces se conservan los caracteres visibles y los emojis compuestos
    Y los separadores de palabras se normalizan antes de guardar
    Y la secuencia de las futuras exportaciones de calendario no retrocede

  Escenario: Abrir el semestre al tocar un enlace secundario del teléfono
    Dada una visita con la barra de navegación inferior
    Cuando toco Más y después Mi semestre
    Entonces se abre la agenda aunque el navegador quite el foco al primer enlace
    Y al tocar fuera del menú se cierra sin cambiar la ruta
