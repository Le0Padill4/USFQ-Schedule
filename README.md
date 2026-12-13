# USFQ-Schedule

Planificador académico para explorar una malla de la USFQ, registrar materias aprobadas y construir horarios sin prerrequisitos incumplidos ni cruces.

**Estado:** repositorio inicial. La especificación y los contratos están en preparación; el producto aún no está implementado. No hay resultados de pruebas ni benchmarks publicados.

## Equipo y alcance

La pareja de Programación Asistida de Aplicaciones (actualizada el 2026-12-01) es I1 Soaks2112 (web, importación, reglas y generador) e I2 Le0Padill4 (PostgreSQL, FastAPI, autenticación, MCP e infraestructura); ver `docs/DIVISION_TRABAJO.md`. Antes de esa fecha se registraba así: El usuario autoriza que el equipo trabaje como trío; la rúbrica entregada indica parejas, así que la aceptación académica del trío queda pendiente de confirmación docente. El Integrante 3 participa en el motor académico, no en la nota de la aplicación por pareja.

## Decisiones

- Python/FastAPI para el motor y API.
- PostgreSQL local en Docker Compose para desarrollo reproducible.
- Next.js/TypeScript para interfaz.
- FastMCP local, lectura únicamente.
- GitHub Actions para validaciones. Vercel y Supabase son opciones de despliegue, no dependencias del entorno de prueba gratuito.

Consulta `docs/ESTADO_PROYECTO.md` para comandos que estén realmente disponibles y `docs/PLAN_MAESTRO.md` para los siguientes hitos.

Trabajo de I1 en PAA:

- interfaz y cuentas: `docs/interfaz_web.md`;
- asistente: `docs/asistente.md` y `docs/contratos_asistente.md`;
- contratos para I2: `docs/contratos_paa.md`;
- privacidad de docentes: `docs/privacidad_docentes.md`;
- investigación: `docs/investigacion.md`;
- linter y cobertura: `docs/calidad.md`;
- guion de defensa: `docs/guion_demo.md`;
- aceptación contra el backend real: `docs/aceptacion_backend_real.md`;
- herramientas MCP para I2: `docs/mcp_herramientas_i2.md`;
- revisión de #47–#49: `docs/revision_i1_pr47_48_49.md`;
- servidor MCP de solo lectura: `docs/mcp.md` y `docs/evidencias/mcp/`;
- preguntas técnicas para la defensa: `docs/defensa_preguntas.md`;
- procedencia y propuesta de licencia: `docs/licencias_y_procedencia.md`.
