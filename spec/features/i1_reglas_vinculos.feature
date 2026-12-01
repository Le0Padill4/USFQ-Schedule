# language: es
Característica: Reglas académicas estrictas y componentes vinculados
  Como estudiante
  quiero ver solo lo que de verdad puedo tomar y que mis horarios respeten las vinculaciones del catálogo
  para no registrarme en combinaciones que Registro rechazaría

  Escenario: Secuencia de inglés
    Dado un estudiante de 1CMP que aprobó ESL 0001, ESL 0002 y ESL 0003
    Cuando consulta su elegibilidad
    Entonces ESL 0004 está habilitada
    Y ESL 0005 y ESL 0006 están bloqueadas
    Y el motivo de ESL 0005 menciona ESL 0004

  Escenario: Exoneración de inglés
    Dado un estudiante sin niveles aprobados con inglés exonerado hasta el nivel 3
    Entonces el nivel 4 está habilitado y el nivel 5 bloqueado

  Escenario: Requisitos Y, O, cadenas y requisitos externos
    Dado una materia que pide A y B y otra que pide C o una materia externa
    Cuando el estudiante aprobó solo A
    Entonces la primera está bloqueada indicando que falta B
    Y la que depende de ella también está bloqueada
    Y la segunda indica su requisito externo

  Escenario: Equivalencia declarada
    Dado un estudiante que declara una equivalencia para una materia de su malla
    Entonces esa materia cuenta como aprobada con origen "equivalencia"

  Escenario: Teoría con ejercicios vinculados
    Dado la teoría 1A agrupada con los ejercicios E1 y la teoría 1B agrupada con E2
    Cuando el estudiante elige la teoría 1A
    Entonces se selecciona automáticamente E1
    Y E2 aparece como incompatible con el motivo

  Escenario: Laboratorio sin cupo
    Dado una teoría con dos laboratorios vinculados, uno lleno
    Cuando el estudiante elige la teoría
    Entonces se selecciona el laboratorio con cupo
    Y la combinación con el laboratorio lleno aparece rechazada por falta de cupo

  Escenario: Vinculación no publicada
    Dado una materia con teoría y ejercicios sin códigos «Agrupado con»
    Entonces no se combina automáticamente y se informa vinculación desconocida

  Escenario: Restricciones de carrera y de nivel
    Dado un NRC restringido a otra carrera y otro que excluye el primer semestre
    Entonces el primero nunca se ofrece
    Y el segundo se ofrece con aviso si el estudiante no declaró su nivel
    Y se descarta si declaró "Primer Año, Semestre 1"

  Escenario: Profesores
    Dado un NRC con dos docentes y otro sin docente asignado
    Entonces la oferta muestra ambos docentes y marca el otro como sin asignar
    Y el generador puede preferir o evitar docentes

  Escenario: Resultados parciales
    Cuando la búsqueda exacta supera el presupuesto de nodos
    Entonces los horarios devueltos son válidos y se marcan como parciales

  Escenario: Cuenta, progreso y aislamiento (web)
    Dado una cuenta sintética nueva
    Cuando completa el onboarding con su carrera y sus materias aprobadas
    Y cierra sesión y vuelve a entrar
    Entonces entra directo al panel con su carrera y su progreso
    Y otro usuario no puede ver ni borrar sus horarios guardados

  Escenario: Materias de cero créditos en el generador
    Dado un estudiante con Inglés 3 aprobado
    Cuando pide un horario con cuatro materias de 3 créditos y ESL 0004 como obligatoria
    Entonces cada horario incluye ESL 0004, sin cruces con las demás
    Y suma 12 créditos (ESL 0004 no suma)
    Y Inglés 5 no se puede pedir

  Escenario: Exoneración declarada
    Dado un estudiante con inglés exonerado hasta el nivel 3
    Entonces ESL 0001 a ESL 0003 aparecen como exoneradas y no se ofrecen
    Y ESL 0004 está habilitado

  Escenario: Ninguna materia bloqueada se agrega
    Dado cualquier estudiante con materias bloqueadas
    Entonces el generador, la validación manual y la selección de componentes las rechazan
