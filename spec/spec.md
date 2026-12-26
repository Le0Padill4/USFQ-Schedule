# Especificación del producto

## Problema y usuario
Un estudiante necesita saber qué materias puede tomar y combinar NRC/paralelos sin violar prerrequisitos ni horarios.

## MVP
Cuenta de demostración; carrera y malla; materias aprobadas; consulta de oferta académica permitida; materias habilitadas; generación de horarios según restricciones/preferencias; explicación del resultado. Catálogo académico autorizado en el entorno funcional. Los datos de prueba se cargan explícitamente.

## Requisitos

- R1: autenticar y asociar materias aprobadas a un usuario de demostración.
- R2: mostrar malla y prerrequisitos por carrera.
- R3: no ofrecer una materia cuyo prerrequisito no esté aprobado.
- R4: obtener NRC/profesor/horario solo de fuente registrada o fixture identificado.
- R5: no generar horarios con reuniones superpuestas.
- R6: ordenar resultados según preferencias declaradas y explicar el puntaje.
- R7: MCP responde consultas académicas permitidas con acceso de solo lectura.
- R8: CI verifica lint, pruebas y build; release final documenta límites.

Criterios verificables y BDD están en `spec/features/`. Toda ampliación del MVP necesita aceptación en PR.

## Ampliación PAA (2026-12-01, I1 Soaks2112)

Equipo PAA: I1 Soaks2112 (experiencia de usuario, importación académica, elegibilidad y generador) e I2 Le0Padill4 (PostgreSQL, FastAPI, autenticación, MCP e infraestructura). La autoría histórica de Estructuras de Datos no cambia.

- R9: solo se muestran como disponibles las materias cuyo requisito Y/O se cumple con lo aprobado, lo exonerado (inglés `ESLEXO>=n`, posgrado `GREXO>=1`) o las equivalencias declaradas. Lo que no se puede verificar (correquisitos, notas mínimas, equivalencias oficiales) se informa como regla desconocida.
- R10: cada materia tiene un estado (`aprobada`, `habilitada` o `bloqueada`). Las bloqueadas dicen qué requisito falta.
- R11: teoría, ejercicios y laboratorio de una materia solo se combinan si el catálogo los agrupa («Agrupado con»: comparten al menos un código; ver `docs/vinculos_componentes.md`). Si una materia con varios componentes no publica códigos, la vinculación es desconocida y no se combina automáticamente.
- R12: al elegir una teoría se seleccionan automáticamente sus componentes vinculados, con cupo y sin cruces. Se puede cambiar a otra alternativa válida. Ejercicios y laboratorios no suman créditos.
- R13: las restricciones del catálogo por carrera se aplican. Las de nivel se aplican si el estudiante declara su nivel; si no, se avisan como no verificadas.
- R14: la oferta muestra los docentes publicados (varios, ninguno o sin asignar). Se puede buscar y filtrar por docente, preferir docentes y evitarlos en el generador.
- R15: el generador usa el grafo curricular, el índice AVL, backtracking/CSP, branch and bound y Top-K con heap del dominio. Si corta por presupuesto, marca los resultados como parciales; si no, como óptimos verificados.
- R16: cuenta, perfil y progreso académico (carrera, versión de malla, aprobadas, inglés, equivalencias, preferencias y horarios guardados) se guardan en PostgreSQL vía la API de I2. Cada usuario solo ve y modifica lo suyo. `localStorage` solo guarda preferencias visuales.
- R17: las materias de 0 créditos (inglés) entran al generador: ocupan su horario, cumplen sus prerrequisitos y no suman créditos (`docs/generador_cero_creditos.md`).
- R18: un nivel cubierto por una exoneración que la malla acepta en su lugar (`ESL 000k` ← `ESLEXO>=k`) aparece como «exonerada» y no se ofrece. No se infiere lo que la malla no dice.
- R19: ninguna materia bloqueada puede agregarse por el generador, la validación manual ni la selección de componentes (`docs/auditoria_restricciones.md`).
- R20: el entorno funcional autorizado usa nombres docentes de la fuente; los fixtures en Git y CI usan seudónimos (`docs/privacidad_docentes.md`).
- R21: un asistente académico con la mascota (GIF original) responde preguntas frecuentes desde una base de conocimiento con fuentes oficiales, fecha de consulta y limitaciones. Si no tiene información verificada, lo dice y remite a Registro.
- R22: el asistente consulta el motor (elegibilidad, componentes, generación) con el contexto de la sesión. No modifica datos sin confirmación explícita y rechaza peticiones de secretos o de datos de otros usuarios (`docs/asistente.md`).
- R23: un servidor MCP (`servidor_mcp/`, SDK oficial `mcp` 2.x) expone exactamente las 12 herramientas de solo lectura de `services/asistente/herramientas.py`. Delega en `ejecutar` y `ServicioAcademico`, sin duplicar reglas ni algoritmos. Cada resultado conserva el estado «optimo» o «parcial» del generador.
- R24: el MCP lee el catálogo publicado de PostgreSQL con `CatalogRepository`, mediante una conexión propia en transacciones de solo lectura. El rol recomendado solo tiene `SELECT` sobre `catalog_snapshot` y `curriculum_snapshot`; no puede leer usuarios, sesiones, CSRF ni intentos. Fuera de PostgreSQL solo usa los archivos sintéticos, y únicamente si se pide de forma explícita.
- R25: el MCP admite por defecto un perfil sintético explícito por consulta. Solo un proceso stdio dedicado puede abrir, al arrancar, un resumen mínimo exportado voluntariamente por el estudiante y protegido por permisos del sistema. En ese modo rechaza perfiles en las llamadas. Valida versión del resumen, carrera publicada, códigos de la malla, rangos y tamaños. No consulta tablas de usuarios ni acepta identificadores como identidad.
- R26: el MCP valida con JSON Schema antes de ejecutar. Rechaza parámetros desconocidos, herramientas no registradas, argumentos y resultados demasiado grandes, y limita la concurrencia y el tiempo. Los errores devuelven un código y un mensaje, sin trazas, SQL ni secretos.
- R27: el transporte por defecto es stdio. Streamable HTTP solo arranca con `USFQ_MCP_HTTP_PRUEBAS=1`, en loopback y con protección contra DNS rebinding, hasta que exista autenticación acordada con I2.
## Contrato PAA propuesto para integración

El contrato de la web de Soaks en `docs/contratos_paa.md` de la rama `feat/i1-web-cuentas` es la referencia a revisar y aceptar en PR antes de cerrar la integración. PostgreSQL conserva cuentas, progreso, horarios y oferta autorizada; FastAPI autentica, valida y delega las reglas a `ServicioAcademico` y `domain/`. La sesión usa cookie HttpOnly, Secure y SameSite=Lax, CSRF, expiración y revocación. El aislamiento, la persistencia tras reinicio y los límites de acceso son criterios verificables, no capacidades ya demostradas. Los escenarios propuestos están en `spec/features/paa_backend.feature`.

## U2: primer incremento de persistencia

La primera migración propuesta conserva instantáneas por período y procedencia,
NRC como texto, reuniones y múltiples docentes. Una clave foránea compuesta
impide mezclar períodos. Una publicación por período es única; la publicación
transaccional, importación, usuarios y el resto del esquema requieren incrementos
posteriores y no se consideran implementados por esta migración.

### Contrato de importación sintética U2

El importador acepta el formato explícito de #43, valida antes de escribir,
retiene el texto de vinculación y los códigos sin convertir una deducción empírica
en norma, y publica bajo bloqueo transaccional por período. Los resultados y
metadatos no incluyen etiquetas de docentes que no sean sintéticas. Una fuente
vacía o inválida no retira el catálogo anterior. La importación no confiere
permisos sobre fuentes privadas ni demuestra completitud institucional.

Las importaciones rechazadas registran una categoría fija, sin texto ni datos
recibidos, mediante una transacción separada cuando PostgreSQL está disponible.

### U3: sesiones y perfiles

Las cuentas de demostración usan contraseñas con Argon2id y sesiones persistentes
revocables; las solicitudes autenticadas se asocian al usuario de la sesión.
La cookie es HttpOnly, Secure y SameSite=Lax. La escritura exige CSRF y origen
permitido; sus garantías se acreditan con pruebas PostgreSQL e HTTP.

### Integración real U4

Las rutas académicas consumen snapshots PostgreSQL y el servicio académico;
las operaciones personalizadas usan la sesión. Una malla incompatible se
rechaza, una restricción desconocida se informa y un horario solo se guarda tras
validación con su snapshot. El puntaje provisto por el cliente no se almacena.
