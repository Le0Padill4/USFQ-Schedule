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
