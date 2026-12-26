# language: es
Característica: Generar un horario de dos carreras
  Escenario: Planificar sin cambiar el perfil
    Dada una carrera principal y una segunda carrera compatible
    Cuando indico mis aprobadas adicionales y escojo materias de ambas mallas
    Entonces puedo generar horarios que respetan los requisitos, componentes, cruces y carga total
    Y cada código compartido aparece y suma créditos una sola vez
    Y mi carrera principal y mis aprobadas siguen intactas

  Escenario: Abrir y comprobar un horario guardado
    Dado un horario de doble carrera guardado con sus aprobadas adicionales
    Cuando vuelvo a abrirlo
    Entonces se valida en su contexto y puedo ver ambas carreras
    Y el enlace público no revela las aprobadas adicionales ni la segunda carrera declarada

  Escenario: Evitar un cruce de reglas
    Cuando la segunda carrera coincide con la principal, es incompatible o no figura en el catálogo
    Entonces no se genera ni se guarda ese horario
    Y una materia bloqueada o de regla desconocida no se habilita con el formulario de la segunda carrera

  Escenario: Volver a generar para una sola carrera
    Dado que probé una combinación de dos mallas
    Cuando regreso a la modalidad de una carrera
    Entonces solo puedo elegir materias de mi carrera principal y no reaparecen resultados de la combinación
