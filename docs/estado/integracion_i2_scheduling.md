# Integración propuesta de Schedule

La rama combina temporalmente #16/#17 y los heads actuales de #18/#19. Es un
borrador sujeto a las revisiones, CI y dependencias de esos PR. No modifica los
archivos propios de I3; el defecto de aislamiento de periodo en su API directa
sigue pendiente. El adaptador I2 usa grafo y CourseIndex, crea y consulta un
NRCIndex por `(periodo, NRC)`, prepara únicamente ofertas del periodo solicitado,
aplica pertenencia explícita a 1CMP/1MAC y valida horarios conocidos y cruces
con I2. El generador invocado es el de I3. El grafo todavía solo representa AND;
OR y correquisitos no están resueltos.

En Python 3.13 `python3 scripts/run_unittest_ci.py` pasó 104 pruebas, sin
omisiones. Una prueba compara 10.000 solicitudes sintéticas de generación con
reglas de elegibilidad y filtrado independientes para el fixture y la referencia
lenta de I3; además consulta NRC repetidos en dos periodos y revisa el índice.
El fixture es pequeño, con prerequisitos AND y una materia solicitada por vez;
no demuestra la referencia lenta completa del motor ni una carga representativa.
Los resultados múltiples, conflictos, malla, horarios desconocidos, duplicados y
ceros iniciales tienen casos dirigidos adicionales. No se ejecutaron benchmarks.
