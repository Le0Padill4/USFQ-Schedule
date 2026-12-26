# Mi plan de carrera · guía y criterios de cálculo

Abre **Mi plan** para usar las herramientas de planificación. Mantén las materias aprobadas al día
en **Malla**. Las proyecciones son estimaciones para conversar con tu coordinación y con Registro.
No certifican requisitos, autorizaciones, cupos ni fecha de graduación.

## Prerrequisitos y graduación

- En `#/plan?ver=grafo`, selecciona una materia y sigue sus conexiones en cualquiera de las dos
  direcciones. En cada grupo basta una alternativa, pero se deben cumplir todos los grupos.
  Los estados proceden del motor de elegibilidad. Los códigos externos y los requisitos que la fuente
  no permite resolver se indican por separado. Las barras y recuentos usan los créditos de la malla.
- La ruta crítica es una cadena máxima del grafo de requisitos **obligatorios conocidos y pendientes**.
  El cálculo recorre el grafo en orden topológico. Excluye las alternativas, casillas, reglas ajustadas
  o desconocidas y los ciclos. El listado de prioridades de la proyección también contempla caminos
  alternativos y puede sugerir otras materias.
- En `#/plan?ver=auditoria`, revisa el detalle por grupo y la guía de especialización que tiene tu malla.
  Las categorías son orientativas. La clasificación agrupa códigos y nombres identificables por área
  y no permite contar la misma fila dos veces. El total distingue créditos cubiertos y pendientes.
  Si el total que declara la fuente difiere de la suma calculada, se muestra una advertencia.
  Las casillas genéricas siguen pendientes. La app no valida la imputación de electivas, el mínimo
  de nota, Writing Intensive, títulos o prácticas. Los niveles de inglés se cuentan aunque valgan
  cero créditos. El historial ajeno a la malla se presenta aparte.
- La proyección reutiliza `POST /api/v1/me/plan/projection` y el planificador existente. Incluye
  las reglas sin confirmar como hipótesis explícitas. Si quedan cursos sin ubicar, no anuncia
  un semestre de cierre. En **Proyección** puedes ajustar límites y fijar materias.

## Importación voluntaria y privacidad

En `#/plan?ver=historial`, elige un CSV UTF-8 de hasta 64 KiB y 300 filas, con el encabezado
`codigo`. Escribe un único código de materia aprobada por fila, sin comillas, nombres, identificadores
ni notas. La vista muestra un ejemplo de formato con tu malla. Solo los códigos concretos reconocidos
aparecen seleccionados. Para corregir una fila elige otra materia, o selecciona omitir. Puedes
descartar la vista previa sin guardar nada. Se conservan las materias y equivalencias previas.

La lectura ocurre en memoria en el navegador, sin guardar el archivo en el servidor o en el almacenamiento
local. Al pulsar **Agregar**, confirma el número de materias y la carrera. Con una sesión autenticada
se ejecuta `PATCH /api/v1/me/passed-courses` según el [contrato](CONTRATOS_INTEGRACION.md).
El cuerpo admite exclusivamente `carrera` y `aprobadas`. La petición requiere origen, sesión y token
CSRF válidos. El límite por cuenta es 12 intentos por minuto. El servidor bloquea la fila del perfil,
verifica la carrera activa y todos los códigos, excluye casillas y equivalencias, y hace una única
inserción sin reemplazos. Las importaciones simultáneas se serializan y repetir el envío no duplica
créditos. Responde con el número de altas. El modo visitante mantiene el progreso temporal y envía
al motor de simulación solo el contexto académico necesario.

## Simulador de GPA

En `#/plan?ver=gpa`, separa las cargas de períodos anteriores, del actual y futuras. Para agilizar
el ingreso puedes sumar los créditos que tuvieron la misma nota en cada grupo. El cálculo divide
la suma de puntos ponderados entre los créditos computables. Usa los intentos que consten en tu
kárdex. El simulador no deduce una aprobación a partir de una letra ni decide cómo computar
repeticiones u homologaciones. La edición consultada del
[Manual de grado USFQ de abril de 2024, pp. 46–48](https://www.usfq.edu.ec/sites/default/files/2024-04/manual-del-estudiante-de-grado-23042024.pdf#page=46)
indica A, B, C, D con valores 4, 3, 2, 1 y F o N con cero. Las opciones sin incidencia en el promedio
y los cursos de cero créditos se excluyen del divisor. Una raya indica que no hay créditos computables.
Confirma la vigencia de la norma con Registro.

El GPA acumulado usa períodos anteriores y actual. La simulación incorpora además las notas futuras.
Para una meta se resta del puntaje objetivo el puntaje acumulado y se divide por los créditos futuros
computables. El mínimo se muestra redondeado hacia arriba a centésimas y se señala si supera 4.
El formulario no envía las notas. Se borra al abandonar la vista.

## Cambio de carrera, segunda carrera y minors

En `#/plan?ver=carreras`, elige el tipo de estudio y ajusta la carga para comparar dos escenarios.
Los escenarios son locales y no modifican tu perfil. Se usa el orden de malla y solo se ubica una
materia si sus grupos Y/O se cumplen con períodos anteriores. Las casillas reservan carga, las reglas
dudosas quedan sin ubicar y las distribuciones incompletas se señalan. El límite técnico de ocho
cursos por semestre coincide con el de la proyección principal.

- **Cambio** usa como hipótesis de reconocimiento solo materias aprobadas con código, nombre,
  créditos y reglas coincidentes. El informe separa los cursos en conflicto. No descuenta casillas,
  exoneraciones declaradas, equivalencias, PASEM ni cursos finales identificados.
- **Doble carrera** propone terminar primero la malla de origen y reservar otra etapa para las
  materias adicionales. Las coincidencias son candidatas sujetas a aprobación. El
  [Manual de grado USFQ, pp. 42–45](https://www.usfq.edu.ec/sites/default/files/2024-04/manual-del-estudiante-de-grado-23042024.pdf#page=42)
  incluye restricciones de modalidad, carrera, jornada, plazos, rendimiento y autorizaciones.
  La aplicación advierte de las incompatibilidades detectables por modalidad y nombre, y separa
  PASEM y el curso final. No supone autorización ni simultaneidad efectiva.
  **Generar horario de ambas carreras** abre el [generador](manual_v3.md#armar-un-horario-de-doble-carrera)
  con el destino elegido. El generador combina clases de un período y evalúa cada malla por separado.
  Tu proyección a largo plazo, las aprobadas del perfil y la carrera principal se conservan.
- **Minor en Emprendimiento** usa la
  [malla de CADE de 2026](https://www.usfq.edu.ec/sites/default/files/2026-04/usfq-subespecializacion-cade-emprendimiento_2026.pdf).
  Cambia el selector de colegio para distinguir FIN 2001 de FIN 3084. Se reserva la carga completa
  de 15 créditos. Si faltan los requisitos de FIN 2001, la estimación queda incompleta.
- **Minor en Computación** usa la
  [malla enlazada por la USFQ](https://www.usfq.edu.ec/es/oferta-academica/minors/minor-en-ingenieria-en-ciencias-de-la-computacion)
  en su [PDF de 2022](https://www.usfq.edu.ec/sites/default/files/2022-03/malla-subespecializacion-poli-ingenieria-en-ciencias-de-las-computacion.pdf).
  De las materias CMP de tres créditos de la malla de Computación se excluyen las de tu propia carrera.
  Se ocupan primero los dos espacios con el nivel más alto y se evita duplicar cursos. Las candidatas
  provienen de una malla de referencia y no necesariamente abarcan todas las opciones disponibles.
  Revisa requisitos externos y vigencia con coordinación.

Estas son las dos subespecializaciones documentadas en esta versión. Otros programas requieren sus
propias fuentes y pruebas. No se descargan nuevas ofertas ni se consulta información de Banner.

## Verificación local

Con datos sintéticos y el catálogo del repositorio se ejecutaron los siguientes comandos.

- `node --test tests/estudios_v3.mjs` pasó 9 pruebas, incluidas las 66 mallas y sus 4.356 pares ordenados.
- `python -m unittest tests.test_plan_carrera tests.test_pwa tests.test_b5_diseno integration_tests.test_historial_v3`
  pasó 27 pruebas con PostgreSQL 16 aislado por socket y migraciones hasta 0007.
- `python tests/e2e/test_estudios_v3.py <carpeta>` pasó tanto con el adaptador de desarrollo como
  contra FastAPI por HTTPS local y PostgreSQL, con el catálogo de prueba del repositorio.
  Se probaron 1280, 768, 375 y 320 px, modo oscuro, navegación del grafo, corrección y cancelación
  de importaciones, rechazo de archivos inválidos, metas sin escritura de notas, incompatibilidades
  y las dos subespecializaciones. Las comprobaciones de nombre accesible y desbordes son heurísticas.
- `python tests/e2e/test_plan_carrera.py <carpeta>` pasó la regresión de proyección y escenarios con el adaptador.

Estas comprobaciones no acreditan despliegue, conformidad WCAG completa ni certificación académica.
