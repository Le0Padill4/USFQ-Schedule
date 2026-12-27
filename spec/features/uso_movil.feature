# language: es
Característica: Preparar el semestre desde el celular
  Escenario: Configurar una doble carrera sin perder el inicio del siguiente paso
    Dado que elijo mi carrera después de desplazarme por el catálogo
    Cuando se abre el paso de aprobadas
    Entonces veo la pregunta inicial, puedo añadir una segunda carrera compatible y elegir mi nivel
    Y puedo continuar sin completar las materias para editarlas después

  Escenario: Gastón ofrece ayuda según la pantalla
    Dado que estoy en la malla del celular
    Cuando abro a Gastón
    Entonces encuentro una sugerencia sobre requisitos sin enviar una consulta automáticamente
    Y puedo cerrar el panel con un botón o deslizando la cabecera hacia abajo

  Escenario: Elegir el horario que usaré
    Dado que guardé dos horarios en mi cuenta
    Cuando fijo uno como principal y después actualizo mis preferencias del generador
    Entonces al volver a entrar con mi cuenta sigue elegido ese horario
    Y otra cuenta no puede fijarlo
    Y al borrarlo se elimina mi elección
