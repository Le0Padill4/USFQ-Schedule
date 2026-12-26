# language: es
Característica: Comparar dos horarios por voluntad de sus titulares
  Escenario: Comparación desde Mis horarios
    Dado que mi amigo me envió un enlace de lectura que sigue vigente
    Y tengo un horario del mismo período
    Cuando pego el enlace en Comparar con un amigo y pulso Comparar
    Entonces veo qué NRC compartimos y qué materias tienen secciones distintas
    Y puedo buscar franjas sin clases de ambos dentro del intervalo que elija
    Y las horas se calculan en mi navegador sin enviar mi horario

  Escenario: Enlace no utilizable
    Cuando pego un enlace externo, de otra ruta o mal formado
    Entonces el navegador lo rechaza antes de cualquier consulta
    Cuando el enlace ha vencido o se ha revocado
    Entonces no se muestra ningún resultado anterior ni dato del titular

  Escenario: Datos incompletos
    Dado que una sección carece de reuniones publicadas
    Cuando comparo ambos horarios
    Entonces se identifican los NRC que coinciden
    Pero no se afirman intervalos libres
    Y si los períodos difieren se rechaza toda la comparación

  Escenario: Privacidad
    Cuando cierro la comparación o la borro
    Entonces se eliminan enlace y resultados de la vista y se cancela cualquier consulta pendiente
    Y no quedan guardados en el almacenamiento del navegador
