# language: es
Característica: Planificador web con malla real y oferta cargada
  Para armar mi horario
  Como estudiante de 1CMP o 1MAC
  Quiero marcar lo que aprobé y elegir cada NRC sabiendo si tiene cupo y si se cruza

  Antecedentes:
    Dado la malla pública de la USFQ guardada en public/data/mallas.json

  Escenario: Materias habilitadas según los prerrequisitos Y/O de la malla
    Dado que elegí la carrera "1CMP"
    Y marqué como aprobada "CMP 2102"
    Cuando abro el paso "Elegir clases"
    Entonces "CMP 3002" aparece como habilitada
    Y "CMP 4007" aparece bloqueada porque le falta "CMP 3002" y "CMP 3005"

  Escenario: Una alternativa fuera de la malla cumple el grupo O
    Dado que elegí la carrera "1CMP"
    Y declaré como equivalencia "MAT 1301"
    Entonces "MAT 2004" aparece como habilitada

  Escenario: No se puede elegir un NRC sin cupo
    Dado una oferta cargada donde el NRC "A1" de "CMP 3002" tiene 0 cupos disponibles
    Entonces el botón "Elegir" del NRC "A1" está deshabilitado con el motivo "Sin cupo disponible"

  Escenario: No se puede elegir un NRC que se cruza con otro ya elegido
    Dado que elegí un NRC de "CMP 3002" los lunes de 07:00 a 08:20
    Y existe un NRC de "CMP 3005" los lunes de 08:00 a 09:20
    Entonces ese NRC de "CMP 3005" no se puede elegir y el motivo nombra el cruce

  Escenario: Sin oferta cargada no se inventan NRC
    Dado que no existe public/data/oferta.json ni public/data/oferta.csv
    Entonces el paso "Elegir clases" pide cargar la oferta y no muestra ningún NRC

  Escenario: Teoría y Laboratorio de la misma materia
    Dado que elegí el NRC de Teoría de "IEE 2001"
    Entonces puedo elegir además un NRC de Laboratorio de "IEE 2001"
    Pero no otro NRC de Teoría de "IEE 2001"
    Y la selección avisa "Te falta elegir: IEE 2001 · Laboratorio" hasta que lo elija

  Escenario: Oferta real del período publicada sin datos de docentes
    Dado public/data/oferta.json del período 202620
    Entonces todas sus materias pertenecen a las mallas 1CMP y 1MAC o a las optativas listadas
    Y ningún registro contiene nombre, correo ni identificador de docentes

  Escenario: El horario debe tener entre 12 y 16 créditos
    Dado que elegí materias que suman 15 créditos
    Entonces no puedo elegir otra materia de 3 créditos y el motivo dice "Superaría el máximo de 16 créditos"
    Pero sí puedo elegir el Laboratorio de una materia ya elegida, porque no suma créditos
    Y con menos de 12 créditos el botón "Ver mi horario" está deshabilitado e indica cuántos faltan

  Escenario: Ver el docente de cada NRC
    Dado la oferta 202620 publicada con el nombre del docente
    Cuando el estudiante abre las secciones de una materia
    Entonces cada NRC muestra el docente tal como lo publica el catálogo
    Y la oferta no contiene correos ni identificadores de docentes
