# Secuencia integrada propuesta para el cierre

Se combina una copia aislada de #26, main tras #20, la cadena de #23 y el aporte
I1 #33. Los commits originales se conservan como padres de la propuesta de
integración. No se fusionaron en main los PR pendientes ni se sustituyó su revisión.
La copia de paquete incorpora además #25, #34 y las actualizaciones I3 hasta
42ca2f6, incluido su diferencial con NRC e importaciones obligatorias. El
conflicto documental se resuelve conservando exactamente el contrato bcfe478
reconciliado por I2; no se redacta otra interfaz incompatible.

`tests/test_i1_motor_cierre.py` importa obligatoriamente todas las piezas.
Una semilla (20261130), un estado continuo y 10.000 pasos mezclan altas/bajas y
consultas de materias y NRC, rango, cambios de reglas/progreso, dependencias
potenciales, elegibilidad, Top-K y generación/optimización. Los modelos de
índices y reglas usan listas, separados de hash/AVL/grafo. La referencia I3
existente genera y puntúa con listas y conjuntos de minutos; no se oculta esa
decisión ni se presenta como una segunda referencia totalmente nueva.

Cada solicitud compara tres generadores por dos selectores mediante las tres
vistas de elegibilidad (canónica, barrido y contadores) y los dos métodos de
mejores K. La entrada de ofertas de producción se lee del NRCIndex rápido,
en lugar de alimentarlo con los valores del oráculo. Se comprueban respuestas,
errores e invariantes y estado observable después de cada paso.

Primera corrida: detectó que el fixture de Top-K mezclaba resultados de
solicitudes con preferencias distintas: igual puntaje/NRC podía tener otra
explicación. Se corrigió el fixture para conservar un solo contexto de puntaje;
no se cambió el motor para imponer estabilidad entre contextos no equivalentes.

Después pasó la secuencia: 1.668 operaciones de solicitud, con 848 comparadas
hasta generación y 820 rechazos por registros elegibles ausentes. Incluyó
383 altas con NRC reutilizado en otro período, 577 cambios de reglas, 426 de
progreso, 562 consultas de dependencias, 376 de rango y 487 de Top-K.
Hubo 247 solicitudes fijadas, 257 con varias materias, 309 con resultados,
119 errores UNKNOWN_NRC y 83 INVALID_RANGE. Son pasos de esta misma secuencia;
no se suman los diferenciales independientes existentes.

El fixture tiene seis códigos de reglas, dos períodos y reuniones cortas.
Preserva desconocidos y correquisitos bloqueados; no acredita reglas reales,
concurrencia, todas las magnitudes ni completitud universal. Los datos son
sintéticos y el número de casos no reemplaza la revisión de los oráculos.
No se midieron tiempos de rendimiento.

```sh
python -m pip install -r requirements-i3-bench.txt
python scripts/run_unittest_ci.py
```

La combinación sigue siendo una propuesta en borrador para I2/I3: primero
resolver la cadena, revisar diferencias y ejecutar CI del head definitivo.
