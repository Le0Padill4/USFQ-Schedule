# language: es
Característica: Mapa gráfico de la malla curricular
  Escenario: Consultar la carrera completa por semestres
    Dada una malla con materias aprobadas, disponibles, bloqueadas y por verificar
    Cuando elijo la vista Mapa
    Entonces cada materia ocupa una posición en su semestre
    Y las flechas van desde el prerrequisito hacia la materia que lo incluye
    Y las alternativas se distinguen por el trazo y por el texto

  Escenario: Explorar relaciones sin confundir requisitos con alternativas
    Dada una materia que requiere A y una de las opciones B o C
    Cuando la selecciono
    Entonces se resaltan sus conexiones directas
    Y puedo leer los grupos Y y O y saltar a sus materias
    Y las condiciones, códigos externos y reglas desconocidas se indican sin crear materias ficticias

  Escenario: Conservar el contexto al filtrar y cambiar el zoom
    Dado que estoy en el mapa de la malla
    Cuando busco una materia y cambio la escala
    Entonces la coincidencia queda centrada dentro del mapa cuando hay espacio
    Y los demás semestres y sus conexiones permanecen disponibles
    Y al borrar el filtro puedo volver a la escala original y centrar la selección

  Escenario: Recorrer el mapa en un teléfono o con teclado
    Dada una pantalla de 320 píxeles de ancho
    Cuando desplazo el mapa o recorro las materias con flechas
    Entonces la página conserva su ancho y puedo consultar el detalle de la selección
    Y al cerrar el detalle con Escape vuelve el foco al botón que lo abrió
    Y la exploración no escribe en el historial académico
