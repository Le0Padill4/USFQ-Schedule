# language: es
Característica: Preparar un horario desde el teléfono
  Escenario: Ver todo el plan de estudios
    Dado que el estudiante está en Malla
    Cuando cambia entre Semestres, Árbol y Mapa
    Entonces se conserva su filtro y la búsqueda
    Y solo se muestra la vista seleccionada

  Escenario: Consultar un resultado antes de guardarlo
    Cuando el generador devuelve opciones
    Entonces puedo ampliar cada horario y volver sin perder resultados
    Y puedo preparar la lista de NRC de una opción que no sea simulación

  Escenario: Preparar la matrícula sin enviar información al sistema universitario
    Dado un horario válido del período actual
    Cuando abro el modo matrícula
    Entonces veo los NRC agrupados por materia con todos sus componentes
    Y puedo copiar uno, un grupo o la lista sin duplicados ni datos personales
    Y si el navegador rechaza el portapapeles puedo seleccionar la lista a mano
    Y se advierte que el catálogo es histórico y debo confirmar la oferta y restricciones
    Y ninguna acción inscribe al estudiante ni registra los NRC como inscritos

  Escenario: Prevenir el uso de datos no válidos
    Dado un horario histórico, de otro período, inválido o simulado por cupos
    Cuando se muestra el detalle del horario
    Entonces no se habilita la preparación de NRC para matrícula

  Escenario: Filtrar sin perder la selección
    Cuando selecciono materias obligatorias y opcionales y busco otra por nombre o código
    Entonces conservo las selecciones incluso si el filtro oculta esas filas
    Y los créditos diferencian los obligatorios de los posibles

  Escenario: Cambiar la imagen de Gastón
    Cuando elijo un estilo desde la cabecera del chat o desde el perfil
    Entonces puedo confirmar, cancelar y volver al estilo original
    Y el navegador recuerda solo la preferencia visual y conserva el icono de instalación

  Escenario: Recalcular antes de copiar
    Cuando cambio la selección de secciones
    Entonces no puedo preparar los NRC hasta validar esa selección
    Y al cambiar las materias habilitadas desaparecen las propuestas anteriores
    Y cada propuesta conserva solo sus avisos de sección y los avisos generales

  Escenario: Cerrar la personalización tras girar el celular
    Dado que abrí el selector desde el chat
    Cuando giro el teléfono y cierro el selector
    Entonces el foco vuelve a un control visible del chat
