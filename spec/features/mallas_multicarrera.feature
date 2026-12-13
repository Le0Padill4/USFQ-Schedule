# language: es
# Bloque 2 (2026-12-13). Pruebas: tests/test_b2_multicarrera.py, tests/test_i3_mallas_web.py,
# tests/test_skill_validador.py, tests/test_i3_generation.py, integration_tests/test_mallas_multicarrera.py.
Característica: Mallas de todas las carreras de grado

  Escenario: Se listan todas las carreras con su procedencia
    Dado el catálogo con las mallas públicas de 66 carreras
    Cuando un visitante consulta las carreras
    Entonces cada carrera indica su colegio, su estado de verificación y cuántas reglas son desconocidas
    Y 1CMP y 1MAC figuran como verificadas manualmente
    Y listar las carreras no construye las reglas de ninguna malla

  Escenario: Una regla desconocida no se trata como ausencia de requisitos
    Dada una materia cuyo requisito publicado mezcla Y/O sin paréntesis
    Cuando un estudiante consulta su elegibilidad
    Entonces la materia aparece como «desconocida» con el motivo
    Y no aparece como habilitada aunque no tenga materias aprobadas pendientes

  Escenario: Un ciclo entre alternativas deja la regla más estricta y se informa
    Dada una materia cuyas alternativas forman un ciclo dentro de su malla
    Cuando se construye la malla
    Entonces se omite solo la alternativa que cierra el ciclo y el grupo conserva otra
    Y la materia informa el ajuste en «ajuste_regla»

  Escenario: Cambiar de carrera conserva las materias aprobadas
    Dado un estudiante de 1CMP con una materia compartida y una propia aprobadas
    Cuando cambia su carrera a otra que solo comparte la primera
    Entonces la compartida cuenta como aprobada en la nueva malla
    Y la propia se conserva en «historial» sin suponer equivalencias
    Y al volver a 1CMP ambas vuelven a contar

  Escenario: Republicar las mallas no vuelve históricos los horarios guardados
    Dado un horario guardado sobre el snapshot publicado
    Cuando se republican solo las mallas reutilizando la oferta publicada
    Entonces se crea un snapshot nuevo con la misma oferta y el anterior queda retirado
    Y el horario guardado sigue vigente con su detalle
    Y repetir la republicación no crea otro snapshot

  Escenario: No se publica un catálogo que quite una carrera en uso
    Dado un usuario cuya carrera es 9SYN
    Cuando se intenta importar un catálogo sin 9SYN
    Entonces la importación falla con «CARRERA_EN_USO» y no publica nada

  Escenario: Una restricción de carrera con nombre no confirmado no excluye al estudiante
    Dado un NRC restringido a «COMPUTACIÓN»
    Y una carrera cuyo nombre Banner no aparece en ninguna restricción del período
    Cuando se revisa la sección para esa carrera
    Entonces la sección sigue permitida y la restricción queda «sin verificar»

  Escenario: El generador acepta cualquier carrera del catálogo
    Dado un catálogo sintético con 1CMP y 1MAC
    Cuando se pide un horario para 1XXX
    Entonces falla con CAREER_NOT_SUPPORTED
    Y para una carrera que sí está en el catálogo se genera normalmente
