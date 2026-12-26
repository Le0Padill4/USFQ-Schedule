# language: es
Característica: Preparar el día desde el Panel
  Escenario: Distinguir las entregas de hoy y los próximos exámenes
    Dadas tareas, entregas, exámenes y eventos personales de distintas fechas
    Cuando abro el Panel desde otra zona horaria
    Entonces veo la fecha de Quito y las actividades pendientes de hoy por hora
    Y los próximos exámenes incluyen los de hoy que aún no pasaron
    Y cada actividad aparece una sola vez y las completadas solo cuentan en el avance
    Y puedo abrir Mi semestre para revisar todos los pendientes

  Escenario: Consultar una sola próxima clase
    Dados dos horarios vigentes, una simulación y un horario histórico
    Cuando cambio el horario elegido
    Entonces solo veo el bloque del horario seleccionado y su procedencia
    Y la información se presenta como una referencia sin confirmar inscripción

  Escenario: Empezar sin registros o recuperar la agenda
    Dado que no tengo horarios ni actividades guardadas
    Cuando abro el Panel
    Entonces puedo ir a Mis horarios y abrir Mi semestre para registrar una actividad
    Y si falla la lectura de la agenda se indica el error con una opción para reintentar

  Escenario: Pasar la medianoche de Quito
    Dado que tengo abierto el Panel el domingo
    Cuando empieza el lunes en Quito
    Entonces la fecha y el progreso semanal reflejan el nuevo día
    Y la selección de horario se mantiene

  Escenario: Usar el acceso al generador con el puntero
    Dado que entro al panel como visitante
    Cuando paso el puntero sobre el enlace de generar horarios
    Entonces el texto del botón conserva el contraste en tema claro y oscuro
