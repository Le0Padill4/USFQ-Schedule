# language: es
Característica: Planificación académica con evidencia y privacidad
  Escenario: Explorar una ruta
    Dadas las materias de una malla con alternativas y reglas desconocidas
    Cuando se elige una materia
    Entonces se muestran requisitos Y/O, dependientes y su estado según el motor
    Y la ruta crítica solo recorre requisitos obligatorios pendientes verificables

  Escenario: Importar un archivo en forma voluntaria
    Dada una cuenta con progreso y equivalencias
    Cuando se previsualiza un CSV de aprobadas
    Entonces se pueden corregir códigos, excluir filas y cancelar sin escrituras
    Y solo al confirmar se agregan materias concretas sin eliminar el historial ni duplicar créditos

  Escenario: Rechazar la importación completa
    Cuando se presenta un lote con un código ajeno a la malla, sin CSRF o para otra carrera
    Entonces el usuario conserva íntegramente su progreso anterior

  Escenario: Auditar el avance
    Cuando se abre la auditoría
    Entonces se distinguen créditos, Colegio General, electivas, inglés y requisitos de carrera
    Y las casillas, notas y condiciones no comprobadas quedan pendientes de revisión

  Escenario: Simular el GPA sin transmitir notas
    Cuando se introducen créditos y calificaciones de periodos anteriores, actuales y futuros
    Entonces se ponderan solo los créditos que afectan al promedio según la escala documentada
    Y se compara el escenario con la meta sin enviar ni persistir los datos

  Escenario: Evaluar cambio, segunda carrera y minor
    Cuando se compara otra malla pública o una subespecialización documentada
    Entonces aparecen coincidencias candidatas, conflictos, requisitos y alternativas de carga
    Y ninguna coincidencia modifica el perfil ni certifica una homologación
