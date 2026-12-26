# language: es
Característica: Consultar las actividades y la próxima clase desde el teléfono
  Escenario: Revisar las fechas con poco espacio
    Dado un estudiante con actividades pendientes y una completada
    Cuando alterna entre la agenda y el calendario desde un móvil de 320 píxeles
    Entonces las siete fechas de cada semana se ven sin desplazamiento horizontal
    Y se distinguen el día actual, el seleccionado y el número de actividades

  Escenario: Registrar una entrega
    Cuando abre el formulario de actividad en el teléfono
    Entonces puede leer cada campo con letra de al menos 16 píxeles
    Y puede guardar o cancelar sin perder acceso a los campos al desplazarse

  Escenario: Identificar su siguiente bloque
    Dado que el estudiante tiene más de un horario guardado
    Cuando consulta el panel en modo claro u oscuro
    Entonces puede elegir un horario y leer la hora, el aula y las próximas entregas
