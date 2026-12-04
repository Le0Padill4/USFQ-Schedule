# División del trabajo

## Responsables

- **Integrante 1:** Combat-Engine personajes/hash y pruebas; USFQ-Schedule grafo curricular y frontend de PAA.
- **Integrante 2:** Combat-Engine combate/turnos; USFQ-Schedule AVL, backend/API/BD, autenticación y MCP. Es el segundo integrante de PAA.
- **Integrante 3:** Combat-Engine historial/rankings; USFQ-Schedule generación, optimización, benchmarks y pruebas diferenciales. No se cuenta como integrante de la pareja PAA.

## Límites de propiedad

Integrante 1 posee `domain/curriculum_graph` y `web` vistas/malla. Integrante 2 posee `domain/course_index`, `api`, `adapters/postgres` y `mcp`. Integrante 3 posee `domain/scheduling`, `benchmarks` y referencia lenta. Modelos compartidos solo cambian con PR de contrato.

Cada persona configura su nombre y correo Git individualmente. Ningún integrante aprueba su propio PR. El revisor valida alcance, tests y comandos; la autoría y las contribuciones deben reflejar trabajo real.

## Equipo PAA (actualización del 2026-12-01)

Esta sección no cambia la autoría ni los responsables de Estructuras de Datos descritos arriba; esos se conservan como historial. Para el proyecto de PAA la pareja es:

- **I1 PAA, Soaks2112:**
  - experiencia de usuario: web, login, onboarding, malla, constructor y generador;
  - importación académica: oferta, docentes, vinculaciones y restricciones;
  - reglas de elegibilidad y adaptación del generador (`services/`).
  - Soaks2112 figura como Integrante 3 en la división de Estructuras de Datos.
- **I2 PAA, Le0Padill4:**
  - PostgreSQL, FastAPI y autenticación;
  - MCP, Docker e infraestructura del homelab.

Los contratos entre ambos están en `docs/contratos_paa.md`.

## Contribuciones finales de PAA (v1.0, 3 de diciembre de 2026)

Resumen verificable en el historial de Git y en los PR. La división de Estructuras de Datos de arriba se conserva como historial: en ella, **josef3883** (Jose Francisco Diaz) figura como autor del grafo curricular y del frontend inicial; **Le0Padill4**, de `course_index`, la API y la persistencia; y **Soaks2112**, de la generación, la optimización y los benchmarks.

| Integrante | PR principales | Aportes |
|---|---|---|
| **I1 — Soaks2112** | #38, #39–#45, #50, #54–#56, #59, #60 y `release/v1.0` | Capa `services/`; importación de la oferta 202620; vinculaciones «Agrupado con» y restricciones; materias de 0 créditos; web con cuentas, malla, constructor y generador; asistente y Gastón; Agent Skill `usfq-catalog-validator`; aceptación HTTP y E2E; servidor MCP y su corrección de concurrencia; importación de docentes autorizados; rol `usfq_api`; actualización de dependencias; documentación de calidad, investigación, seguridad, defensa y entrega |
| **I2 — Le0Padill4** | #46–#49, #51–#53, #57, #58 y #61 | Plan de integración; persistencia PostgreSQL y migraciones Alembic; importador transaccional y snapshots; cuentas, sesiones y autenticación; API académica FastAPI; integración sanitizada; Docker Compose y homelab; corrección del E2E de registro; despliegue en Vercel y Supabase; restauración del catálogo académico autorizado, con conservación de usuarios e historial |

**Revisiones cruzadas** (estado del 3 de diciembre de 2026):
- **I1** revisó #47–#49, #52 y #61, y aprobó #48, #52, #53, #58 y #61.
- **I2** aprobó #38, #55 y #56, y pidió cambios en #41, #45 y #54. Lo pedido en #54 (concurrencia) está corregido en `aa4cf90`, y su re-revisión está pendiente.

Ningún integrante aprobó sus propios PR.
