# language: es
Característica: Mallas trazables sin volver a consultar la oferta
  Escenario: La fuente oficial cambia o no responde
    Dado un catálogo publicado y las huellas oficiales de referencia
    Cuando se verifica el inventario de grado y el detalle de las mallas
    Entonces se distinguen altas, bajas, cambios de página, de materias y errores HTTP
    Y nunca se reemplaza el catálogo publicado ni se solicitan NRC

  Escenario: Regla no interpretable o créditos dudosos
    Dado un prerrequisito con conectores ambiguos, HTML truncado o una materia repetida
    Cuando se normaliza y valida el catálogo
    Entonces la regla no se marca libre y los créditos no se cuentan dos veces
    Y se avisa qué debe confirmarse con la universidad

  Escenario: Selección por carrera y año de ingreso
    Dado que una carrera tiene versiones documentadas para distintos años
    Cuando se consulta el año de ingreso de la carrera
    Entonces se devuelve solo la versión vinculada por una fuente oficial
    Y si falta el vínculo se informa sin inferirlo del año de publicación
    Y la consulta no modifica perfiles ni historial

  Escenario: Importación incompleta o repetida
    Dada una oferta autorizada publicada
    Cuando se importa una malla con una referencia de versión inexistente
    Entonces se rechaza y se registra el fallo sin retirar la publicación previa
    Y repetir la importación válida reutiliza los mismos identificadores

  Escenario: Cobertura por carrera
    Dada la elegibilidad de una malla y las secciones del período cargado
    Cuando se muestra la cobertura
    Entonces se excluyen las casillas genéricas y se aclara que los cupos son históricos
    Y la falta de secciones cargadas se distingue de la oferta de la universidad
