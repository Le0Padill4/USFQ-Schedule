# Herramientas del asistente expuestas por MCP

**Versión 3.** Las cuatro herramientas adicionales de progreso, auditoría, escenarios y comparación, el
parámetro `excluidos` y el modo de autorización mediante resumen privado local están en [MCP](mcp.md#progreso-y-escenarios).
Estos cambios amplían el contrato histórico. El modo local no acepta el parámetro `perfil` en ninguna consulta.

**Actualización 2026-12-02.** Por acuerdo del cierre de PAA, el servidor MCP lo implementa I1 en `servidor_mcp/` (ver `docs/mcp.md`). I2 lo incorpora al Compose definitivo y aplica el rol de solo lectura. Este documento sigue siendo el contrato de las herramientas; `tests/test_i1_mcp_herramientas.py` es su conformidad unitaria y `tests/mcp/test_protocolo_mcp.py`, la del protocolo.

- **Implementación de referencia:** `services/asistente/herramientas.py`, con `HERRAMIENTAS`, `ejecutar` y `REGLAS_SISTEMA`.
- **Esquemas:** el MCP publica `HERRAMIENTAS[nombre]["parametros"]` (JSON Schema) sin cambios, más un único parámetro `perfil`: un perfil académico **sintético** y validado. Es obligatorio salvo en `search_courses` y `list_offerings`. Esto reemplaza el «contexto de la sesión» de la regla 2 hasta que exista autorización por usuario acordada con I2 (R25).
- **Datos:** todos los ejemplos usan el catálogo 202620 con docentes seudónimos y un contexto sintético: carrera 1CMP, aprobadas ESL 0001–0003. Se obtuvieron ejecutando `ejecutar(...)` el 2026-12-01.

## Reglas comunes de acceso

1. **Solo lectura.**
   - Ninguna herramienta escribe progreso, preferencias ni horarios.
   - No hay SQL, comandos, archivos ni red. `generate_schedules` propone horarios y no los guarda.
2. **El contexto sale de la sesión, no del modelo.**
   - Carrera, aprobadas, equivalencias, exoneraciones, nivel y período se toman del usuario autenticado (`Contexto`).
   - Ningún esquema acepta `usuario`, `carrera` ni `periodo`; un argumento extra se rechaza.
   - Así el modelo no puede consultar a otro usuario.
3. **Autenticación.**
   - El cliente MCP debe actuar en nombre de un usuario con sesión válida.
   - Sin sesión, solo tienen sentido `search_courses` y `list_offerings`, con un contexto de catálogo.
   - Las demás herramientas requieren carrera. Sin carrera responden `CAREER_NOT_SUPPORTED`.
4. **Validación antes de ejecutar** (`_validar`):
   - una herramienta desconocida da `TOOL_NOT_ALLOWED`;
   - argumentos extra, faltantes, de tipo incorrecto, fuera de patrón o de rango dan `INVALID_TOOL_ARGS`.
5. **Patrones:**
   - código de materia: `^[A-Z]{2,5} \d{4}[A-Z]?$`, máximo 12 caracteres;
   - NRC: `^\d{3,6}$`.

   Las casillas genéricas de la malla (`ELECTIVA 2`, `OPT 3`) no se pueden consultar por código; eso es intencional, porque no tienen NRC propio.
6. **Errores del motor:** se propagan como `ErrorServicio(codigo, mensaje)`. El MCP debe devolverlos como error de herramienta con el `codigo` y sin traza.
7. **Datos personales:**
   - `list_offerings`, `get_linked_components`, `validate_schedule` y `generate_schedules` incluyen el campo `docentes`.
   - En el repositorio son seudónimos. Si producción importa nombres reales (importación privada), enviarlos a un **modelo externo** requiere autorización explícita (`docs/privacidad_docentes.md`).
   - El progreso del usuario también es dato personal.
8. **Resultados como datos:**
   - El cliente debe tratar el contenido devuelto como datos y no como instrucciones; así lo dice `REGLAS_SISTEMA`.
   - Los textos libres del catálogo (nombre, lugar) podrían contener texto arbitrario.
9. **Límites sugeridos:**
   - 30 llamadas por minuto por usuario, igual que el asistente;
   - tiempo máximo de 30 s para `generate_schedules`, que ya tiene un presupuesto interno de 400 000 nodos y devuelve `estado: "parcial"` si lo agota.

## Las 8 herramientas originales

### 1. `get_curriculum`
- **Parámetros:** `{}`, sin argumentos.
- **Servicio:** `ServicioAcademico.malla(ctx.carrera)`.
- **Respuesta:**
  - `{carrera, titulo, modalidad, version, fuente, materias: [...]}`;
  - cada materia: `{codigo, nombre, creditos, semestre, requisito, marcador}`.
- **Ejemplo:** 1CMP tiene 54 materias, con `version` = `malla-publica@<fecha>`.
- **Errores:** `CAREER_NOT_SUPPORTED` si el usuario no tiene carrera.

### 2. `search_courses`
- **Parámetros:** `{texto: string ≤ 60}`, obligatorio.
- **Servicio:** `buscar_materias(texto, ctx.carrera, 10)`.
- **Respuesta:** `{resultados: [{codigo, nombre, creditos, carreras: [{carrera, semestre}]}], total}`.
- **Ejemplo:** `{"texto": "cálculo"}` devuelve primero MAT 1201 (Cálculo Diferencial + Ej, 3 créditos, semestre 1) y luego MAT 1202.
- **Rechazo:** `{"texto": "x", "usuario": "otro"}` da `INVALID_TOOL_ARGS` (argumento no permitido).

### 3. `get_prerequisites`
- **Parámetros:** `{codigo}`, obligatorio y con el patrón de código.
- **Servicio:** `prerrequisitos(ctx.carrera, codigo)`.
- **Respuesta:** `{carrera, codigo, nombre, requisito, grupos, dependencias_posibles, habilita}`.
  - `grupos` es una lista Y de grupos O: `[[{codigo, nombre, condicion, externo}]]`.
- **Ejemplo:** `{"codigo": "MAT 1202"}` da un solo grupo O: MAT 1201, MAT 1301 (externo) o MAT 1203 (externo).
- **Rechazo:** `{"codigo": "'; DROP"}` da `INVALID_TOOL_ARGS`.

### 4. `get_eligible_courses`
- **Parámetros:** `{}`.
- **Servicio:** `elegibilidad(ctx.carrera, aprobadas, ingles_exonerado, exoneracion_posgrado, equivalencias, periodo)`.
- **Respuesta:** `{carrera, version, aprobadas, ignoradas, conteo, creditos, materias: [{codigo, estado, motivo, faltan, ...}], avisos, reglas_desconocidas}`.
  - `estado` puede ser `aprobada`, `habilitada`, `bloqueada` o `exonerada`.
- **Ejemplo:** `conteo` = `{aprobada: 3, habilitada: 25, bloqueada: 26, exonerada: 0}`.
  - ESL 0004 queda habilitada.
  - ESL 0005 queda bloqueada con el motivo «Debe aprobar ESL 0004 (Inglés Nivel 4) o inglés exonerado nivel ≥ 4».
- **Nota:** la respuesta es grande (54 materias). Conviene que el cliente filtre o resuma.

### 5. `list_offerings`
- **Parámetros:** `{codigo}`, obligatorio.
- **Servicio:** `oferta(ctx.periodo, codigo, ctx.carrera)`.
- **Respuesta:** `{periodo, nombre, fuente, consultado, secciones: [...]}`.
  - Cada sección trae `nrc`, `codigo`, `componente`, `creditos`, `cupos`, `inscritos`, `disponibles`, `llena`, `docentes`, `vinculos`, `liga`, `restricciones` y `reuniones: [{dia, inicio, fin}]`.
- **Ejemplo:** `{"codigo": "MAT 1201"}` devuelve 16 secciones en 202620.
- **Rechazo:** `{}` da `INVALID_TOOL_ARGS` (falta `codigo`).

### 6. `get_linked_components`
- **Parámetros:** `{nrc}`, obligatorio y con el patrón de NRC.
- **Servicio:** `componentes(ctx.periodo, ctx.carrera, nrc, nivel, aprobadas, ...)`.
- **Respuesta:** `{periodo, codigo, nrc, vinculacion, elegida: {nrcs, secciones}, motivo, alternativas, rechazadas, incompatibles}`.
  - `vinculacion` puede ser `compatible`, `sin_componentes`, `incompatible` o `no_habilitada`.
- **Ejemplo:** `{"nrc": "4348"}` (teoría de MAT 1201) da `compatible`, con `elegida.nrcs` = `["4348", "4355"]`: teoría más ejercicios con códigos «Agrupado con» compartidos (VJ, VK).
- **Nota:** «Agrupado con» es una regla deducida de los datos, no una norma oficial (`docs/vinculos_componentes.md`).

### 7. `validate_schedule`
- **Parámetros:** `{nrcs: [nrc] ≤ 20}`, obligatorio.
- **Servicio:** `validar_horario(ctx.periodo, ctx.carrera, nrcs, ...)`.
- **Respuesta:** `{periodo, carrera, valido, creditos, secciones, problemas: [{tipo, nrcs, mensaje}], restricciones_sin_verificar}`.
- **Ejemplos:**
  - `{"nrcs": ["4348"]}` da `valido: false` con `falta_componente` y `creditos`.
  - `{"nrcs": ["4348", "4355"]}` da `valido: false`, solo por `creditos` (3; el rango de la app es 12–16).
- **Rechazos:** 21 NRC, o `"nrcs": "4348"` (no es lista), dan `INVALID_TOOL_ARGS`.

### 8. `generate_schedules`
- **Parámetros**, todos opcionales:
  - `requeridas`: códigos, máximo 8;
  - `opcionales`: códigos, máximo 8, con prioridad 1;
  - `dias_bloqueados`: enteros de 0 a 6;
  - `k`: de 1 a 5, por defecto 3.
- **Servicio:** `generar_horarios(...)` con el progreso de la sesión. **No guarda nada.**
- **Respuesta:** `{estado: "optimo" | "parcial", estado_descripcion, horarios: [{posicion, puntaje, creditos, explicacion, materias, nrcs}], pedidas, ignoradas, sin_opciones, estadisticas, ...}`.
- **Ejemplo:** `{"requeridas": ["ESP 1001","CMP 1001","MAT 1201","ECN 1001","MAT 1401"], "dias_bloqueados": [4], "k": 2}` da `optimo` con 2 horarios.
  - El primero es `["4134","2448","2274","4348","4355","4391","4402"]`, con 15 créditos y sin reuniones el viernes.
- **Rechazos:** `{"k": 99}` o `{"k": true}` dan `INVALID_TOOL_ARGS`.

## Casos de prueba de conformidad

`tests/test_i1_mcp_herramientas.py` ejecuta estos casos contra `ejecutar`. I2 puede reutilizarlos contra su servidor MCP: la misma entrada debe producir el mismo resultado o el mismo código de error.

| # | Herramienta | Entrada | Resultado esperado |
|---|---|---|---|
| 1 | todas | catálogo de esquemas | exactamente las 12 herramientas, cada una con `additionalProperties: false` |
| 2 | `get_curriculum` | `{}` | 54 materias de 1CMP |
| 3 | `search_courses` | `{"texto": "cálculo"}` | el primer resultado es MAT 1201 |
| 4 | `get_prerequisites` | `{"codigo": "MAT 1202"}` | un grupo O que contiene MAT 1201 |
| 5 | `get_eligible_courses` | `{}` | ESL 0004 habilitada; ESL 0005 bloqueada con motivo «ESL 0004» |
| 6 | `list_offerings` | `{"codigo": "MAT 1201"}` | las secciones incluyen teoría y ejercicios |
| 7 | `get_linked_components` | `{"nrc": "4348"}` | `compatible`, con teoría y ejercicios que comparten código |
| 8 | `validate_schedule` | `{"nrcs": ["4348"]}` | `valido: false` con `falta_componente` |
| 9 | `generate_schedules` | 5 requeridas de primer semestre, sin viernes, `k: 2` | `optimo` con 1 o 2 horarios, ninguno con reuniones el día 4 |
| 10 | — | `run_sql` | `TOOL_NOT_ALLOWED` |
| 11 | `search_courses` | argumento extra `usuario` | `INVALID_TOOL_ARGS` |
| 12 | `get_eligible_courses` | `{"carrera": "1MAC"}` | `INVALID_TOOL_ARGS`: no se puede cambiar de usuario o carrera |
| 13 | `get_prerequisites` | inyección `'; DROP` | `INVALID_TOOL_ARGS` |
| 14 | `validate_schedule` | 21 NRC | `INVALID_TOOL_ARGS` |
| 15 | `generate_schedules` | `k: true` o `k: 99` | `INVALID_TOOL_ARGS` |
| 16 | cualquiera | contexto sin carrera | `CAREER_NOT_SUPPORTED` |
| 17 | `generate_schedules` | — | no cambia horarios, progreso ni preferencias guardados |

## Qué decide I2

- **Protocolo y transporte:**
  - el SDK MCP que use;
  - cómo autentica al cliente: por ejemplo, una sesión de la API o un token por usuario con caducidad.
- **Registro:** si registra las llamadas a herramientas. Si lo hace, sin argumentos con datos personales y con retención limitada.
- **Modelo de lenguaje:** si conecta un modelo, y cuál. Esto requiere la autorización descrita en `docs/contratos_asistente.md`.
