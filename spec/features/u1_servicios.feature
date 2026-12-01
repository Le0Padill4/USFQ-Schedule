# language: es
Característica: Capa de servicios académicos sobre domain/
  Como API, servidor MCP y web
  quiero una sola capa de casos de uso
  para que elegibilidad, cruces y horarios salgan siempre del motor probado y no de JavaScript

  Antecedentes:
    Dado el catálogo cargado desde public/data/mallas.json y public/data/oferta.json

  Escenario: Los requisitos Y/O se evalúan con las reglas de I1
    Dado cualquier expresión de requisitos de las mallas 1CMP y 1MAC
    Cuando se convierte a grupos Y de alternativas O
    Entonces para cualquier conjunto de materias aprobadas el resultado coincide con evaluar la expresión original

  Escenario: Elegibilidad por carrera
    Dado un estudiante de 1CMP que aprobó "MAT 1201"
    Cuando consulta su elegibilidad
    Entonces "MAT 1202" aparece habilitada
    Y una materia aprobada no aparece como habilitada
    Y las materias con requisitos pendientes indican los grupos que faltan

  Escenario: Códigos aprobados que no son de la carrera
    Dado un estudiante de 1CMP que envía un código que no existe en su malla
    Cuando consulta su elegibilidad
    Entonces el código aparece en "ignoradas" y no cambia el resultado

  Escenario: Generar horarios sin cruces y con 12 a 16 créditos
    Dado un estudiante de 1CMP sin materias aprobadas
    Cuando pide horarios para el período 202620 con las materias del primer semestre
    Entonces cada horario devuelto no tiene cruces entre sus NRC
    Y suma entre 12 y 16 créditos
    Y incluye teoría y ejercicios cuando la materia ofrece ambos componentes
    Y no usa paralelos sin cupo salvo que se pidan explícitamente

  Escenario: Validar una selección manual
    Dado una selección con dos NRC que se cruzan
    Cuando se valida
    Entonces el resultado informa el cruce con ambos NRC

  Escenario: Un NRC de otro período no se mezcla
    Dado una oferta con el mismo NRC en otro período
    Cuando se generan horarios para 202620
    Entonces solo se usan secciones de 202620
