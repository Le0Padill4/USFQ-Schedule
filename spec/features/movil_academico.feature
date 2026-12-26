# language: es
Característica: Consultar mi avance y la oferta desde el móvil
  Escenario: Registrar el avance desde una pantalla compacta
    Dado que elijo una carrera en un teléfono de 320 píxeles de ancho
    Cuando marco un semestre de materias aprobadas
    Entonces puedo cambiar de carrera o guardar y continuar en la misma barra de acciones
    Y los códigos, nombres y créditos de las materias siguen visibles

  Escenario: Consultar la malla, la oferta y mi plan
    Dado que ya elegí una carrera y guardé mi avance
    Cuando abro mi malla en el móvil
    Entonces puedo recorrer los semestres en vertical y filtrar las materias por estado
    Y en la oferta puedo leer el NRC, componente, horario, docente y cupos sin desplazar la tabla lateralmente
    Y en Mi plan puedo elegir el semestre de una materia con un control de al menos 44 píxeles de alto
