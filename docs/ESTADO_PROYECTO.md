# Estado del proyecto

## v4.5 · Diseño de la agenda

La revisión visual usa la caché pública `usfq-schedule-v4.5-agenda`. Conserva el motor y la API.
Las miniaturas aplican la escala del grupo de propuestas y los accesos diarios respetan el patrón
semanal del horario principal. Se documentan en el [manual](manual_v3.md) y el [sistema de diseño](sistema_diseno.md).

Pruebas locales con datos sintéticos antes de integrar

- Pasaron los recorridos de navegación, horarios y progreso con Chromium y WebKit de Playwright 1.63.
- En la auditoría con FastAPI, PostgreSQL 16 y Chromium, 328 combinaciones de vistas, anchos y temas
  terminaron sin hallazgos automáticos ni desbordes. Quedaron comprobaciones manuales en 248.
  Los tamaños de pantalla son simulados.

## v4.1 a v4.5 · Uso desde el celular

El [historial](../CHANGELOG.md) y el [manual](manual_v3.md#desde-el-celular) describen los cinco
incrementos. Se distribuyen juntos con la caché pública `usfq-schedule-v4.5-movil`. La API privada
de horario principal reutiliza la tabla de preferencias existente. El esquema sigue en
`0012_perfil_doble`. No se requiere importar datos, cambiar permisos ni añadir servicios.

Verificación local con datos de prueba antes de integrar

- Pasaron 442 pruebas de Python, 13 comprobaciones HTTP contra el adaptador, 85 de integración
  con PostgreSQL 16 y 67 de JavaScript. La cobertura de PAA fue del 82 % y Ruff pasó.
- Los recorridos de primer ingreso, generador, malla y horario principal se probaron a tamaños
  simulados en Chromium y WebKit. Las pruebas nuevas se ejecutan en el flujo de CI de la web.
- En el control de accesibilidad local con FastAPI, Chromium y axe se revisaron 328 combinaciones.
  No se detectaron infracciones ni desbordes y 246 combinaciones requieren alguna revisión manual.
  Las pruebas no acreditan conformidad completa ni incluyen un dispositivo físico.

## Dos mallas en el perfil y simplificación móvil

**Perfil → Mis carreras** guarda una segunda malla compatible. Panel y Malla presentan el avance
de cada una. El generador abre la pareja guardada y permite hacer simulaciones independientes.
La revisión aditiva `0012_perfil_doble` guarda la pareja activa, una revisión y el historial privado
de aprobadas exclusivas. Véanse la [guía](manual_v3.md#guardar-una-segunda-carrera-y-ver-las-dos-mallas)
y el [procedimiento de despliegue](despliegue.md).

Verificación local previa al PR, con datos sintéticos y el catálogo de desarrollo.

- `python scripts/run_unittest_ci.py` bajo coverage pasó 442 pruebas con un 83 % en el alcance de PAA.
- `python -m unittest discover -s integration_tests -v` pasó 84 pruebas con PostgreSQL 17.
- `node --test tests/*.mjs` pasó 66 pruebas. `python -m ruff check .` pasó.
- `python tests/e2e/test_perfil_doble.py /tmp/capturas` recorrió perfil, recarga, avance de ambas mallas, transferencia de visita y generador. Chromium y WebKit cubrieron el recorrido en dimensiones simuladas. Se agregó `test_panel_ligero.py` para el panel y los accesos móviles.
- `test_accesibilidad_v3.py` con axe y FastAPI local revisó 320 combinaciones sin infracciones detectadas ni desbordes. En 240 hubo elementos que la herramienta dejó para revisión humana. No acredita conformidad completa ni una prueba en teléfono físico.

## Horarios de doble carrera

El [generador de dos carreras](manual_v3.md#armar-un-horario-de-doble-carrera) admite visitas
y cuentas. Las materias compartidas compatibles cuentan una vez. El guardado, la lectura y la
exportación privada requieren `0011_horario_doble` antes de promover esta versión.
La oferta y las mallas provienen del catálogo ya cargado.

Verificación local del cambio con datos de prueba, 26 de diciembre de 2026.

- `python scripts/run_unittest_ci.py` bajo coverage pasó 438 pruebas, con 83 % de cobertura de ramas y líneas en el alcance de PAA.
- `python -m unittest discover -s integration_tests -v` pasó 79 pruebas en PostgreSQL 17. En una base desechable también se comprobó el ciclo de Alembic desde la base hasta 0011, el descenso y la nueva subida.
- `node --test tests/*.mjs` pasó 59 pruebas. `python -m ruff check .` terminó sin hallazgos.
- `python tests/e2e/test_horario_doble.py /tmp/capturas` pasó en Chromium con el adaptador local y con FastAPI y PostgreSQL sintéticos. Con `AXE_CORE_JS` se revisaron 24 estados por servidor en claro y oscuro, a 320, 390, 768 y 1280 px. WebKit pasó el mismo recorrido funcional con FastAPI, añadiendo `webkit` como segundo argumento. Son pruebas de navegador con dimensiones simuladas.

## v4.0 · 26 de diciembre de 2026

Las entregas [3.1](entrega/release_v3.1.md) y [3.3](entrega/release_v3.3.md) se integraron mediante
los PR #83 y #84. La [4.0](entrega/release_v4.0.md) requiere 0010_semestre. Las revisiones
aditivas preservan el catálogo de 66 mallas y 1.181 NRC del período histórico 202620.
Revisa la [operación](despliegue.md) y los [límites del calendario y los cálculos](semestre_v4.md).

## v3.0 · 26 de diciembre de 2026

El PR #81 incorporó la preparación del esquema privado y la infraestructura. La producción
se verificó con la migración 0007 aplicada, snapshot 4 y 1.181 NRC conservados. El cambio
curricular corresponde a 1ARM. Las secciones anteriores de este documento reflejan el estado
en su fecha de publicación.

- [Cambios y límites](../CHANGELOG.md), [manual](manual_v3.md) y [notas de la versión](entrega/release_v3.0.md).
- [Cotejo oficial](evidencias/catalogo_v3_2026-12-26.md), [motor y referencia](motor_v3.md), [planificación](estudios_v3.md).
- [Migraciones y operación](despliegue.md) y [evidencia de capacidad](infraestructura_v3.md).
- La segunda entrega requiere 0008 para enlaces y actividad. Verificar la revisión en PostgreSQL
  además de comprobar la plataforma en `/ready`. Los permisos administrativos se conceden
  individualmente a cuentas identificadas. No registrar nombres ni credenciales aquí.

## Evolución 2 (14 y 15 de diciembre de 2026) — v2.0

- **Fusionado en `main`:**
  - #73 migración `0007`;
  - #74 cuentas;
  - #75 «Mi plan de carrera»;
  - #76 comparador y Gastón avanzado;
  - #77 panel de administración y reportes;
  - #78 PWA, modo oscuro e inglés;
  - #79 recordatorio `.ics`, reporte de error con consentimiento e importación autorizada de períodos;
  - #80 documentación y release.
- **Informe con pruebas reales y bloqueos:** [`entrega/evolucion2_2026-12.md`](entrega/evolucion2_2026-12.md).
  **Release:** [`entrega/release_v2.0.md`](entrega/release_v2.0.md).
- **Producción:** corre `main` y `/ready` responde 200 con el snapshot 3 (66 carreras). Las funciones que
  necesitan `0007` responden `503 FEATURE_NOT_READY` hasta que I2 aplique la migración (`"plataforma": false`).
  El resto funciona.

## Publicación de las 66 mallas (14 de diciembre de 2026)

- **Producción:** publicadas el 14 de diciembre de 2026 por I2 (snapshot 3). `/api/v1/careers` devuelve 66 carreras, y la oferta (1181 NRC, 352 docentes, 1182 bloques) es idéntica a la anterior según su huella pública.
- **Procedimiento y verificación:** [`publicacion_66_mallas.md`](publicacion_66_mallas.md).
- **Cobertura por carrera** con la oferta de producción: [`mallas_cobertura_produccion.md`](mallas_cobertura_produccion.md).

## Evolución integral (13 de diciembre de 2026)

Seis PR apilados: #65 (B1 infraestructura y seguridad) → #66 (B2 mallas de 66 carreras)
→ #67 (B3 generador) → #68 (B4 Gastón) → #69 (B5 UX/UI) → #70 (flujo completo y documentación).
- **#65 a #70 están fusionados en `main`** (13 de diciembre de 2026).
- **Estado real, pruebas, CI y acciones pendientes de I2:** [`entrega/evolucion_integral_2026-12.md`](entrega/evolucion_integral_2026-12.md).
- **Producción (verificado el 14 de diciembre de 2026, 01:14 UTC):** corre el B5 y `/ready` responde 200. I2 aplicó la 0006 en la base de producción; hasta entonces `/ready` respondía `503 SCHEMA_NOT_READY` y fallaba la lista de horarios guardados.
- **Después:** las 66 mallas se publicaron el 14 de diciembre de 2026 (ver arriba) y se probaron con una cuenta sintética. Ver [`despliegue.md`](despliegue.md).

## Versión v1.0 (histórico)

**Actualizado:** 8 de diciembre de 2026. La versión **v1.0** está fusionada en `main` (`dad7611`, #62).

## Estado

- **Producto:** completo dentro del alcance congelado de PAA.
  - Cuentas y progreso persistente en PostgreSQL.
  - Malla con prerrequisitos.
  - Oferta real 202620 con docentes, aulas y cupos.
  - Componentes vinculados, restricciones y materias de 0 créditos.
  - Generador Top-K y horarios guardados.
  - Gastón y servidor MCP de solo lectura.
  - Agent Skill.
- **Integración:** #62 fusionó `release/v1.0` en `main` el 8 de diciembre de 2026, con la aprobación de Le0Padill4. Los 13 checks del PR terminaron en verde, y también los 5 workflows que se ejecutan con cada push a `main`. Ver [`../evidencias/README.md`](../evidencias/README.md).
- **Requisitos del enunciado:** contrastados con el PDF oficial `Proyecto_Final.pdf` en [`entrega/matriz_paa.md`](entrega/matriz_paa.md), que incluye la lista de comprobación de la sección 11.
- **Producción:** <https://usfq-schedule.vercel.app/>, administrada por I2. I2 está actualizando el despliegue con el catálogo real; la verificación final de la versión desplegada queda a su cargo.
- **Release v1.0:** el tag `v1.0` y el release con su artefacto **no están publicados**. Requieren la aprobación de ambos integrantes. Ver [`entrega/release_v1.0.md`](entrega/release_v1.0.md).

## Comandos disponibles

| Qué | Comando |
|---|---|
| Web en modo desarrollo | `USFQ_DEV=1 python scripts/dev/servidor_dev.py --puerto 8780` |
| Stack completo | `docker compose -f compose.u4.yml up -d --build --wait` (ver README) |
| Pruebas | `python scripts/run_unittest_ci.py`; `python -m unittest discover -s integration_tests` (requiere `USFQ_TEST_DATABASE_URL`); `python tests/e2e/*.py` |
| MCP | `USFQ_MCP_DATABASE_URL=... python -m servidor_mcp` |
| Linter | `ruff check .` |

**Resultados verificados:** [`calidad.md`](calidad.md) y [`entrega/release_v1.0.md`](entrega/release_v1.0.md).
**Cumplimiento de la rúbrica:** [`entrega/matriz_paa.md`](entrega/matriz_paa.md).
