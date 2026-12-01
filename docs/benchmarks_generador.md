# Benchmarks del generador

Generado por `benchmarks/generador_bnb.py` con la oferta 202620 (3 repeticiones, mediana).
Python 3.13.18. Tiempos del entorno de desarrollo; sirven para comparar casos entre sí, no como cifra absoluta.

## B&B frente a la referencia CSP + heap Top-K

| Caso | Estado | Nodos | Podas | Horarios evaluados | Chequeos de cruce | ms (mediana) | MiB pico | Mejores puntajes |
|---|---|---|---|---|---|---|---|---|
| B&B · 5 obligatorias · sin preferencias | optimo | 4204 | 0 | 3689 | 22022 | 536 | 0.3 | [0, 0, 0] |
| CSP+heap · 5 obligatorias · sin preferencias | optimo | 4204 | 0 | 3689 | 22022 | 516 | 3.4 | [0, 0, 0] |
| B&B · 5 obligatorias · menos días | optimo | 680 | 7 | 589 | 3737 | 91 | 0.2 | [-30, -30, -30] |
| CSP+heap · 5 obligatorias · menos días | optimo | 4204 | 0 | 3689 | 22022 | 491 | 3.5 | [-30, -30, -30] |
| B&B · 5 obligatorias · menos huecos | optimo | 4204 | 0 | 3689 | 22022 | 522 | 0.2 | [-80, -80, -80] |
| CSP+heap · 5 obligatorias · menos huecos | optimo | 4204 | 0 | 3689 | 22022 | 509 | 3.4 | [-80, -80, -80] |
| B&B · 5 obligatorias · viernes libre | optimo | 4204 | 0 | 3689 | 22022 | 517 | 0.2 | [100, 100, 100] |
| CSP+heap · 5 obligatorias · viernes libre | optimo | 4204 | 0 | 3689 | 22022 | 476 | 3.2 | [100, 100, 100] |

Puntajes de B&B y de la referencia: iguales en todos los casos.

## Influencia de K (5 obligatorias, menos huecos)

| Caso | Estado | Nodos | Podas | Horarios evaluados | Chequeos de cruce | ms (mediana) | MiB pico | Mejores puntajes |
|---|---|---|---|---|---|---|---|---|
| K=1 · menos huecos | optimo | 4204 | 0 | 3689 | 22022 | 526 | 0.1 | [-80] |
| K=5 · menos huecos | optimo | 4204 | 0 | 3689 | 22022 | 513 | 0.2 | [-80, -80, -80] |
| K=10 · menos huecos | optimo | 4204 | 0 | 3689 | 22022 | 501 | 0.2 | [-80, -80, -80] |
| K=20 · menos huecos | optimo | 4204 | 0 | 3689 | 22022 | 529 | 0.3 | [-80, -80, -80] |
| K=50 · menos huecos | optimo | 4204 | 0 | 3689 | 22022 | 602 | 0.8 | [-80, -80, -80] |

## Influencia del número de opcionales (K=10)

| Caso | Estado | Nodos | Podas | Horarios evaluados | Chequeos de cruce | ms (mediana) | MiB pico | Mejores puntajes |
|---|---|---|---|---|---|---|---|---|
| 4 opcionales · sin preferencias | optimo | 726 | 76 | 648 | 2579 | 77 | 0.2 | [40, 40, 40] |
| 4 opcionales · menos días | optimo | 39 | 5 | 28 | 206 | 16 | 0.2 | [20, 20, 20] |
| 5 opcionales · sin preferencias | optimo | 4205 | 514 | 3690 | 22022 | 493 | 0.2 | [50, 50, 50] |
| 5 opcionales · menos días | optimo | 277 | 40 | 223 | 1411 | 44 | 0.2 | [20, 20, 20] |
| 6 opcionales · sin preferencias | optimo | 46602 | 5345 | 38705 | 236324 | 5597 | 0.2 | [50, 50, 50] |
| 6 opcionales · menos días | optimo | 715 | 263 | 437 | 8509 | 177 | 0.2 | [30, 30, 30] |
| 7 opcionales · sin preferencias | optimo | 260888 | 23754 | 201266 | 1187732 | 28373 | 0.2 | [50, 50, 50] |
| 7 opcionales · menos días | optimo | 3393 | 2908 | 440 | 30414 | 242 | 0.2 | [30, 30, 30] |
| 8 opcionales · sin preferencias | parcial | 3931 | 1067 | 267532 | 14943 | 37461 | 0.3 | [50, 50, 50] |
| 8 opcionales · menos días | optimo | 42718 | 37512 | 2344 | 282988 | 2778 | 0.2 | [30, 30, 30] |

## Orden de las materias (5 obligatorias, menos huecos, K=5)

| Caso | Estado | Nodos | Podas | Horarios evaluados | Chequeos de cruce | ms (mediana) | MiB pico | Mejores puntajes |
|---|---|---|---|---|---|---|---|---|
| orden pedido ['ESP 1001', 'CMP 1001', 'MAT 1201', 'ECN 1001', 'MAT 1401'] | optimo | 4204 | 0 | 3689 | 22022 | 405 | 0.2 | [-80, -80, -80] |
| menos opciones primero ['ESP 1001', 'CMP 1001', 'MAT 1201', 'ECN 1001', 'MAT 1401'] | optimo | 4204 | 0 | 3689 | 22022 | 468 | 0.2 | [-80, -80, -80] |
| más opciones primero ['MAT 1401', 'ECN 1001', 'MAT 1201', 'CMP 1001', 'ESP 1001'] | optimo | 4204 | 0 | 3689 | 22022 | 490 | 0.2 | [-80, -80, -80] |

