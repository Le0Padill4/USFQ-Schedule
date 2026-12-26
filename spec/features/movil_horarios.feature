# language: es
Característica: Elegir clases y comparar propuestas desde el teléfono
  Escenario: Explorar clases sin desplazar la página horizontalmente
    Cuando una estudiante abre el constructor en un teléfono de 320 a 390 píxeles
    Entonces cada sección muestra su NRC, horario y docente en el ancho de la vista
    Y puede saltar de la lista a su selección y regresar con el teclado

  Escenario: Generar con preferencias opcionales
    Dado que la estudiante seleccionó materias con el formulario móvil
    Cuando navega entre los ajustes y el botón de generación
    Entonces se mantienen los valores de las materias y el foco identifica el destino
    Y puede guardar, inspeccionar la semana y comparar los resultados sin perder los controles

  Escenario: Alternar teléfono y escritorio
    Cuando el ancho vuelve a 768 píxeles
    Entonces desaparecen los accesos directos móviles sin perder la selección

  Escenario: Agenda semanal
    Cuando la estudiante pulsa Ver por día en la vista semanal
    Entonces puede leer todas las reuniones de ese horario en orden de día y hora
    Y al volver a la cuadrícula se conserva la selección
