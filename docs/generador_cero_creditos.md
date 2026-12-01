# Materias de 0 créditos en el generador

## Problema
El motor de horarios de Estructuras de Datos (`domain/scheduling`) exige `EligibleCourse.credits >= 1`, así que los niveles de inglés (`ESL 0001–0006`, 0 créditos en la malla) no podían entrar al generador. `domain/` no se modifica: conserva la entrega histórica.

## Solución en `services/academico.py`
El servicio pasa al motor créditos escalados:
- una materia de `c` créditos entra con `c·100`;
- una de 0 créditos entra con `1`.

Las restricciones se traducen así:

```
12 ≤ créditos reales ≤ 16   ⇔   12·100 ≤ créditos escalados ≤ 16·100 + n_cero
```

`n_cero` es el número de materias de 0 créditos pedidas, como máximo 8 (`MAX_PEDIDAS`), siempre menos que 100. La equivalencia es exacta:
- los créditos reales aportan múltiplos de 100;
- las materias de 0 créditos aportan entre 0 y `n_cero`, menos de 100;
- así, un total de 11 créditos reales nunca llega a 1200, y uno de 17 siempre supera `1600 + n_cero`.

Las cotas de poda del branch and bound (`credits + credit_suf < min_credits` y `credits + slot.credits > max_credits`) son lineales, así que siguen siendo correctas con el problema escalado. El puntaje no usa créditos. Los créditos que se muestran siempre se recalculan con los valores reales de la malla.

Con esto, las materias de 0 créditos:
- se pueden pedir como obligatorias u opcionales y se puede fijar su NRC;
- ocupan sus bloques y participan en cruces, días bloqueados y preferencias;
- deben cumplir sus prerrequisitos (Inglés 5 sigue bloqueado sin Inglés 4);
- no suman créditos (5 materias de 3 créditos más ESL 0004 suman 15).

## Pruebas (`tests/test_i1_cero_creditos.py`)

**Prueba diferencial contra una referencia de fuerza bruta independiente.** La referencia enumera todas las combinaciones sin usar `services` ni el motor y puntúa con la fórmula de `domain/scheduling/scoring.py`.
- **Casos:** 200 instancias sintéticas con semilla fija, cada una con 4 materias de 3 créditos y 2 de 0 créditos, teoría y ejercicios vinculados y paralelos llenos.
- **Comparación:** se corre con branch and bound y con backtracking + heap.
- **Resultado:** 31 instancias tienen horarios y 169 no. En todas el servicio coincide con la referencia: el mismo óptimo y los mismos puntajes; cada horario devuelto es una combinación válida de la referencia; y donde la referencia no encuentra horarios, el servicio tampoco.

**Otras comprobaciones:**
- las materias de 0 créditos no suman;
- solo materias de 0 créditos no alcanzan el mínimo;
- se respetan el NRC fijado y los días bloqueados;
- con la oferta real 202620, ESL 0004 entra al horario e Inglés 5 sigue bloqueado.
