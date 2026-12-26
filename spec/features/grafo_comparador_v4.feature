# language: es
Característica: Explorar la malla y comparar horarios sin depender del color
  Escenario: Ampliación sin perder el contexto
    Dado que una materia está seleccionada en el mapa
    Cuando acerco, alejo y restauro el mapa con los botones
    Entonces se anuncia el porcentaje y se conserva la materia
    Y las tarjetas se ajustan al ancho de la pantalla

  Escenario: Seguir un requisito usando el teclado
    Cuando enfoco el primer requisito desde los controles y pulso Intro
    Entonces se selecciona el requisito y el foco queda en el centro
    Y puedo volver a los dependientes mediante las flechas

  Escenario: Ventajas de los horarios
    Cuando comparo dos o tres horarios
    Entonces identifico quién tiene más días libres entre semana, menos minutos de huecos y salida más temprana
    Y los empates y las diferencias se indican con texto también en móvil
    Y un horario sin reuniones publicadas no gana por falta de datos
