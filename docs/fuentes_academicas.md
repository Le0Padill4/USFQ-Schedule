# Fuentes académicas y oferta — investigación inicial I2

## Mallas de todas las carreras de grado — 13 de diciembre de 2026 (bloque 2)

Decisión definitiva: el scraping se limita a las **mallas curriculares públicas**. La oferta (NRC,
docentes, aulas, horarios, lugares, cupos) **no** se vuelve a extraer; se reutiliza la ya importada.

| Aspecto | Detalle |
|---|---|
| Fuente | Malla digital oficial, `https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/`: inventario `ObtenerCarreras` (tipo UG, grado), `DetalleMalla?codigoCarrera=…` y la consulta pública de prerrequisitos por materia. Mismo origen que las mallas v1.0 de 1CMP y 1MAC |
| Acceso | Sin autenticación, sin cookies ni formularios. Peticiones **secuenciales** con espera ≥ 1 s (1,5 s en la corrida), reintentos con espera exponencial y caché local (`data/cache/mallas`, fuera de Git) para no repetir consultas. El sitio no publica `robots.txt` (404 el 2026-12-13). No se elude ningún control |
| Corrida | 2026-12-13: 966 peticiones de red; 74 filas de inventario = 70 códigos distintos; 66 mallas extraídas; 4 carreras (1ADG, 1PMP, 2EDU, 2PER) responden HTTP 500 y quedan **sin malla** (no se inventa nada) |
| Herramientas | `scripts/mallas/extraer_mallas.py` (descarga y normaliza), `scripts/mallas/parsear.py` (HTML → materias y requisitos), `scripts/mallas/construir_catalogo.py` (combina con v1.0, conteos e informe) |
| Procedencia | `data/mallas/inventario_carreras.json`, `mallas_extraidas.json`, `procedencia.json` (URL, fecha y SHA-256 de cada respuesta) y `conteos.json` |
| Informe | [mallas_importacion.md](mallas_importacion.md): carreras por colegio, estado de verificación, avisos, diferencias de versión con v1.0 y cobertura de oferta |

Validación del extractor: las mallas 1CMP y 1MAC extraídas el 2026-12-13 coinciden **sin diferencias de
contenido** con las verificadas a mano en v1.0 (códigos, nombres, créditos, semestres y requisitos).
Las otras 64 carreras se marcan `extraida_automaticamente`: no se revisaron a mano.

Reglas de interpretación:

- Una regla desconocida **no** es ausencia de restricción. `estado_requisito` distingue `verificado`,
  `publicado`, `sin_requisitos`, `casilla`, `no_interpretable` y `no_consultado`; los dos últimos hacen
  que la materia aparezca como `desconocida` en la elegibilidad, nunca como habilitada.
- 18 entradas (13 expresiones) mezclan Y/O sin paréntesis; la precedencia que usa Banner no es
  verificable desde la fuente, así que quedan `no_interpretable`.
- Los requisitos de la fuente son globales por materia. Cuando las alternativas de una materia forman un
  ciclo dentro de una malla (p. ej. ADM 2003 ↔ MAK 3002 en 1MAK, 2ADM y 2MAK), el servicio omite la
  alternativa que cierra el ciclo **solo si el grupo conserva otra**, deja la regla más estricta y lo
  informa en `ajuste_regla`.
- Notas mínimas («C-», «C») se conservan en `notas_minimas`; la aplicación no registra notas, así que
  se muestran como aviso y no se usan para habilitar.
- Las casillas repetidas (p. ej. ocho «CPRIVADAS») se numeran (`CODE 2`…) para que los créditos sumen como
  en la fuente. 1ARF suma 146 de 149 créditos publicados porque la página lista DIC 1101 dos veces.
- Cambio de carrera: las materias aprobadas que no están en la nueva malla se conservan en `historial`; no
  se asumen equivalencias que la fuente no publica.

## Catálogo funcional recuperado — 3 de diciembre de 2026

| Conjunto | Fuente, fecha y alcance |
|---|---|
| 1CMP | [Malla digital oficial de Ingeniería en Ciencias de la Computación](https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla?codigoCarrera=1CMP). Snapshot de malla del 1 de diciembre de 2026 05:16 UTC. 54 entradas, 46 materias concretas y 8 casillas curriculares. |
| 1MAC | [Malla digital oficial de Matemáticas Aplicadas y Computación](https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla?codigoCarrera=1MAC&out=1). Mismo snapshot, 53 entradas, 46 materias concretas y 7 casillas curriculares. La [página de la carrera](https://www.usfq.edu.ec/es/oferta-academica/pregrado/ingenieria-en-matematicas-aplicadas-y-computacion-mac) usa «Ingeniería en Matemáticas Aplicadas y Computación». |
| Oferta funcional actual | [Catálogo de cursos USFQ](https://catalogodecursos.usfq.edu.ec/dashboard/home), período `202620`, consultado el 3 de diciembre de 2026 a las 14:44 de Ecuador dentro de una sesión institucional. 19 áreas, 1.181 NRC, 285 códigos de catálogo y 352 docentes. Hay 88 NRC sin docente publicado y 12 con varios. |
| Proyección a las dos mallas | 645 NRC tras aplicar el filtro histórico de materias de 1CMP y 1MAC, variantes en inglés equivalentes a su código base de planificación y cinco optativas documentadas de gestión de proyectos. Los otros 536 NRC quedan disponibles para consulta en el catálogo importado, fuera de esta proyección. La búsqueda institucional sin filtro mostró 3.808 secciones. Esta importación mantiene el alcance de las 19 áreas históricas. |
| Oferta histórica filtrada | JSON del 1 de diciembre de 2026 a las 14:11 de Ecuador. 631 NRC, 64 códigos de oferta y 223 docentes. Los 631 NRC están en la captura actual. La proyección añadió 14 NRC. Cambiaron las etiquetas docentes publicadas de 21 NRC y los inscritos de 152. Códigos, nombres, créditos, cupos totales, horarios semanales, lugares iniciales, vinculaciones y restricciones coinciden. |
| Extracción histórica de 19 áreas | El registro del 1 de diciembre cita 1.164 NRC de 284 materias. La nueva consulta devuelve 17 NRC más. Falta el archivo histórico de 1.164 filas para reconstruir la diferencia por NRC entre esas dos consultas. |

Se contrastaron los códigos y créditos de las 92 materias concretas de las dos mallas. En 1CMP, el texto de `FIS 2701` de la fuente digital difiere en un espacio antes de `+Lab/Ej`. Se contrastaron 61 consultas oficiales de prerrequisitos de materias distintas. La lógica AND/OR de las 92 entradas coincidió con el snapshot recuperado. El planificador registra avance por aprobación. Un grupo de alternativas del prerrequisito no constituye una equivalencia oficial y el material de importación no acredita todos los correquisitos o equivalencias.

La oferta contiene campus, modalidad, sesión, horario, fecha y ubicación por bloque, así como docentes, secciones, créditos, componentes, vinculaciones y restricciones. Se conservan 1.182 bloques publicados. De los 1.181 NRC, 1.150 tienen horario semanal utilizable y 1.118 tienen ubicación de edificio o aula. En los 194 NRC que distinguen cupos abiertos y reservados, se conservan los cuatro valores de capacidad y uso. La cifra de disponibilidad en la app corresponde a cupos abiertos. Los bloques sin día se conservan como información de fuente y no se convierten en clases programadas. El detector trabaja con el horario semanal, y los bloques publicados con fechas diferentes permanecen visibles por separado.

El profesor pidió mostrar los nombres publicados asociados a los NRC. La evidencia de esta instrucción es el registro del integrante I1 en [PR #60](https://github.com/Le0Padill4/USFQ-Schedule/pull/60). La importación se hizo fuera de Git en el entorno funcional privado. La redistribución pública se evalúa por separado.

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
