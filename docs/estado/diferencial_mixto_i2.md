# Diferencial mixto I2: periodos, reglas y generación

Comando desde la raíz: `python3 scripts/run_unittest_ci.py`. La prueba
`test_i2_diferencial_periodos.py` utiliza la semilla fija 20261130 y mezcla
10.000 pasos sintéticos. Altas, bajas y consultas de los índices NRC y de
materias se contrastan con listas recorridas linealmente. La secuencia también
reconstruye reglas AND/OR y consulta horarios con pertenencia explícita, ofertas
de dos periodos y la referencia de generación de I3; no usa datos reales.

En Python 3.13 en macOS, la secuencia mixta tuvo 752 altas y 700 bajas NRC,
694 consultas exitosas, 1.260 duplicados rechazados, 445 altas con el mismo NRC
en otro periodo, 344 altas y 346 bajas de materias, 509 cambios de reglas,
1.765 solicitudes rechazadas por registros elegibles ausentes y 1.284 solicitudes
de horarios comparadas, 1.048 con resultados. Se verificaron invariantes tras
cada paso; la salida de la prueba conserva también los demás contadores.

La prueba no sustituye una referencia lenta independiente de todas las
operaciones del motor: la referencia de generación de I3 usa conjuntos de
minutos y el catálogo de códigos y los tipos de regla son acotados. No incorpora
branch and bound ni cubre todas las mutaciones del motor; para el alcance más
amplio sigue pendiente resolver la cadena de #20 a #23. Los escenarios Gherkin
son especificación y no se ejecutó un runner BDD.
