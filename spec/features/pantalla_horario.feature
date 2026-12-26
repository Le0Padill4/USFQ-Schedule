# language: es
Característica: Ampliar un horario para consultarlo en el teléfono
  Escenario: Abrir y salir sin cambiar la selección
    Dado que preparé un horario con varias materias
    Cuando abro la vista ampliada desde el teclado
    Entonces el horario ocupa la pantalla y el foco queda dentro del diálogo
    Y al pulsar Escape o el control de salida recupero el foco en el botón de origen
    Y mis secciones siguen intactas

  Escenario: Consultar un día y girar la pantalla
    Cuando pulso una clase de la semana
    Entonces puedo consultar las horas, NRC, docente y ubicación de ese día
    Y al girar el teléfono conservo la vista y el día seleccionados
    Y puedo elegir otro día, incluso uno sin reuniones, y volver a la semana

  Escenario: Distinguir materias sin depender del color
    Cuando elijo un color para una materia
    Entonces todos sus bloques y componentes comparten ese color
    Y cada bloque conserva su código y una descripción legible
    Y los nombres accesibles de los botones empiezan por el texto visible

  Escenario: Recordar colores solo en la pestaña activa
    Dado que elegí un color para una materia
    Cuando cierro y vuelvo a abrir este horario u otro en la misma pestaña
    Entonces la materia conserva ese color aunque tenga otro NRC
    Y otra pestaña recibe los colores predeterminados
    Y al salir o recargar se olvidan las elecciones sin escribirlas en disco ni en el servidor

  Escenario: Consultar la hora de Quito desde otra zona horaria
    Dado que el lunes hay una reunión con fechas y horas publicadas
    Cuando en Quito es lunes y la hora cae dentro del rango visible y las fechas vigentes
    Entonces una línea indica la hora de Quito en la columna del lunes
    Y la línea desaparece fuera de ese rango
    Y la planificación no confirma inscripción ni inventa fechas para los bloques sin calendario
