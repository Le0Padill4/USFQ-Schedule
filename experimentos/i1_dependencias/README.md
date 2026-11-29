# Experimento I1: dependencias transitivas

Solo un experimento de una operación del grafo, no los dos benchmarks del motor.
Los datos son sintéticos; no se extrajeron mallas ni oferta académica real.

Desde la raíz, con Python 3.14 y sin dependencias externas:

```text
python experimentos/i1_dependencias/benchmark.py
```

Genera `resultados/mediciones.csv` (48 filas), `medianas.csv` (16 filas),
`entorno.json` y `dependencias.svg`. El CSV contiene los tiempos reales en ns;
el gráfico usa milisegundos y coloca tamaños por duplicación. Ejecutarlo otra
vez reemplaza los resultados de esa corrida; conservarlos antes si se comparan
máquinas o versiones.

## Método

- Tamaños: 32, 64, 128 y 256 materias sintéticas inicialmente en cadena.
- Cada lote tiene 1.500 operaciones; semilla 20261125 + tamaño.
- Consultas repetidas: 2% de probabilidad de mutación, consultas a las últimas
  cuatro materias. Cambios frecuentes: 70% mutaciones y consultas uniformes.
- Las mutaciones alternan presencia de aristas consecutivas y sí cambian los
  antecedentes observables; no introducen ciclos.
- Candidatos: recorrido bajo demanda y el mismo recorrido con caché por materia.
  Cada mutación vacía toda la caché. Devuelven la misma tupla ordenada.
- Una ejecución previa sirve de calentamiento/referencia por escenario/tamaño.
  Se alterna el orden de los candidatos, tres repeticiones en esta misma máquina.
- `perf_counter_ns` mide construcción y lote. Se incluyen mantenimiento de
  adyacencias, detección de ciclos, invalidación y reconstrucción de caché.
- Las salidas se comparan exactamente fuera del intervalo cronometrado y se
  verifican invariantes después de cada ejecución. La prueba del workload
  comprueba expresamente que quitar/restaurar una arista cambia/restaura la salida.

## Corrida final del 25 nov 2026

Windows 11 AMD64, Python 3.14.0. Medianas del tiempo total en ms:

| Escenario | V | Recorrido | Caché |
| --- | ---: | ---: | ---: |
| Consultas repetidas | 32 | 2.209 | 0.380 |
| Consultas repetidas | 64 | 1.871 | 0.488 |
| Consultas repetidas | 128 | 6.724 | 0.993 |
| Consultas repetidas | 256 | 4.140 | 1.097 |
| Cambios frecuentes | 32 | 1.236 | 1.276 |
| Cambios frecuentes | 64 | 1.384 | 1.428 |
| Cambios frecuentes | 128 | 1.515 | 1.566 |
| Cambios frecuentes | 256 | 1.938 | 1.902 |

En esta corrida la caché ganó en las consultas repetidas. En cambios frecuentes
el recorrido tuvo menor mediana en tres tamaños, con diferencias pequeñas;
para V=256 ganó la caché por alrededor de 0.036 ms. No se atribuye significación
estadística a diferencias tan pequeñas. El costo no crece monótonamente porque
la traza y la longitud de componentes alcanzables cambian al cambiar V, además
del ruido y las constantes. No se presenta este gráfico como prueba de una ley
asintótica ni se busca una corrida que haga ganar siempre a un candidato.

## Límites y decisión

No hay medición de memoria, intervalos de confianza ni ensayo en otra máquina.
El tiempo incluye el arnés y retención de respuestas; no es latencia aislada de
una consulta. Se usa una familia de grafos (cadenas fragmentadas), no todo tipo
de malla ni los tres escenarios globales del motor. Las probabilidades no son
telemetría observada de estudiantes. Los tamaños pequeños son intencionales:
solo prueban el intercambio local entre caché, consultas y mutaciones.

Teóricamente, A no retiene una caché entre consultas. B puede retener O(V²)
códigos si se consultan muchos antecedentes sobre un DAG estable. No se afirma
que ese consumo se haya medido. La producción local conserva el recorrido
simple, sin caché: no hay carga real documentada que justifique agregar estado
compartido y su invalidación. El candidato con caché queda en el experimento.

## Corrección metodológica real

La primera corrida alternaba aristas redundantes sobre una cadena completa.
Aunque mutaba el grafo, no cambiaba los antecedentes transitivos: no permitía
detectar una caché obsoleta. Se añadió primero una prueba que falló; luego se
corrigió el workload para alternar aristas consecutivas y se volvió a medir.
`corrida_inicial_descartada/` conserva los cuatro archivos anteriores (CSV de
mediciones y medianas, metadatos y gráfico), versionados en este PR para
trazabilidad. Esa corrida es evidencia del error metodológico: queda excluida
de la tabla anterior, del análisis y de los resultados vigentes. Los archivos
válidos están únicamente en `resultados/`; no se mezclan ambas corridas.
La corrección queda documentada aquí y en la prueba del workload, ambas
incluidas en la contribución.
