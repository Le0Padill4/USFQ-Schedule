# language: es
Característica: Explorar un nivel del árbol de prerrequisitos de una materia
  Escenario: Distinguir los grupos obligatorios de las alternativas
    Dada una materia que exige A y además una de las alternativas B o C
    Cuando consulto su árbol con A ya aprobada
    Entonces veo los dos grupos completos y el estado de A
    Y B y C indican la materia como dependiente sin afirmar que la habilitan por sí solas

  Escenario: No deducir una regla a partir de un texto o una nota
    Dada una materia con notas mínimas publicadas y una regla que no se pudo interpretar o consultar
    Cuando consulto sus requisitos
    Entonces veo las notas y una advertencia para verificar la regla con mi coordinación
    Y no se infieren relaciones a partir de esas notas ni se afirma que la materia carezca de requisitos

  Escenario: Reconocer condiciones, casillas y materias externas
    Dadas alternativas de inglés, exoneración de posgrado y un código ajeno a la malla
    Cuando despliego esos elementos
    Entonces se distingue una condición declarada de una materia aprobada o exonerada
    Y las casillas genéricas y los códigos externos quedan identificados sin inventar sus requisitos

  Escenario: Interrumpir solamente la rama circular
    Dado que dos ramas distintas llevan a una materia común
    Cuando una de ellas regresa a un código ya visitado en su recorrido
    Entonces se identifica el ciclo y deja de expandirse esa rama
    Y la materia común sigue siendo consultable desde la otra rama

  Escenario: Evitar cruces entre versiones o carreras
    Dada una versión o carrera de elegibilidad diferente de la malla
    Cuando consulto el árbol
    Entonces se mantienen las relaciones de la malla y se advierte de la incompatibilidad
    Y no se importan las aprobadas ni las exoneraciones de otra versión o carrera
