# Diferencial mixto I2: periodos, reglas y generación

Comando desde la raíz: `python3 scripts/run_unittest_ci.py`. La prueba
`test_i2_diferencial_periodos.py` utiliza la semilla fija 20261130 y mezcla
10.000 pasos sintéticos. Altas, bajas y consultas del índice NRC se contrastan
con una lista recorrida linealmente. Las solicitudes combinan reglas AND/OR,
pertenencia explícita, ofertas de dos periodos y la referencia de generación
de I3; no se usan datos institucionales reales.

En Python 3.13 en macOS, el runner estricto ejecutó 122 pruebas sin omisiones.
En la secuencia mixta hubo 943 altas, 898 bajas, 1.258 consultas exitosas,
1.570 duplicados rechazados, 586 bajas y 739 consultas de claves ausentes,
594 altas con el mismo NRC en otro periodo y 4.006 solicitudes de horarios,
3.772 con resultados. Se verificaron invariantes tras cada paso.

La prueba no sustituye una referencia lenta independiente de todas las
operaciones del motor: CourseIndex y el conjunto de reglas permanecen fijos, y
la referencia de generación de I3 usa conjuntos de minutos. No incorpora
branch and bound ni cubre todas las mutaciones del motor; para el alcance más
amplio sigue pendiente resolver la cadena de #20 a #23. Los escenarios Gherkin
son especificación y no se ejecutó un runner BDD.
