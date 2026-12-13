# Benchmarks del catálogo multicarrera (bloque 2)

Medido el 2026-12-13 en una laptop de desarrollo (Intel Core i7-10510U, 15,8 GB, Windows 11,
Python 3.13.9), en proceso, sin red ni PostgreSQL, con `benchmarks/catalogo_multicarrera.py`.
Son tiempos de una sola máquina: sirven para comparar versiones entre sí, no como cifras de producción
(Vercel usa otra CPU, y en frío se suman la importación de módulos y la consulta a Supabase).

Tiempo y memoria se miden en pasadas separadas (tracemalloc multiplica los tiempos). p50/p95 sobre
`n` repeticiones; «primer uso» = construir la malla de una carrera en un catálogo recién cargado.

```bash
git worktree add ../antes evolucion/b1-infra-seguridad          # código anterior al bloque 2
python benchmarks/catalogo_multicarrera.py --raiz ../antes --etiqueta "antes"
git show evolucion/b1-infra-seguridad:public/data/mallas.json > /tmp/mallas_v1.json
python benchmarks/catalogo_multicarrera.py --mallas /tmp/mallas_v1.json --etiqueta "después, mallas v1"
python benchmarks/catalogo_multicarrera.py --etiqueta "después, 66 carreras"
```

## Resultados

### antes: código b1 + mallas v1 (2 carreras): 2 carreras, 107 entradas de malla

| Medición | p50 (ms) | p95 (ms) | Otro |
|---|---|---|---|
| carga en frío (oferta + mallas) | 39.762 | 41.693 | n=20 |
| carreras() | 0.012 | 0.012 | n=200 |
| malla(1CMP) primer uso | 0.084 | 0.102 | n=5 |
| malla(1CMP) en caliente | 0.056 | 0.097 | n=200 |
| elegibilidad(1CMP) | 1.1 | 1.428 | n=200 |
| construir todas las mallas tras la carga | 0.071 | 0.08 | n=5 |
| memoria (MB, tracemalloc) |  |  | pico_carga=1.91, tras_carga=1.07, con_1CMP=1.07, con_todas=1.07 |

### después: código b2 + mallas v1 (2 carreras): 2 carreras, 107 entradas de malla

| Medición | p50 (ms) | p95 (ms) | Otro |
|---|---|---|---|
| carga en frío (oferta + mallas) | 32.903 | 37.06 | n=20 |
| carreras() | 0.003 | 0.003 | n=200 |
| malla(1CMP) primer uso | 3.445 | 3.904 | n=5 |
| malla(1CMP) en caliente | 0.089 | 0.15 | n=200 |
| elegibilidad(1CMP) | 1.133 | 1.408 | n=200 |
| construir todas las mallas tras la carga | 7.522 | 13.081 | n=5 |
| memoria (MB, tracemalloc) |  |  | pico_carga=1.74, tras_carga=0.93, con_1CMP=1.05, con_todas=1.17 |

### después: código b2 + 66 carreras (carga perezosa): 66 carreras, 3518 entradas de malla

| Medición | p50 (ms) | p95 (ms) | Otro |
|---|---|---|---|
| carga en frío (oferta + mallas) | 64.275 | 66.719 | n=20 |
| carreras() | 0.026 | 0.027 | n=200 |
| malla(1CMP) primer uso | 3.712 | 3.971 | n=5 |
| malla(1CMP) en caliente | 0.091 | 0.103 | n=200 |
| elegibilidad(1CMP) | 1.128 | 1.404 | n=200 |
| malla(1ADM) primer uso | 4.018 | 5.275 | n=5 |
| elegibilidad(1ADM) | 1.205 | 1.434 | n=200 |
| construir todas las mallas tras la carga | 237.151 | 253.113 | n=5 |
| memoria (MB, tracemalloc) |  |  | pico_carga=4.04, tras_carga=3.26, con_1CMP=3.37, con_todas=8.01 |

## Lectura

- **Carga perezosa.** Antes, `cargar_json` construía las reglas de todas las carreras al arrancar. Con 66
  carreras eso añadiría unos 237 ms (p50, fila «construir todas las mallas») a cada arranque en frío. Ahora
  la carga lee el JSON y la oferta (64 ms p50) y cada malla se construye la primera vez que alguien la usa
  (≈ 4 ms), una vez por catálogo e instancia.
- **Consultas de un estudiante.** `elegibilidad(1CMP)` no cambia: 1,10 ms antes y 1,13 ms después (p50).
  `malla(1CMP)` en caliente sube de 0,056 a 0,091 ms (p50) porque la respuesta incluye ahora la procedencia
  y el estado de cada requisito.
- **Listado de carreras.** Se calcula una vez por catálogo y se devuelven copias: 0,026 ms (p50) con 66
  carreras. Sin esa memoización medía 2,98 ms p50 y 4,45 ms p95 por llamada (corrida previa con el mismo
  script, antes de memoizar; esa medición de `carreras()` no estaba bajo tracemalloc).
- **Memoria.** Con 66 carreras el catálogo ocupa 3,3 MB tras la carga y 8,0 MB si se construyen todas las
  mallas (tracemalloc; solo objetos de Python). Antes ocupaba 1,1 MB con 2 carreras.
- **Caché compartida sin datos personales.** El catálogo se cachea por snapshot (clave: URL de la base,
  id y digest; LRU de 2). Solo guarda datos del catálogo (mallas, oferta, carreras y los nombres de carrera
  vistos en restricciones). El progreso, las preferencias y los horarios de cada usuario no se cachean.

## Consultas SQL por carga del catálogo

`CatalogRepository.service_catalog_snapshot` hace 2 consultas cuando falla la caché (digest y documentos)
y 1 cuando acierta (digest), sin importar el número de carreras. Las cuenta
`integration_tests/test_mallas_multicarrera.py::test_importacion_en_lotes_de_muchas_carreras` con un
listener de SQLAlchemy sobre PostgreSQL en CI (con 42 carreras). No se midieron localmente: en esta máquina
no hay PostgreSQL ni Docker.

## No medido

- Latencia HTTP en Vercel y tiempo de consulta en Supabase (requiere desplegar; pendiente para I2).
- Tiempo de generación de horarios: el bloque 2 no cambia el generador. Sus benchmarks están en
  [benchmarks_generador.md](benchmarks_generador.md); el bloque 3 los vuelve a medir.
