# language: es
Característica: Lectura rápida del horario y del avance
  Escenario: Comparar la distribución de las clases
    Dado que genero varias propuestas con reuniones de hora conocida
    Cuando reviso los resultados desde el celular
    Entonces cada propuesta muestra las franjas ocupadas de lunes a domingo
    Y puedo leer los intervalos con tecnología de asistencia o abrir el detalle completo

  Escenario: Horario principal sin información completa
    Dado que una sección del horario no tiene una hora válida
    Cuando consulto la propuesta
    Entonces se omite la miniatura para no sugerir disponibilidad
    Y se mantienen las acciones y avisos de la propuesta

  Escenario: Dos carreras y movimiento reducido
    Dado que mi perfil tiene dos carreras y prefiero reducir movimiento
    Cuando abro el panel
    Entonces cada anillo comunica los créditos y el porcentaje de su propia carrera
    Y el indicador de navegación cambia sin desplazamiento animado

  Escenario: Entrar desde la distribución de clases del horario principal
    Dado que tengo un horario principal con todos sus bloques
    Cuando toco un día en su gráfico
    Entonces se abre la vista diaria del patrón correspondiente a ese día
    Y al cerrarla vuelve el foco al botón que usé
