# Evolución integral de USFQ Schedule: informe consolidado

**Fecha:** 13 de diciembre de 2026 · **Base:** `main` en `dad7611` (v1.0, PR #62)
**Estado real:**
- **#65 a #70 están fusionados en `main`.** #65 a #69 se fusionaron el 13 de diciembre de 2026 entre las 20:49 y las 21:16 UTC; I2 fusionó #70 a las 22:05 UTC (`09f56e2`).
- **Incidente, ya resuelto:** al desplegar B2 a B5 (`14abf38`), la base de producción seguía en `0004_users`.
  - **Síntomas:** `/ready` respondía `503 SCHEMA_NOT_READY`, y la lista de horarios guardados fallaba porque su consulta usa `catalog_snapshot.offer_digest`, la columna de la 0006.
  - **Datos:** no se perdió nada; el despliegue no escribe en la base.
  - **Solución:** I2 aplicó la 0006 en la base de producción.
- **Verificación externa (14 de diciembre de 2026, 01:14 UTC, solo lecturas):**
  - `/health` y `/ready` responden 200 con el código del B5, que sirve `/js/ics.js` y devuelve `verificacion` en `/api/v1/careers`;
  - `/ready` comprueba en cada petición que exista `offer_digest`.
- **Pendiente (sección 4):** confirmar `alembic_version`, roles, `CRON_SECRET`, republicación de mallas (`/api/v1/careers` devuelve 2 carreras de las 66) y prueba con cuenta sintética.

## 1. Resumen

| Bloque | PR | Rama | Pruebas unitarias (`run_unittest_ci`) | CI al cierre |
|---|---|---|---|---|
| — | — | `main` | 263 OK (línea base) | — |
| B1 Infraestructura y seguridad | [#65](https://github.com/Le0Padill4/USFQ-Schedule/pull/65) | `evolucion/b1-infra-seguridad` | 276 OK (también en `main` tras fusionar) | En verde · **fusionado** |
| B2 Mallas de 66 carreras | [#66](https://github.com/Le0Padill4/USFQ-Schedule/pull/66) | `evolucion/b2-mallas-multicarrera` | 299 OK | **Fusionado** (`585ca98`), corrección de CI en `d3a07e8` |
| B3 Generador | [#67](https://github.com/Le0Padill4/USFQ-Schedule/pull/67) | `evolucion/b3-generador` | 319 OK | **Fusionado** (`aec62bb`), corrección de CI en `f109340` |
| B4 Gastón | [#68](https://github.com/Le0Padill4/USFQ-Schedule/pull/68) | `evolucion/b4-gaston` | 336 OK | **Fusionado** (`cc79819`) |
| B5 UX/UI | [#69](https://github.com/Le0Padill4/USFQ-Schedule/pull/69) | `evolucion/b5-ux` | 343 OK | **Fusionado** (`14abf38`), correcciones de CI en `647c1c0` y `536baed` |
| Flujo completo y documentación | [#70](https://github.com/Le0Padill4/USFQ-Schedule/pull/70) | `evolucion/b6-flujo-docs` | 343 OK | **Fusionado** por I2 (`09f56e2`) |

- **Pruebas unitarias:** los conteos son de ejecuciones locales (Windows, Python 3.13.9). Ninguna prueba se eliminó ni se omitió: el ejecutor de CI falla si hay omitidas.
- **CI:** el estado viene de la consulta al cerrar el informe. El estado vigente es el que muestra cada PR.
- **Fallos de CI corregidos durante la evolución, sin eliminar pruebas:**
  - #66, job MCP: el importador rechazaba el catálogo de 66 carreras;
  - #67, `postgres`: la equivalencia comparaba `duracion_ms`;
  - #69, `web-e2e` y `browser-postgres`: dos `.lista` en el panel, una espera faltante en la E2E y el desborde móvil con fuentes de Linux.

## 2. Entregas por bloque

### B1 · Infraestructura y seguridad (#65)

- **Cambios:**
  - los previews de Vercel no escriben en la base de producción (`api/entorno.py`);
  - observabilidad con `X-Request-ID` y logs con allowlist de campos;
  - encabezados de seguridad y CSP;
  - RLS y roles mínimos (`usfq_api`, importador, MCP), migraciones 0005 y 0006;
  - purga programada protegida con `CRON_SECRET`.
- **Commits:** `c96203f`, `144e5c1`, `848474b`.
- **Documentación:** `docs/seguridad.md`, `docs/despliegue.md`, `spec/features/infra_seguridad.feature`.
- **Limitación:** no se probó contra Supabase real. La integración con PostgreSQL corre en CI (`u2-postgres.yml`).

### B2 · Mallas multicarrera (#66)

- **Cambios:**
  - extracción de las **mallas curriculares** públicas de 66 carreras de grado con `scripts/mallas/`: secuencial, espera de al menos 1 s, caché y sin sesión;
  - **no se volvió a extraer la oferta** (NRC, docentes, aulas, horarios ni cupos);
  - multicarrera en servicios, API, MCP y web;
  - mallas con carga perezosa (`MallasPerezosas`);
  - importador con `--reutilizar-oferta-publicada` y `CARRERA_EN_USO`.
- **Procedencia:** 2 mallas verificadas a mano (1CMP, 1MAC) y 64 extraídas automáticamente, rotuladas así en todas las capas.
- **Validador:** `usfq-catalog-validator` da 0 errores y 40 advertencias.
- **Commits:** `574a1d7` y `d3a07e8`. El segundo corrigió el fallo del job MCP: el importador rechazaba `req_original` y los nombres vacíos. Ahora una materia sin nombre publicado se rotula «(sin nombre publicado)» con su aviso.
- **Documentación:** `docs/mallas_importacion.md`, `docs/fuentes_academicas.md`, `docs/u2_importacion.md`, `docs/benchmarks_catalogo.md`, `spec/features/mallas_multicarrera.feature`.
- **Limitación:** las 64 mallas automáticas pueden tener errores de lectura y requisitos no interpretables. Esos requisitos se tratan como **desconocidos**, nunca como «sin requisitos».

### B3 · Generador (#67)

- **Cambios:**
  - hora de entrada y salida, y docentes preferidos o a evitar, cada uno como obligatorio o como preferencia;
  - horarios variados;
  - tiempo máximo con resultado parcial y su motivo;
  - cancelación desde la web;
  - resumen por horario;
  - sugerencias de infactibilidad, cada una verificada y aplicada solo con clic;
  - alternativas en el constructor y en los horarios guardados.
- **Rendimiento:** en los escenarios de v1.0 los nodos y los horarios son los mismos. El detalle está en [`benchmarks_generador_b3.md`](../benchmarks_generador_b3.md) (i7-10510U).
- **Commits:** `85ccc63` y `f109340`. El segundo corrige la prueba de equivalencia memoria/PostgreSQL, que comparaba `duracion_ms`, una medición del reloj.
- **Documentación:** `docs/api.md`, `docs/CONTRATOS_INTEGRACION.md`, `spec/features/generador_personalizado.feature`.
- **Limitación:** el benchmark es de una sola máquina, con una variación de ±4 % entre rondas.

### B4 · Gastón (#68)

- **Identidad:** se conserva igual: cerdito rosado, saco rojo, logo del dragón, mascota flotante y 7 estados con movimiento reducido.
- **Cambios:**
  - responde sobre las 66 carreras: por colegio, código o nombre, semestre con seguimiento, créditos comparados con el total publicado, y procedencia con la fuente;
  - si el requisito de una materia cambia entre carreras, lo dice;
  - ante carreras homónimas o nombres repetidos, pregunta con botones;
  - planifica con hora de entrada y salida, «de preferencia» y opciones variadas;
  - convierte las sugerencias del generador en botones cuya consulta pide exactamente ese cambio (ida y vuelta probada en 1500 casos).
- **Sin modelo de lenguaje.** El contexto personal sale solo de la sesión.
- **Commit:** `24dc67e`.
- **Pruebas:**
  - `tests/test_b4_gaston.py` (17 pruebas);
  - E2E `tests/e2e/test_gaston_b4.py`;
  - prueba de FastAPI con `contexto` forjado (422), solo en CI.
- **Limitaciones:**
  - la interpretación es por reglas, sin comprensión general del lenguaje;
  - la oferta publicada es la del alcance v1.0 (631 secciones), así que Gastón describe cualquier malla pero solo planifica con esa oferta. La cobertura por carrera está en `docs/mallas_importacion.md`.

### B5 · UX/UI (#69)

- **Sistema de diseño:** tokens, contraste AA de 15 pares verificado por prueba y `docs/sistema_diseno.md`.
- **Onboarding:** búsqueda por nombre o código sin tildes y por colegio, más la ficha de la malla con versión, procedencia y fuente.
- **Versión de la malla:** se muestra, pero no se elige. El catálogo publica una sola versión por carrera y no se inventaron otras.
- **Panel:** período y avance por semestre.
- **Malla:** búsqueda y manejo del foco.
- **«Oferta y docentes»:** vista nueva de solo consulta.
- **Calendario:** exportación `.ics` con fechas que escribe el estudiante.
- **Estados:** error con reintento y aviso sin conexión.
- **Accesibilidad:** enlace de salto, modal accesible y calendario con alternativa textual.
- **Correcciones:** dos desbordes móviles que ya existían.
- **Sin framework ni dependencias nuevas.**
- **Commits:** `ddc619c`, `647c1c0` y `536baed`. Los dos últimos corrigen fallos del CI de #69:
  - el panel tenía una segunda `.lista`, y `test_restart_real` (contra PostgreSQL) chocaba con el modo estricto de Playwright al pasar a «Mis horarios»;
  - `test_ux_b5` contaba opciones del perfil antes de que la vista se pintara;
  - en Linux, con fuentes más anchas, la fila de estadísticas del panel desbordaba 5 px a 375 px (regla `1fr 1fr 1fr` de v1.0). Ahora usa `minmax(0, 1fr)`, y `test_ux_b5` repite la medición móvil con una fuente ancha para detectarlo también en Windows.
- **Pruebas:** `tests/test_b5_diseno.py` (7 pruebas) y E2E `tests/e2e/test_ux_b5.py`.
- **Limitación:** la accesibilidad se comprobó con heurísticas automáticas, no con una auditoría con lector de pantalla ni con axe-core. **No se afirma conformidad WCAG completa.**

### Flujo completo y documentación (#70)

- **E2E `tests/e2e/test_flujo_completo.py`:** visitante pregunta a Gastón → registro → onboarding con búsqueda → panel → malla → clases y NRC con componente vinculado → oferta y docentes → generar sin viernes y guardar → mis horarios y `.ics` → Gastón con sesión (cruces del horario guardado, plan con hora de salida y guardado confirmado) → recarga → salir.
- **Documentación:** `docs/arquitectura.md`, `docs/ESTADO_PROYECTO.md`, `docs/CONTRATOS_INTEGRACION.md` (B4 y B5), `docs/seguridad.md` (B3 a B5), `AGENTS.md` y este informe.

## 3. Verificación realizada (local)

| Qué | Resultado |
|---|---|
| `python scripts/run_unittest_ci.py` | 343 OK en B5 y B6 |
| Jobs mínimos sin SQLAlchemy ni FastAPI (simulación) | 336 OK en B4. En B5 las 7 pruebas nuevas solo usan la biblioteca estándar |
| `python -m unittest tests.aceptacion.test_api_http` | OK (B3 y B4) |
| `ruff check .` | Sin errores en cada bloque |
| E2E con Edge (Chromium de Playwright no está instalado localmente) | Todas OK en el estado final: `test_web_cuentas`, `test_asistente`, `test_gaston`, `test_generador_b3`, `test_gaston_b4`, `test_ux_b5`, `test_transicion_rutas` y `test_flujo_completo` |
| Benchmark del generador | Documentado en `benchmarks_generador_b3.md` |

**No se ejecutó localmente:**
- Integración con PostgreSQL (`integration_tests/`): no hay PostgreSQL ni Docker. Corre en `u2-postgres.yml`.
- `node --check`: no hay Node. Corre en `i3-web.yml`, y la sintaxis también queda cubierta porque el navegador carga los módulos en las E2E.
- E2E contra el backend real (`u4-e2e-real.yml`).
- Ninguna prueba contra producción.

## 4. Acciones para I2

Vercel despliega `main` al fusionar un PR. Los bloques B1 a B5 ya están en `main`. Las migraciones de Supabase se ejecutan aparte según [`../despliegue.md`](../despliegue.md).

**Estado al 14 de diciembre de 2026, 01:14 UTC:**
- **Hecho:** la 0006 está en la base de producción (`/ready` en 200 con el B5).
- **Por confirmar:** que `SELECT version_num FROM alembic_version` devuelva `0006_oferta_equivalente`. Si la columna se añadió a mano, la 0005 (RLS) podría no estar aplicada.
- **Lo demás sigue pendiente.**

1. **Con #65 (B1, ya fusionado y desplegado):**
   - aplicar la migración **0005** en Supabase, a mano y con respaldo previo, siguiendo las comprobaciones antes y después de `docs/despliegue.md`. Activa RLS como defensa en profundidad; el código del B1 no la exige para arrancar;
   - definir `CRON_SECRET` en Vercel;
   - adoptar el rol `usfq_api` para la API (recomendado).
2. **Para dejar operativo el esquema que requiere #66 (B2):**
   - aplicar la migración **0006** después de la 0005. Desde B2, `/ready` comprueba el esquema. La ausencia de `offer_digest` hace que `/ready` devuelva `SCHEMA_NOT_READY` y afecta a los horarios guardados. **Hecho:** la columna existe en producción;
   - volver a ejecutar `persistence/sql/rol_importador.sql`.
3. **Tras actualizar el esquema, republicar las mallas sin tocar la oferta:**
   ```bash
   python -m persistence.import_cli --catalog-mode authorized --mallas public/data/mallas.json \
     --reutilizar-oferta-publicada 202620 --expected-courses @data/mallas/conteos.json
   ```
   En PowerShell, `'@data/mallas/conteos.json'` va entre comillas: `@` al inicio de un argumento es un operador.
4. **Verificar el despliegue:**
   - `/health` y `/ready` responden;
   - `/api/v1/careers` devuelve 66 carreras;
   - funcionan el registro, el onboarding con búsqueda, el generador y Gastón con una cuenta sintética;
   - el encabezado CSP está presente.

   Opcionalmente, crear una base o rama de Supabase para previews, que hoy son de solo lectura por diseño.
5. **Opcional:** auditar la accesibilidad con un lector de pantalla y decidir si se incorpora axe-core en CI, que sería una dependencia nueva.

## 5. Restricciones respetadas

- **Infraestructura:** Vercel y Supabase siguen como base. No hay homelab, Tailscale ni servidores personales, y Docker queda solo para desarrollo y pruebas.
- **Scraping:** solo de las mallas curriculares públicas. No se volvieron a extraer NRC, docentes, aulas, horarios, lugares ni cupos.
- **Datos:**
  - el catálogo real se mantiene y `public/data/` conserva los docentes seudonimizados;
  - las cuentas de prueba son sintéticas;
  - no se registraron secretos ni datos académicos privados.
- **Repositorio:** no se reescribió el historial. Los commits y los PR conservan la autoría de cada integrante.
- **Costos y producción:** no hay servicios de pago ni modelo de lenguaje, y producción no se tocó.
- **Pruebas y PR:** ninguna prueba se eliminó para obtener CI en verde. Las dos aserciones de `tests/test_b2_multicarrera.py` que cambiaron en el B4 se adaptaron al nuevo comportamiento, que cita todas las carreras.
- **Seguridad:** no se afirma que el sistema sea completamente seguro. Los riesgos residuales están en `docs/seguridad.md`.
