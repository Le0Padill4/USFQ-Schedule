# Arquitectura — USFQ Schedule (v1.0 y evolución integral)

> **Evolución integral (13 de diciembre de 2026, PR #65 a #70; #65 fusionado, el resto abierto).** La arquitectura de capas no cambió.
> Lo que se añadió en cada bloque está en [Evolución por bloques](#evolución-por-bloques).

## Visión general

```mermaid
flowchart TB
  subgraph Cliente
    W[Web: public/<br/>HTML, CSS y JS, módulos ES]
    GW[Gastón: public/js/asistente.js]
  end
  subgraph Borde
    PX[Caddy en Compose / Vercel en producción<br/>HTTPS, mismo origen]
  end
  subgraph Aplicación
    API[FastAPI: api/app.py y api/academic.py<br/>sesión, CSRF, Origin, límites, validación]
    SA[ServicioAcademico: services/academico.py<br/>elegibilidad, vínculos, restricciones, generación]
    AS[Gastón: services/asistente/<br/>reglas, FAQ BM25, contexto ligero,<br/>guía de carreras y planificador]
    DOM[Dominio: domain/<br/>grafo curricular, AVL, índice NRC, CSP + B&B, heap Top-K]
    MCP[Servidor MCP: servidor_mcp/<br/>stdio, 12 herramientas de solo lectura]
  end
  subgraph Datos
    REPO[CatalogRepository: persistence/repository.py]
    IMP[Importador: persistence/catalog_import.py e import_cli]
    PG[(PostgreSQL 16<br/>snapshots del catálogo y datos de usuario)]
  end
  W --> PX --> API
  GW --> PX
  API --> SA --> DOM
  API --> AS --> SA
  API --> REPO --> PG
  MCP --> REPO
  MCP --> SA
  IMP --> PG
```

## Capas y responsabilidades

| Capa | Carpeta | Responsabilidad | No hace |
|---|---|---|---|
| Frontend | `public/` | Pantallas (login, onboarding multicarrera, panel, malla, clases y NRC, oferta y docentes, generador, mis horarios, perfil), calendario y exportación `.ics`, Gastón, sistema de diseño con tokens; muestra siempre texto plano (`textContent`) o HTML escapado | No decide reglas académicas: todo lo calcula la API |
| API | `api/` | Rutas REST `/api/v1`, autenticación, sesión, CSRF, Origin, límites de intentos y de generación, validación con Pydantic (`extra='forbid'`) y errores uniformes | No contiene reglas de prerrequisitos ni de horarios |
| Servicios | `services/` | `ServicioAcademico` (elegibilidad, prerrequisitos, oferta, componentes «Agrupado con», restricciones, 0 créditos y generación) y Gastón (`services/asistente/`) | No accede a la base de datos |
| Dominio | `domain/` | Estructuras y algoritmos de Estructuras de Datos: `curriculum_graph` (DAG y reglas Y/O), `course_index` (AVL e índice de NRC, conflictos) y `scheduling` (CSP, branch and bound, heap Top-K, puntaje) | No depende de web ni de base de datos. No se modificó en PAA. |
| Repositorios | `persistence/` | Migraciones Alembic, importador transaccional con validación de procedencia y privacidad, `CatalogRepository` (snapshot publicado por fuente y período) | No aplica reglas académicas |
| Base de datos | PostgreSQL 16 | Snapshots del catálogo (malla y oferta) y datos de usuario (cuentas, sesiones, progreso, preferencias, horarios) | — |
| MCP | `servidor_mcp/` | Herramientas de lectura con esquemas JSON validados y su propio rol de lectura | No escribe, no ejecuta SQL arbitrario, no conoce usuarios |

## Patrón de diseño

**Backend: arquitectura en capas con Service Layer y Repository.**
- **Service Layer:** `ServicioAcademico` (`services/academico.py`) es la única puerta a las reglas académicas. La API, Gastón y el MCP lo usan, así que ninguno repite reglas ni algoritmos.
- **Repository:** `CatalogRepository` (`persistence/repository.py`) encapsula el SQL del catálogo. Los servicios no acceden a la base de datos.
- **Dependencias hacia el dominio:** `domain/` no depende de la web, de la API ni de la base de datos, como en una arquitectura limpia. Los modelos de entrada y salida de la API son de Pydantic y no se filtran al dominio.

**Frontend: equivalente a MVVM sin framework.**

| Rol de MVVM | Dónde está | Qué hace |
|---|---|---|
| Modelo (acceso a datos) | `public/js/api.js` | Es el único módulo que llama a `fetch` contra `/api/v1`, con la cookie de sesión y el token CSRF |
| ViewModel (estado de la vista) | Objeto `E` y funciones `cargarBase`, `cargarPerfil` y `cargarOferta` de `public/js/app.js` | Pide los datos a la API y los deja listos para las vistas, sin calcular reglas académicas |
| Vista | Funciones `vista*` de `app.js` (`vistaMalla`, `vistaClases`, `vistaGenerar`, etc.) y utilidades de `public/js/ui.js` | Pintan el estado con `textContent` y envían las acciones del usuario |

El enrutador (`RUTAS` y el evento `hashchange`) elige la vista. A diferencia de un MVVM con framework, no hay enlace de datos automático: cada vista se vuelve a pintar al cambiar de ruta o tras una acción.

## Cómo se relacionan

1. **Lectura del catálogo.** `CatalogRepository.published_snapshot(término, fuente)` elige el snapshot publicado, y `service_catalog_snapshot(id)` construye el `ServicioAcademico` a partir de ese snapshot.
   - **FastAPI** lo hace por cada petición académica.
   - **Gastón** usa ese mismo servicio, porque lo crea la ruta del asistente.
   - **El servidor MCP** repite el procedimiento con el rol `usfq_mcp_lectura`.

   Así, la API, Gastón y el MCP responden con el **mismo snapshot**.
2. **Datos personales.** El progreso, las preferencias y los horarios se leen con la identidad de la **sesión**, nunca con un `user_id` del cliente. El contexto de Gastón se arma en el servidor (`contexto_desde_perfil`).
3. **Escritura.** Solo la API escribe, y solo en las tablas de usuario. El catálogo lo escribe exclusivamente el importador, en una transacción que publica un snapshot nuevo y retira el anterior. Si el conteo esperado no coincide, no se publica nada.
4. **Generación.** La API valida la entrada y limita la concurrencia (2 generaciones a la vez y 5 por minuto por usuario). `ServicioAcademico` adapta las materias de 0 créditos y los componentes, y el dominio ejecuta el CSP con presupuesto. El puntaje se firma con HMAC para que el cliente no pueda alterarlo al guardar.

## Decisiones técnicas y justificación

| Decisión | Por qué | Alternativa descartada |
|---|---|---|
| Web app en lugar de Flutter | El enunciado recomienda Flutter por continuidad, pero acepta otra pila justificada. El motor y las reglas ya estaban en Python. Ya existía una interfaz web en HTML y JavaScript (`31dfc45`). El estudiante la usa desde el navegador, sin instalar nada. Playwright la verifica de extremo a extremo en el CI (`u4-e2e-real.yml` y `i3-web.yml`). | Flutter, web o móvil: habría que reescribir la interfaz en Dart y añadir otra cadena de herramientas y un paso de compilación. El backend en Python habría seguido igual. |
| Python en la API y en el motor | El motor de Estructuras de Datos ya era Python, así que la API lo reutiliza sin traducir reglas | Un backend en otro lenguaje habría duplicado reglas |
| FastAPI + Pydantic | Validación declarativa, `extra='forbid'` y tipado | Flask sin validación integrada |
| Frontend sin framework | Sin paso de compilación y servible por nginx, FastAPI o Vercel. El README histórico mencionaba Next.js/TypeScript, pero **no se usó**. | Next.js: más dependencias sin beneficio para el alcance |
| PostgreSQL con snapshots inmutables | Una publicación nueva no rompe los horarios guardados (quedan como históricos) y se puede auditar qué catálogo respondió | Sobrescribir la oferta en sitio |
| Importador como único escritor del catálogo | La procedencia y la privacidad se validan en un solo lugar; la API no puede alterar la oferta | Carga desde la API |
| Modo `authorized` y `synthetic` | El entorno funcional usa datos reales; el CI y las pruebas, fixtures sintéticos, sin mezclarlos | Un solo catálogo (el error real de usar el sintético en producción se corrigió en #61) |
| Gastón sin modelo de lenguaje | No envía datos a terceros, no inventa y es comprobable con pruebas deterministas | Un LLM de pago |
| MCP por stdio con rol propio | Funciona con agentes locales sin abrir puertos; el rol solo lee 2 tablas | HTTP remoto sin autenticación (deshabilitado) |
| Docker Compose aislado | Todo el sistema se ejecuta gratis y es reproducible; solo el proxy publica un puerto, en loopback | Depender de Vercel o Supabase para probar |
| Vercel + Supabase en producción | Despliegue gratuito administrado por I2 | Servidor propio expuesto a Internet |

## Despliegue

- **Compose (`compose.u4.yml`):**
  - servicios: `postgres`, `migrate`, `importer` (montaje de solo lectura), `api`, `frontend` (nginx), `proxy` (Caddy con TLS interno) y `mcp` (perfil opcional);
  - redes `backend` y `web` internas; PostgreSQL no publica puertos.
- **Producción:** Vercel ejecuta `api/main.py` (`NullPool`, IP del cliente detrás del proxy de Vercel) contra Supabase PostgreSQL. La configuración y los secretos de producción son responsabilidad de I2.

## Evolución por bloques

| Bloque | PR | Capa | Qué se añadió |
|---|---|---|---|
| B1 Infraestructura y seguridad | #65 | API, persistencia, despliegue | Previews de Vercel sin escritura en producción (`api/entorno.py`), observabilidad con `X-Request-ID` y logs con allowlist, RLS y roles mínimos, encabezados de seguridad |
| B2 Mallas multicarrera | #66 | Datos, servicios, MCP, web | 66 mallas de la malla digital pública (`scripts/mallas/`), carga perezosa (`MallasPerezosas`), validación por formato (`domain/carreras.py`), importador con `--reutilizar-oferta-publicada` |
| B3 Generador | #67 | Dominio, servicios, API, web | Hora de entrada/salida, docentes obligatorios o preferidos, diversidad, presupuesto de tiempo, sugerencias verificadas y alternativas en el constructor. Sin cambiar los resultados de v1.0 |
| B4 Gastón | #68 | Servicios (asistente), web | `GuiaCarreras` (`carreras.py`) responde sobre las 66 mallas con procedencia; `planificador.py` traduce frases a parámetros del generador y las sugerencias a botones (ida y vuelta probada); requisitos que cambian por carrera |
| B5 UX/UI | #69 | Web | Tokens y componentes (`docs/sistema_diseno.md`), onboarding con búsqueda, panel, «Oferta y docentes», `.ics` (`public/js/ics.js`), estados de error y sin conexión, accesibilidad. Sin framework y sin cambios de backend |
| Flujo y documentación | #70 | Pruebas, docs | E2E del flujo completo e informe consolidado ([`entrega/evolucion_integral_2026-12.md`](entrega/evolucion_integral_2026-12.md)) |

Lo que se mantuvo:
- **Datos y contexto:** la API, Gastón y el MCP leen el mismo snapshot, y el contexto personal de la web sale solo de la sesión.
  El MCP usa perfiles sintéticos por defecto. Un proceso stdio dedicado admite un [resumen local
  voluntario](mcp.md#resumen-personal-voluntario-en-un-proceso-dedicado) sin consultar las tablas de usuarios.
- **Escritura del catálogo:** solo la hace el importador.
- **Sin servicios de pago:** no hay un modelo de lenguaje ni otros servicios de pago.

## Referencias

- [`api.md`](api.md): rutas REST.
- [`CONTRATOS_INTEGRACION.md`](CONTRATOS_INTEGRACION.md), [`contratos_paa.md`](contratos_paa.md) y [`contratos_asistente.md`](contratos_asistente.md): contratos.
- [`u2_importacion.md`](u2_importacion.md): importación.
- [`u4_integracion_real.md`](u4_integracion_real.md): integración con el backend real.
- [`mcp.md`](mcp.md), [`asistente.md`](asistente.md) y [`seguridad.md`](seguridad.md).
- [`motor_operaciones.md`](motor_operaciones.md): estructuras y algoritmos del dominio.
