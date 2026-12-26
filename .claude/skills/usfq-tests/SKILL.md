---
name: usfq-tests
description: Ejecuta y diagnostica pruebas de USFQ Schedule en Python, MCP, Chromium o PostgreSQL. Úsala para verificar una regresión o reproducir las comprobaciones del CI.
---

# Pruebas locales y evidencia de integración

Consulta el flujo correspondiente de `.github/workflows/` para las versiones de Python, dependencias y
comandos actuales. Para cambios funcionales, reproduce primero el caso con datos sintéticos y define su
escenario de aceptación. Desde la raíz del repositorio verifica que el entorno apunte a un sistema de
pruebas. Las suites web y de API pueden crear o eliminar cuentas. Para el adaptador efímero ejecuta en una
subshell sin URL externa.

```bash
python -m ruff check .
python scripts/run_unittest_ci.py
(
  unset USFQ_API_URL USFQ_WEB_URL
  python -m unittest tests.aceptacion.test_api_http
  python tests/e2e/test_motor_v3.py "$(mktemp -d)"
)
```

- El adaptador en memoria cubre el contrato básico. Para FastAPI con PostgreSQL aislado reproduce
  `u2-postgres.yml` y `u4-e2e-real.yml`. Ejecuta migraciones y fixtures solo en la base desechable.
- `paa-calidad.yml` mide cobertura con ramas. Comprueba las omisiones aunque el proceso termine con éxito.
- `mcp.yml` distingue archivos sintéticos del rol de solo lectura con PostgreSQL. Sin ese rol hay casos
  omitidos deliberadamente en protocolo. La descarga personal solo se ensaya con datos sintéticos.
- En Chromium sigue `i3-web.yml`. Revisa errores de consola y navegación móvil y de teclado. Mantén las
  capturas temporales fuera del repositorio y comprueba que solo contienen información sintética.

Registra revisión, comandos, totales por suite, fallos, omisiones y causa. Reproduce fallos con la misma
semilla. Si cambia una referencia, documenta la regla y conserva la independencia del oráculo.
