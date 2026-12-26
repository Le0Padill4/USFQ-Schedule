---
name: usfq-deploy
description: Prepara o verifica un release de USFQ Schedule en Vercel y Supabase, incluidas migraciones, respaldo, aislamiento del preview y reversión. Úsala para desplegar solo dentro de la autorización aplicable.
---

# Release de USFQ Schedule en Vercel y Supabase

Consulta `AGENTS.md`, `docs/infraestructura_v3.md` y `docs/despliegue.md` desde la raíz del repositorio.
Identifica el commit, PR, destino y revisión Alembic. La autorización de un preview no habilita producción.
Usa Docker únicamente para desarrollo o pruebas.

1. Comprueba `git status --short`, `git rev-parse HEAD` y `alembic heads`. Verifica el CI del mismo
   commit y revisa omisiones. Conserva cambios locales ajenos. Producción requiere la aprobación aplicable
   de I2 y la vía de PR. La fusión a main puede activar un despliegue.
2. Confirma que preview usa una base distinta o permanece en modo de solo lectura. Verifica origen,
   modo del catálogo y nombres de variables requeridas sin revelar valores. Prueba escrituras solo en una
   base desechable con fixtures sintéticos. Comprueba que el artefacto no incluye secretos ni datos privados.
3. Antes de modificar la base autorizada, comprueba respaldo cifrado y restauración aislada, compatibilidad
   con la versión anterior y procedimiento de reversión. Verifica el esquema activo y la revisión en línea.
   En Supabase usa el esquema privado y sus permisos específicos. Vercel no ejecuta las migraciones
   manuales. Si faltan autorización, respaldo verificado o certeza sobre el destino, detén la mutación
   y especifica qué falta. Continúa las verificaciones independientes.
4. Tras desplegar, contrasta el SHA servido con el esperado. Verifica navegación, cabeceras, recursos,
   catálogo publicado, estado de la API y registros sin datos de cuenta. Distingue preview de producción.
   Si falla un control crítico, detén la promoción y sigue el procedimiento de reversión autorizado.
   Prefiere recuperar un despliegue compatible y conservar las tablas aditivas.

Registra revisión, entorno, enlace de despliegue, migración observada, resultados y límites. Un build local
o un preview exitoso no prueban que el cambio esté activo en producción.
