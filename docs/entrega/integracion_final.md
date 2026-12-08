# Integración final y consolidación de PR — v1.0

**Fecha:** 3 de diciembre de 2026. **Rama candidata:** `release/v1.0`, sobre #61 (`1bf66c8`).

## Estrategia

1. **Un único PR definitivo `release/v1.0` → `main`.**
   - `main` (`8573a45`, la entrega de Estructuras de Datos) es ancestro de `release/v1.0`, así que la fusión no tiene conflictos y conserva el historial, incluida la autoría de josef3883, Le0Padill4 y Soaks2112.
   - La rama contiene el producto completo:
     - motor académico, frontend, PostgreSQL, FastAPI y autenticación;
     - catálogo real autorizado, restricciones, componentes ligados y materias de 0 créditos;
     - generador y horarios persistentes;
     - Gastón, MCP y el Agent Skill;
     - investigación, pruebas, documentación y evidencias.
2. **Modo de fusión.** Se recomienda **merge commit**, no squash, para preservar la autoría de cada commit. Ningún integrante fusiona su propio trabajo sin la revisión del otro.
3. **Cambios posteriores de I2 en Vercel.** Si I2 agrega commits sobre #61 (`codex/restaurar-catalogo-20261203`), se incorporan a `release/v1.0` con un merge, sin rebase ni `--force`.
4. **Después de fusionar,** se cierran los PR de la tabla marcados «cerrar tras la integración», con un comentario que enlace este documento. No se borra ninguna rama ni referencia remota.
5. **Release v1.0.** Se publica solo con `main` integrado, el CI de `main` en verde y la aprobación de ambos integrantes ([`release_v1.0.md`](release_v1.0.md)).

## Consolidación de PR #38–#61

**Cómo se comprobó:** para cada PR se verificó si su commit head es ancestro de `release/v1.0`. Si no lo es, se comparó blob por blob cada archivo que el PR agrega o modifica contra `release/v1.0`.
- **«Iguales»:** el archivo está idéntico.
- **«Evolucionados»:** el archivo existe con cambios posteriores.
- **«Ausentes»:** el archivo no está en `release/v1.0`.

| PR | Autor | Aporte | En `release/v1.0` | Estado de revisión | Acción tras la integración |
|---|---|---|---|---|---|
| #38 | Soaks2112 | Capa `services/` y consolidación de #26/#33 | Contenido integrado vía #48 (20 archivos: 14 iguales, 6 evolucionados) | Aprobado por I2 | Cerrar: redundante |
| #39 | Soaks2112 | Docentes visibles 202620 | Integrado vía #48 **sin** los nombres reales del historial. Ausente: `tests/web/logic.test.mjs`, que probaba `public/logic.js`, eliminado al pasar las reglas a la API en #41 | Sin revisión final | Cerrar: superado por #60 y #61 |
| #40 | Soaks2112 | «Agrupado con», restricciones y elegibilidad estricta | Vía #48 (38 archivos: 17 iguales, 20 evolucionados, 1 ausente, el mismo `logic.test.mjs`) | — | Cerrar: redundante |
| #41 | Soaks2112 | Web con cuentas, contrato `contratos_paa.md` | Vía #48 (64 archivos: 20 iguales, 41 evolucionados) | I2 pidió cambios; atendidos en la evolución posterior (#55, #58, #59) | Cerrar: redundante |
| #42 | Soaks2112 | Materias de 0 créditos, auditoría y benchmarks | Vía #48 (73 archivos: 31 iguales, 39 evolucionados) | — | Cerrar: redundante |
| #43 | Soaks2112 | Catálogo sintético e importación privada | Vía #48 (75 archivos: 33 iguales, 39 evolucionados). El modo sintético queda para CI | — | Cerrar: redundante |
| #44 | Soaks2112 | Asistente y mascota iniciales | Vía #48; los recursos `cerdito-reposo/habla` se reemplazaron por los transparentes `gaston-*` (#59) | — | Cerrar: superado por #59 |
| #45 | Soaks2112 | Agent Skill, linter, cobertura e investigación | Vía #48 (112 archivos: 63 iguales, 43 evolucionados; los 3 ausentes son los recursos de la mascota anterior) | I2 pidió cambios; el skill y sus pruebas están en `release/v1.0` | Cerrar: redundante |
| #46 | Le0Padill4 | Plan de integración PAA (borrador) | Parcial (2 iguales, 2 evolucionados) | — | Cerrar: superado por `PLAN_MAESTRO.md` |
| #47 | Le0Padill4 | U2: persistencia e importación (borrador) | Vía #48 (11 iguales, 9 evolucionados) | Comentado por I1 | Cerrar: redundante |
| #48 | Le0Padill4 | Integración sanitizada de servicios y PostgreSQL | **Ancestro** | Aprobado por I1 | Se incorpora con el PR definitivo |
| #49 | Le0Padill4 | U3: cuentas y perfiles (borrador) | Vía #52 (4 iguales, 9 evolucionados) | Comentado por I1 | Cerrar: redundante |
| #50 | Soaks2112 | Aceptación contra FastAPI, herramientas MCP para I2, capturas | Contenido integrado (17 iguales, 15 evolucionados, 0 ausentes) | — | Cerrar: redundante |
| #51 | Le0Padill4 | Flujo académico real (borrador) | Superado por #52 (17 iguales, 21 evolucionados) | — | Cerrar: redundante |
| #52 | Le0Padill4 | Backend real y aceptación | **Ancestro** | Aprobado por I1, a fusionar junto con #53 | Se incorpora |
| #53 | Le0Padill4 | Sincronización del E2E de registro | **Ancestro** | Aprobado por I1 | Se incorpora |
| #54 | Soaks2112 | Servidor MCP y corrección de concurrencia | **Ancestro** | I2 pidió cambios en `f3978ad`; corregido en `aa4cf90`; **re-revisión pendiente** | Se incorpora |
| #55 | Soaks2112 | Causa raíz del fallo E2E (vista anterior) | **Ancestro** | Aprobado por I2 | Se incorpora |
| #56 | Soaks2112 | Documentación de cierre y defensa | **Ancestro** | Aprobado por I2 | Se incorpora |
| #57 | Le0Padill4 | Cerdito de consultas estático (borrador) | **No integrado** (6 de 7 archivos ausentes) | I1 sugirió no fusionarlo | Cerrar: duplica a Gastón (#59) |
| #58 | Le0Padill4 | Cuentas y asistente en Vercel | **Ancestro** | Aprobado por I1 | Se incorpora |
| #59 | Soaks2112 | Gastón | **Ancestro** | **Revisión de I2 pendiente** | Se incorpora |
| #60 | Soaks2112 | Docentes reales autorizados | **Ancestro** | **Revisión de I2 pendiente** | Se incorpora |
| #61 | Le0Padill4 | Restauración del catálogo autorizado | **Ancestro** (`1bf66c8`) | Aprobado por I1 | Se incorpora |

**Nota sobre #48.** Es la integración **sanitizada**: volvió a aplicar el contenido de #38–#45 sin los commits históricos con nombres reales. Por eso esos PR no son ancestros, aunque su contenido está presente. La autoría original sigue visible en sus PR y en sus ramas, que no se borran.

**PR anteriores a #38** (#9, #11, #26, #34–#36): son trabajo de Estructuras de Datos o borradores previos a PAA y quedan fuera de esta consolidación. No se cierran sin la autorización de sus autores.

## Aprobaciones necesarias antes de fusionar

1. I2 re-revisa #54 (corrección de concurrencia), revisa #59 y #60, y revisa el PR definitivo `release/v1.0` → `main`.
2. I2 da su visto bueno a la actualización de dependencias (FastAPI 0.135.4 y Starlette 1.10.0), porque Vercel instala `requirements.txt`.
3. I1 revisa los cambios que I2 haga en Vercel antes de fusionarlos en `release/v1.0`.
4. Ambos integrantes aprueban `LICENSE` y `NOTICE.md`; josef3883, por la parte de Estructuras de Datos.
5. La protección de `main` (revisión obligatoria) la configura el propietario. Con el token de esta sesión no se pudo consultar (403).
