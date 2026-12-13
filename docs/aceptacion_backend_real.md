# Pruebas de aceptación contra el backend real de I2

El adaptador en memoria (`scripts/dev/servidor_dev.py`) es **solo un entorno de desarrollo**. Que una prueba pase contra él no demuestra que funcione con FastAPI y PostgreSQL. Este documento explica cómo correr las mismas pruebas contra la API real y registra los resultados **realmente ejecutados**.

## Qué hay

| Prueba | Qué cubre | Cómo apuntarla al backend real |
|---|---|---|
| `tests/aceptacion/test_api_http.py` | 13 escenarios HTTP del contrato (detalle abajo) | `USFQ_API_URL`, `USFQ_API_ORIGIN` y `USFQ_API_INSECURE=1` |
| `tests/aceptacion/reinicio.py` | Persistencia tras reiniciar la API y PostgreSQL, en dos fases: `preparar` y `verificar` | `USFQ_API_URL` |
| `tests/e2e/test_web_cuentas.py` | El navegador recorre registro, onboarding, malla, componentes, generador, guardado, recarga, separación de usuarios y móvil | `USFQ_WEB_URL`, `USFQ_WEB_INSECURE=1` |
| `tests/e2e/test_asistente.py` | El navegador prueba el asistente: preguntas frecuentes, fuentes, respuestas personalizadas, confirmación, seguridad y movimiento reducido | `USFQ_WEB_URL`, `USFQ_WEB_INSECURE=1` |

Los 13 escenarios de `test_api_http.py`:
- registro y cookie;
- formato de errores;
- CSRF;
- onboarding y recuperación;
- materias habilitadas y secuencia de inglés;
- códigos fuera de la malla;
- teoría y ejercicios ligados;
- generación;
- guardado de horarios y separación de usuarios;
- preferencias;
- asistente;
- cambio de carrera;
- límite de intentos.

**Detalles de uso:**
- Sin variables, todas usan el adaptador en memoria. Así se ejecutan en CI como regresión.
- Las cuentas son sintéticas y llevan un sufijo aleatorio.
- `test_api_http.py` hace 6 llamadas de registro o login antes de probar el límite, para no disparar antes de tiempo el límite de 10 por minuto por IP.

**Requisitos del backend real:**
- Catálogo 202620 sintético importado:

  ```bash
  python -m persistence.import_cli --mallas public/data/mallas.json --oferta public/data/oferta.json --expected-offerings 631 --expected-courses @data/mallas/conteos.json
  ```
- Para los e2e, la web y la API deben servirse desde el **mismo origen HTTPS**, porque la cookie es `Secure; SameSite=Lax`. Además, `public/config.js` debe apuntar a la API (`apiBase: ""` si comparten origen).

```bash
USFQ_API_URL=https://<host> USFQ_API_INSECURE=1 python -m unittest -v tests/aceptacion/test_api_http.py
USFQ_API_URL=https://<host> python tests/aceptacion/reinicio.py preparar /tmp/reinicio.json
#   … reiniciar los contenedores de la API y de PostgreSQL conservando el volumen …
USFQ_API_URL=https://<host> python tests/aceptacion/reinicio.py verificar /tmp/reinicio.json && rm /tmp/reinicio.json
USFQ_WEB_URL=https://<host> python tests/e2e/test_web_cuentas.py /tmp/capturas
USFQ_WEB_URL=https://<host> python tests/e2e/test_asistente.py /tmp/capturas
```

Los e2e imprimen las respuestas de la API con 404 o 5xx, lo que permite ver qué rutas faltan.

## Resultados ejecutados (2026-12-01)

**Entorno:**
- API de **#49** (`6e0271f`) **sin modificaciones**: `uvicorn api.main:app` por HTTPS con un certificado autofirmado de prueba;
- PostgreSQL 16 local y temporal, migrado con `alembic upgrade head` (`0004_users`), con el catálogo sintético importado (631 NRC);
- adaptador en memoria de la rama `feat/i1-cierre-paa`.

### `test_api_http.py`

| # | Escenario | Adaptador en memoria | FastAPI #49 |
|---|---|---|---|
| 01 | Registro y cookie `HttpOnly; Secure; SameSite=Lax` | OK | OK |
| 02 | Errores con el formato del contrato y mensaje legible | OK | **FALLA**: E1 (mensaje = código) y E2 (404 `{"detail": ...}`) |
| 03 | Escritura sin CSRF da 403 | OK | **FALLA**, solo por E1. El 403 y la protección funcionan. |
| 04 | Onboarding, cierre de sesión, login y recuperación del progreso | OK | OK |
| 05 | Materias habilitadas y secuencia de inglés | OK | **PENDIENTE**: `/me/eligibility` responde 404 |
| 06 | Código fuera de la malla da `UNKNOWN_COURSE` | OK | **FALLA**, solo por E1 |
| 07 | Teoría y ejercicios ligados | OK | **PENDIENTE**: `/offerings` responde 404 |
| 08 | Generación sin viernes | OK | **PENDIENTE**: `/schedules/generate` responde 404 |
| 09 | Guardar un horario; otro usuario recibe 404 | OK | **PENDIENTE**: depende de 08 y de `/me/schedules` |
| 10 | Preferencias, incluido el rango inválido | OK | **FALLA**, solo por E1 |
| 11 | Asistente: preguntas frecuentes, CSRF y respuesta personalizada | OK | **PENDIENTE**: `/assistant/faq` responde 404 |
| 12 | Cambio de carrera con `ignoradas` | OK | OK |
| 13 | Límite de intentos de login | OK | OK |

Con el adaptador en memoria pasan los 13. Contra #49 pasan 4: los escenarios 01, 04, 12 y 13. Si se ignora solo la comprobación del mensaje legible (E1), contra #49 pasan además 03, 06 y 10, y el 02 sigue fallando por E2.

El adaptador falló 2 escenarios en la primera ejecución, y se corrigieron:
- **Preferencias:** aceptaba créditos mínimos mayores que los máximos. Ahora valida los rangos del contrato y responde `INVALID_PREFERENCES`.
- **Prueba de ruta inexistente:** ahora se hace con sesión.

### `reinicio.py` contra #49
- `preparar` y `verificar`, con un reinicio real de PostgreSQL (`pg_ctl restart`) y de la API, dan **OK**: el perfil, las aprobadas y las preferencias se recuperan.
- El horario guardado queda **PENDIENTE**: no hay `/schedules/generate` ni `/me/schedules`.

### Navegador contra #49 (web servida en el mismo origen, sin cambios en la API)
- **`test_web_cuentas.py` FALLA en el primer paso.** La web pide `GET /api/v1/careers` (404) y muestra «Error del servidor».
- **`test_asistente.py` FALLA.** `GET /api/v1/assistant/faq` y `/careers` responden 404.

### Navegador contra #49 más un shim de revisión (no es el backend real)

Para probar cuentas y perfil desde el navegador, se agregaron en un arnés **fuera del repositorio** dos rutas de lectura (`/careers` y `/careers/{id}/curriculum`) que llaman a `ServicioAcademico`. Todo lo demás era #49.

Funcionó:
- registro desde la web;
- onboarding: el PATCH del perfil y el PUT de las aprobadas, con la carrera y las aprobadas guardadas en PostgreSQL;
- cookie no legible desde JavaScript;
- recarga con sesión;
- cierre de sesión y nuevo login;
- separación de usuarios;
- PATCH sin CSRF responde 403.

Se observó:
- después del onboarding, `/me/eligibility` responde 404 y el panel muestra «Error del servidor»;
- con una contraseña incorrecta, la web muestra «INVALID_CREDENTIALS» (E1).

**Este resultado no cuenta como aceptación contra FastAPI.**

## Para declarar la integración aceptada

Hace falta todo lo siguiente, **contra el despliegue real de I2**:
1. `test_api_http.py`: 13/13.
2. `reinicio.py`: OK, incluido el horario guardado.
3. `test_web_cuentas.py` y `test_asistente.py`: OK.

Registrar en `docs/bitacora_ia.md` el commit, la fecha, el entorno y la salida. Hasta entonces, **la integración con FastAPI no está verificada**.
