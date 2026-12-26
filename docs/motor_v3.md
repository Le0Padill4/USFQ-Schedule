# Generador 3 y pruebas de sustitución

En **Generar**, marca como obligatorias las materias que deban figurar en todas las opciones. Una prioritaria
es opcional con peso 3 y las demás opcionales pesan 1. El motor sigue aplicando los límites de 12 a 16 créditos
de la aplicación, las exoneraciones y la vinculación inferida de componentes. Los cupos y la oferta son históricos.
Una sección sin cupo puede simularse expresamente. La inscripción y el cupo real se confirman con la universidad.

**Añadir bloque** reserva un intervalo semanal de trabajo, deporte, transporte u otra actividad. El motivo
queda en el formulario. La solicitud envía solo día, inicio y fin. Las clases que comienzan cuando termina el
bloque no lo solapan. Los bloques y los NRC excluidos solo se aplican a la búsqueda actual.

El primer resultado es el principal. **Comparar** presenta el principal junto con los dos respaldos de mayor
puntaje mostrados. La variante de diversidad mantiene el principal y puede preferir un respaldo más diferente.
**Sustituir** precarga las mismas materias como obligatorias y excluye el NRC seleccionado. Revisa el resto
del formulario y pulsa **Generar**. Esto nunca edita un horario guardado. Si se agotaron todas las opciones de un
componente, el generador no recomienda solo la teoría. También se rechazan dos NRC fijados que no formen parte
de una misma combinación. Una materia opcional puede omitirse aunque solo acepte uno de sus paralelos.

## Diferencial local

La búsqueda B&B conserva las cotas, heap, desempate por NRC, nodos, grafo, AVL y comprobación independiente.
La ocupación de cada opción se precalcula dentro de su búsqueda usando un bit por minuto de la semana.
Una intersección con la ocupación acumulada sustituye el recorrido de los pares de reuniones sin redondear
sus extremos. La referencia y el validador independiente siguen usando sus comparaciones por intervalos.

Mediciones locales con CPython 3.13.13, siete repeticiones, cinco materias con diez paralelos sintéticos
cada una, minimización de huecos y días, semilla 14 y K=5. Se contrasta el resultado completo en cada repetición
con la enumeración CSP. Para reproducir, ejecuta `python -m benchmarks.motor_v3` en esta revisión y
el mismo archivo sobre el código de `b16dbd1`. El tiempo cubre solo el motor, sin HTTP ni PostgreSQL.

| Franjas | Mediana anterior | Mediana nueva | Nodos por versión | Comparaciones por pares antes | Intersecciones acumuladas ahora |
|---:|---:|---:|---:|---:|---:|
| 10 | 34,946 ms | 25,866 ms | 5.573 | 50.472 | 19.800 |
| 110 | 124,371 ms | 96,098 ms | 17.607 | 138.700 | 41.160 |

- `python -m unittest tests.test_motor_v3 tests.test_u1_servicios tests.test_i3_bnb tests.test_i1_reglas_y_vinculos tests.test_b3_generador_servicio tests.test_b3_generador_dominio` pasó 72 pruebas. Incluye comparación con la referencia independiente, pesos de ambos signos, cotas y 18 combinaciones de exclusiones y franjas.
- `python tests/e2e/test_motor_v3.py /tmp/usfq-motor-v3`, `test_generador_b3.py` y `test_comparador.py`
  pasaron en Chromium con el adaptador sintético local. La prueba 3 inspecciona la petición de bloqueo, las
  vinculaciones tras sustituir, el comparador y la anchura móvil. Revisa también capturas de 390, 820 y 1440 px.
