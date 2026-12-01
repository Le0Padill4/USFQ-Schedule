# Capa de servicios (U1)

`services/` reúne los casos de uso del planificador. La API (U3), el servidor MCP (U3) y la web (U4) entran por aquí. Así la elegibilidad, los cruces y el orden de los horarios salen siempre de `domain/` y no se duplican en JavaScript.

```python
from services import ServicioAcademico

s = ServicioAcademico()               # lee public/data/mallas.json y oferta.json
s.carreras()
s.malla("1CMP")
s.buscar_materias("cálculo", "1CMP")
s.prerrequisitos("1CMP", "MAT 1202")
s.oferta("202620", codigo="MAT 1201")
s.elegibilidad("1CMP", ["MAT 1201"], ingles_exonerado=2)
s.validar_horario("202620", "1CMP", ["4348", "4356"])
s.generar_horarios("202620", "1CMP", ["MAT 1201"], requeridas=["MAT 1202"], k=5)
s.mejores_k("202620", "1CMP", [], opcionales=[("ESP 1001", 2), ("ECN 1001", 1)])
```

Estos nueve casos de uso son los que expondrá el MCP.

## Qué hace cada parte

| Archivo | Responsabilidad |
|---|---|
| `services/requisitos.py` | Lee las expresiones de la malla (`&`, `\|`, paréntesis, `ESLEXO>=n`) y las convierte a grupos Y de alternativas O. |
| `services/catalogo.py` | Carga mallas y oferta. Arma `CurriculumRules` por carrera y las secciones con `Meeting`. En U2 se cargará desde Postgres. |
| `services/academico.py` | Casos de uso y política del producto: 12–16 créditos, componentes, cupos, límites de búsqueda y errores. |

De `domain/` usa:
- `CurriculumRules.report` para la elegibilidad Y/O;
- `CourseIndex`, `NRCIndex`, `prepare_scheduling` (de #26) y `conflicts`;
- `build_problem`, `best_schedules_bnb`, `generate_backtracking` y `top_k_heap`.

`domain/` no se modificó.

## Política

- **Créditos:** cada horario suma entre 12 y 16 créditos. Se puede pedir un rango más estrecho dentro de esos límites, pero no uno más amplio.
- **Componentes:** si una materia ofrece teoría y ejercicios o laboratorio, cada horario incluye un paralelo de cada componente, y solo combinaciones agrupadas por el catálogo («Agrupado con»). Ver `docs/vinculos_componentes.md`. *(Antes se combinaban libremente; era un error, corregido en la rama `feat/i1-oferta-vinculos`).*
- **Cupo:** por defecto no se usan paralelos llenos. Se pueden incluir con `incluir_llenas=True` o fijando el NRC.
- **Paralelos equivalentes:** los que tienen el mismo horario se agrupan. El horario muestra el de más cupo y lista los demás en `equivalentes`.
- **Sin horario publicado:** esas secciones no entran al generador y se informan en `sin_opciones`.
- **Sugerencia:** si no se piden materias, se proponen hasta 5 habilitadas de los semestres más bajos, como opcionales con prioridad por semestre. La respuesta trae `sugeridas: true`.
- **Límites:**
  - hasta 8 materias por búsqueda;
  - k entre 1 y 50;
  - 400 000 nodos de búsqueda; al pasarlos se devuelve `SEARCH_LIMIT` y se pide acotar.
- **Materias que no se generan:**
  - las casillas genéricas (`HUM`, `OPT 1`, …);
  - (desde `feat/i1-cero-creditos`, las de 0 créditos **sí** se generan: ver `docs/generador_cero_creditos.md`).

Los puntos pendientes de decisión están en `docs/CONTRATOS_INTEGRACION.md`, sección *Capa de servicios*.

## Errores

`ErrorServicio` tiene un `codigo` estable, un `mensaje` y un `estado_http` sugerido para la API.

| Código | Cuándo |
|---|---|
| `CAREER_NOT_SUPPORTED` | La carrera no está cargada. |
| `UNKNOWN_TERM` | El período no está cargado. |
| `UNKNOWN_COURSE` | La materia no está en la malla. |
| `UNKNOWN_NRC` | El NRC no existe en el período. |
| `NOT_ELIGIBLE` | La materia no está habilitada, es una casilla genérica o tiene 0 créditos. |
| `INVALID_RANGE` | Créditos, k, días o franjas inválidos. |
| `INVALID_PREFERENCES` | Hay preferencias desconocidas. |
| `INVALID_METHOD` | El método pedido no existe. |
| `TOO_MANY_COURSES` | Se pidieron más de 8 materias. |
| `SEARCH_LIMIT` | La búsqueda pasó el presupuesto de nodos. |
| `INVALID_PASSED` | La lista de materias aprobadas tiene un formato inválido. |

## Pruebas

```bash
python -m unittest tests.test_u1_servicios -v
python scripts/run_unittest_ci.py      # suite completa
```

Las pruebas de `tests/test_u1_servicios.py` usan una malla y una oferta sintéticas, más una prueba de humo con los datos publicados en `public/data`. Comprueban:

- **Requisitos:** los grupos Y/O equivalen a la expresión original de cada requisito de 1CMP y 1MAC, en 200 conjuntos aleatorios por expresión.
- **Elegibilidad:** el reporte de `CurriculumRules` coincide con evaluar la expresión, en 60 estudiantes aleatorios por carrera.
- **Horarios generados:**
  - no tienen cruces;
  - suman entre 12 y 16 créditos;
  - incluyen todos los componentes;
  - no usan paralelos sin cupo ni sin horario.
- **Métodos:** branch and bound y backtracking con heap devuelven el mismo Top-K.
- **Otros casos:**
  - NRC fijado;
  - el mismo NRC en otro período;
  - días bloqueados;
  - validación de una selección manual;
  - errores de política.
- **Datos publicados:** los horarios del primer semestre de 1CMP salen sin cruces, y la salida no incluye datos de docentes.
