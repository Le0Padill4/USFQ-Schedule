# language: es
Característica: Preparar un horario en el celular sin perder la selección
  Escenario: Volver de consultar la malla antes de generar
    Dado que elegí materias, un filtro, un docente y un bloque personal
    Cuando voy a Malla y regreso a Generar en la misma sesión
    Entonces puedo continuar en el mismo paso y posición con mis controles restaurados
    Y solo se consideran las materias que siguen disponibles para mi perfil
    Y los borradores se descartan al salir y no se escriben en el almacenamiento del navegador

  Escenario: Retomar una simulación con dos carreras
    Dado que elegí aprobadas adicionales y filtré materias de la segunda carrera
    Cuando consulto el panel y retomo el borrador
    Entonces vuelvo a la misma combinación, con su filtro y sus selecciones
    Y el perfil conserva sus carreras originales

  Escenario: Elegir con un toque y ajustar la prioridad
    Cuando toco el nombre de una materia en el celular
    Entonces pasa a obligatoria y el total de créditos se actualiza
    Y puedo cambiarla a opcional o prioritaria y quitarla con otro toque
    Y puedo revisar mis preferencias o usar las actuales para generar

  Escenario: Comparar resultados en el celular
    Cuando se generan cinco opciones
    Entonces veo el primer resumen sin desplazar la página
    Y puedo guardar y abrir el horario completo desde la tarjeta compacta
    Y puedo desplegar explicaciones, NRC, sustituciones y el calendario
    Y las advertencias de cupo o restricciones y el estado de búsqueda siguen disponibles
