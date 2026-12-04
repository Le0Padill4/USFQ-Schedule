# Análisis de rendimiento del generador

Las mediciones están en `docs/benchmarks_generador.md`. Se generan con `python benchmarks/generador_bnb.py` sobre la oferta 202620 real, con vínculos «Agrupado con».

- Los tiempos se midieron **con `tracemalloc` activo**, que añade sobrecarga; sirven para comparar casos entre sí.
- La columna «Horarios evaluados» cuenta las llamadas a `score_schedule`. Para eso envuelve la función sin cambiar su resultado.
- En el caso «parcial», esa columna suma el intento completo y el reducido.
- El motor (`domain/scheduling`) **no se modificó**.

## Qué muestran los datos

1. **Corrección.** B&B y la referencia CSP + heap Top-K del dominio devuelven los mismos puntajes en los 4 casos con preferencias. La prueba diferencial de `tests/test_i1_cero_creditos.py` compara además contra una fuerza bruta independiente.
2. **Memoria.** B&B guarda solo el heap de K elementos: 0,2–0,8 MiB de pico. CSP + heap materializa todos los horarios: unos 3,4 MiB con 3 689 horarios.
3. **K casi no influye:** de K=1 a K=50 el número de nodos no cambia (4 204), porque la poda no se activa.
4. **Las preferencias deciden si hay poda:**
   - «Menos días» poda bien: con 5 obligatorias, 680 nodos frente a 4 204. La cota usa `len(días)` y nunca puede bajar.
   - «Menos huecos» y «viernes libre» no podan nada (0 podas). La cota optimista de huecos es `max(0, w·7·1440) = 0`, así que nunca supera al umbral. La de día libre vale 1 mientras ese día no esté ocupado, que es exactamente lo que se quiere maximizar.
   - Sin preferencias, todos los horarios empatan. La regla del dominio «con empate no se poda» (`b < th`, estricto) existe para que el desempate por NRC sea determinista, pero obliga a recorrer todo.
5. **Las opcionales hacen crecer la búsqueda de forma exponencial cuando no hay poda:**

   | Opcionales (sin preferencias) | Nodos | Tiempo |
   |---|---|---|
   | 4 | 726 | — |
   | 5 | 4 205 | — |
   | 6 | 46 602 | 5,6 s |
   | 7 | 260 888 | 28 s |
   | 8 | corta en el presupuesto y devuelve un resultado **parcial** | — |

   Con «menos días», 8 opcionales terminan en 42 718 nodos, con resultado óptimo.
6. **Orden de las materias:** pedirlas en otro orden no cambia nada (4 204 nodos en los tres órdenes). `build_problem` ya ordena las materias: obligatorias primero, luego por menos opciones (heurística MRV) y luego por código.

## Técnicas investigadas (propuestas, sin implementar)

| Técnica | Situación actual | Qué ganaría | Cómo comprobar que no rompe la corrección |
|---|---|---|---|
| Ordenamiento de materias (MRV) | Ya existe en `build_problem`. | Nada adicional en estos casos. | — |
| Precálculo de incompatibilidades | `offerings_conflict` se recalcula: 22 022 chequeos para 4 204 nodos con 5 materias. | Una matriz de cruces por par de opciones (≈ 44² entradas aquí) convierte cada chequeo en una consulta O(1). | El mismo Top-K que la referencia en la prueba diferencial. |
| Forward checking | No existe: una materia se queda sin opciones compatibles recién cuando se llega a ella. | Con la matriz anterior, filtrar los dominios de las materias pendientes al elegir una opción y retroceder si alguno queda vacío. Las obligatorias detectan el fracaso antes. | Igual; además, comparar nodos visitados. |
| Cota de huecos más ajustada | Cota optimista = 0. | Por cada día ya ocupado, los huecos entre bloques ya fijados no pueden desaparecer si las materias pendientes no caben en ellos. Una cota exacta exige razonar sobre las opciones pendientes; una cota simple y válida es «huecos entre bloques fijados que ninguna opción pendiente puede llenar». | Comprobar sobre instancias aleatorias que `cota ≥ puntaje` de todo horario completo, como hace `score_upper_bound` en las pruebas del dominio. |
| Cota de día libre | 1 mientras el día esté libre. | Ya es ajustada: el día solo deja de estar libre cuando se ocupa. | — |
| Poda con empate | Estricta (`b < th`), para desempatar por NRC de forma determinista. | Podar con `b <= th` cuando el heap ya tiene K horarios con un puntaje mayor que b. No cambia el Top-K si el desempate se incorpora a la cota. | Requiere cambiar el dominio, que es entrega histórica, así que queda como propuesta para su autor. |

Ninguna se implementó en `domain/`, porque es la entrega histórica de Estructuras de Datos. Para usarlas sin tocar `domain/`, el servicio podría filtrar las opciones antes de llamar al motor, por ejemplo descartar las que se cruzan con un NRC fijado. Eso sería forward checking de un solo nivel, y su efecto debería medirse con este mismo benchmark.

## Distinción óptimo / parcial

- Cuando la búsqueda supera 400 000 nodos, el servicio la repite con 3 opciones por materia y marca el resultado como `parcial`: horarios válidos, sin garantía de ser los mejores.
- En cualquier otro caso, el resultado es `optimo`, verificado contra la referencia en las pruebas.
