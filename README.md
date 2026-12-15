# USFQ Schedule

Planificador académico para estudiantes de grado de la Universidad San Francisco de Quito. Nació para **Ingeniería en Ciencias de la Computación (1CMP)** e **Ingeniería en Matemáticas Aplicadas y Computación (1MAC)**, cuyas mallas están verificadas a mano. Desde el bloque 2 (2026-12-13) incluye las mallas públicas de **66 carreras**; las otras 64 se extrajeron automáticamente de la malla digital oficial y se marcan como tales (ver [`docs/mallas_importacion.md`](docs/mallas_importacion.md)). La cobertura de cada carrera con los 1.181 NRC de producción está en [`docs/mallas_cobertura_produccion.md`](docs/mallas_cobertura_produccion.md), y el procedimiento para publicarlas en producción, en [`docs/publicacion_66_mallas.md`](docs/publicacion_66_mallas.md). La oferta cargada conserva su alcance de 19 áreas: que una materia no tenga NRC no significa que no se ofrezca. Se registran las materias aprobadas y la aplicación muestra:
- qué materias se pueden tomar y por qué otras siguen bloqueadas;
- qué NRC se ofertan y quién los dicta;
- los mejores horarios posibles, sin cruces y respetando las vinculaciones teoría-ejercicio-laboratorio.

Proyecto final de **Programación Asistida de Aplicaciones (CMP 3002, PAA)**, construido sobre el motor de **Estructuras de Datos** del mismo equipo. **No es un sistema oficial de la USFQ:** los NRC, cupos y prerrequisitos deben confirmarse en el sistema de la universidad antes de inscribirse.

> **Versión:** v1.0, fusionada en `main` el 8 de diciembre de 2026 (#62). El tag `v1.0` y el release con su artefacto están pendientes; ver [`docs/entrega/release_v1.0.md`](docs/entrega/release_v1.0.md).
> **Despliegue público:** <https://usfq-schedule.vercel.app/>. I2 está actualizando la versión definitiva en Vercel con el catálogo real; la verificación final de la versión desplegada queda a su cargo.

## Problema

Para armar un semestre hay que cruzar a mano:
- la malla, con prerrequisitos Y/O, casillas electivas y una secuencia de inglés de 0 créditos;
- la oferta del período, con NRC, componentes vinculados por «Agrupado con», restricciones por carrera, aulas y cupos;
- las preferencias personales: días libres, horas a evitar y docentes.

Un error se paga en la matrícula: un ejercicio que no corresponde a su teoría, un cruce o una materia sin el requisito cumplido.

## Funcionalidades

| Área | Qué hace |
|---|---|
| Cuentas | Registro, inicio y cierre de sesión, cambio de contraseña, sesión con cookie segura y CSRF; códigos de recuperación de un solo uso (sin correo), sesiones activas, exportación de datos, eliminación de la cuenta, aviso de privacidad y términos |
| Onboarding | Búsqueda entre las 66 carreras por nombre o código (sin tildes) y por colegio; versión, procedencia y fuente de la malla; búsqueda y «marcar semestre» en las aprobadas |
| Progreso | Carrera, materias aprobadas, nivel de inglés, exoneraciones y equivalencias, guardados en PostgreSQL; avance por semestre en el panel |
| Malla | Estado de cada materia (aprobada, habilitada, bloqueada, exonerada) con el motivo del bloqueo |
| Oferta | NRC reales del período 202620 con docente, horario, campus, edificio, aula y cupos; filtros por materia y docente; «Oferta y docentes» consulta toda la oferta (todas las carreras) y la ficha de cada docente con su calendario |
| Componentes | Teoría con su ejercicio o laboratorio compatible según «Agrupado con» |
| Restricciones | Restricciones de sección por carrera, publicadas por el catálogo |
| Materias de 0 créditos | Los niveles de inglés entran al generador sin romper el rango de 12 a 16 créditos |
| Generador | Top-K horarios sin cruces; días bloqueados, hora de entrada/salida y docentes como restricción **o** preferencia, huecos, horarios variados, resumen por horario, sugerencias verificadas cuando no hay horarios (se aplican solo con un clic), tiempo máximo y cancelación; resultado «óptimo verificado» o «parcial» con su motivo |
| Horarios guardados | Guardado con confirmación y puntaje firmado (HMAC); los horarios de un catálogo anterior se conservan como históricos; exportación a calendario `.ics` con recordatorio opcional, impresión, duplicar y editar en el constructor |
| Comparador | Compara 2 o 3 horarios guardados lado a lado: créditos, días, huecos, entrada y salida, docentes, preferencias cumplidas y una explicación de las diferencias |
| Mi plan de carrera | Proyección orientativa semestre a semestre hasta completar la malla, según prerrequisitos, carga elegida, materias en curso y fijadas; ruta crítica, materias sin ubicar con su motivo y escenarios guardados |
| Interfaz | Sistema de diseño con tokens ([`docs/sistema_diseno.md`](docs/sistema_diseno.md)): contraste AA verificado (también en modo oscuro), foco visible, saltar al contenido, estados de carga, vacío, error con reintento y sin conexión; móvil desde 375 px; español e inglés; sin framework |
| PWA | Instalable, con actualización controlada y arranque sin conexión; el service worker nunca guarda respuestas de la API ([`docs/pwa.md`](docs/pwa.md)) |
| Reportes y administración | Los estudiantes reportan datos incorrectos o problemas, y los errores de la página se reportan solo con su confirmación. Panel protegido por rol: métricas agregadas, bandeja de reportes, auditoría, validación en seco de importaciones y publicación auditada de snapshots |
| Gastón | Compañero académico conversacional, con respuestas fundamentadas y sin modelo de lenguaje; responde preguntas compuestas, créditos pendientes, prioridades, comparación de horarios, plan de carrera y guía de la app |
| MCP | Servidor de solo lectura con 8 herramientas académicas para agentes (stdio) |
| Agent Skill | `usfq-catalog-validator`, que valida ofertas y mallas antes de importarlas |

## Capturas

Generadas por las pruebas E2E con cuentas y catálogo **sintéticos**:

| | | |
|---|---|---|
| ![Inicio de sesión](docs/capturas/01-login.png) | ![Malla con bloqueos](docs/capturas/05-malla-bloqueada.png) | ![Constructor con vínculos](docs/capturas/06-constructor-vinculos.png) |
| ![Generador](docs/capturas/07-generador.png) | ![Gastón flotante](docs/capturas/14-gaston-flotante.png) | ![Gastón en conversación](docs/capturas/15-gaston-conversacion.png) |
| ![Onboarding: búsqueda de carrera](docs/capturas/b5-01-onboarding-busqueda.png) | ![Panel con avance por semestre](docs/capturas/b5-03-panel.png) | ![Ficha de un docente con su calendario](docs/capturas/b5-04-docente.png) |

Todas están en [`docs/capturas/`](docs/capturas/), incluidas las de móvil (09, 10, 13, 16 y 17). Las evidencias que no se ven desde el código (CI, protección de `main`, MCP y skill) están indexadas en [`evidencias/`](evidencias/README.md).

## Gastón, tu compañero académico

Gastón es el cerdito de saco rojo que flota en la esquina inferior derecha.
- **Conversación:** responde saludos, agradecimientos y despedidas con variantes que no se repiten, y recuerda la última materia de la conversación («¿y qué profesores la dan?»).
- **Consultas académicas:** salen del mismo `ServicioAcademico` que usa la API: materias disponibles, bloqueadas y faltantes, inglés, prerrequisitos, docentes, NRC y aulas, cruces y generación de horarios.
- **Carreras (bloque 4):** responde sobre las 66 mallas (por colegio, por semestre, créditos y procedencia) y dice cuándo un requisito cambia según la carrera.
- **Planificación (bloque 4):** entiende hora de entrada y salida, «de preferencia» y opciones variadas. Si no hay horarios, ofrece las sugerencias del generador como botones: ninguna se aplica sin tu clic.
- **Sin sesión:** responde lo público e invita a iniciar sesión para lo personal.
- **Límites:** **no usa un modelo de lenguaje** ni envía datos a terceros, y no guarda nada sin confirmación.

Detalle en [`docs/asistente.md`](docs/asistente.md).

## Arquitectura

```mermaid
flowchart LR
  N[Navegador<br/>HTML, CSS y JS] -->|HTTPS, mismo origen| P[Caddy / Vercel]
  P -->|estáticos| F[public/]
  P -->|/api/v1| A[FastAPI · api/]
  A --> S[ServicioAcademico · services/]
  A --> G[Gastón · services/asistente]
  G --> S
  S --> D[Dominio · domain/<br/>grafo, AVL, CSP, B&B, heap Top-K]
  A --> R[CatalogRepository · persistence/]
  R --> DB[(PostgreSQL 16)]
  M[Servidor MCP · servidor_mcp/<br/>stdio, solo lectura] --> R
  M --> S
  I[Importador · persistence/import_cli] --> DB
```

FastAPI, Gastón y el MCP leen el **mismo snapshot publicado** del catálogo. Las reglas académicas viven en un solo lugar (`domain/` y `services/`), y la web no decide nada por su cuenta. Ver [`docs/arquitectura.md`](docs/arquitectura.md).

## Tecnologías

| Capa | Tecnología |
|---|---|
| Frontend | HTML, CSS y JavaScript sin framework ni paso de compilación |
| API | Python 3.13, FastAPI 0.135, Starlette 1.10, Uvicorn |
| Persistencia | PostgreSQL 16, SQLAlchemy 2.0, Alembic, psycopg 3 |
| Autenticación | Argon2id (`argon2-cffi`), cookie `HttpOnly; Secure; SameSite=Lax`, CSRF por sesión |
| Motor | Python puro: grafo curricular, árbol AVL, índice de NRC, CSP con branch and bound, heap acotado |
| MCP | SDK oficial `mcp` 2.3 (stdio) y `jsonschema` |
| Infraestructura | Docker Compose (PostgreSQL, migración, importador, API, nginx, Caddy y MCP), Vercel + Supabase en producción |
| Calidad | `unittest`, Playwright (Chromium), Ruff, coverage y GitHub Actions (11 workflows, incluido `artefacto`, que genera el ZIP del release) |

## Instalación y ejecución local

Requisitos: Python 3.13 y Git. Docker es opcional.

### A. Modo desarrollo (sin base de datos, en un minuto)

Usa un adaptador en memoria con el **catálogo sintético** del repositorio. Sirve para explorar la interfaz y a Gastón.

```bash
git clone https://github.com/Le0Padill4/USFQ-Schedule.git && cd USFQ-Schedule
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
USFQ_DEV=1 python scripts/dev/servidor_dev.py --puerto 8780
# abrir http://127.0.0.1:8780
```

El adaptador **no** es el backend real: no demuestra seguridad ni persistencia.

### B. Backend real con Docker Compose (PostgreSQL, API, web y proxy HTTPS)

```bash
cp .env.example .env              # completar los valores privados; .env no se versiona
python scripts/synthetic_e2e_catalog.py /tmp/catalogo-sintetico   # o el directorio del catálogo autorizado
# docker compose lee .env automáticamente
docker compose -f compose.u4.yml up -d --build --wait
# abrir https://127.0.0.1:18443 (certificado local de Caddy)
```

- **Encadenamiento:** `compose.u4.yml` ejecuta las migraciones (`alembic upgrade head`) y el importador antes de levantar la API.
- **Red:** solo el proxy publica un puerto, ligado a `127.0.0.1`.
- **Catálogo sintético:** usa `USFQ_CATALOG_MODE=synthetic`, `USFQ_EXPECTED_OFFERINGS=7` y `USFQ_EXPECTED_COURSES='{"1CMP":12,"1MAC":10}'`.
- **Verificación en CI:** el arranque, la aceptación HTTP, los E2E y la persistencia tras reiniciar se comprueban en cada PR (`u4-e2e-real.yml`).

### C. API con un PostgreSQL existente

```bash
pip install -r requirements-u3.txt
export USFQ_DATABASE_URL=postgresql+psycopg://<usuario>:<clave>@<host>:5432/<base>
alembic upgrade head
python -m persistence.import_cli --catalog-mode synthetic --mallas <mallas.json> --oferta <oferta.json> \
       --expected-offerings <N> --expected-courses '{"1CMP":<n>,"1MAC":<m>}'
USFQ_ALLOWED_ORIGIN=https://<origen> USFQ_RATE_SECRET=<32+ bytes> USFQ_SERVE_FRONTEND=1 \
  uvicorn api.main:app --ssl-keyfile <key.pem> --ssl-certfile <cert.pem>
```

**Permisos mínimos:** se recomienda que la API use el rol `usfq_api` y no el dueño del esquema (`persistence/sql/rol_api.sql`; ver [`docs/seguridad.md`](docs/seguridad.md)).

### Variables de entorno

| Variable | Uso |
|---|---|
| `USFQ_DATABASE_URL` | URL `postgresql+psycopg://` de la API, las migraciones y el importador (obligatoria) |
| `USFQ_ALLOWED_ORIGIN` | Origen HTTPS exacto que acepta la API (obligatoria) |
| `USFQ_RATE_SECRET` | Secreto de al menos 32 bytes para los límites de intentos y el puntaje firmado (obligatoria) |
| `USFQ_CATALOG_MODE` | `authorized` (por defecto) o `synthetic` (CI y pruebas) |
| `USFQ_ACADEMIC_TERM` | Período publicado; por defecto `202620` |
| `USFQ_SERVE_FRONTEND` | `1` para que la API sirva `public/` en el mismo origen |
| `USFQ_MCP_DATABASE_URL` | URL del rol `usfq_mcp_lectura` para el servidor MCP |
| `USFQ_POSTGRES_PASSWORD`, `USFQ_CATALOG_DIR`, `USFQ_EXPECTED_OFFERINGS`, `USFQ_EXPECTED_COURSES`, `USFQ_HTTPS_PORT` | Solo para `compose.u4.yml` |

La plantilla es [`.env.example`](.env.example). Nunca se versionan secretos ni el `.env`.

## Catálogo académico autorizado

**Datos del entorno funcional.** La aplicación usa el catálogo real del período **202620**, consultado el **3 de diciembre de 2026** por I2 con una sesión institucional, según [`docs/fuentes_academicas.md`](docs/fuentes_academicas.md):
- **Oferta completa:** 1.181 NRC de 19 áreas, 285 códigos, 352 docentes y 1.182 bloques horarios.
- **Proyección a las dos mallas:** 645 NRC, con los 631 NRC históricos preservados.
- **Mallas:** 3.518 entradas de 66 carreras (54 de 1CMP y 53 de 1MAC verificadas a mano; el resto extraídas de la malla digital, con procedencia en `data/mallas/`).

Por solicitud del profesor, los docentes aparecen con su nombre real.

**Qué hay en el repositorio.** Por la diferencia entre acceso y autorización para redistribuir, el repositorio **no** incluye ese archivo: `public/data/`, los fixtures, las pruebas y las capturas usan datos sintéticos.

**Cómo se carga** (fuera de Git):

```bash
python -m persistence.import_cli --catalog-mode authorized \
  --mallas <mallas oficiales.json> --oferta data/privado/oferta_202620.json \
  --expected-offerings <N> --expected-courses @data/mallas/conteos.json
```

Para publicar solo una malla nueva sin tocar la oferta: `--reutilizar-oferta-publicada 202620` en lugar de `--oferta` (ver [`docs/u2_importacion.md`](docs/u2_importacion.md)).

El modo autorizado exige la procedencia oficial (`catalogodecursos.usfq.edu.ec` y la malla digital) y rechaza los docentes sintéticos, los correos y los identificadores. Ver [`docs/privacidad_docentes.md`](docs/privacidad_docentes.md) y [`docs/u2_importacion.md`](docs/u2_importacion.md).

## Pruebas

```bash
pip install -r requirements-u3.txt playwright && python -m playwright install chromium
python scripts/run_unittest_ci.py                         # motor, servicios, Gastón, skill y contratos (343 pruebas tras el bloque 5)
USFQ_TEST_DATABASE_URL=postgresql+psycopg://... python -m unittest discover -s integration_tests   # PostgreSQL (28)
python tests/e2e/test_web_cuentas.py                      # E2E de cuentas, malla, generador y guardado
python tests/e2e/test_generador_b3.py                     # E2E del generador: hora de salida, sugerencias, diversidad, cancelar
python tests/e2e/test_gaston_b4.py                        # E2E de Gastón multicarrera y plan con sugerencias aceptadas por clic
python tests/e2e/test_ux_b5.py                            # E2E de UX: onboarding, oferta y docentes, .ics, estados, accesibilidad
python tests/e2e/test_gaston.py && python tests/e2e/test_asistente.py
ruff check .
```

**Contra el backend real:** con `USFQ_WEB_URL=https://...` los E2E se ejecutan sobre FastAPI y PostgreSQL (ver [`docs/aceptacion_backend_real.md`](docs/aceptacion_backend_real.md)).

**Resultados verificados del candidato v1.0:** cifras, CI y exclusiones en [`docs/calidad.md`](docs/calidad.md) y [`docs/entrega/release_v1.0.md`](docs/entrega/release_v1.0.md). En resumen:
- suite estricta: 263 pruebas;
- integración con PostgreSQL: 28/28;
- aceptación HTTP: 13/13;
- MCP: 14/14 contra PostgreSQL;
- cobertura de ramas del alcance medido: 80,0 %.

## Servidor MCP

Servidor de **solo lectura** con 8 herramientas: carreras, malla, prerrequisitos, oferta, materias habilitadas, componentes, validación y generación de horarios.
- **Transporte:** stdio.
- **Base de datos:** rol PostgreSQL `usfq_mcp_lectura`, con `SELECT` en 2 tablas del catálogo y transacciones de solo lectura.
- **Concurrencia:** como máximo 2 generaciones a la vez, también después de un timeout.
- **HTTP remoto:** deshabilitado.

```json
{"mcpServers": {"usfq": {"type": "stdio", "command": "python", "args": ["-m", "servidor_mcp"],
  "env": {"USFQ_MCP_DATABASE_URL": "postgresql+psycopg://usfq_mcp_lectura:<clave>@<host>:5432/<base>"}}}}
```

Ver [`docs/mcp.md`](docs/mcp.md).

## Agent Skill

[`.claude/skills/usfq-catalog-validator/`](.claude/skills/usfq-catalog-validator/SKILL.md) detecta los defectos de un catálogo antes de importarlo: NRC duplicados, horarios imposibles, «Agrupado con» desconocido, prerrequisitos cíclicos y datos personales.

**Comparación con y sin el skill**, una ejecución por condición:

| Condición | Defectos detectados | Falsos positivos | Tiempo |
|---|---|---|---|
| Con el skill | 19 de 19 | 0 | 34,5 s |
| Sin el skill | 18 de 19 | 2 | 55,3 s |

Al ser una sola ejecución por condición, no es una muestra estadística.

## Investigación

[`docs/investigacion.md`](docs/investigacion.md) documenta, con fuentes, aplicación, resultados y limitaciones:
- Playwright y la carrera de navegación reproducida de forma determinista;
- el MCP con el SDK oficial y la concurrencia en anyio;
- el Agent Skill;
- Gastón sin modelo de lenguaje;
- PostgreSQL y la autenticación.

## Integrantes y contribuciones

| Integrante | GitHub | Contribuciones principales en PAA |
|---|---|---|
| I1 | [Soaks2112](https://github.com/Soaks2112) | Servicios académicos, importación de la oferta, vinculaciones y restricciones, materias de 0 créditos, web, Gastón, servidor MCP, Agent Skill, aceptación y E2E, rol de mínimo privilegio, documentación de calidad, investigación, defensa y entrega |
| I2 | [Le0Padill4](https://github.com/Le0Padill4) | PostgreSQL, migraciones e importador transaccional, autenticación y sesiones, API FastAPI, Docker Compose y homelab, despliegue en Vercel y Supabase, restauración del catálogo autorizado, aceptación con el backend real |

**Estructuras de Datos:** el motor histórico (`domain/`) es de **Le0Padill4**, **Soaks2112** y **josef3883** (Jose Francisco Diaz). Su autoría se conserva en el historial de Git y en [`docs/DIVISION_TRABAJO.md`](docs/DIVISION_TRABAJO.md).

**Asistencia de IA:** el uso de IA (Claude, Codex) y los errores reales de los agentes están en [`docs/bitacora_ia.md`](docs/bitacora_ia.md) y [`docs/retrospectiva.md`](docs/retrospectiva.md).

## Limitaciones conocidas

- **Fuente oficial:** no es un sistema oficial; la oferta es un snapshot del 3 de diciembre de 2026 y cambia en la fuente.
- **Vinculaciones:** «Agrupado con» se interpreta de forma empírica. Correquisitos y equivalencias que no figuran en las fuentes revisadas no se acreditan.
- **Cotejo histórico:** falta el archivo de 1.164 NRC del 1 de diciembre para cotejarlo por NRC con la consulta actual.
- **Gastón:** usa reglas, así que no entiende negaciones complejas; divide las preguntas compuestas por signos de interrogación o punto y coma.
- **Plan de carrera:** es una proyección orientativa; no garantiza que las materias se ofrezcan en esos semestres ni una fecha de graduación.
- **Períodos:** solo existe el período 202620; los nuevos entran solo desde un archivo autorizado ([`docs/importacion_oferta.md`](docs/importacion_oferta.md)).
- **Inglés:** traduce la estructura de la app; los datos académicos se muestran en español, como los publica la USFQ.
- **MCP:** no recibe preferencias en `generate_schedules`; el transporte HTTP remoto está deshabilitado por falta de autenticación.
- **Límites de peticiones:** detrás de un proxy se comparten por IP del proxy. La purga diaria de sesiones corre como cron de Vercel y necesita `CRON_SECRET`.

Más detalle en [`docs/seguridad.md`](docs/seguridad.md) y en la [retrospectiva](docs/retrospectiva.md).

## Licencia y créditos

- **Código propio:** propuesta MIT en [`LICENSE`](LICENSE), pendiente de aprobación de ambos integrantes.
- **Terceros:** [`NOTICE.md`](NOTICE.md) lista dependencias, recursos y exclusiones. La marca y el logo de la USFQ, los datos académicos institucionales y el dibujo de la mascota **no** están cubiertos por la licencia del código.

Detalle en [`docs/licencias_y_procedencia.md`](docs/licencias_y_procedencia.md).
