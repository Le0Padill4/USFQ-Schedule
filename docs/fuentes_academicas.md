# Fuentes académicas y oferta — investigación inicial I2

## Catálogo funcional recuperado — 3 de diciembre de 2026

| Conjunto | Fuente, fecha y alcance |
|---|---|
| 1CMP | [Malla digital oficial de Ingeniería en Ciencias de la Computación](https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla?codigoCarrera=1CMP). Snapshot de malla del 1 de diciembre de 2026 05:16 UTC. 54 entradas, 46 materias concretas y 8 casillas curriculares. |
| 1MAC | [Malla digital oficial de Matemáticas Aplicadas y Computación](https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla?codigoCarrera=1MAC&out=1). Mismo snapshot, 53 entradas, 46 materias concretas y 7 casillas curriculares. La [página de la carrera](https://www.usfq.edu.ec/es/oferta-academica/pregrado/ingenieria-en-matematicas-aplicadas-y-computacion-mac) usa «Ingeniería en Matemáticas Aplicadas y Computación». |
| Oferta recuperada | [Catálogo de cursos USFQ](https://catalogodecursos.usfq.edu.ec/dashboard/home), período `202620`, consulta del 1 de diciembre de 2026 19:11 UTC. JSON histórico de 631 NRC, 64 códigos y 223 nombres distintos, con 554 NRC con un docente, 3 con dos y 74 sin docente asignado. 613 NRC tienen bloques y 605 tienen lugar. |
| Extracción de mayor alcance | 1.164 NRC de 284 materias en las 19 áreas documentadas, según el registro histórico de importación. La normalización conservó las materias de las mallas y cinco optativas de gestión de proyectos, mapeó el sufijo inglés `E` al código base cuando correspondía y filtró otros cursos. La diferencia aritmética es de 533 NRC. Falta el archivo de 1.164 para identificar todas las exclusiones y validar si hay clases pertinentes que faltan. Las 19 áreas fueron una selección del catálogo institucional. |

La comparación actual contra ambas mallas digitales verificó los códigos y créditos de las 92 entradas de materias concretas. El texto de `FIS 2701` en 1CMP difiere en un espacio antes de `+Lab/Ej`. Se contrastaron también 61 consultas oficiales de prerrequisitos de materias distintas. La lógica AND/OR de las 92 entradas coincidió con el snapshot recuperado. Las notas mínimas, correquisitos y equivalencias necesitan el detalle publicado correspondiente, y una alternativa de prerrequisito por sí sola no acredita una equivalencia.

Se conservaron todos los docentes y bloques que figuran en el JSON recuperado, sus NRC, paralelos, cupos, inscritos, tipos, códigos de vinculación y restricciones. En esta versión, `lugar` es el lugar combinado de la primera reunión. Campus, modalidad, edificios y aulas por bloque requieren una exportación con esos campos. Una nueva normalización admite esos datos si se reciben explícitamente. La oferta refleja la consulta original y los cupos pueden haber variado.

El profesor pidió mostrar los nombres publicados asociados a los NRC. La evidencia de esta instrucción es el registro del integrante I1 en [PR #60](https://github.com/Le0Padill4/USFQ-Schedule/pull/60). Los archivos recuperados se usan en el entorno funcional autorizado, fuera de Git. La redistribución pública se evalúa por separado.

## Investigación histórica


Consulta: 25 de noviembre de 2026 (hora de Ecuador). Este documento registra
observaciones, no autoriza recolección automatizada ni afirma que los datos
obtenidos sean completos. El MVP solo permite elegir las carreras 1CMP y 1MAC;
las materias compartidas, Colegio General, inglés, laboratorios, ejercicios,
optativas y electivas se incluyen según reglas verificadas, no por prefijo.

## Mallas oficiales

| Fuente | Observado | SHA-256 del HTML recibido |
| --- | --- | --- |
| [1CMP digital](https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla?codigoCarrera=1CMP) | 9 semestres, 142 créditos | `b734ab3b4d53e4bf8ff43ccc656f107299b095e0cce250f374a97ee4d5d12fe0` |
| [1MAC digital](https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla?codigoCarrera=1MAC&out=1) | 9 semestres y 1 verano, 139 créditos | `b37e1851753c41657ebb5a8b7178e81c342abfe966cdfcbe06b92f2990746a06` |

Los hashes identifican las respuestas HTML de la consulta, no una versión
oficial ni un archivo preservado. Ambas páginas muestran códigos, nombres,
créditos y semestres sugeridos, y advierten que la malla está sujeta a cambios.
Ambas muestran materias como ESP 1001 y MAT 1201. Los controles de prerrequisitos
y descripción funcionan en la muestra revisada, pero no se han inspeccionado
todos ni se conocen todas sus semánticas. Una arista ausente no debe
interpretarse como ausencia de requisitos.

### Muestra de controles y reglas observadas

- En ambas mallas, el control de prerrequisitos de CMP 3002 muestra CMP 2102,
  Programación Avanzada en C++, con nota `C`. El control de descripción muestra
  la descripción de Estructuras de Datos. Verificado manualmente en ambas
  páginas el 25 nov 2026; no extrapolar esta única muestra a otras materias.
- La guía de especialización de 1CMP indica tres optativas de nivel 2000 o
  3000 de cualquier área de la universidad, siempre que se cumplan sus
  prerrequisitos. La guía de 1MAC describe optativas de las áreas CMP, IIN,
  ECN, MAT o IEE de nivel 3000 en adelante. La elegibilidad por materia sigue
  requiriendo verificación; no son listas ya importadas.
- En 1CMP el encabezado dice nueve semestres, pero la tabla también muestra un
  verano para PAS 4000. Registrar esa estructura tal como aparece, sin inferir
  equivalencia con el encabezado ni una discrepancia de créditos.
- La sección de Colegio General de 1CMP documenta, entre otras condiciones,
  nota mínima C para determinados requisitos y suficiencia de inglés por una
  de varias vías. Son requisitos de graduación y no deben convertirse sin más
  en prerrequisitos individuales de todas las materias.

Contrastes disponibles: [PDF de bloques 1CMP](https://www.usfq.edu.ec/sites/default/files/2026-05/malla_de_bloques_ingenieria_en_ciencias_de_la_computacion_06052026.pdf),
[PDF de bloques 1MAC](https://www.usfq.edu.ec/sites/default/files/2026-01/malla_de_bloques_ingenieria_en_matematicas_aplicadas_y_computacion.pdf),
[página 1CMP](https://www.usfq.edu.ec/es/oferta-academica/pregrado/ingenieria-en-ciencias-de-la-computacion) y
[página 1MAC](https://www.usfq.edu.ec/es/oferta-academica/pregrado/ingenieria-en-matematicas-aplicadas-y-computacion-mac).
Los PDF identifican secciones de ejercicios y laboratorios; queda pendiente una
comparación detallada de versiones, requisitos de graduación, optativas,
correquisitos, alternativas y notas mínimas. No se ha aprobado importar reglas.

## Catálogo de oferta

[Formulario de oferta](https://catalogodecursos.usfq.edu.ec/dashboard/home):
redirige a inicio de sesión institucional Microsoft; el usuario ingresó por su
cuenta para una inspección puntual de la interfaz. La página permite filtrar
por periodo, colegio, área, campus, sesión, días, hora, texto, inglés, writing
intensive y cupos disponibles. Los resultados observados están paginados y la
vista ofrece tamaños de página. La búsqueda `3002` en el periodo seleccionado
`202610` devolvió 79 resultados, incluyendo múltiples paralelos de ADM-3002.
Esto es una observación puntual de la UI, no una muestra persistida de datos
oficiales ni una inferencia sobre elegibilidad.

Los campos visibles incluyen código, NRC, nombre, paralelo, lugar, sesión,
horario (días, horas y fechas), docente, créditos, colegio, cupos, inscritos y
restricciones. Se observaron modalidades presencial y en línea; un resultado en
línea mostraba `0000–0001` sin días, cuyo significado es desconocido. No se ha
comprobado cómo se vinculan laboratorios/ejercicios, la fecha de actualización
ni si todo campo aparece siempre. El NRC debe tratarse junto con su periodo.

No se han verificado términos de uso, límites ni autorización institucional para
automatizar o redistribuir los resultados. Tampoco se ha identificado API o
exportación oficial autorizada. No se han extraído cookies ni credenciales, ni
se ha realizado scraping; la accesibilidad visual no equivale a permiso para
automatizar. No se debe implementar un scraper específico hasta documentar
permisos y presentar y aprobar el plan de extracción correspondiente.

### Extracciones realizadas (período 202620)

El texto anterior describe la inspección inicial. Después se hicieron dos
consultas con la sesión de estudiante de I3, quien inició sesión por su cuenta;
no se guardaron cookies ni credenciales.

- **Primera consulta (2026-12-01):** oferta de las materias de 1CMP y 1MAC.
  - Método: 19 búsquedas por área con 2 s de espera entre búsquedas.
  - Resultado: `public/data/oferta.json`. El método está detallado en
    `docs/importacion_oferta.md`.
- **Segunda consulta (2026-12-01):** solo el nombre de los docentes de cada NRC.
  - Método: las mismas 19 búsquedas, con las mismas esperas.
  - El catálogo también devuelve correo institucional e ID Banner del docente;
    esos campos **no** se guardan.
  - Base: la excepción de `AGENTS.md` aprobada por I3. Fue **sustituida** por la
    política de seudónimos (`docs/privacidad_docentes.md`): el repositorio ya no
    guarda nombres reales.

Sigue sin verificarse si los términos de uso o una autorización institucional
permiten automatizar o redistribuir estos resultados. El equipo asume ese
riesgo al publicar la oferta; si la USFQ lo pide, se retira el campo `docente`
(o la oferta completa) del sitio.

## Plan pendiente de validación

1. Completar inspección de filtros, paginación, datos vinculados y una muestra
   mínima autorizada; comprobar términos, límites y vía oficial disponible.
2. Determinar reglas de pertenencia y opciones elegibles para las dos mallas sin
   filtrar solamente por CMP/MAC ni descargar indiscriminadamente el catálogo.
3. Si se autoriza automatización, proponer una fuente concreta, mapeo y pruebas;
   deduplicar por periodo/NRC, preservar reuniones y origen, validar antes de
   publicar, limitar solicitudes, usar reintentos acotados y conservar la última
   versión válida si falla la actualización. Definir cadencia con el equipo.
4. Si no existe permiso, usar importación de archivo oficial autorizado o
   fixtures sintéticos rotulados. Separar importación de mallas y oferta;
   herramientas MCP de sincronización requieren acuerdo con el contrato actual,
   que establece lectura únicamente.
