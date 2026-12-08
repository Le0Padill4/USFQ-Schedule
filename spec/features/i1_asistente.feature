# language: es
Característica: Asistente académico con mascota
  Como estudiante
  quiero preguntar en lenguaje natural sobre mis materias, prerrequisitos y horarios
  para entender mis opciones sin leer toda la malla

  Escenario: Abrir y cerrar
    Cuando pulso el botón flotante con el cerdito
    Entonces se abre la ventana con el saludo y las preguntas frecuentes
    Y Escape la cierra y devuelve el foco al botón

  Escenario: Pregunta frecuente con fuentes
    Cuando pregunto "¿Cómo funciona un NRC?"
    Entonces el cerdito habla mientras aparece la respuesta
    Y la respuesta muestra sus fuentes oficiales con la fecha de consulta

  Escenario: Pregunta sin información verificada
    Cuando pregunto algo que no está en la base de conocimiento
    Entonces el asistente dice que no tiene información verificada y remite a Registro

  Escenario: Inglés personalizado
    Dado que aprobé Inglés 1, 2 y 3
    Cuando pregunto "¿Qué inglés puedo tomar?"
    Entonces me dice que puedo tomar Inglés Nivel 4 y que Inglés Nivel 5 permanece bloqueado

  Escenario: Horario sin viernes sin guardar automáticamente
    Cuando pido "Quiero un horario sin clases los viernes"
    Entonces recibo horarios del generador sin clases el viernes
    Y solo se guarda uno si pulso "Guardar" y lo confirmo

  Escenario: Entrada maliciosa
    Cuando escribo HTML o pido la contraseña de otro usuario
    Entonces el texto se muestra como texto y la petición se rechaza

  Escenario: Movimiento reducido
    Dado que mi sistema prefiere movimiento reducido
    Entonces el cerdito no se anima y el GIF no se descarga
