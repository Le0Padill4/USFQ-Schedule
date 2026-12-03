# Demostración del MCP con un agente (2026-12-02)

## Qué se ejecutó
- **Servidor:** `python -m servidor_mcp` por **stdio**, rama `feat/i1-mcp` sobre #53, con PostgreSQL 16 local y temporal.
  - Migraciones `0001`–`0004` y catálogo sintético 202620 importado: 631 NRC y docentes seudónimos.
  - Conexión con el rol `usfq_mcp_lectura` (`servidor_mcp/sql/rol_lectura.sql`). En todas las respuestas, `_meta.usfq/fuente` vale `"postgresql"`.
- **Cliente MCP:** el oficial del SDK `mcp` 2.3.0 (`mcp.Client` con `StdioServerParameters`), mediante `scripts/mcp/cliente_registro.py`. Cada invocación lanza el servidor, negocia el protocolo `2026-07-28` y queda registrada completa en `demo_agente_20261202.jsonl`: argumentos sintéticos, `is_error` y resultado estructurado.
- **Agente:** Claude (Opus 5.5), en la sesión de Claude Code de I1. Eligió cada herramienta y sus argumentos a partir de la pregunta y leyó los resultados.
  - Primero se intentó un **Claude Code anidado** (`claude -p … --mcp-config`), para que el agente cliente fuera el propio Claude Code. Respondió «Authentication error» y no se forzaron credenciales.
  - Por eso el agente no es un cliente MCP integrado. Las llamadas, en cambio, sí pasan por el protocolo MCP real.
  - Para repetirlo con Claude Code o Codex propios, ver «Configurar un cliente» en `docs/mcp.md`.

**Perfil sintético** usado en todas las consultas personalizadas: `{"sintetico": true, "carrera": "1CMP", "aprobadas": ["ESL 0001", "ESL 0002", "ESL 0003"]}`.

## Preguntas, invocaciones y resultados

Los resultados se copian del JSONL, sin editarlos.

| # | Pregunta | Invocaciones reales | Resultado |
|---|---|---|---|
| 0 | (descubrimiento) | `tools/list` | Las 8 herramientas |
| 1 | ¿Qué materias puedo tomar después de aprobar Inglés 3? | `get_eligible_courses` | 25 habilitadas, 26 bloqueadas y 3 aprobadas (ver detalle 1) |
| 2 | ¿Qué prerrequisitos necesito para Estructuras de Datos? | `search_courses` («Estructuras de Datos») → `get_prerequisites` (CMP 3002) → `get_prerequisites` (CMP 2102) | Ver detalle 2 |
| 3 | ¿Qué ejercicios son compatibles con esta teoría? (teoría 4348 de MAT 1201) | `list_offerings` (MAT 1201) → `get_linked_components` (4348) | Ver detalle 3 |
| 4 | Genera cinco horarios sin clases los viernes | `generate_schedules` (5 materias de primer semestre, `dias_bloqueados: [4]`, `k: 5`) | Ver detalle 4 |
| 5 | Valida este horario y explica los conflictos | `validate_schedule` (horario 1 con el ejercicio 4356 y una segunda teoría, 4350) | Ver detalle 5 |
| 6 | Incluye una materia de cero créditos | `generate_schedules` (las mismas 5 materias + ESL 0004, sin viernes, `k: 3`) | Ver detalle 6 |

**Detalle de los resultados:**

1. **Materias tras Inglés 3.**
   - Habilitadas: ESL 0004 (Inglés 4, 0 créditos), ESP 1001, CMP 1001, MAT 1201, ECN 1001, MAT 1401, CMP 1101, entre otras.
   - ESL 0005 bloqueada: «Debe aprobar ESL 0004 (Inglés Nivel 4) o inglés exonerado nivel ≥ 4».
   - CMP 3002 bloqueada: «Debe aprobar CMP 2102».
2. **Prerrequisitos de Estructuras de Datos.**
   - CMP 3002 (semestre 5 en 1CMP y 1MAC) requiere CMP 2102 (Programación Avanzada en C++).
   - CMP 2102 requiere CMP 1101 o IEE 3080.
   - CMP 3002 habilita CMP 4004E, CMP 3004, CMP 4007 y CMP 4002.
3. **Ejercicios compatibles con la teoría 4348.**
   - La vinculación es `compatible`, y la elegida es 4348 + **4355**: comparten los códigos «Agrupado con» VJ y VK.
   - 4356, 4462, 4357, 4463 y los demás ejercicios son incompatibles, por ejemplo: «Teoría 4348 (VJ|VK) no está agrupada con Ejercicios 4356 (VL|VM)».
4. **Cinco horarios sin viernes.**
   - Estado `optimo` («Óptimos verificados: la búsqueda exploró todas las combinaciones»), con 4204 nodos.
   - 5 horarios distintos, todos con 15 créditos y clases solo de lunes a jueves.
   - Todos tienen **puntaje 0**: la herramienta no recibe preferencias (ver «Límites»).
5. **Validación con conflictos.** `valido: false`, con 4 problemas:
   - `no_vinculados` 4348–4356;
   - `componente_repetido` 4348–4350 («dos paralelos de MAT 1201 · Teoría»);
   - `no_vinculados` 4356–4350;
   - `cruce` 4356–4391 («MAT 1201 (4356) se cruza con MAT 1401 (4391)»).

   Además, las restricciones de campus aparecen como «sin verificar».
6. **Materia de cero créditos.**
   - Estado `optimo` con 3 horarios.
   - Cada uno incluye ESL 0004, NRC 2848, de lunes a jueves de 16:00 a 17:20, **con 0 créditos**. El total sigue en 15 créditos.

Con estos resultados, la respuesta del agente a cada pregunta es la columna «Resultado». No hay conversación inventada: lo que no está en el JSONL no se afirma.

## Límites observados
- **Sin preferencias en la generación.** `generate_schedules` no acepta preferencias, así que la generación sin preferencias empata en puntaje 0. Esto viene del contrato original de la herramienta (`docs/mcp_herramientas_i2.md`); agregar preferencias sería una ampliación y queda fuera del cierre.
- **Requisitos no publicados.** CMP 5992, PAS 4000 e ING 0001 aparecen habilitadas porque la malla pública no les publica requisitos. El resultado lo advierte en `reglas_desconocidas` (por ejemplo, «Notas mínimas y requisitos de graduación: no se modelan»).
- **Restricciones de campus o nivel.** Quedan «sin verificar» si el perfil no declara `nivel`.
