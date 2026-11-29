# Aporte experimental I1 para el informe

Operaciones propuestas bajo responsabilidad de I1:

1. Dependencias transitivas ordenadas: recorrido bajo demanda frente a cache
   invalidada al cambiar el grafo. Conservar resultados acelera consultas
   repetidas; recorrer evita memoria retenida y reconstruccion cuando hay cambios.
2. Habilitadas AND dado un perfil: barrido frente a contadores incrementales.
   Perfiles efimeros favorecen barrido y perfiles activos consultados muchas
   veces favorecen contadores. Se cuenta construir y modificar cada perfil.

Se publican las mediciones existentes de los dias 25 y 27 nov, no una nueva
corrida de tiempos. Cada experimento tiene dos escenarios, cuatro tamanos,
tres repeticiones, 48 filas crudas, 16 medianas, metadatos y SVG. Las pruebas
de reproducibilidad/semantica se ejecutaron nuevamente: runner estricto con
32 pruebas correctas, sin omisiones. Los comandos de cada README repiten su
experimento y pueden producir tiempos diferentes en otro entorno.

Los CSV no miden memoria total ni OR/correquisitos. El experimento de contadores
usa una malla AND fija; cambiar la malla exige reconstruir el estado del perfil.
No se trasladan sus mediciones a las reglas OR de #27. Analisis de complejidad,
invariantes y costos compartidos en ANALISIS_GRAFO.md.

Estos resultados se aportan a la lista final de 6–8 operaciones y a los tres
escenarios del equipo (Issue #4); no constituyen aprobacion de dicha lista ni
una medicion del motor completo. Los diferenciales individuales del grafo y
contadores tampoco sustituyen el diferencial integrado de I3.
