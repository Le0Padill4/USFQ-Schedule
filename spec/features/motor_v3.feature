# language: es
Característica: Horarios y asistencia fundamentados en el catálogo del período
  Escenario: Reemplazar un paralelo conservando los componentes vinculados
    Dado un horario con teoría, ejercicios y laboratorio
    Cuando simulo la retirada de un NRC de teoría y bloqueo una franja de transporte
    Entonces cada respaldo cumple los vínculos, los créditos y el tiempo bloqueado
    Y no cambia el horario original ni se afirma que haya cupos actuales

  Escenario: Incompatibilidad de componentes
    Cuando excluyo el último laboratorio o fijo dos NRC incompatibles
    Entonces no se recomienda un conjunto parcial aunque la teoría tenga cupos históricos

  Escenario: Planificación privada con Gastón
    Cuando pregunto por mi promedio, el avance o una segunda carrera
    Entonces las calificaciones del simulador se quedan en la pestaña
    Y las coincidencias entre carreras requieren confirmación académica

  Escenario: MCP de solo lectura
    Dado un perfil sintético o un resumen local autorizado al iniciar stdio
    Cuando solicito comparar horarios, proyectar un plan o revisar lo pendiente
    Entonces el servidor valida el perfil con la malla y delega en el motor
    Y rechaza identidades, rutas y parámetros ajenos al contrato
