# Arquitectura — USFQ-Schedule

## Capas

- `domain`: modelos, grafo, AVL, reglas y generación sin dependencias de web/BD.
- `services`: `ServicioAcademico`, elegibilidad, consultas y lógica de Gastón.
- `persistence`: migraciones de PostgreSQL, importador transaccional y lector compartido.
- `servidor_mcp`: herramientas académicas de lectura sobre el mismo snapshot.
- `api`: FastAPI REST y autenticación.
- `public`: frontend JavaScript, estado de pantalla y calendario.

El motor Python es la fuente de reglas de prerrequisitos y generación. La API recibe/devuelve JSON; el frontend presenta resultados. PostgreSQL en Docker Compose permite correr el flujo sin pago ni conexión a Supabase. MCP se ejecuta localmente con consultas de lectura limitada.

## Tecnología y costo

FastAPI/Python comparte el lenguaje del motor; PostgreSQL almacena oferta y progreso; JavaScript del navegador cubre la web. Docker asegura versiones entre Windows y macOS. Vercel Hobby y Supabase Free son opciones para demo con límites, no dependencias del entorno reproducible.

## Seguridad

Las cuentas de prueba son sintéticas y los docentes del catálogo funcional provienen de la oferta autorizada. Contraseñas con hash robusto, consultas parametrizadas, autorización por usuario, secretos fuera del repositorio y rol de solo lectura para MCP.

> Se usa el nombre en minúsculas exigido por la guía oficial de Programación Asistida para evitar un conflicto de mayúsculas/minúsculas en Windows y macOS.

## Integración U4 en revisión

La topología, los límites de snapshot y la evidencia de PostgreSQL, API,
frontend y proxy están descritos en `docs/u4_integracion_real.md`. La rama no
constituye despliegue ni aceptación de producción.


## Catálogo funcional

`compose.u4.yml` encadena migraciones, importación desde un montaje privado de solo lectura, API, frontend y proxy HTTPS local. El modo predeterminado `authorized` exige un snapshot autorizado de `USFQ_ACADEMIC_TERM`; CI declara `synthetic`. La publicación de PostgreSQL conserva los snapshots retirados. FastAPI y el MCP seleccionan por período y procedencia, y cargan por identificador de snapshot a través de `CatalogRepository`. Gastón ejecuta sus consultas con el `ServicioAcademico` creado por FastAPI para ese mismo snapshot.

Las cuentas, preferencias y registros de progreso conservan su almacenamiento. Para una cuenta existente de la misma carrera, la elegibilidad reconoce los códigos de la malla vigente y el API de progreso conserva como historial los códigos que requieren revisión. Los horarios siguen vinculados al snapshot original. Si su snapshot no está vigente, la interfaz muestra sus NRC históricos sin mostrar docentes o bloques como oferta vigente.
