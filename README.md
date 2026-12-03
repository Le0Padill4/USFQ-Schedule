# USFQ-Schedule

Planificador académico para explorar una malla de la USFQ, registrar materias aprobadas y construir horarios sin prerrequisitos incumplidos ni cruces.

**Estado:** repositorio inicial. La especificación y los contratos están en preparación; el producto aún no está implementado. No hay resultados de pruebas ni benchmarks publicados.

## Equipo y alcance

Para el entorno funcional, usa el catálogo académico autorizado de 1CMP y 1MAC en PostgreSQL. `compose.u4.yml` requiere un directorio de importación privado y los conteos revisados. Si falta el snapshot del período configurado, la API devuelve `CATALOG_NOT_READY` y la web muestra el error.

- [Fuentes, alcance y cifras](docs/fuentes_academicas.md)
- [Importación transaccional y ejecución privada](docs/u2_importacion.md)
- [MCP de solo lectura](docs/mcp.md)

El snapshot funcional local del período **202620**, Segundo Semestre 2026/2027, se consultó el **3 de diciembre de 2026** y contiene **1.181 NRC de 285 códigos de catálogo**, **352 docentes distintos** y **107 entradas de malla**. La proyección de las dos mallas y las optativas de gestión de proyectos contiene **645 NRC**. El histórico filtrado de 631 NRC permanece preservado.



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
