# language: es
Característica: Planificar sin confundir una hipótesis con una sección disponible
  Escenario: Guardar una hipótesis
    Dado un horario cuyo único impedimento es una sección sin cupo en el corte histórico
    Cuando elijo guardar una simulación
    Entonces queda identificada en mi cuenta y su validación sigue mostrando el impedimento
    Y no se acepta como horario válido ni se comparte por enlace

  Escenario: Conservar las demás restricciones
    Dado un horario con un cruce además del problema de cupo
    Cuando intento guardarlo como simulación
    Entonces se rechaza sin persistir la selección

  Escenario: Acceso móvil
    Dada una sesión con carrera seleccionada
    Cuando uso el teléfono
    Entonces puedo cambiar de sección desde una barra inferior accesible sin perder el foco
    Y puedo reintentar una búsqueda saturada sin reescribir las preferencias
