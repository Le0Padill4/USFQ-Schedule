# USFQ-Schedule: informe conjunto de Estructuras de Datos

**Borrador técnico para revisión del equipo; no es todavía la entrega final.**
Esta versión reúne evidencia I1, I2 e I3 y señala lo que no está integrado o
no está demostrado. No sustituye el cierre de PR ni la inspección del ZIP.

La copia de revisión de #35 reúne también la propuesta de contrato #25, las
correcciones documentales #34 y los cambios recientes de la cadena I3 hasta
42ca2f6. Los padres originales se conservan. Es una combinación para revisión,
no una afirmación de que todos esos PR estén ya aceptados o fusionados en main.
El detalle teórico de scheduling está en `docs/informe_i3.md`; el de I1 en
`docs/i1/CIERRE_ACADEMICO_20261130.md`, y las fuentes de I2 conservan sus README.

## Motor y alcance

El motor prepara propuestas de horario para Computación (`1CMP`) y Matemáticas
Aplicadas y Computación (`1MAC`) a partir de reglas curriculares, progreso,
ofertas por período, restricciones y preferencias. Las pruebas usan datos
sintéticos; no se infiere pertenencia curricular por prefijo ni se crean
reglas institucionales. La pertenencia es explícita y puede ser compartida.

I1 representa requisitos como AND de grupos OR. Reglas desconocidas bloquean
la elegibilidad. Los correquisitos se conservan, pero se bloquean hasta contar
con un contrato y fuente verificables. I2 mantiene un AVL de materias y un
índice de NRC por `(periodo, NRC)`, con cadenas exactas y ceros iniciales.
I3 genera y ordena horarios; las reuniones usan intervalos semiabiertos y un
horario desconocido no se interpreta como libre.

## Contribuciones

- I1: grafo, reglas curriculares, pruebas y experimentos de dependencias y
  elegibilidad. Fuentes: `docs/i1/` y `experimentos/i1_*/`.
- I2: AVL e índices de materia y NRC, adaptación a elegibilidad y generación,
  pruebas y experimentos de rangos y bajas. Fuentes: `docs/estado/`,
  `domain/course_index/`, `domain/integration/` y `experimentos/i2_*/`.
- I3: modelos de scheduling, generación, selección, optimización y mediciones.
  El informe y resultados de I3 se encuentran en la cadena de PR #20–#24;
  su integración en el árbol final sigue pendiente de revisión.

## Escenarios globales propuestos

Los porcentajes son hipótesis de diseño, no mediciones de estudiantes.

| Escenario | Mezcla | Tamaño y distribución |
| --- | --- | --- |
| Planificación normal | 70 % mejores K, 20 % elegibles y consultas de materias, 10 % altas/bajas de ofertas | 10³–10⁴ combinaciones por solicitud, pocos cruces |
| Semana de inscripción | 85 % mejores K con K=10, 15 % cambios de ofertas | 10⁵–10⁶ combinaciones, preferencias fuertes y muchos cruces |
| Exploración amplia | 60 % solicitudes con K grande o sin preferencias, 40 % consultas simples | 10⁵–10⁶ combinaciones y preferencias débiles |

## Operaciones candidatas para evaluación

La lista siguiente aún requiere validación de equivalencia en el motor final y
aprobación del equipo. Una medición de un componente no demuestra por sí sola
que toda la operación exista o que su costo compartido haya sido medido.

| Operación | Candidatos y condiciones | Estado |
| --- | --- | --- |
| Dependencias transitivas | Recorrido bajo demanda / caché invalidada al cambiar el grafo. Caché favorece consultas repetidas; recorrido evita retención e invalidación cuando cambian datos. | Experimento I1 integrado; no prueba todo el motor. |
| Elegibilidad | Barrido / contadores por perfil. Barrido favorece perfiles efímeros; contadores amortizan su construcción en perfiles activos. | Aporte I1: candidatos AND/OR equivalentes con pertenencia y bloqueo conservador; 10.000 pasos comprobados. Los tiempos conservados pertenecen al código AND anterior, no al módulo nuevo. |
| Consulta de rango de materias | AVL / lista ordenada con búsqueda binaria. Lista favoreció lecturas en las cargas medidas; AVL favoreció el lote grande con muchas inserciones. | Expuesta en CourseIndex y comparada con listas en la secuencia de cierre. I2 ratifica costos y escenarios del experimento. |
| Baja de una materia en el índice | AVL / lista ordenada. En la corrida I2 AVL favoreció bajas al inicio para N=50.000; lista favoreció bajas al final. | Borra el registro del índice; no borra automáticamente reglas/ofertas. Una consulta posterior con código elegible ausente falla explícitamente. No se promete transacción global. |
| Top-K de resultados puntuados | Heap acotado / ordenar y cortar. Heap favorece K pequeño; ordenar puede favorecer K grande o datos ya ordenados. | Código, resultados y límites I3 presentes en la copia de revisión; aceptación de la cadena pendiente. |
| Mejores K horarios | Generar y seleccionar / branch and bound. La poda favorece cotas efectivas; generar y seleccionar evita el costo de cotas débiles. | Ambos métodos se comparan en la secuencia integrada de cierre; aceptación colectiva pendiente. |

La generación exhaustiva no se cuenta como comparación válida por sí sola:
en las mediciones I3 conservadas no ganó un escenario. No se usa esa respuesta
obvia para completar artificialmente la lista.

## Estructuras e invariantes

I1 propone validar sus dos operaciones con el análisis y los contratos de
[`CIERRE_ACADEMICO_20261130.md`](i1/CIERRE_ACADEMICO_20261130.md). El anexo detalla
construcción frente a consulta, invalidación de caché, resincronización del
progreso y costos compartidos, además de comandos y preparación de defensa.
Esta incorporación se somete a revisión externa; no sustituye la ratificación
de las operaciones de I2/I3 ni declara terminado el paquete.

El diseño usa el grafo curricular I1, AVL propio I2 y secuencias y tablas de
dispersión del lenguaje: tres familias; grafo y AVL son implementaciones del
equipo. El grafo valida aristas y ausencia de ciclos; la unión de alternativas
OR se valida de forma conservadora. El AVL verifica orden, altura, balance y
tamaño. El NRCIndex impone unicidad de la pareja exacta `(periodo, NRC)`.
El generador valida restricciones duras antes de ordenar por puntaje.

No se supone sincronización transaccional entre índices y grafo: una materia
elegible sin registro en CourseIndex produce un error explícito. La preparación
de scheduling reconstruye el NRCIndex desde la instantánea de ofertas en cada
solicitud; su tiempo y memoria se suman al costo de la operación integrada.
Cachear dependencias o contadores exige contabilizar invalidación y reconstrucción
cuando cambian reglas o progreso.

## Pruebas y resultados disponibles

En la propuesta I2 #26, `python3 scripts/run_unittest_ci.py` ejecutó 122
pruebas locales sin omisiones. Una secuencia integrada de 10.000 pasos mezcla
altas, bajas y consultas de materias y NRC, cambios AND/OR y solicitudes de
horarios frente a listas y la referencia de generación de I3. Incluyó 445 altas
con NRC repetido en otro período, 509 cambios de reglas, 1.765 errores por
registros elegibles ausentes y 1.284 solicitudes comparadas, 1.048 no vacías.
La semilla y los límites figuran en `docs/estado/diferencial_mixto_i2.md`.

Esta prueba no cubre todos los tipos de reglas ni branch and bound y la
referencia de generación usa conjuntos de minutos. La prueba #23 de I3
también requiere cerrar la cobertura NRC/OR y ejecutarse sin omisiones con
todas sus dependencias. No se suman pruebas aisladas para presentarlas como
un solo diferencial completo.

La ampliación propia de #35 agrega una sola secuencia de 10.000 pasos con todos
los métodos de scheduling, NRC/períodos, AND/OR, progreso, dependencias y rango.
Sus contadores y límites están en `docs/i1/DIFERENCIAL_CIERRE.md`; no se suman
a los de la corrida I2 anterior. La referencia de generación I3 mantiene sus
listas y conjuntos de minutos y el catálogo sigue siendo pequeño y sintético.

I1 conserva CSV y SVG de dependencias y habilitadas, cada uno con dos cargas,
cuatro tamaños y tres repeticiones; los datos descartados de una corrida inicial
están identificados y no se mezclan con los resultados vigentes. I2 conserva
CSV y SVG de rangos y bajas: rangos usa dos cargas y cuatro tamaños, mientras
bajas usa dos cargas, cuatro tamaños y cinco repeticiones. Son experimentos de
componentes y no incluyen todos los costos de sincronización del motor.

I3 documenta CSV y gráficos de Top-K y mejores K con dos candidatos, varias
cargas, cuatro tamaños y tres repeticiones en una máquina Windows. Su análisis
está en la rama de #22; no se presenta como integrado hasta cerrar esa cadena.

## Reproducción y cierre pendiente

```sh
python3 scripts/run_unittest_ci.py
python3 -m unittest discover -s tests -p test_i2_diferencial_periodos.py -v
```

Para repetir experimentos se deben consultar sus README: algunos reemplazan
los resultados existentes, que primero deben preservarse. Falta consolidar el
código y las mediciones de I3, cerrar contratos y revisión independiente,
validar las seis comparaciones y costos, ampliar la referencia lenta y
comprobar el ZIP con un manifiesto revisado desde un directorio limpio.
