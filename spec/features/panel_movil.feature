# language: es
Característica: Empezar el día desde el teléfono
  Escenario: Consultar las opciones antes de clases
    Dado que aún no tengo un horario activo
    Cuando abro el Panel
    Entonces veo la acción de generar o continuar mi borrador
    Y al guardar una opción válida puedo revisar sus NRC para preparar la matrícula

  Escenario: Fijar un horario guardado y abrir el día local
    Dado que tengo dos propuestas para el período
    Cuando elijo una como principal y vuelvo a entrar
    Entonces se abre esa opción en Próxima clase
    Y desde Panel y Horarios puedo consultar el día de Quito aunque no haya clases
    Y puedo acceder a todas las propuestas, cambiar o quitar la principal

  Escenario: Terminar el semestre
    Dado un horario con fechas completas de grado regular
    Cuando ya pasaron las clases y los exámenes finales
    Entonces el Panel ofrece actualizar las aprobadas sin marcar ninguna por mí

  Escenario: Horario con información parcial
    Dado que hay módulos sin fechas comprobables
    Cuando abro el Panel
    Entonces se conserva la consulta del patrón semanal sin dar por terminado el período
    Y una simulación o un horario histórico no puede fijarse como principal
