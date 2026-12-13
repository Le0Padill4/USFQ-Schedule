# Benchmark del generador: antes y después del bloque 3

Medido con `benchmarks/generador_b3.py` sobre la oferta 202620 del repositorio (`public/data/oferta.json`: estructura real y docentes seudonimizados), con la malla 1CMP e Inglés 1–3 aprobados, el 2026-12-13.
Equipo: Intel i7-10510U (laptop), Windows 11, Python 3.13.9. **Antes** = rama `evolucion/b2-mallas-multicarrera`
(git worktree); **después** = `evolucion/b3-generador`. 11 repeticiones por escenario tras un calentamiento;
p50 / p95 en milisegundos, en proceso (sin red ni base de datos). Los tiempos de un portátil varían por
temperatura y frecuencia: por eso se corrieron dos rondas alternando versiones.

```
git worktree add ../antes-b3 evolucion/b2-mallas-multicarrera
python benchmarks/generador_b3.py --raiz ../antes-b3 --etiqueta antes --repeticiones 11
python benchmarks/generador_b3.py --etiqueta después --repeticiones 11
```

## Escenarios comunes (mismos parámetros en ambas versiones)

| Escenario | Nodos (antes = después) | Antes, ronda 1 | Después, ronda 1 | Antes, ronda 2 | Después, ronda 2 |
|---|---|---|---|---|---|
| 5 obligatorias · sin preferencias | 4204 | 323,3 / 334,9 | 324,8 / 345,8 | 334,0 / 430,7 | 331,3 / 348,4 |
| 5 obligatorias · menos huecos | 4204 | 326,6 / 367,1 | 332,9 / 354,1 | 325,6 / 333,0 | 329,5 / 378,4 |
| 5 obligatorias · viernes bloqueado | 4204 | 331,0 / 360,1 | 325,7 / 335,9 | 321,9 / 333,9 | 325,5 / 479,8 |
| 6 opcionales · menos huecos · K=10 | 79581 | 5513,2 / 5653,1 | 5502,1 / 5666,8 | 5959,8 / 6653,7 | 5596,6 / 5709,8 |
| 5 obligatorias · docente preferido (obligatorio) | 1210 | 99,9 / 108,1 | 103,8 / 158,9 | 107,2 / 118,6 | 100,2 / 105,5 |
| 5 obligatorias · K=50 | 4204 | 340,9 / 347,4 | 351,8 / 372,8 | 374,2 / 398,2 | 356,0 / 369,2 |

En los seis escenarios, ambas versiones devuelven el mismo estado (`optimo`), la misma cantidad de horarios, el mismo mejor puntaje y los mismos nodos. Las diferencias de tiempo (±4 %) cambian de signo entre rondas, así que están dentro del ruido de medición: **no se observa una mejora ni una regresión de rendimiento**. El bloque 3 no buscaba acelerar el motor, sino personalizarlo sin hacerlo más lento.

## Escenarios nuevos (solo después)

Ronda única de 7 repeticiones.

| Escenario | Estado | Horarios | Mejor puntaje | Nodos | Sugerencias | ms p50 / p95 |
|---|---|---|---|---|---|---|
| Docente preferido (preferencia) | optimo | 5 | 50 | 1210 | 0 | 108,4 / 112,3 |
| Salida 17:30 (obligatoria) | optimo | 5 | 0 | 1926 | 0 | 155,0 / 164,5 |
| Salida 12:00 → infactible + sugerencias | optimo (infactibilidad verificada) | 0 | — | 1 | 2 | 387,8 / 392,3 |
| Entrada 09:00 (preferencia) | optimo | 5 | 0 | 796 | 0 | 101,0 / 103,3 |
| Diversidad K=5 (busca 20 y elige 5) | optimo | 5 | 0 | 4204 | 0 | 335,4 / 349,8 |
| 6 opcionales sin preferencias · tiempo máximo 500 ms | parcial (tiempo) | 10 | 50 | 277 | 0 | 385,9 / 397,5 |

Lectura:

- **Restricciones duras más fuertes, búsquedas más cortas.** La hora de salida o de entrada poda el espacio antes de buscar: 1926 y 796 nodos frente a 4204.
- **Las sugerencias tienen un costo acotado.** El escenario infactible cuesta unos 390 ms: la búsqueda original (que demuestra la infactibilidad) y hasta 12 relajaciones de una sola condición, cada una con 60 000 nodos y 1,2 s como máximo, y 4 s en total. En la respuesta, `sugerencias_completas: false` indica que no se alcanzó a probarlas todas.
- **El límite de tiempo se respeta.** Con `tiempo_maximo_ms=500`, la búsqueda exacta se corta al 70 % del tiempo y se repite con 3 opciones por materia. El resultado llega en unos 386 ms y se declara `parcial` con `motivo_parcial: "tiempo"`. Nunca se presenta como óptimo.
- La cancelación desde la interfaz (AbortController) no aparece en esta tabla: deja de esperar la respuesta, pero el servidor termina su búsqueda, que está acotada por `tiempo_maximo_ms`.

## Corrección (además del rendimiento)

- `tests/test_b3_generador_dominio.py`: en 240 problemas aleatorios pequeños con docentes preferidos y evitados, branch and bound, «todos + Top-K» y la enumeración de referencia (`reference_schedules`) dan exactamente los mismos horarios, puntajes y explicaciones. Además, la cota de B&B es admisible: ningún horario completo la supera.
- `tests/test_i3_differential.py` y `tests/test_i3_ranking.py` siguen pasando sin cambios.
