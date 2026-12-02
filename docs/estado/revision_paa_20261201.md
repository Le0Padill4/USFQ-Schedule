# Revisión PAA — 1 diciembre 2026

Revisiones obtenidas de GitHub; se probaron copias locales aisladas. No se han fusionado los PR ni se ha desplegado el backend.

| PR | Head revisado | `scripts/run_unittest_ci.py` | Web |
|---|---|---|---|
| #38 | `3488bee319dc86ec0d2cc3b37c0450f239de4c4f` | 166, OK | `node --test tests/web/logic.test.mjs`, OK |
| #39 | `cdc8365` | 136, OK | `node --test tests/web/logic.test.mjs`, OK |
| #40 | `f547a63` | 191, OK | `node --test tests/web/logic.test.mjs`, OK |
| #41 | `a14e5cb` | 198, OK | `node --check public/js/*.js`, OK |

Comando Python: `/tmp/usfq-paa-test-venv/bin/python scripts/run_unittest_ci.py`, Python 3.13 con matplotlib 3.11.2. Sin matplotlib el ejecutor salió con código 1 por una prueba omitida; se instaló la dependencia en un entorno virtual aislado y se repitieron todas las suites sin omisiones. Las suites se solapan y no se suman.

En el árbol sintético de #43 (`e201d4864adf4e44197b7c04d32d488dd6ed78e8`), `/tmp/usfq-paa-test-venv/bin/python tests/e2e/test_web_cuentas.py /tmp/usfq-paa-capturas-sinteticas` pasó con Playwright 1.63.0 y Chromium, sin errores de consola reportados. La prueba arrancó `servidor_dev.py`, con datos y sesiones en memoria. No se probó el backend real ni un reinicio de PostgreSQL. El test en #41 lee `USFQ_WEB_URL` y no lee `USFQ_API_BASE`.

La inspección de #41 confirma llamadas a `CurriculumRules.report`, `prepare_scheduling`, `build_problem`, backtracking y branch and bound desde `ServicioAcademico`. El servicio añade política y adaptación de componentes; la interpretación de «Agrupado con» sigue siendo empírica. La solución de cero créditos y sus pruebas propuestas están en #42, pendientes de revisión independiente.

Los nombres reales y algunas capturas figuran en ramas y referencias públicas heredadas por #39–#42. #43 sustituye los datos en su árbol, no en los commits anteriores. Antes de integrar: acordar remediación con los autores, comprobar el historial y los despliegues y preservar autoría. No se ejecutó limpieza remota ni se verificó retirada por GitHub.

Docker está instalado pero el daemon local no respondió; Tailscale local informó `Running`, lo cual no demuestra acceso al homelab ni configuración HTTPS. El backend persistente, el aislamiento real y el reinicio permanecen sin verificar.
