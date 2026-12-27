# language: es
Característica: La segunda carrera forma parte del perfil cuando el estudiante así lo elige
  Escenario: Guardar y consultar dos mallas
    Dada una cuenta con una carrera principal y una materia común aprobada directamente
    Cuando elijo una segunda carrera compatible en Perfil y vuelvo a abrir la aplicación
    Entonces puedo alternar las dos mallas y consultar el avance propio de cada una
    Y solo las coincidencias directas verificables se reflejan como aprobadas en ambas

  Escenario: Registrar el avance de la segunda carrera
    Cuando marco una materia exclusiva de la segunda malla como aprobada
    Entonces se actualizan los créditos y prerrequisitos de la segunda malla
    Y permanecen intactas las aprobadas y equivalencias de la principal
    Y Generar utiliza por defecto las dos carreras y ese progreso
    Pero una simulación distinta o un horario anterior no altera el perfil

  Escenario: Retirar y recuperar una carrera
    Cuando retiro la segunda carrera o cambio la principal
    Entonces no se mezclan materias de la pareja anterior ni se modifican los horarios guardados
    Y al volver a seleccionar la misma pareja se recuperan las aprobadas adicionales compatibles
    Y una modificación desde otra pestaña con una revisión antigua se rechaza

  Escenario: Usar una pantalla pequeña
    Cuando consulto el panel, las mallas, el generador y el perfil en el celular
    Entonces veo primero las tareas frecuentes y puedo desplegar el resto de opciones
    Y los controles y el contenido se mantienen accesibles sin desplazamiento lateral de la página
