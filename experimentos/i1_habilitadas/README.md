# Experimento I1: materias habilitadas por perfil

Comparación local sobre una instantánea sintética de prerrequisitos AND.
Ambos candidatos devuelven exactamente los códigos habilitados ordenados:
excluyen aprobadas y reglas desconocidas. No amplía el contrato del producto.

Desde la raíz, Python 3.14.0, sin paquetes externos:

```text
python -m unittest discover -s tests -p 'test_i1_eligibility_candidates.py' -v
python experimentos/i1_habilitadas/benchmark.py
```

El benchmark reemplaza los resultados de la corrida: conservarlos antes de
comparar máquinas. Genera 48 mediciones, 16 medianas, metadatos y un SVG en
`resultados/`. Los CSV conservan nanosegundos; la tabla y el gráfico usan ms.

## Operación y costos

La malla se copia con `CurriculumSnapshot.from_graph`: adyacencias inmutables,
desacopladas del grafo original. Cada perfil tiene sus propias aprobadas.
La instantánea es común a ambos candidatos y no se cronometra su creación;
sí se cronometra crear cada perfil, agregar/retirar aprobadas y materializar
respuestas. Cambiar la malla exige otra instantánea y reconstruir los perfiles;
este experimento no mide ni implementa sincronización con un grafo mutable.

V: materias; E: aristas; P: aprobadas; K: habilitadas; d: dependientes directos
de la materia actualizada. Costos esperados con tablas hash normales:

| Operación | Barrido | Contadores |
| --- | --- | --- |
| Crear/reemplazar perfil | O(P) | O(P + V + E) |
| Agregar/retirar aprobada | O(1) | O(1 + d) |
| Habilitadas ordenadas | O(V + E + K log K) | O(K log K) |
| Memoria persistente por perfil | O(P) | O(P + V + K) |

La instantánea compartida ocupa O(V + E). El barrido crea un conjunto temporal
de hasta O(V) y la salida; los contadores retienen índices por perfil. El
verificador recalcula los contadores y habilitadas, fuera de la medición.
No se midió memoria. Estas cotas no representan OR, correquisitos ni notas.

## Método

- DAG sintético de 64, 256, 1024 y 4096 materias; a partir del índice 4, dos
  prerrequisitos distintos por materia. Cada índice múltiplo de 13 tiene reglas
  desconocidas. Ningún dato representa una malla oficial.
- Semilla `20261127 + tamaño`; aprobadas iniciales: un tercio de las materias.
- `perfil_activo`: un perfil, 400 acciones, probabilidad de consulta del 80%;
  las demás acciones alternan aprobar/retirar según el estado actual.
- `perfiles_efimeros`: 32 perfiles independientes, dos cambios y una consulta
  por perfil. La inicialización importa cuando hay poco uso por perfil.
- Una pasada de calentamiento por candidato; tres repeticiones alternando su
  orden. `perf_counter_ns` mide inicialización y operaciones por separado.
- Todas las respuestas se contrastan con `CourseGraph` y se verifican
  invariantes fuera del tiempo medido. El arnés y la retención de respuestas
  sí forman parte del tramo de operaciones.
- Las medianas de inicialización, operaciones y total se calculan por separado;
  sumar las primeras dos medianas puede diferir de la mediana del total.

## Corrida del 27 nov 2026

Windows AMD64, Python 3.14.0. Medianas del lote completo en ms:

| Escenario | V | Barrido | Contadores |
| --- | ---: | ---: | ---: |
| Perfil activo | 64 | 1.215 | 0.185 |
| Perfil activo | 256 | 4.487 | 0.388 |
| Perfil activo | 1024 | 24.568 | 1.244 |
| Perfil activo | 4096 | 156.493 | 6.111 |
| Perfiles efímeros | 64 | 0.361 | 0.709 |
| Perfiles efímeros | 256 | 1.273 | 2.294 |
| Perfiles efímeros | 1024 | 4.526 | 8.661 |
| Perfiles efímeros | 4096 | 21.754 | 37.933 |

En esta corrida los contadores tuvieron menor mediana en los cuatro perfiles
activos y el barrido en los cuatro lotes de perfiles efímeros. La ventaja cambia
con la cantidad de consultas que amortiza la construcción del estado por perfil.
Son cargas diseñadas, no telemetría de estudiantes; tres repeticiones en una
máquina no establecen una garantía general ni intervalos de confianza.

## Corrección y decisión

Primero se escribieron los escenarios BDD y cinco pruebas; la primera ejecución
falló por ausencia del módulo. Luego las cinco pasaron: AND/desconocidas,
entradas inválidas atómicas, reemplazo/duplicados, instantánea inmutable y
10.000 operaciones de perfil con semilla fija, comprobando respuestas y estado
con el grafo canónico. Este último es un oráculo compartido del módulo, distinto
de la referencia independiente de listas que ya prueba el grafo.

La prueba de 10.000 acciones es de estos candidatos sobre una malla fija,
no del motor completo. No cubre cambios curriculares durante un perfil,
concurrencia, datos reales ni los tres escenarios globales de Estructuras.
La producción conserva `CourseGraph.eligible_courses`; ambos candidatos quedan
en `experimentos/` hasta acordar cargas y contratos con I2/I3. Para la entrega
global falta seleccionar operaciones comunes, integrar el diferencial del
motor y revisar estas mediciones junto con los resultados de I2/I3.
