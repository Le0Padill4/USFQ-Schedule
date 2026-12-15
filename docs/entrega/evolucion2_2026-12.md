# Evolución 2 — informe final (14 y 15 de diciembre de 2026)

Alcance: el brief «USFQ Schedule — Evolución integral y actualización de producción». Todo entró por PR con el
CI en verde, sin desactivar ni borrar pruebas, y producción se actualizó con cada fusión (Vercel despliega
`main`). No se extrajo la oferta, no se usaron datos sintéticos en lugar de los reales, no se contrataron
servicios y no se reescribió el historial.

## 1. PR fusionados

| PR | Contenido | Commit en `main` |
|---|---|---|
| #73 | Migración `0007_plataforma`, opcional para desplegar (`/ready` informa `plataforma`) | `2a8370d` |
| #74 | Cuentas: sesiones, exportación, eliminación, códigos de recuperación, privacidad y términos | `86b50c1` |
| #75 | «Mi plan de carrera»: proyección orientativa y escenarios guardados | `5880fdd` |
| #76 | Comparador de horarios (duplicar, editar) y Gastón avanzado | `e38379b` |
| #77 | Panel de administración por rol, reportes de estudiantes, auditoría y validación en seco | `d868385` |
| #78 | PWA instalable sin datos privados en caché, modo oscuro AA y español/inglés | `65ae8f5` |
| #79 | Recordatorio `.ics` opcional, reporte de error con consentimiento e importación autorizada de períodos | `4dc0747` |
| #80 | Documentación (README, API, estado, este informe) y release v2.0 | ver el PR |

## 2. Pruebas (resultados reales)

- `ruff check .`: sin errores.
- Suite sin dependencias (lo mismo que los jobs mínimos de CI): **372 pruebas OK**, sin omitidas.
- **E2E con Playwright** y el adaptador de desarrollo, en local con Edge y en CI con Chromium (i3-web). Todos en
  verde:
  - `test_web_cuentas`, `test_asistente`, `test_gaston`, `test_gaston_b4`, `test_generador_b3`, `test_ux_b5`;
  - `test_flujo_completo`, `test_cuentas_plataforma`, `test_plan_carrera`, `test_comparador`;
  - `test_admin_reportes`, `test_pwa_tema`, `test_recordatorios_errores`, `test_transicion_rutas`.
- **Integración con PostgreSQL 16** (`integration_tests/`, job `u2-postgres` con `alembic upgrade head`): en
  verde, incluidas las pruebas nuevas `test_plataforma_0007`, `test_cuentas`, `test_cuentas_api`,
  `test_planes`, `test_admin` y `test_funciones_plataforma`. No hay PostgreSQL local; estas pruebas corren
  solo en CI.
- **E2E contra FastAPI y PostgreSQL reales con HTTPS** (`browser-postgres`): en verde. Con el certificado de
  prueba, Chromium rechazaba el service worker. El navegador de prueba acepta ahora ese certificado, así que la
  PWA también se prueba contra el backend real.

Fallos de CI encontrados y corregidos (no se desactivó nada):

| Fallo | Causa | Corrección |
|---|---|---|
| Pruebas omitidas en el job mínimo | Necesitaban dependencias | Movidas a `integration_tests/` |
| Carrera en el E2E del comparador | El nombre se leía antes de que cargara | Se espera a que cargue |
| Validación en seco del panel sin el servidor de desarrollo | Importaba SQLAlchemy al cargar el módulo | Importación diferida y prueba de regresión sin dependencias |
| Contenedor MCP | Le faltaba un módulo | Constante duplicada, con una prueba que exige que coincidan |
| Errores de consola por el service worker en el E2E con HTTPS | Certificado autofirmado de prueba | El navegador de prueba acepta ese certificado |

## 3. Producción (verificado el 15 de diciembre de 2026, 00:30 UTC)

- `GET /ready` responde 200: `{"status":"ready","entorno":"production","solo_lectura":false,"periodo":"202620",
  "snapshot":3,"fuente":"authorized","plataforma":false}`. Las 66 mallas y los 1181 NRC reales siguen
  publicados sin cambios.
- `GET /api/v1/admin/status` sin sesión responde 401: la versión nueva está desplegada.
- PWA, comprobada en Edge real contra producción, sin iniciar sesión:
  - `sw.js` (v2) se sirve con `Cache-Control: no-cache` y el manifiesto como `application/manifest+json`;
  - el service worker se activa y controla la página;
  - la caché guarda 23 recursos públicos y **0 respuestas de `/api/`**;
  - sin conexión, la estructura carga y aparece el aviso «Sin conexión».
- En el navegador integrado de la app de escritorio el service worker no se registra («unknown error»).
  Este equipo tiene un antivirus que intercepta HTTPS. El mismo sitio funciona en Edge, así que no es un fallo
  del producto.

## 4. Bloqueos reales (necesitan credenciales o acciones que no tengo)

1. **Aplicar `0007_plataforma` en Supabase** y volver a ejecutar `persistence/sql/rol_api.sql` si la API usa
   `usfq_api`. No tengo la URL del dueño de la base. Pasos en
   [`../despliegue.md`](../despliegue.md#aplicar-la-0007-y-nombrar-administradores). Hasta entonces responden
   `503 FEATURE_NOT_READY`: los códigos de recuperación, los escenarios guardados del plan, los reportes y el
   panel de administración. Todo lo demás funciona, incluida la proyección del plan.
2. **Nombrar al primer administrador**, como dueño y con un usuario existente:
   `INSERT INTO app_role(user_id, role) SELECT id, 'admin' FROM app_user WHERE username = '<usuario>';`
3. **`CRON_SECRET`:** con 1 y 2 hechos, el panel muestra si está configurado (`configuracion.cron_secret`).
   Si dice «No», hay que crearlo en Vercel para que corra la purga diaria.
4. **Borrar la cuenta sintética de verificación** `prueba.mallas66.i1`:
   `DELETE FROM app_user WHERE username = 'prueba.mallas66.i1' RETURNING id;`
5. **Mallas 1ADG, 1PMP, 2EDU y 2PER:** la malla digital oficial volvió a responder HTTP 500 el 15 de diciembre de
   2026 a las 00:32 UTC, con una sola petición por código. Siguen sin malla y no se inventan. Cuando la fuente
   responda, se regeneran con `scripts/mallas/` y se republican.
