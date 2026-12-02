# Revisión de I1 (Soaks2112) de los PR #47, #48 y #49

**Fecha:** 2026-12-01.

**Versiones revisadas:**
- #46 `1d41fd5`;
- #47 `6e99af5`;
- #48 `8adbde2`;
- #49 `6e0271f`.

Los cuatro están en borrador.

**Entorno:**
- PostgreSQL 16 local y temporal;
- Python 3.13 con las dependencias de `requirements-u2.txt` y `requirements-u3.txt`;
- Playwright 1.63 con Chromium;
- certificado HTTPS autofirmado de prueba.

No se tocó el homelab de I2. Todo con cuentas y datos sintéticos.

**Cómo leer este documento:**
- «Verificado» significa que se ejecutó y se observó el resultado.
- Lo que solo se leyó en el código dice «revisión de código».
- Los resultados de las pruebas de aceptación están en `docs/aceptacion_backend_real.md`.

## Resumen

| PR | Veredicto | Motivo |
|---|---|---|
| #48 | Integrable cuando salga de borrador. Falta resolver las capturas y una decisión de autoría. | Conserva íntegro el trabajo de I1 y el de #46 y #47. Pasan las pruebas y la equivalencia con PostgreSQL. |
| #47 | Correcto, pero queda **superado por #48**, que ya lo contiene. | Fusionar los dos duplicaría la historia y generaría conflictos. |
| #49 | **Bloqueado para la integración con la web.** Tiene 3 errores concretos y le faltan rutas del contrato. | Lo implementado (cuentas, perfil, progreso, preferencias y cambio de carrera) funciona y persiste tras reiniciar. |

## #48: integración sanitizada

### Verificado

1. **Contribuciones de I1 sin pérdidas.** Se comparó blob por blob contra #45 (`4943741`). Son **idénticos**:
   - motor académico y servicios (`services/requisitos.py`, `academico.py`, `vinculos.py`, `catalogo.py`);
   - restricciones (`restricciones_seccion.py` y la auditoría);
   - materias de cero créditos (código, pruebas y documento);
   - componentes ligados;
   - frontend (`public/`);
   - asistente con la mascota (JS, servicio, herramientas, base de conocimiento y GIF);
   - Agent Skill;
   - investigación;
   - pruebas unitarias y e2e;
   - linter y cobertura (`ruff.toml`, `paa-calidad.yml`, `docs/calidad.md`).

   Los únicos archivos de #45 que cambian en #48 son:
   - `docs/PLAN_MAESTRO.md` (de #46);
   - `spec/spec.md`, que agrega secciones al final y conserva R1–R22;
   - las 13 capturas, que se **eliminaron**.
2. **Último commit de #47.** El registro de fallos de importación (`6e99af5`) está incorporado (`a6b09b7`). Además, #48 añade la comprobación de coherencia entre `liga` y `vinculos`.
3. **Pruebas:**
   - pasan las 229 pruebas de `scripts/run_unittest_ci.py`;
   - pasan las 5 de `integration_tests` contra PostgreSQL 16;
   - la migración funciona desde cero.
4. **Equivalencia con el catálogo completo.** Se importó la oferta 202620 seudonimizada (631 NRC). Se compararon 63 consultas de `ServicioAcademico` leyendo de archivos y de PostgreSQL (`CatalogRepository.service_catalog`): carreras, mallas, 50 consultas de elegibilidad con progreso aleatorio, 8 generaciones de horarios, oferta y docentes. Hubo **0 diferencias**. Las generaciones con progreso aleatorio pueden dar listas vacías. Por eso se agregaron dos generaciones de primer semestre: sin viernes con k = 3, y con «menos huecos» y k = 5. Devolvieron 3 y 5 horarios idénticos desde archivos y desde PostgreSQL.
5. **Privacidad.** Se revisaron los 258 archivos de texto contra las 223 etiquetas históricas de docentes, buscando el nombre completo y el par de apellidos:
   - 0 coincidencias;
   - ningún correo personal, cédula, ID Banner ni teléfono;
   - los únicos correos son institucionales o de ejemplo (`ejemplo.edu`, `b.c`).

   Detalle en `docs/privacidad_docentes.md`.

### A resolver antes de aprobar

- **R1, capturas.** #48 eliminó las 13 capturas, pero `docs/asistente.md`, `docs/interfaz_web.md`, `docs/investigacion.md` y `docs/guion_demo.md` las siguen citando.

  Las regeneré con el adaptador y datos sintéticos. En cada captura comparé el texto de la página contra las 223 etiquetas: 0 coincidencias, y los seudónimos aparecen donde se muestran docentes. Las PNG no tienen fragmentos de texto ni EXIF.

  Las propongo en un PR hacia la rama de #48.
- **R2, autoría (decisión del equipo).** El commit `88867c3` trae unas 10 500 líneas de I1. Su autor Git es Le0Padill4, y Soaks2112 figura como `Co-authored-by`. GitHub muestra a los dos, pero `git log` y `git blame` lo atribuyen a I2.

  Opciones:
  - (a) Mantenerlo y documentar la autoría en `docs/integracion_sanitizada.md` y en el informe. Ya está parcialmente hecho.
  - (b) Cambiar el autor de ese commit a Soaks2112, con Le0Padill4 como committer. Esto reescribe una rama no fusionada de I2, así que solo lo decide él.

  En ningún caso se reescribe `post-entrega` ni `main`.
- **R3, plan desactualizado.** `docs/PLAN_MAESTRO.md` (de #46) lista solo #38–#43. Falta el asistente (#44), el skill y la calidad (#45) y el estado de U2 y U3.
- **Nota menor.** En `spec/spec.md` falta una línea en blanco antes de «## Contrato PAA propuesto para integración».

### Recomendación de integración

Integrar **solo #48**, que es la vía sanitizada.

- #38–#45 se cierran sin fusionar, porque #39–#42 y sus descendientes tienen nombres reales en commits anteriores.
- #46 y #47 también quedan cubiertos por #48.
- #49 debe rehacerse sobre #48. Hoy está apilado sobre #47, y al combinarlo con #48 se verificaron **7 conflictos**:
  - `services/requisitos.py`;
  - `spec/spec.md` y `spec/features/paa_backend.feature`;
  - `persistence/catalog_import.py` y `integration_tests/test_u2_import.py`;
  - `docs/u2_importacion.md`;
  - `.github/workflows/u2-postgres.yml`.

## #47: base PostgreSQL del catálogo

### Verificado
- `alembic upgrade head`, `downgrade base` y `upgrade head` funcionan.
- Pasan las 4 pruebas de integración, las 136 del motor y el CI.
- Importar el catálogo completo seudonimizado da 631 ofertas.
- El importador rechaza:
  - docentes que no sean seudónimos (`DATO_PERSONAL`);
  - horarios que se solapan;
  - prerrequisitos mal formados.

### Observaciones (revisión de código, no bloquean)
- `offering_relation` no tiene `ON DELETE CASCADE`. No afecta mientras las instantáneas no se borren.
- La validación de datos personales solo cubre las etiquetas de docentes. Los campos libres (`nombre`, `lugar`) no se revisan. Él mismo lo declara.
- Queda **superado por #48**.

## #49: cuentas y perfiles (U3)

### Verificado y correcto

Probado con `tests/aceptacion/test_api_http.py` contra FastAPI + PostgreSQL por HTTPS, y en el navegador:
- **Registro:** responde 201. La cookie lleva `HttpOnly`, `Secure` y `SameSite=Lax` y no se puede leer desde JavaScript. Las contraseñas se guardan con `$argon2id$`.
- **Sesión:** `/auth/session` entrega el `csrf`. Cerrar sesión responde 204, y la cookie anterior queda revocada (401).
- **CSRF:** sin la cabecera, la escritura responde 403 y los datos no cambian. Una petición sin `Origin` o de otro origen también responde 403.
- **Onboarding y progreso:**
  - se guardan la carrera, las aprobadas y las equivalencias, y se recuperan al volver a iniciar sesión;
  - un código fuera de la malla da 400 `UNKNOWN_COURSE`, sin cambiar los datos;
  - las equivalencias se aceptan solo con códigos de la malla, igual que en el adaptador y el contrato.
- **Preferencias:** se guardan y se leen. Un rango inválido (créditos mínimos mayores que los máximos) da 4xx y no cambia nada.
- **Cambio de carrera:** de 1CMP a 1MAC, devuelve `ignoradas` con CMP 1001 y lo borra de las aprobadas.
- **Separación de usuarios:** el segundo usuario no ve el progreso ni las preferencias del primero.
- **Límite de intentos:** el login 11 da 429.
- **Persistencia tras reiniciar:** con `tests/aceptacion/reinicio.py`, el perfil, las aprobadas y las preferencias se recuperan después de reiniciar PostgreSQL y la API.
- **Pruebas propias:** pasan sus 9 pruebas de integración; las migraciones suben y bajan.

### Errores concretos (con reproducción)

- **E1. El `mensaje` repite el código.** Todas las respuestas de error devuelven `{"codigo": "X", "mensaje": "X"}`. La web muestra `mensaje` al usuario, así que con una contraseña incorrecta aparece «INVALID_CREDENTIALS».
  - **Reproducción:** `test_02`, `test_03`, `test_06` y `test_10`. También el navegador, con el arnés descrito en `docs/aceptacion_backend_real.md`.
  - **Corrección:** un texto en español por código. Por ejemplo, para `INVALID_CREDENTIALS`: «usuario o contraseña incorrectos».
- **E2. Errores fuera del formato del contrato.** Las rutas inexistentes y los métodos no permitidos devuelven el formato por defecto de FastAPI, no `{"error": {...}}`. Por ejemplo, `GET /api/v1/me/no-existe` da 404 `{"detail": "Not Found"}` y `DELETE /api/v1/auth/session` da 405 `{"detail": "Method Not Allowed"}`.
  - **Reproducción:** `test_02`.
  - **Corrección:** un `exception_handler(StarletteHTTPException)` que use `error(...)`.
- **E3. El límite por IP cuenta los éxitos.** `limited()` suma una entrada por cada registro y login, también los correctos.
  - **Reproducción:** 11 registros de usuarios **distintos** desde una IP en un minuto dan `[201 ×10, 429]`.
  - **Impacto:** detrás de un proxy inverso o de la red de la universidad, todos los usuarios comparten IP. Más de 10 accesos por minuto, en total, bloquean a todos. La descripción del PR ya menciona la política de IP para proxy; esto lo demuestra.
  - **Sugerencia:**
    - por IP, contar solo los intentos fallidos;
    - mantener el límite por usuario;
    - usar la IP real solo desde un proxy de confianza.

### Bloqueos para la integración (rutas pendientes del contrato)

Contra #49 tal cual, la web **no arranca**. Lo primero que pide es `GET /api/v1/careers`, que responde 404 y deja la pantalla en «Error del servidor». También los e2e del navegador fallan en el primer paso.

Faltan estas rutas:

| Contrato | Rutas |
|---|---|
| `docs/contratos_paa.md`: catálogo | `/careers`, `/careers/{id}/curriculum`, `/careers/{id}/courses/{codigo}/prerequisites`, `/offerings`, `/instructors`, `/offerings/{term}/{nrc}/components` |
| `docs/contratos_paa.md`: con sesión | `/me/eligibility`, `/me/schedules` (GET y POST), `/me/schedules/{id}` (GET y DELETE), `/schedules/validate`, `/schedules/generate` |
| `docs/contratos_asistente.md` | `/assistant/faq`, `/assistant/messages` |

Todas delegan en `ServicioAcademico` y en `Asistente`, que ya existen y son equivalentes con PostgreSQL. Ver la referencia en `scripts/dev/servidor_dev.py`.

### Observaciones (no bloquean)
- **O1.** El login distingue mayúsculas. La web ahora envía el usuario en minúsculas también al iniciar sesión (corregido en el PR de I1). Normalizarlo en el servidor, como hace el adaptador, evitaría depender del cliente.
- **O2.** Los errores de validación de Pydantic devuelven 422 `INVALID_INPUT`, y otras validaciones del mismo tipo devuelven 400. Conviene unificarlos, aunque la web no depende de esto.
- **O3.** No hay limpieza de `user_session` vencidas ni de `login_attempt`. Él mismo lo declara.
- **O4.** `saved_schedule` ya referencia `snapshot_id`, lo que conserva la versión del catálogo con que se guardó. Es mejor que el esquema sugerido en el contrato: conviene mantenerlo.
