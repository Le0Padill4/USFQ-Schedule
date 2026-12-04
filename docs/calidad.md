# Calidad del código PAA (I1): linter y cobertura

Resultados medidos el 2026-12-01 en la rama `feat/i1-skill-validador`, con Python 3.13.18. El job `calidad` de `.github/workflows/paa-calidad.yml` los repite en CI con Python 3.11.

## Herramientas

| Herramienta | Versión | Licencia | Por qué | Costo y mantenimiento |
|---|---|---|---|---|
| ruff | 0.14.10 (fija) | MIT | Linter rápido. Una sola herramienta cubre pycodestyle, pyflakes, bugbear, pyupgrade e isort. | Gratis. Solo se instala en CI y desarrollo; no es una dependencia del producto. |
| coverage.py | 7.10.7 (fija) | Apache-2.0 | Mide cobertura de líneas y ramas sobre el runner de unittest que ya existe. | Gratis. Solo se usa en CI y desarrollo. |

## Linter

- **Configuración** (`ruff.toml`):
  - reglas `E, F, W, B, UP, I`, con líneas de 120 caracteres;
  - se ignora solo `E731`, porque las lambdas asignadas son intencionales en las tablas de ordenamiento.
- **Alcance:** el código PAA de I1, que incluye:
  - `services/`;
  - `scripts/dev`, `scripts/oferta` y `scripts/auditoria`;
  - `benchmarks/generador_bnb.py`;
  - el skill;
  - las pruebas e2e;
  - las pruebas de PAA.
- **Fuera del alcance, a propósito:**
  - `domain/` y `experimentos/`;
  - `scripts/run_unittest_ci.py`;
  - las pruebas `test_i1_curriculum_*`, `test_i1_eligibility_*`, `test_i1_period_*`, `test_i1_rules_*` y `test_i2_*`.

  Son parte de la entrega histórica de Estructuras de Datos, con autoría de otros integrantes, y no se modifican.

**Primera ejecución:**
- 106 hallazgos. 13 los corrigió `ruff --fix`: orden de imports, `datetime.UTC`, una anotación entre comillas y un import sin uso (`HTTPStatus`).
- Las correcciones automáticas también habían tocado archivos históricos de ED. **Se revirtieron**, y esos archivos quedaron fuera del alcance.

**Correcciones manuales en el código PAA:**
- **37 líneas largas:** se partieron. No se subió el límite.
- **6 `B023` en el validador del skill:** la función de búsqueda de ciclos estaba definida dentro de un bucle y capturaba sus variables. No era un error en la práctica, porque se llamaba dentro de la misma iteración, pero se extrajo a `_ciclos(grafo)` para que no dependa de eso.
- **4 `B905`:** cada `zip` lleva ahora `strict=`. Es `True` donde las listas deben medir lo mismo y `False` en el par de vecinos (`ms`, `ms[1:]`), que miden distinto a propósito.

**Resultado:** `python -m ruff check .` devuelve «All checks passed!».

Después de los cambios siguen OK las 229 pruebas de unittest y las dos pruebas e2e, `test_web_cuentas.py` y `test_asistente.py`.

## Cobertura

Comando, igual al de CI:

```bash
python -m coverage run --branch \
  --source=services,scripts/dev,scripts/oferta,scripts/auditoria,.claude/skills/usfq-catalog-validator/scripts \
  scripts/run_unittest_ci.py
python -m coverage report --omit='*/__init__.py'
```

Resultado real: 229 pruebas OK en la primera medición. Actualización del 2026-12-01 en `feat/i1-cierre-paa`: 234 pruebas OK y **82 %** en total (ver la nota al final de la tabla).

| Módulo | Sentencias | Sin cubrir | Ramas | Ramas parciales | Cobertura |
|---|---:|---:|---:|---:|---:|
| `services/requisitos.py` | 113 | 1 | 48 | 1 | 99 % |
| `services/catalogo.py` | 139 | 4 | 28 | 3 | 96 % |
| `services/restricciones_seccion.py` | 31 | 2 | 12 | 2 | 91 % |
| `services/academico.py` | 498 | 42 | 218 | 23 | 90 % |
| `services/vinculos.py` | 53 | 4 | 26 | 4 | 90 % |
| `.claude/skills/.../validar_catalogo.py` | 269 | 29 | 160 | 21 | 88 % |
| `services/asistente/asistente.py` | 302 | 46 | 122 | 20 | 80 % |
| `scripts/oferta/normalizar_oferta.py` | 111 | 26 | 32 | 4 | 76 % |
| `services/asistente/herramientas.py` | 62 | 15 → 2 | 42 | 6 → 2 | 70 % → **96 %** |
| `scripts/dev/servidor_dev.py` | 312 → 325 | 106 → 108 | 130 → 132 | 23 → 24 | 65 % |
| `.claude/skills/.../evaluar.py` | 31 | 11 | 12 | 3 | 58 % |
| `scripts/auditoria/auditar_restricciones.py` | 124 | 57 | 40 | 5 | 52 % |
| **Total** | **2045 → 2058** | **343 → 332** | **870 → 872** | **115 → 112** | **81 % → 82 %** |

El umbral de CI es 80 %: `--fail-under=80`.

**Cómo leer las cifras bajas:**
- **`servidor_dev.py`:** el 65 % solo cuenta la API en proceso de `test_i1_api_contrato.py`. Las rutas HTTP reales, cookies y archivos estáticos se ejercitan en las pruebas e2e, que lanzan el servidor como subproceso y no se miden. Además, este archivo es un adaptador temporal y no código de producción.
- **`auditar_restricciones.py` y `evaluar.py`:** son scripts de informe. Las pruebas cubren su lógica, pero no la escritura del Markdown ni la línea de comandos.
- **`herramientas.py`:** subió de 70 % a 96 % con `tests/test_i1_mcp_herramientas.py`, los 17 casos de conformidad documentados para el MCP de I2.
- **`servidor_dev.py`:** la suite HTTP `tests/aceptacion/test_api_http.py` lo ejercita como subproceso, igual que los e2e, así que tampoco se mide. Corre en el job `paa-calidad`.
- **JavaScript (`public/js`):** no se mide. Está cubierto funcionalmente por las pruebas e2e.

## Actualización 2026-12-02: MCP y aceptación real

| Comprobación | Dónde | Resultado verificado |
|---|---|---|
| Linter sobre `servidor_mcp`, `tests/mcp`, `scripts/mcp` y `services/asistente` | `ruff.toml`, `mcp.yml` | All checks passed (local y CI #54) |
| Protocolo MCP con un cliente real, contra PostgreSQL 16 y el rol de solo lectura | `tests/mcp/test_protocolo_mcp.py` | 14/14 (local y CI #54, este con autenticación por contraseña) |
| Conformidad de las herramientas | `tests/test_i1_mcp_herramientas.py` | 17 casos OK |
| Build y humo del contenedor MCP | `servidor_mcp/Dockerfile`, `scripts/mcp/humo_contenedor.py` | OK en CI #54 (no hay Docker local) |
| Aceptación HTTP contra FastAPI #52 | `tests/aceptacion/test_api_http.py` | 13/13 (ejecutado por I1 el 2026-12-02) |
| Regresión de la transición de rutas | `tests/e2e/test_transicion_rutas.py` | Falla sin la corrección y pasa con ella (#55) |
| Suite estricta | `scripts/run_unittest_ci.py` | 235 OK |

El job de cobertura (`paa-calidad`) no mide `servidor_mcp`, porque se ejecuta como subproceso en las pruebas de protocolo, igual que el adaptador en los e2e.

## Actualización 2026-12-02 (cierre): Gastón, concurrencia del MCP y docentes autorizados

| Comprobación | Dónde | Resultado verificado (local) |
|---|---|---|
| Suite estricta con Gastón | `scripts/run_unittest_ci.py` en #59 | 262 OK |
| Cobertura de ramas, igual que en `paa-calidad` | #59 | 83 % en total (umbral 80); `conversacion.py` 100 %, `asistente.py` 80 % |
| Gastón: unidad | `tests/test_i1_gaston.py` | 25 OK, 60 subpruebas |
| Gastón: E2E con el adaptador | `tests/e2e/test_gaston.py`, `tests/e2e/test_asistente.py` | OK en 3 ejecuciones seguidas cada uno |
| Gastón contra el backend real | `test_asistente.py` y `test_web_cuentas.py` contra uvicorn (HTTPS) + PostgreSQL 16 con el catálogo sintético del CI | OK |
| Recorte de la mascota | `scripts/recursos/recortar_mascota.py --verificar` | Esquinas transparentes, menos del 2 % de halo y cuerpo opaco en los 3 fotogramas |
| Concurrencia del MCP | `tests/mcp/test_concurrencia_mcp.py` (#54, `aa4cf90`) | 5/5, estable en 5 ejecuciones; protocolo 14/14 contra PostgreSQL |
| Docentes autorizados | `integration_tests/` contra PostgreSQL 16 (#60) | 24 OK |
| Linter | `ruff check .` | Sin errores en #54, #59 y #60 |

El estado del CI remoto de cada PR está en el PR correspondiente; este documento solo registra ejecuciones locales.

## Verificación final v1.0 (3 de diciembre de 2026, `release/v1.0`)

| Suite | Comando | Resultado local |
|---|---|---|
| Suite estricta (motor, servicios, Gastón, skill y contrato) | `python scripts/run_unittest_ci.py` | 263 OK |
| PostgreSQL (importador, autenticación, API académica, catálogo funcional, rol `usfq_api`) | `python -m unittest discover -s integration_tests`, en una base limpia | 28 OK, también con FastAPI 0.135.4 y Starlette 1.10.0 |
| Aceptación HTTP contra FastAPI + PostgreSQL | `python -m unittest tests.aceptacion.test_api_http` | 13/13 (modo autorizado y API como `usfq_api`) |
| E2E con el adaptador | `test_gaston`, `test_asistente`, `test_web_cuentas`, `test_transicion_rutas` | OK |
| E2E contra FastAPI + PostgreSQL | `test_web_cuentas`, `test_asistente` con `USFQ_WEB_URL` | OK |
| MCP | conformidad 5/5 (17 casos), concurrencia 5/5 (×3), protocolo 12 + 2 omitidas, protocolo PostgreSQL 14/14 | OK |
| Linter | `ruff check .` | Sin errores |
| Dependencias | `pip-audit -r requirements*.txt` | 0 vulnerabilidades conocidas |

### Cobertura medida y exclusiones

| Alcance | Medición | Resultado |
|---|---|---|
| `services`, `scripts/dev`, `scripts/oferta`, `scripts/auditoria` y los scripts del skill (igual que `paa-calidad.yml`, sin `__init__.py`) | Cobertura de ramas con `run_unittest_ci.py` | **80,0 %** (2.537 sentencias, 1.064 ramas). Umbral del CI: 80 % |
| `domain/` | No se mide en `paa-calidad` | Lo cubren las pruebas de Estructuras de Datos (`test_i2_*`, `test_i3_*`, diferenciales) |
| `api/`, `persistence/` | No se miden con coverage | Las cubren `integration_tests/` (28), la aceptación HTTP (13) y los E2E contra PostgreSQL en `u4-e2e-real.yml` |
| `servidor_mcp/` | No se mide con coverage | Lo cubren las 5 pruebas de concurrencia, las 14 del protocolo y los 17 casos de conformidad en `mcp.yml` |

**Archivos bajos dentro del alcance:**
- `scripts/oferta/verificar_publicacion.py` da 0 %, porque solo se ejecuta con el catálogo privado;
- `scripts/auditoria/auditar_restricciones.py` da 52 %;
- `evaluar.py` del skill da 58 %;
- `scripts/dev/servidor_dev.py` da 66 %;
- `services/asistente/asistente.py` da 76 %.

No se buscó el 100 %.
