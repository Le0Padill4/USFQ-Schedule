# Aporte I1 al informe: operaciones, costos y defensa

Revisión del 30 nov 2026. Propuesta de incorporación al informe conjunto;
requiere revisión externa. Solo fixtures sintéticos de 1CMP/1MAC. No se
atribuyen reglas institucionales ni matrícula simultánea de correquisitos.

## Dos operaciones de I1

| Operación | Contrato y bordes | Dos candidatos del mismo problema |
| --- | --- | --- |
| Dependencias transitivas | Código exacto → tupla ordenada de antecedentes potenciales; no escribe. Código ausente/inválido produce GraphError. En OR, los antecedentes potenciales no son todos obligatorios. | Recorrido por adyacencias / mismo recorrido con caché por código e invalidación total al modificar el grafo. |
| Materias habilitadas por progreso | Versión, carrera y aprobadas → códigos ordenados; excluye aprobadas, desconocidas y correquisitos no verificados; aplica AND de grupos OR y pertenencia explícita. Entradas inválidas no alteran el perfil. | Barrido de reglas / contadores de alternativas aprobadas por grupo y grupos incumplidos por materia. |

Los candidatos AND/OR están en `experimentos/i1_reglas/candidates.py` y pueden
entregarse a `generate_integrated` mediante su protocolo
`eligible_courses(passed)`. Actualizan únicamente el estado del perfil
experimental. La producción conserva CurriculumRules y no cambia de candidato
por introducir este experimento. No hay un grafo nuevo ni un scraper.

## Cuándo gana cada candidato

Dependencias: caché evita repetir un recorrido sobre una malla estable. El
recorrido conserva menos estado y evita invalidaciones con cambios frecuentes.
La corrida del 25 nov ganó caché en consultas repetidas y recorrido en tres de
cuatro tamaños de cambios frecuentes; las diferencias pequeñas no establecen
significación estadística. CSV/SVG: `experimentos/i1_dependencias/resultados/`.
La corrida inicial descartada se conserva separada como evidencia del error.

Elegibilidad: para un perfil efímero, barrido evita construir contadores de
toda la malla; para un perfil activo con muchas lecturas y pocos cambios,
contadores amortiza ese costo y evita recorrer todas las alternativas por
consulta. Este intercambio es teórico para el nuevo módulo AND/OR. Las
mediciones del 27 nov (`experimentos/i1_habilitadas/resultados/`) pertenecen al
código AND anterior: favorecieron barrido en perfiles efímeros y contadores en
activos. No son tiempos del módulo nuevo ni se extrapolan sus factores a OR.

Ambas operaciones tienen alternativas equivalentes y situaciones razonables
favorables a cada una. I1 las propone para las seis del equipo; I2 debe ratificar
rango/baja e I3 Top-K/mejores K. No se cuenta generación exhaustiva como otra
operación si no gana ningún escenario, ni se cuentan BFS y DFS por tener nombres
distintos sin una comparación adicional del mismo contrato.

## Tiempo, espacio y mantenimiento

V: materias; E: aristas potenciales distintas; A: ocurrencias de alternativas;
G: grupos; Cq: correquisitos retenidos; P: aprobadas recibidas/almacenadas;
K: elegibles; R: antecedentes
devueltos; d: grupos que mencionan la materia cuyo progreso cambia. Cotas con
hash esperado, claves de longitud acotada; las comparaciones de strings añaden
su costo si las claves crecen. Los verificadores de pruebas no son consultas.

| Operación | Tiempo | Espacio extra relevante |
| --- | --- | --- |
| Recorrer dependencias | O(Vr+Er+R log R), peor O(V+E+V log V) | O(Vr+Er) de frontera/visitados y salida |
| Caché: fallo/acierto | Fallo: recorrido; acierto O(1) para devolver la tupla inmutable retenida | Hasta O(V²) códigos retenidos; salida compartida inmutable |
| Invalidar caché | O(C+S) como cota conservadora al liberar C entradas y S referencias retenidas; no es siempre O(1) | Se libera la caché; no se reutilizan resultados obsoletos |
| Crear perfil de barrido | O(P) | O(P) persistente por perfil |
| Crear/reemplazar perfil de contadores | O(P+V+A) | O(P+V+G+K) por perfil |
| Aprobar/retirar en barrido / contadores | O(1) / O(1+d), esperado | Índices de ocurrencias compartidos O(V+A) |
| Consultar barrido / contadores sin resincronizar progreso | O(V+A) / O(K log K) | Salida O(K) |
| Protocolo `eligible_courses(passed)` | Añade validación O(P); en contadores también diferencias entre progreso viejo/nuevo y O(sum d) de sus cambios | O(P) temporal; no se oculta este costo al conectar I2 |

RulesSnapshot deriva registros y ocurrencias de CurriculumRules ya validado.
No reconstruye otro grafo. Su creación incluye el snapshot ordenado del grafo:
O(V log V+E log E+A), común a los dos perfiles. Los registros compartidos
incluyen O(Cq) referencias de correquisitos, sin convertirlos en habilitados.
Cambiar versión requiere
reconstruir ambos perfiles; no se mantiene una caché de una versión anterior.

Costos del grafo canónico confirmados por I1: alta esperada O(1); baja
O(grado entrante+saliente); añadir prerrequisito O(V+E) por detectar ciclos;
quitarlo O(1) esperado y marca las reglas del destino desconocidas.
Topología determinista usa heap: O(E+V log V). BFS/DFS ordenan vecinos y no se
describen simplemente como O(V+E) sin sumar ese ordenamiento. Elegibilidad AND
original: O(P+V+E+K log K). CurriculumRules consulta O(P+V+A) esperado y construye
en O(A+Cq+E(V+E)+V log V+E log E), cota conservadora que incluye invariantes y
ordenamiento de snapshots; consultas y construcción son costos distintos.

La consulta integrada añade CourseIndex por elegible, reconstrucción del
NRCIndex para todas las ofertas (incluidos otros períodos), validación de pares
de reuniones de cada oferta y la comprobación final de cruces. Esos costos se
suman a elegibilidad y generación. Grafo/índices no prometen una transacción:
un código elegible sin registro produce KeyError. La versión y carrera de la
vista deben coincidir con la solicitud. Los costos de AVL/NRC los ratifica I2.

## Pruebas realmente ejecutadas en esta contribución

Primero se escribieron BDD y tests: el módulo faltante produjo ImportError.
Después pasaron tres tests nuevos y el runner estricto con 125 pruebas, sin
omisiones, Python 3.12.14/Windows. La secuencia nueva de 10.000 pasos comparó
barrido, contadores, reglas canónicas y un barrido de listas independiente:
1.209 aprobaciones, 1.295 retiros, 1.275 reemplazos y 1.242 reconstrucciones.
Incluyó 1.240 solicitudes al generador frente a su referencia, 1.132 no vacías.
Comprueba transición OR al retirar una sola alternativa, cambios de carrera,
errores atómicos, pertenencia compartida y bloqueo de desconocidos/correquisitos.

Es una contribución de perfiles y la frontera de scheduling, no una referencia
de todas las operaciones. No incluye branch and bound, importación real,
concurrencia o notas. La secuencia mixta I2 del mismo árbol y la cadena I3
mantienen sus propios alcances; no se suman contadores para fabricar una corrida
global. No se midieron tiempos nuevos. Gherkin es especificación legible, sin
ejecutar un runner BDD. Codex ayudó a implementar/revisar; Clang/Python y las
bibliotecas declaradas permitieron verificar los módulos correspondientes.

## Defensa individual

- Explicar por qué retirar una de dos alternativas aprobadas no deshabilita
  un grupo OR: el contador debe pasar de 2 a 1, no marcarlo incumplido.
- Explicar por qué un grupo vacío no demuestra ausencia de requisitos sin
  `known=True`, y por qué un correquisito sin reglas verificadas bloquea.
- Mostrar el costo de reconstrucción de una versión y la diferencia entre
  consulta incremental y protocolo que vuelve a recibir todas las aprobadas.
- Explicar rotaciones/altura del AVL I2, ceros en NRC y clave por período.
- Explicar el heap I3, desempate `(-score,nrcs)` y poda estricta del B&B ante
  empate; una referencia también puede compartir un error, como ocurrió con período.
- Reconocer qué tiempos pertenecen a AND, qué se probó con OR y qué falta en
  el ZIP conjunto. No atribuir validez académica al número de tests por sí solo.
