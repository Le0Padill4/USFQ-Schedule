# language: es
Característica: Revisar la malla con una mano
  Escenario: Abrir y recorrer semestres en el celular
    Dada una malla con materias pendientes
    Cuando consulto Semestres en el celular
    Entonces se abre el semestre declarado si existe en esa malla
    Y si no hay nivel declarado se abre el primer semestre con materias pendientes
    Y puedo desplegar otros semestres o buscar en todos sin perder mi selección
    Y en una pantalla grande sigo viendo todas las columnas

  Escenario: Volver a dos mallas en la misma pestaña
    Cuando filtro las disponibles en la primera carrera y busco una materia en la segunda
    Entonces cada malla conserva su búsqueda, sus filtros y sus semestres abiertos
    Y al volver desde el Panel conservo la posición en la malla
    Pero al salir de la cuenta no se reutiliza esa vista

  Escenario: Registrar y deshacer una aprobación directa
    Cuando marco una materia con un toque o la quito de mis aprobadas
    Entonces se recalcula el avance de la carrera correspondiente y puedo deshacer el cambio
    Y al ocultar aprobadas puedo seguir deshaciendo la última acción
    Y las equivalencias, exoneraciones y casillas no se modifican con el botón rápido
    Y las materias comunes se editan en la malla principal

  Escenario: Consultar los requisitos desde el celular
    Cuando toco el nombre de una materia
    Entonces la ficha se abre desde abajo y contiene el foco
    Y puedo cerrarla con el botón, Escape o deslizando su cabecera hacia abajo
    Y el foco vuelve al control de origen sin perder el contexto
