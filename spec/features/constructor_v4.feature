# language: es
Característica: Elegir un NRC desde la lista o por arrastre
  Escenario: Arrastrar una teoría con componentes
    Dado un NRC de teoría con un ejercicio vinculado
    Cuando arrastro la fila a Tu selección
    Entonces se consulta al mismo validador de componentes que al pulsar Elegir
    Y la selección incluye el ejercicio sin cambiar la hora de clase

  Escenario: El arrastre no permite importar una selección externa
    Dada una lista de secciones elegibles
    Cuando suelto texto o datos arrastrados desde otra aplicación
    Entonces la selección no cambia
    Y puedo seguir usando Elegir con el teclado

  Escenario: Registro manual de una hipótesis de cupo
    Dado un horario cuyos únicos problemas validados son secciones llenas
    Cuando elijo Guardar simulación
    Entonces el registro es privado y queda identificado como simulación
