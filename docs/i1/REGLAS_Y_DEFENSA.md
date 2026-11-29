# Reglas de I1: contrato propuesto y defensa

## Decisiones para revisar con I2/I3

`CourseRule(code, careers, groups, known, corequisites)` conserva pertenencia
explicita a una o ambas carreras 1CMP/1MAC. Los codigos y la version son exactos;
no se deduce pertenencia por prefijo. Cada grupo es OR y todos los grupos son
obligatorios: `all(any(aprobada in grupo))`. Una tupla de grupos vacia solo
habilita una materia si `known=True` fue declarado expresamente.

`CurriculumRules(version, records)` reutiliza una unica instancia del grafo de
adyacencia propio de I1. Todas las alternativas aportan aristas potenciales para
detectar ciclos. La union debe ser aciclica, aunque un ciclo pudiera evitarse
eligiendo otra alternativa; es una politica conservadora a revisar. Las
dependencias potenciales no se presentan como materias todas obligatorias.

El grafo AND original y su API permanecen compatibles. Su proyeccion dentro de
la capa nueva mantiene reglas desconocidas para impedir que se confunda OR con
AND. La elegibilidad nueva consulta los grupos explicitos. Los correquisitos
se conservan, pero devuelven `UNSUPPORTED_COREQUISITE` y no habilitan la materia.
Su matricula simultanea exige coordinar restricciones del generador; no hay
reglas institucionales verificadas adjuntas que permitan inventar esa semantica.

`rules.for_career(career).eligible_courses(passed)` cumple el protocolo del
adaptador grafo–AVL #17. El llamador selecciona la version correcta y debe usar
la misma carrera en la vista y ScheduleRequest. I2 sigue siendo responsable de
importacion, procedencia y creditos. La capa no importa datos reales ni duplica
scrapers. Propuesta para responder las preguntas de I1 en #25; requiere revision
de I2/I3 antes de usarse como contrato de equipo.

## Correctitud, costos y evidencia

Invariantes: mismos nodos en metadatos y grafo; cada alternativa coincide con
una arista potencial; indices inversos y grados correctos; union aciclica;
registros inmutables y ausencia de habilitacion por reglas desconocidas.

Con V materias, E aristas distintas, A alternativas y P aprobadas, construir
cuesta hasta O(E(V+E)+V log V) por la deteccion de ciclos incremental del grafo
actual. La consulta cuesta O(P+V+A) esperado por sus conjuntos y diccionarios;
el orden de registros se calcula al construir. Espacio O(V+E+A), ademas de la
salida. Los chequeos completos de invariantes de las pruebas agregan su propio
costo y no se presentan como parte de una consulta cronometrada.

Se escribieron primero escenarios y pruebas; la primera corrida fallo porque
el modulo no existia. Pasaron las pruebas del grafo existente y cinco nuevas.
El diferencial nuevo comparo 10.000 consultas y 2.000 reconstrucciones con una
referencia por listas; 8.116 consultas tuvieron materias habilitadas.

`python experimentos/i1_reglas/verify.py` arma una copia de I2 #26
(`17789b94`) y copia solamente esta capa y sus pruebas de integracion. Comparo
10.000 solicitudes completas contra listas y la referencia de I3: 6.806 con
horarios no vacios. Incluye dos carreras, AND/OR, desconocidos, NRC compartido
entre periodos y restricciones de dias. Son datos sinteticos y lecturas; no es
una prueba de importacion o de todas las mutaciones del motor. El diferencial
con mutaciones existente de I3 debe seguir ejecutandose sin omisiones.

La capa nueva no se cuenta como otra operacion academica por haber sido probada.
El aporte de I1 a la comparacion de candidatos sigue siendo dependencias
(recorrido frente a cache invalidada) y habilitadas AND (barrido frente a
contadores), con experimentos ya realizados. No se trasladan esas mediciones
a OR ni se inventa una medicion nueva. La seleccion global de 6–8 operaciones,
escenarios y costos de indices se cierra con I2/I3 antes del informe colectivo.

## Preguntas de defensa individual

- ¿Por que un OR no es otra arista AND? A o B requiere uno; dos aristas AND
  exigirian ambos. Explicar el evaluador por grupos y mostrar un caso concreto.
- ¿Que significa desconocido? Ausencia de evidencia completa, distinta de
  conocer que no hay requisitos. Mostrar que no se habilita por omision.
- ¿Como se detecta un ciclo? Recorrido iterativo antes de agregar una arista;
  explicar tambien el orden topologico y su politica conservadora para OR.
- ¿Por que una materia compartida no se deduce por codigo? Las entradas de
  malla son explicitas y versionadas; un mismo curso puede pertenecer a ambas.
- ¿Que debe hacer I2? Mantener AVL, identidades exactas y NRC por periodo;
  contar la construccion/mantenimiento de indices al medir el motor completo.
- ¿Que hace I3? Genera combinaciones sin cruces y ordena por puntaje entero y
  NRC; explicar exhaustive/backtracking y heap frente a ordenacion completa.
- ¿Por que una referencia no basta? Puede compartir una omision, como el
  periodo en #19. Se agregaron expectativas explicitas y casos de regresion.
- ¿Que falta? Contratos revisados, correquisitos si se verifican, politica de
  periodos integrada en I3, diferencial sin skips, informe y ZIP del equipo.
