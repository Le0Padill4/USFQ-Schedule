# Arquitectura de USFQ Schedule v4.5

La aplicación sirve el frontend y FastAPI en el mismo origen HTTPS de Vercel. PostgreSQL en
Supabase mantiene el catálogo versionado, las cuentas y los recursos persistentes. El MCP se
ejecuta en un proceso local separado. El [manual](manual_v3.md) describe las funciones del estudiante
y [la referencia REST](api.md) detalla qué datos cruzan cada interfaz.

## Estado de la vista móvil

Los módulos ES usan la misma API y el mismo motor académico en celular y escritorio.
`generador-movil.js` conserva el formulario al cambiar de ruta. `malla-movil.js` separa el estado
de lectura por carrera. Ambos descartan la memoria al salir de la sesión. `deslizar.js` comparte
el gesto de cierre de la ficha y de Gastón. Se mantiene una alternativa por botón y por teclado.

`panel-movil.js` consulta el horario principal de la cuenta. La API valida al propietario y guarda
su UUID en `user_preference.data`. Al actualizar las preferencias del generador, PostgreSQL
fusiona los campos en la fila y conserva esa elección. La lectura del motor excluye el UUID.
La selección de una visita usa memoria temporal. Al crear una cuenta con copia, se busca el horario
equivalente guardado en el servidor y se usa su nuevo UUID. La caché de la PWA continúa limitada
a archivos estáticos públicos.

## Visión general

```mermaid
flowchart TB
  subgraph Navegador
    WEB["Web y PWA · módulos ES"]
    LOCAL["GPA, CSV, grafo, simulaciones e iCalendar"]
    VIS["Visita en memoria"]
    WEB --> LOCAL
    WEB --> VIS
  end
  subgraph Vercel
    CDN["Contenido estático de public/"]
    API["FastAPI · main.py y api/"]
    G["Gastón · reglas y fuentes"]
  end
  subgraph Motor
    SA["ServicioAcademico y proyección de carrera"]
    DOM["Grafo Y/O, AVL, índice NRC, CSP y branch and bound"]
    SA --> DOM
  end
  subgraph Persistencia
    REPO["CatalogRepository"]
    PG[("PostgreSQL · usfq_schedule_private")]
    IMP["Importador autorizado"]
    IMP --> PG
    REPO --> PG
  end
  MCP["Proceso local MCP · stdio"]
  CDN --> WEB
  WEB --> API
  VIS --> API
  API --> G --> SA
  API --> SA
  API --> REPO
  API --> PG
  MCP --> SA
  MCP --> REPO
```

El motor es una biblioteca Python que corre dentro de FastAPI o del proceso MCP. El diagrama muestra
dependencias de código. No hace falta operar otro servicio de cálculo.

## Capas y responsabilidades

| Componente | Responsabilidad | Límite |
|---|---|---|
| `public/js/app.js`, `ui.js`, `api.js` | Rutas por fragmento, estado de la vista, formularios, calendario y cliente HTTP | El navegador carece de credenciales de PostgreSQL |
| `public/js/visitante.js`, `estudios.js`, `academico.js` | Simulación temporal, lectura del CSV, GPA, grafo, auditoría y escenarios académicos | Las notas permanecen en la vista. Guardar progreso exige una acción explícita |
| `api/app.py` y módulos de rutas | Sesión, origen, CSRF, límites, validación de modelos, operaciones por propietario y administración | La identidad del titular procede de la sesión. Los permisos administrativos se verifican en el servidor |
| `services/` | Elegibilidad, restricciones, oferta, componentes, generación, planes, cohortes y respuestas de Gastón | Reutiliza datos del catálogo seleccionado sin abrir conexiones a PostgreSQL |
| `domain/` | Grafo curricular, índices de cursos y NRC, resolución de restricciones, ordenación de resultados | Independiente de HTTP, Pydantic y PostgreSQL |
| `persistence/` | Importación, lectura y almacenamiento de versiones, migraciones y permisos | El rol de importación es independiente del rol de la API |
| `servidor_mcp/` | 12 operaciones académicas de lectura con esquemas cerrados | Sin acceso a tablas de cuentas, escritura, SQL arbitrario ni transporte remoto habilitado |

## Cómo se relacionan

### Catálogo, versiones y cobertura

La fuente y el período configurados seleccionan la publicación. Cada `catalog_snapshot` enlaza una
oferta con una versión de `curriculum_snapshot`. La API vuelve a consultar qué publicación está activa.
La caché por proceso conserva como máximo dos catálogos identificados por conexión, id y huella del
contenido. Ocho cerrojos coordinan su construcción para evitar recalcular la misma entrada en solicitudes
concurrentes. Los grafos de cada carrera se construyen bajo demanda. La caché no contiene perfiles.

La importación valida procedencia, estructura, conteos y carreras en uso antes de publicar. Para actualizar
mallas se reutiliza la oferta autorizada, sin extraer secciones ni docentes de nuevo. El importador crea
versiones en una transacción. Un administrador puede activar una versión preparada o restaurar una retirada
mediante una función de base con comprobación de rol y auditoría. Los horarios conservan la referencia
a su publicación. Si solo cambia la malla y la oferta sigue siendo equivalente, la API lo reconoce mediante
`offer_digest`.

La [verificación del 26 de diciembre](evidencias/catalogo_v3_2026-12-26.md) encontró 70 códigos únicos
y pudo contrastar 66 mallas y 1 031 códigos de materia. Las cuatro páginas inaccesibles quedan pendientes.
La versión por carrera se calcula sobre contenido curricular y se distingue de la fecha de descarga.
Para identificar una cohorte se necesita una asociación documentada. Mientras falte se informa
`sin_confirmar`. La cobertura histórica cuenta códigos concretos con secciones y excluye casillas.
Un NRC registrado puede estar lleno o tener restricciones. Más detalles en [Catálogo](catalogo_v3.md).

### Cuenta, visitante y planificación

Una cuenta conserva su progreso, preferencias, horarios y escenarios. La API carga la identidad de
la cookie de sesión y verifica la propiedad del recurso. La importación aditiva confirma en el navegador
los códigos de materias antes de enviarlos. El servidor bloquea el perfil, vuelve a validar carrera y
códigos e inserta el lote sin reemplazar equivalencias. Al pasar a otra carrera en el catálogo autorizado
se conserva el historial ajeno a la nueva malla.

En una visita la web omite credenciales y mantiene las elecciones en memoria. Las solicitudes
`/visitor/*` llevan un perfil académico mínimo a los mismos servicios de elegibilidad, proyección,
validación y generación. El servidor no guarda un perfil de visitante. Salir o recargar la página descarta
la simulación. Los límites de frecuencia y contadores agregados siguen siendo aplicables.

La [proyección de Mi plan](estudios_v3.md) usa `services/plan_carrera.py`. Guardar un escenario conserva
sus parámetros y notas de texto. Al abrirlo se vuelve a calcular con el progreso actual. El navegador
construye el grafo, simula el GPA y compara cambios de carrera, doble carrera y los dos minor documentados.
Se distinguen las cadenas obligatorias de las alternativas. Una equivalencia sugerida, una hipótesis sobre
una regla dudosa o una proyección de finalización requieren confirmación institucional.

### Generación y comparación

El servicio combina teoría, ejercicio y laboratorio antes de buscar horarios. Si un filtro retira todos los
NRC de un componente, no recomienda el resto por separado. Se aplican límites de créditos, horarios,
bloques personales, NRC fijados o excluidos y preferencias. En branch and bound cada opción tiene una
máscara de minutos semanales. La intersección detecta cruces sin redondear los intervalos. El heap
mantiene los mejores resultados. Las pruebas diferenciales contrastan la búsqueda con backtracking
y la enumeración independiente por fuerza bruta.

La respuesta distingue una búsqueda completa de una parcial por tiempo o nodos. El estudiante puede
comparar el principal y sus respaldos o excluir un NRC y repetir la consulta. Guardar vuelve a validar
los componentes y comprueba el puntaje firmado cuando corresponde. Las recomendaciones no reservan
cupos. Consulta los [resultados del benchmark y sus límites](motor_v3.md).

### Compartir, agenda y uso sin conexión

El propietario puede emitir una credencial de lectura por horario guardado, sustituirla o revocarla.
`api/compartir.py` valida la huella y la fecha de expiración y usa la publicación guardada. La vista
compartida solo recibe período, códigos de materia, NRC, componentes, días y horas. El enlace dura
siete días y cualquiera que lo reciba puede reenviarlo.

`public/js/fechas.js` presenta seis fechas del semestre regular de grado 202620 con enlace a la fuente.
El recordatorio al abrir el panel es opcional. El navegador genera el archivo de calendario con una
alarma un día antes y el calendario del usuario gestiona su recepción. La exportación de clases permite
indicar el intervalo correspondiente al estudiante. El service worker conserva recursos estáticos
públicos y excluye las respuestas de la API. La interfaz sin red no sustituye el catálogo conectado.

### Gastón y MCP

[Gastón](asistente.md) combina reglas deterministas, preguntas frecuentes, fuentes y herramientas del
motor. El contexto del mensaje puede referirse a una materia o carrera anterior. Solo la sesión aporta
el progreso personal del servidor. En la vista del GPA, una consulta directa puede leer los promedios
que ya calculó el navegador. No se ha activado un proveedor de modelos de lenguaje.

El [MCP](mcp.md) usa el mismo motor, la fuente y el período que configure su operador. PostgreSQL solo
le permite leer publicaciones vigentes y las mallas correspondientes. Con archivos de prueba se usa el
catálogo sintético. Las consultas personalizadas usan un perfil sintético por defecto. En un proceso
stdio dedicado, el estudiante puede suministrar un resumen privado mínimo. Ese proceso rechaza cambios
de perfil por herramienta.

### Administración y actividad

El panel verifica `app_role`. Permite revisar versiones, validar importaciones en seco, examinar reportes
y consultar acciones de administración. La tabla `daily_activity` suma solicitudes, milisegundos y errores
por día UTC y tipo. El panel combina siete días con recuentos actuales de sesiones vigentes, bienvenida
incompleta, horarios y planes. Las carreras con menos de cinco perfiles se agrupan. La
[referencia de métricas](api.md#administración-y-reportes) explica los denominadores y sus límites.
La auditoría de intervenciones administrativas se guarda aparte e identifica al administrador.

## Despliegue

Vercel distribuye `public/` y ejecuta `main.py`, que importa `api/main.py`. La función usa
`NullPool` y el rol `usfq_schedule_api` para acceder al esquema privado. La revisión
`0007_plataforma` habilita recuperación, planes, reportes y administración. La
`0008_enlaces_actividad` agrega enlaces, métricas e índices. Las migraciones son manuales. El MCP
no forma parte de la función pública. Docker Compose se reserva para pruebas y desarrollo.

Las pruebas con PostgreSQL local caracterizan la implementación en las condiciones medidas. La capacidad
y el costo efectivos de Vercel y Supabase dependen de la configuración y el uso de cada entorno.
Consulta [operación](despliegue.md), [seguridad](seguridad.md) y [pruebas de carga](infraestructura_v3.md).

## Evolución por bloques

| Bloque | PR | Capa | Qué se añadió |
|---|---|---|---|
| B1 Infraestructura y seguridad | #65 | API, persistencia, despliegue | Previews de Vercel sin escritura en producción (`api/entorno.py`), observabilidad con `X-Request-ID` y logs con allowlist, RLS y roles mínimos, encabezados de seguridad |
| B2 Mallas multicarrera | #66 | Datos, servicios, MCP, web | 66 mallas de la malla digital pública (`scripts/mallas/`), carga perezosa (`MallasPerezosas`), validación por formato (`domain/carreras.py`), importador con `--reutilizar-oferta-publicada` |
| B3 Generador | #67 | Dominio, servicios, API, web | Hora de entrada/salida, docentes obligatorios o preferidos, diversidad, presupuesto de tiempo, sugerencias verificadas y alternativas en el constructor. Sin cambiar los resultados de v1.0 |
| B4 Gastón | #68 | Servicios (asistente), web | `GuiaCarreras` (`carreras.py`) responde sobre las 66 mallas con procedencia; `planificador.py` traduce frases a parámetros del generador y las sugerencias a botones (ida y vuelta probada); requisitos que cambian por carrera |
| B5 UX/UI | #69 | Web | Tokens y componentes (`docs/sistema_diseno.md`), onboarding con búsqueda, panel, «Oferta y docentes», `.ics` (`public/js/ics.js`), estados de error y sin conexión, accesibilidad. Sin framework y sin cambios de backend |
| Flujo y documentación | #70 | Pruebas, docs | E2E del flujo completo e informe consolidado ([`entrega/evolucion_integral_2026-12.md`](entrega/evolucion_integral_2026-12.md)) |

La tabla recoge los antecedentes de diciembre. Las reglas actuales de v3 se describen arriba.

## Referencias

- [Contrato de integración](CONTRATOS_INTEGRACION.md), [asistente](contratos_asistente.md) y [motor](motor_operaciones.md).
- [Importación](u2_importacion.md), [integración local](u4_integracion_real.md) y [privacidad de docentes](privacidad_docentes.md).

## Flujo del semestre

`semestre.js` gestiona la agenda, el calendario, los objetivos y la asistencia. Los cálculos en
`semestre-calculos.js` usan enteros en centésimas. El panel lee el mismo registro por período.
`proxima-clase.js` calcula el siguiente bloque a partir de un solo horario válido. El comparador
de amigos recibe únicamente el contenido mínimo de un enlace de lectura y compara localmente.

En una visita, el adaptador de memoria conserva copias separadas sin enviar la agenda al servidor.
Tras el consentimiento y el alta, cada agenda se transfiere solo a un período vacío y se verifica
antes de abandonar el modo de visita. Con sesión, `api/semestre.py` compara y actualiza la revisión
en una sentencia atómica de PostgreSQL sobre la clave cuenta/período. La lectura inicial no inserta
filas. Los datos no participan en el motor de horarios, el asistente o el cálculo local de GPA.
