# USFQ Schedule v1.0 — notas del release (borrador preparado)

**Estado: preparado, NO publicado** (8 de diciembre de 2026). Pasos para publicarlo:
1. ~~fusionar `release/v1.0` en `main`, con la revisión de I2~~: **hecho** en #62 (`dad7611`), aprobado por Le0Padill4;
2. ~~CI en verde en `main`~~: **hecho**, con los 5 workflows de `main` en verde sobre `dad7611` (ver [`../../evidencias/README.md`](../../evidencias/README.md));
3. la aprobación de ambos integrantes para crear el tag y el release: **pendiente**.

**Tag propuesto:** `v1.0` sobre el commit de `main` que se publique; si se fusionan más PR de documentación antes, se etiqueta el último, con el CI en verde. El enunciado pide publicar el release «con el artefacto de la aplicación» (sección 7).

## Resumen

USFQ Schedule es un planificador académico para 1CMP y 1MAC de la USFQ, con el catálogo real del período 202620:
- **Cuentas y progreso:** cuentas con progreso persistente en PostgreSQL.
- **Malla y oferta:** malla con prerrequisitos explicados; NRC reales con docentes, aulas y cupos; componentes vinculados por «Agrupado con» y restricciones.
- **Generador:** materias de 0 créditos y Top-K de horarios con preferencias y puntaje firmado.
- **Gastón:** compañero académico sin modelo de lenguaje.
- **Herramientas para agentes:** un servidor MCP de solo lectura y un Agent Skill para validar catálogos.

## Funcionalidades

| Área | Detalle |
|---|---|
| Cuentas | Registro, inicio y cierre de sesión, cambio de contraseña; Argon2id, cookie segura, CSRF y Origin |
| Progreso | Carrera, aprobadas, inglés, exoneraciones, equivalencias y preferencias |
| Catálogo | Snapshots publicados por el importador transaccional; modos `authorized` (funcional) y `synthetic` (CI) |
| Planificación | Elegibilidad con motivos, componentes vinculados, restricciones, 0 créditos, generación Top-K (óptima o parcial), validación y guardado |
| Gastón | Saludos y charla con variantes, 22 FAQ con fuentes, consultas académicas con sesión, contexto ligero, mascota flotante accesible |
| MCP | 8 herramientas de solo lectura por stdio; rol `usfq_mcp_lectura`; concurrencia acotada |
| Agent Skill | `usfq-catalog-validator` |
| Seguridad (nuevo en v1.0) | Rol `usfq_api` de mínimo privilegio; FastAPI 0.135.4 con Starlette 1.10.0 (0 vulnerabilidades conocidas) |

## Resultados de pruebas (rama candidata, 3 de diciembre de 2026)

| Suite | Resultado |
|---|---|
| `scripts/run_unittest_ci.py` | 263 OK |
| `integration_tests/` (PostgreSQL 16) | 28 OK |
| Aceptación HTTP contra FastAPI + PostgreSQL | 13/13 |
| E2E de Playwright con el adaptador | `test_gaston`, `test_asistente`, `test_web_cuentas` y `test_transicion_rutas` OK |
| E2E contra FastAPI + PostgreSQL (modo autorizado y rol `usfq_api`) | `test_web_cuentas` y `test_asistente` OK |
| MCP | Conformidad 17 casos; concurrencia 5/5; protocolo 14/14 contra PostgreSQL |
| Cobertura de ramas (alcance de `paa-calidad`) | 80,0 % |
| Ruff | Sin errores |
| `pip-audit` | 0 vulnerabilidades conocidas |
| CI del PR definitivo (#62) | 13/13 checks en verde, incluidos `U2 PostgreSQL integration`, `U4 real backend E2E` y `Web con cuentas (e2e)` |

## Artefacto

Lo genera el pipeline: el workflow [`artefacto.yml`](../../.github/workflows/artefacto.yml) ejecuta `scripts/entrega/empaquetar.sh`. También se puede generar a mano con `bash scripts/entrega/empaquetar.sh <commit> [directorio]`.
- **Contenido:** un ZIP con todos los archivos versionados del commit y su suma SHA-256. La web no tiene paso de compilación, así que el build web son esos archivos.
- **Exclusiones:** el script **no** incluye `.env`, credenciales, `data/privado/`, bases de datos ni el catálogo autorizado, y falla si detecta uno de esos archivos.
- **Nombre:** `usfq-schedule-<versión>-<sha de 12 caracteres>.zip`. La versión sale de `USFQ_VERSION` (por defecto `v1.0`); el workflow usa el nombre del tag.

| Cuándo | Qué hace el workflow |
|---|---|
| Cada PR y ejecución manual | Genera el ZIP, verifica la suma y los archivos clave, y lo sube como artefacto del run (30 días) |
| Push de un tag `v*` o release publicado | Además adjunta el ZIP y su `.sha256` al release del tag; si el release no existe, crea un borrador |

| Artefacto | Commit | SHA-256 |
|---|---|---|
| `usfq-schedule-v1.0-<sha>.zip` | El commit de `main` que se etiquete `v1.0` | Lo publica el workflow en el archivo `.sha256` del release |

**Para publicar:** crear el tag `v1.0` sobre el commit aprobado de `main` (por ejemplo, con `gh release create v1.0 --target main --notes-file …`). El workflow adjunta el artefacto al release.

**Instrucciones.**
- **Instalación:** las del `README.md` (modo desarrollo, Docker Compose o API con un PostgreSQL existente).
- **Catálogo real:** se carga desde una fuente autorizada con `python -m persistence.import_cli --catalog-mode authorized ...`. Ver el README y `docs/privacidad_docentes.md`.

### Artefacto del candidato

El workflow genera un artefacto en cada PR. El primero fue `usfq-schedule-v1.0-db611c822cf0.zip` (4,9 MB) en el [run 48122811268](https://github.com/Le0Padill4/USFQ-Schedule/actions/runs/48122811268) de #64. El artefacto del release es el que el workflow adjunta al crear el tag `v1.0`.

## Créditos

- **PAA:** Le0Padill4 (I2) y Soaks2112 (I1).
- **Estructuras de Datos:** Le0Padill4, Soaks2112 y josef3883 (Jose Francisco Diaz).
- **Terceros y exclusiones:** `NOTICE.md` y `docs/licencias_y_procedencia.md`.
- **Asistencia de IA:** `docs/bitacora_ia.md`.

## Limitaciones conocidas

- **No es oficial:** confirmar NRC, cupos y prerrequisitos en el sistema de la USFQ.
- **Snapshot:** la oferta es del 3 de diciembre de 2026. Falta el archivo histórico de 1.164 NRC para cotejarlo por NRC.
- **«Agrupado con»:** se interpreta de forma empírica. Los correquisitos y equivalencias que no están en las fuentes no se acreditan.
- **Gastón:** usa reglas y no entiende negaciones complejas ni varias consultas a la vez.
- **MCP:** no recibe preferencias en `generate_schedules`, y el HTTP remoto está deshabilitado.
- **Rol `usfq_api`:** la adopción en Compose y en producción está pendiente de I2.
- **Purga de sesiones:** no está programada.
- **Licencia:** MIT propuesta; requiere la aprobación de todos los titulares.
- **Mascota:** la procedencia del GIF está sin documentar.
- **Video de respaldo:** no existe todavía.
