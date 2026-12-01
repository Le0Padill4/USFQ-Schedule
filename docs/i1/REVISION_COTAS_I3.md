# Propuesta coordinada de precisión del informe I3

Seguimiento de la revisión I1 de #24, sobre da9b8d8. Solo documentación:
no cambia el código de CSP, branch and bound, puntaje o selección de I3.

Se distinguen reuniones por oferta, franjas preferidas, nodos visitados y
combinaciones (incluida la opción de omitir una materia). Se elimina Θ para
el filtro exhaustivo, que corta comparaciones ante un cruce. Se incluyen
ordenamiento de NRC/salidas, comparación lexicográfica y puntaje con franjas.

La memoria de B&B incluye los NRC de cada resultado creado: O(k*C), no O(k)
referencias a una entrada preexistente como en Top-K. La memoria de CSP suma
los dominios filtrados retenidos por los marcos antecesores: O(C²*o) como cota
conservadora. Las cotas no pretenden ser ajustadas ni sustituyen mediciones.

El README requiere el runner estricto para la entrega ya integrada y deja
de presentar una prueba omitida como validación suficiente. La rama parcial
de #24 aún necesita las dependencias; no se acredita como paquete final.

Se contrastaron las fórmulas con los bucles y estructuras de generation.py,
optimize.py, scoring.py y topk.py, y se comprobó diff --check. No se ejecutaron
benchmarks nuevos ni se inventaron pruebas funcionales por modificar prosa.
La propuesta se entrega mediante PR contra docs/i3-informe para revisión I3/I2.
