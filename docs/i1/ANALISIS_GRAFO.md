# Grafo propio: decisiones, invariantes y complejidad

## Representación

`CourseGraph` usa dos listas de adyacencia, implementadas como mapas de conjuntos:
dependientes y prerrequisitos, más grados de entrada y conjunto de reglas completas.
La lógica del grafo, ciclos, recorridos y topología es propia; no usa NetworkX.
Hash maps/sets, cola `deque` y heap son estructuras de la biblioteca estándar.
La estructura propia de I1 es el grafo; el AVL propio de I2 requiere integración
y revisión para cumplir juntos el requisito de dos estructuras propias.

La arista `A -> B` dice que A es prerrequisito de B. En este contrato las aristas
son conjunción: todos los prerrequisitos directos deben estar aprobados. Para
recorrer antecedentes se utiliza `dependencies`, no BFS de dependientes.
El grafo trabaja por códigos; la capa de aplicación debe construir el grafo de
la versión curricular/carrera correspondiente. El grafo no infiere pertenencia.

## Invariantes comprobados

1. Los tres índices contienen exactamente los mismos nodos.
2. Toda arista aparece en ambos sentidos de indexación.
3. Cada grado de entrada coincide con la cantidad de prerrequisitos distintos.
4. No existen autorreferencias, aristas duplicadas ni ciclos dirigidos.
5. Las reglas conocidas solo referencian nodos existentes.

Antes de insertar una arista se busca si el destino ya alcanza al origen.
Si se encuentra ciclo, se rechaza sin alterar el estado. Las consultas devuelven
tuplas separadas del estado interno. El orden lexicográfico es reproducible.
La completitud es un dato explícito del llamador, no una deducción topológica.
Eliminar requisitos invalida la completitud de la materia afectada hasta que
el adaptador confirme de nuevo la regla completa.

## Costos del diseño actual

V: materias; E: aristas; P: códigos aprobados; K: tamaño del resultado;
Vr/Er: vértices/aristas alcanzables; dv: grado de salida de un nodo visitado.
Los accesos hash son esperados; las cotas no asumen hash adversarial.

| Operación | Tiempo | Espacio auxiliar, sin contar salida cuando se indica |
| --- | --- | --- |
| Alta de materia | O(1) esperado | O(1) |
| Alta de arista con prueba de ciclo | O(Vr + Er) | O(Vr + Er), pila iterativa puede contener repetidos |
| Baja de materia | O(grado de entrada + salida) esperado | O(1) |
| Baja de arista / confirmar completitud | O(1) esperado | O(1) |
| BFS/DFS determinista | O(Vr + Er + suma dv log dv) | BFS O(Vr); DFS hasta O(Vr + Er) |
| Dependencias/dependientes transitivos ordenados | O(Vr + Er + K log K) | O(Vr + Er) |
| Dependencias directas ordenadas | O(K log K) | O(K) incluyendo salida |
| Topología de Kahn con heap lexicográfico | O(E + V log V) | O(V) |
| Habilitadas | O(P + V + E + K log K) | O(P + V + K) |
| Snapshot ordenado | O(V log V + E log E) | O(V + E) |
| Verificar invariantes y DAG | O(E + V log V) | O(V) |

El estado persistente del grafo cuesta O(V + E). Mantener índices inversos,
grados y completitud forma parte del costo de cada mutación. Ordenar vecinos
garantiza determinismo y agrega costo: no se declara BFS/DFS O(V+E) sin ese término.
Los asserts del verificador son de diagnóstico; la validación pública y la
prevención de ciclos usan excepciones explícitas, no dependen de los asserts.

## Dos operaciones candidatas para acordar con el equipo

| Operación idéntica para ambos candidatos | Candidato A | Candidato B | Escenarios favorables y costo compartido |
| --- | --- | --- | --- |
| Dependencias transitivas ordenadas de una materia | Recorrido bajo demanda | Caché de resultados, invalidada al cambiar el grafo | A evita estado retenido y mantenimiento de caché; B reutiliza consultas repetidas. Invalidación y reconstrucción se cuentan. Hay experimento de ambos. |
| Habilitadas dado el conjunto de aprobadas | Barrido de prerrequisitos | Contadores de prerrequisitos pendientes por perfil | Implementados y medidos en una instantánea fija: A ganó con perfiles efímeros y B con consultas repetidas por perfil. Se incluyen construcción y altas/bajas de aprobadas. Cambiar la malla requiere reconstruir; ese cambio y la memoria no se midieron. |

El [experimento de habilitadas](../../experimentos/i1_habilitadas/README.md)
contiene cuatro tamaños, dos cargas, tres repeticiones, CSV y gráfico reales
del 27 nov. Cinco pruebas incluyen 10.000 operaciones de perfil comparadas
con `CourseGraph`, manteniendo reglas desconocidas bloqueadas. Ambos candidatos
siguen en el experimento; no cambian la interfaz pública del grafo.

Los contadores simples no resuelven OR ni correquisitos. Cualquier ampliación
debe definir primero su semántica y actualizar ambas alternativas de manera
equivalente. BFS y DFS son capacidades del módulo, no dos operaciones académicas
que automáticamente cuenten por separado. La lista de 6–8 operaciones y los
tres escenarios globales aún necesita el acuerdo de los tres integrantes.

## Pruebas y lo que no demuestran

Hay casos de vacío, desconocidos, duplicados, ciclos, AND, información desconocida,
bajas, componentes desconectados, topología reproducible y cadenas de 1.500 nodos.
La referencia independiente almacena listas y compara cada respuesta/error y el
snapshot de 10.000 operaciones con semilla 20261125; verifica invariantes tras
cada paso. El universo aleatorio usa 24 códigos y también entradas inválidas.

No demuestra todas las topologías, concurrencia, validez de mallas reales,
reglas de graduación, OR/correquisitos, notas mínimas ni el motor completo. La
prueba larga detecta dependencia accidental del límite de recursión, no garantiza
rendimiento para cualquier tamaño. No se midió memoria del grafo.
