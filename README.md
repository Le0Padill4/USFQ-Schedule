# USFQ Schedule

Planificador independiente para estudiantes de grado de la Universidad San Francisco de Quito.
Permite comprobar prerrequisitos, elegir secciones compatibles, comparar horarios y estimar
los semestres pendientes en **66 carreras**. El proyecto nació en Programación Asistida de
Aplicaciones (CMP 3002, PAA) sobre el motor de Estructuras de Datos del mismo equipo.

**[Abrir la aplicación](https://usfq-schedule.vercel.app/) · [Manual para estudiantes](docs/manual_v3.md) · [Instalación local](#instalación-y-ejecución-local)**

Esta guía describe el código de **v4.5**. La disponibilidad en el sitio público depende de
la versión desplegada y del catálogo publicado. La [entrega académica v1.0](docs/entrega/release_v1.0.md)
se conserva como referencia histórica.

> La herramienta no realiza inscripciones. La oferta del período 202620 es un corte histórico
> de 19 áreas. Confirma en el sistema oficial los NRC, cupos, horarios, componentes y requisitos.
> Pueden existir secciones que no estén en el catálogo cargado.

## Primer horario

1. Elige **Explorar sin cuenta** para una visita temporal o crea una cuenta del planificador
   si quieres conservar tus avances. Usa credenciales distintas de las institucionales.
2. Busca la carrera por código o nombre y marca las materias aprobadas. También puedes
   importar un CSV de códigos, revisar las coincidencias y corregirlas antes de confirmar.
3. Abre **Generar**, escoge las materias obligatorias y opcionales y reserva tus bloques
   personales. Para elegir los NRC a mano entra en **Clases y NRC**.
4. Guarda opciones en **Mis horarios**. Compara dos o tres, revisa las restricciones
   pendientes y descarga las clases en formato `.ics`.

## Qué incluye v4.5

La [guía móvil](docs/manual_v3.md#desde-el-celular) explica cómo continuar un borrador, consultar dos
mallas por semestre y fijar el horario principal. Consulta los [cambios de 4.1 a 4.5](CHANGELOG.md).

| Pantalla | Funciones y límites |
|---|---|
| [Mi semestre](docs/semestre_v4.md) | Agenda semanal, calendario mensual, alertas en iCalendar, asistencia y metas de nota por materia. |
| Panel | Próxima clase, pendientes, avance por semestre, horario principal y seis fechas del semestre regular 202620. El aviso se muestra al abrir el panel. El archivo de agenda incluye una alarma por fecha un día antes. |
| Malla | Estados y motivos de bloqueo, equivalencias declaradas, exoneraciones, notas mínimas publicadas, procedencia, cobertura histórica por carrera y consulta del año de ingreso. Sin correspondencia documentada, la versión de la cohorte queda sin confirmar. |
| Clases y NRC | Constructor manual, revisión de cruces, restricciones y componentes de teoría, ejercicio y laboratorio vinculados por «Agrupado con». |
| Oferta y docentes | Búsqueda en el catálogo cargado, ficha y calendario por docente, campus, edificio, aula y cupos históricos. |
| Generar | [Una o dos carreras](docs/manual_v3.md#armar-un-horario-de-doble-carrera) en un horario, sin duplicar créditos compartidos. Materias obligatorias, prioritarias y opcionales, bloques de tiempo, NRC fijados o excluidos, preferencias, sustituciones y comparación de respaldos. Distingue búsquedas parciales de óptimos verificados. |
| Mis horarios | Guardado, comparación [con amigos](docs/amigos_v4.md), simulaciones privadas, duplicación, edición en el constructor, impresión, calendario semanal y enlaces revocables. Los horarios de versiones anteriores quedan identificados como históricos. |
| Mi plan | Proyección por semestre, escenarios guardados, grafo y ruta crítica, revisión de graduación, importación de aprobadas, simulador local de GPA, cambio y doble carrera, minors de Computación y Emprendimiento. |
| Perfil | [Segunda carrera y avance por malla](docs/manual_v3.md#guardar-una-segunda-carrera-y-ver-las-dos-mallas), ajustes académicos, códigos de recuperación de un solo uso, sesiones abiertas, cambio de contraseña, exportación privada, resumen opcional para MCP y eliminación de la cuenta. |
| Reportar un problema y Admin | El estudiante revisa y envía cada reporte. La administración con rol autorizado consulta actividad agregada, reportes, cobertura y auditoría, valida importaciones y publica versiones del catálogo. |
| Gastón | Asistente basado en reglas. Consulta el motor académico, explica pendientes y [compara rutas, cargas y aplazamientos](docs/gaston_v33.md). Las consultas personales requieren sesión. |

La interfaz se adapta a móviles y escritorio, admite tema claro y oscuro y ofrece navegación
principal en español e inglés. Los textos académicos permanecen en su idioma de origen.
La [aplicación instalable](docs/pwa.md) puede abrir la interfaz sin conexión. El servicio
de caché excluye las respuestas de la API. La generación y la consulta de datos requieren red.

## Datos y privacidad

- **Visita temporal.** Los cambios y horarios se mantienen en la pestaña hasta salir o
  recargarla. Las simulaciones envían al motor los datos académicos necesarios sin iniciar
  sesión. Activa la [transferencia a una cuenta nueva](docs/conservar_visita_v31.md) antes de recargar si quieres conservar tus cambios y tu agenda.
- **Cuenta.** El progreso, las preferencias guardadas, los escenarios y los horarios
  persisten en PostgreSQL. Genera y verifica los códigos de recuperación antes de perder
  el acceso. Eliminar la cuenta es irreversible y deja los reportes sin usuario asociado.
- **Archivos y notas.** El CSV de aprobadas se lee en el navegador. Tras confirmar se envían
  carrera y códigos seleccionados. El simulador de GPA funciona en la vista y olvida las
  notas al abandonarla. Las notas que registres en Mi semestre con una cuenta sí se guardan y se incluyen en la exportación privada.
- **Enlaces de lectura.** Al compartir un horario guardado, cualquiera con el enlace ve
  período, códigos, NRC, componentes, días y horas durante siete días. Se omiten nombre,
  docentes, aulas e historial. Crear otro enlace para ese horario invalida el anterior.
  **Revocar enlace** impide nuevas consultas. Las copias ya tomadas quedan fuera de la aplicación.

Consulta [el diseño de seguridad](docs/seguridad.md), [las condiciones de uso de los datos
docentes](docs/privacidad_docentes.md) y los avisos **Privacidad** y **Términos de uso**
al pie de la aplicación.

## Capturas

Estas capturas históricas de las pruebas E2E usan cuentas de prueba y docentes seudonimizados. Algunas pantallas han cambiado en v3.0.

| | | |
|---|---|---|
| ![Inicio de sesión](docs/capturas/01-login.png) | ![Malla con bloqueos](docs/capturas/05-malla-bloqueada.png) | ![Constructor con vínculos](docs/capturas/06-constructor-vinculos.png) |
| ![Generador](docs/capturas/07-generador.png) | ![Gastón flotante](docs/capturas/14-gaston-flotante.png) | ![Gastón en conversación](docs/capturas/15-gaston-conversacion.png) |
| ![Onboarding: búsqueda de carrera](docs/capturas/b5-01-onboarding-busqueda.png) | ![Panel con avance por semestre](docs/capturas/b5-03-panel.png) | ![Ficha de un docente con su calendario](docs/capturas/b5-04-docente.png) |

Todas están en [`docs/capturas/`](docs/capturas/), incluidas las de móvil (09, 10, 13, 16 y 17). Las evidencias que no se ven desde el código (CI, protección de `main`, MCP y skill) están indexadas en [`evidencias/`](evidencias/README.md).

## Gastón, tu compañero académico

Abre la mascota flotante y prueba «¿Qué me falta para graduarme?», «Compara mis horarios»
o «Doble carrera con 1MAC». Las respuestas académicas usan el mismo catálogo y motor que
la API. Si la carrera es ambigua, especifica el código. Gastón usa reglas y una base de
conocimiento local. No necesita un proveedor externo de IA. Las sugerencias y guardados
requieren acciones explícitas del usuario.

La consulta directa «¿Cuál es mi GPA?» desde **Simular GPA** lee en el navegador los
promedios visibles. Otras preguntas pueden viajar a la API. Consulta los
[ejemplos de conversación y límites](docs/asistente.md).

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
  R --> DB[(PostgreSQL)]
  M[Servidor MCP · servidor_mcp/<br/>stdio, solo lectura] --> R
  M --> S
  I[Importador · persistence/import_cli] --> DB
```

FastAPI, Gastón y el MCP configurado para el mismo origen y período usan la versión
publicada del catálogo. El motor de elegibilidad y horarios está en `domain/` y
`services/`. El navegador calcula escenarios exploratorios, el GPA y las vistas previas
de importación. Las reglas de persistencia se validan en el servidor.

- [Arquitectura](docs/arquitectura.md), [API](docs/api.md) y [contratos de integración](docs/CONTRATOS_INTEGRACION.md).
- [Cálculos de Mi plan](docs/estudios_v3.md), [generador y mediciones](docs/motor_v3.md) y [catálogo por carrera y cohorte](docs/catalogo_v3.md).
- [Diseño web](docs/sistema_diseno.md), [infraestructura y ensayos locales](docs/infraestructura_v3.md) y [despliegue](docs/despliegue.md).

## Tecnologías

| Capa | Tecnología |
|---|---|
| Frontend | HTML, CSS y JavaScript sin framework ni paso de compilación |
| API | Python 3.13, FastAPI 0.135, Starlette 1.10, Uvicorn |
| Persistencia | PostgreSQL, SQLAlchemy 2.0, Alembic, psycopg 3 |
| Autenticación | Argon2id (`argon2-cffi`), cookie `HttpOnly; Secure; SameSite=Lax`, CSRF por sesión |
| Motor | Python puro: grafo curricular, árbol AVL, índice de NRC, CSP con branch and bound, heap acotado |
| MCP | SDK oficial `mcp` 2.3 (stdio) y `jsonschema` |
| Infraestructura | Docker Compose para desarrollo y pruebas, Vercel y Supabase para producción |
| Calidad | `unittest`, Playwright, pruebas de Node.js, Ruff, coverage y GitHub Actions |

## Instalación y ejecución local

Usa Python 3.13 y Git. Para las pruebas de JavaScript se usa Node.js 22. Docker es opcional.

### A. Adaptador de desarrollo en memoria

Explora la interfaz con las mallas del repositorio y la oferta de prueba con docentes sintéticos.

```bash
git clone https://github.com/Le0Padill4/USFQ-Schedule.git && cd USFQ-Schedule
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
USFQ_DEV=1 python scripts/dev/servidor_dev.py --puerto 8780
# abrir http://127.0.0.1:8780
```

Al reiniciar el adaptador se pierden las cuentas de prueba. Usa FastAPI y PostgreSQL para probar enlaces compartidos, sesiones seguras y persistencia.

### B. Backend real con Docker Compose (PostgreSQL, API, web y proxy HTTPS)

```bash
test -f .env || cp .env.example .env
python scripts/synthetic_e2e_catalog.py /tmp/catalogo-sintetico
# Completar el .env local antes de arrancar los contenedores.
# docker compose lee .env automáticamente
docker compose -f compose.u4.yml up -d --build --wait
# abrir https://127.0.0.1:18443 (certificado local de Caddy)
```

- `compose.u4.yml` ejecuta las migraciones (`alembic upgrade head`) y el importador antes de levantar la API.
- Solo el proxy publica un puerto, ligado a `127.0.0.1`.
- Para el catálogo sintético usa `USFQ_CATALOG_DIR=/tmp/catalogo-sintetico`, `USFQ_CATALOG_MODE=synthetic`, `USFQ_EXPECTED_OFFERINGS=7` y `USFQ_EXPECTED_COURSES='{"1CMP":12,"1MAC":10}'`.
- El arranque, la aceptación HTTP, los E2E y la persistencia tras reiniciar se comprueban en cada PR (`u4-e2e-real.yml`).

### C. FastAPI con PostgreSQL local

Usa una base de pruebas vacía y aislada. En la terminal define `USFQ_DATABASE_URL`
para esa base, un `USFQ_RATE_SECRET` aleatorio y las rutas `TLS_KEY` y `TLS_CERT`
de un certificado de desarrollo. El siguiente ejemplo usa los archivos del repositorio.

```bash
python -m pip install -r requirements-u3.txt
export USFQ_ENVIRONMENT=test USFQ_CATALOG_MODE=synthetic USFQ_SERVE_FRONTEND=1
export USFQ_ALLOWED_ORIGIN=https://127.0.0.1:8443
alembic upgrade head
python -m persistence.import_cli --catalog-mode synthetic \
  --mallas public/data/mallas.json --oferta public/data/oferta.json \
  --expected-offerings 631 --expected-courses @data/mallas/conteos.json
uvicorn api.main:app --host 127.0.0.1 --port 8443 --ssl-keyfile "$TLS_KEY" --ssl-certfile "$TLS_CERT"
```

Separa en el entorno de destino el rol de la API del propietario que migra e importa.
Consulta [los permisos y el esquema privado](docs/infraestructura_v3.md) antes de desplegar.

### Variables de entorno

| Variable | Uso |
|---|---|
| `USFQ_DATABASE_URL` | URL `postgresql+psycopg://` de la API, las migraciones y el importador (obligatoria) |
| `USFQ_ALLOWED_ORIGIN` | Origen HTTPS exacto que acepta la API (obligatoria) |
| `USFQ_RATE_SECRET` | Secreto de al menos 32 bytes para los límites de intentos y el puntaje firmado (obligatoria) |
| `USFQ_CATALOG_MODE` | `authorized` (por defecto) o `synthetic` (CI y pruebas) |
| `USFQ_ACADEMIC_TERM` | Período publicado. El valor predeterminado es `202620` |
| `USFQ_SERVE_FRONTEND` | `1` para que la API sirva `public/` en el mismo origen |
| `USFQ_ENVIRONMENT` | `development`, `test`, `preview` o `production`. En Vercel se deriva de `VERCEL_ENV`. |
| `USFQ_PREVIEW_DATABASE_URL` | Base separada para los despliegues de prueba. Nunca conectar un preview a producción. |
| `CRON_SECRET` | Secreto del proceso de purga de sesiones vencidas. |
| `USFQ_MCP_DATABASE_URL` | URL del rol `usfq_mcp_lectura` para el servidor MCP |
| `USFQ_POSTGRES_PASSWORD`, `USFQ_CATALOG_DIR`, `USFQ_EXPECTED_OFFERINGS`, `USFQ_EXPECTED_COURSES`, `USFQ_HTTPS_PORT` | Solo para `compose.u4.yml` |

La plantilla es [`.env.example`](.env.example). Nunca se versionan secretos ni el `.env`.

## Catálogo académico autorizado

El [corte autorizado del 3 de diciembre de 2026](docs/fuentes_academicas.md) contiene
**1.181 NRC de 19 áreas**, 285 códigos, 352 docentes y 1.182 bloques para 202620.
La [cobertura por carrera](docs/mallas_cobertura_produccion.md) depende del corte.
Solo el entorno autorizado usa los nombres publicados de los docentes. La oferta
privada queda fuera de Git. El repositorio incluye mallas públicas y un archivo
de pruebas de 631 NRC con docentes seudonimizados. El ejemplo mínimo de Compose
genera un catálogo distinto de siete secciones y dos mallas.

El [cotejo del 26 de diciembre](docs/evidencias/catalogo_v3_2026-12-26.md) registró
66 mallas con 3.518 entradas y 1.031 códigos de materia distintos. 1CMP y 1MAC se
revisaron manualmente. Las otras 64 proceden de la extracción automática de la
malla digital pública. Cuatro códigos seguían dando error HTTP 500. Los prerrequisitos
ambiguos de 13 códigos permanecen sin resolver. Las versiones por año de ingreso se
asignan únicamente cuando existe evidencia de la correspondencia.

```bash
python -m scripts.mallas.verificar --local
python .claude/skills/usfq-catalog-validator/scripts/validar_catalogo.py public/data/mallas.json
```

Estos controles se ejecutan sin red. La única extracción permitida es la de las
mallas digitales públicas. La oferta de un período nuevo requiere un archivo
autorizado. Para cambiar solo las mallas, reutiliza la oferta publicada siguiendo
[la guía de catálogo](docs/catalogo_v3.md) y [el procedimiento de publicación](docs/publicacion_66_mallas.md).
Consulta también [los controles de importación](docs/u2_importacion.md).

## Pruebas

Ejecuta las comprobaciones desde la raíz del repositorio y en un entorno virtual.
Para las pruebas de integración define `USFQ_TEST_DATABASE_URL` únicamente sobre
una base PostgreSQL desechable. Las pruebas pueden modificar y limpiar sus tablas.

```bash
python -m pip install -r requirements-u3.txt -r requirements-mcp.txt -r requirements-i3-bench.txt playwright ruff
python -m playwright install chromium
python scripts/run_unittest_ci.py
python -m unittest discover -s integration_tests
node --test tests/estudios_v3.mjs
CAPTURAS="$(mktemp -d)"
python tests/e2e/test_cobertura_v3.py "$CAPTURAS"
python tests/e2e/test_motor_v3.py "$CAPTURAS"
python tests/e2e/test_estudios_v3.py "$CAPTURAS"
python tests/e2e/test_gaston_b4.py "$CAPTURAS"
python tests/e2e/test_ux_b5.py "$CAPTURAS"
python -m ruff check .
```

El [flujo web de CI](.github/workflows/i3-web.yml) prueba el adaptador en memoria.
El [flujo con PostgreSQL y HTTPS local](.github/workflows/u4-e2e-real.yml) incluye
la visita temporal, la agenda y la revocación de enlaces mediante
`tests/e2e/test_plataforma_v3.py`. Las mediciones del [motor](docs/motor_v3.md) y
de [carga local](docs/infraestructura_v3.md) describen los escenarios ensayados.
Los resultados originales de PAA están en [Calidad](docs/calidad.md).

## Servidor MCP

El servidor ofrece **12 herramientas de solo lectura** por `stdio`.

| Uso | Herramientas |
|---|---|
| Consultar la malla | `get_curriculum`, `search_courses`, `get_prerequisites`, `get_eligible_courses` |
| Consultar secciones y componentes | `list_offerings`, `get_linked_components` |
| Probar horarios | `validate_schedule`, `generate_schedules`, `compare_schedules` |
| Revisar el avance y simular semestres | `get_progress`, `audit_graduation`, `plan_semesters` |

Para probar el servidor con archivos locales, configura el cliente para lanzar el
siguiente proceso desde la raíz del repositorio.

```bash
python -m pip install -r requirements-mcp.txt
USFQ_MCP_FUENTE=archivos python -m servidor_mcp
```

Con PostgreSQL se usa un rol independiente con lectura limitada a dos tablas del
catálogo. El servidor carece de acceso a las tablas de usuarios. Un estudiante puede
autorizar el uso de un resumen puntual desde **Perfil → Tus datos → Progreso para MCP
local**. Se entrega al proceso dedicado mediante `--progreso-local` y debe mantenerse
fuera del repositorio. Revisa las políticas de privacidad del cliente antes de usarlo.
El transporte HTTP remoto permanece deshabilitado. Consulta [configuración, límites
y eliminación del resumen](docs/mcp.md).

## Agent Skills

En [`.claude/skills/`](.claude/skills/) se incluyen guías para [auditoría académica](.claude/skills/usfq-academic-audit/SKILL.md),
[generación de horarios](.claude/skills/usfq-schedule-generator/SKILL.md), [pruebas](.claude/skills/usfq-tests/SKILL.md),
[seguridad](.claude/skills/usfq-security/SKILL.md) y [despliegue](.claude/skills/usfq-deploy/SKILL.md).

[`.claude/skills/usfq-catalog-validator/`](.claude/skills/usfq-catalog-validator/SKILL.md) detecta antes de la importación NRC duplicados, horarios imposibles, «Agrupado con» desconocido, prerrequisitos cíclicos y datos personales.

La comparación histórica del validador en PAA tuvo una ejecución por condición.

| Condición | Defectos detectados | Falsos positivos | Tiempo |
|---|---|---|---|
| Con el skill | 19 de 19 | 0 | 34,5 s |
| Sin el skill | 18 de 19 | 2 | 55,3 s |

Al ser una sola ejecución por condición, no es una muestra estadística.

## Investigación

La [investigación de PAA](docs/investigacion.md) documenta la carrera de navegación
reproducida con Playwright, el MCP con el SDK oficial y la concurrencia en anyio,
el validador de catálogos, Gastón, PostgreSQL y la autenticación.

## Integrantes y contribuciones

| Integrante | GitHub | Contribuciones principales en PAA |
|---|---|---|
| I1 | [Soaks2112](https://github.com/Soaks2112) | Servicios académicos, importación de la oferta, vinculaciones y restricciones, materias de 0 créditos, web, Gastón, servidor MCP, Agent Skill, aceptación y E2E, rol de mínimo privilegio, documentación de calidad, investigación, defensa y entrega |
| I2 | [Le0Padill4](https://github.com/Le0Padill4) | PostgreSQL, migraciones e importador transaccional, autenticación y sesiones, API FastAPI, Docker Compose y homelab, despliegue en Vercel y Supabase, restauración del catálogo autorizado, aceptación con el backend real |

El motor histórico de **Estructuras de Datos** (`domain/`) es de **Le0Padill4**, **Soaks2112** y **josef3883** (Jose Francisco Diaz). Su autoría se conserva en el historial de Git y en [`docs/DIVISION_TRABAJO.md`](docs/DIVISION_TRABAJO.md).

El uso de IA (Claude, Codex) y los errores reales de los agentes están en [`docs/bitacora_ia.md`](docs/bitacora_ia.md) y [`docs/retrospectiva.md`](docs/retrospectiva.md).

## Limitaciones conocidas

- Solo está cargado el período 202620. Para incorporar otro se necesita un [archivo autorizado](docs/importacion_oferta.md).
  Falta el archivo de 1.164 NRC del 1 de diciembre para cotejarlo sección por sección con el corte del 3 de diciembre.
- «Agrupado con» se interpreta de forma empírica. Los correquisitos y las equivalencias
  ausentes de las fuentes revisadas requieren confirmación.
- La proyección de carrera no garantiza oferta futura, autorización académica ni fecha de graduación.
- Gastón puede interpretar mal negaciones complejas. Formula por separado las consultas ambiguas.
- `generate_schedules` en MCP admite exclusiones de NRC y tiene menos preferencias que la interfaz web.
- La IP utilizada para limitar peticiones depende del adaptador de despliegue. Fuera de Vercel varios clientes tras el mismo proxy pueden compartir límite.
- Las pruebas automáticas de accesibilidad y las revisiones por tamaño de pantalla no acreditan conformidad WCAG completa.

Más detalle en [`docs/seguridad.md`](docs/seguridad.md) y en la [retrospectiva](docs/retrospectiva.md).

## Licencia y créditos

- La propuesta MIT para el código propio en [`LICENSE`](LICENSE) queda pendiente de aprobación de ambos integrantes.
- [`NOTICE.md`](NOTICE.md) lista dependencias, recursos y exclusiones. La marca y el logo de la USFQ, los datos académicos institucionales y el dibujo de la mascota **no** están cubiertos por la licencia del código.

Detalle en [`docs/licencias_y_procedencia.md`](docs/licencias_y_procedencia.md).
