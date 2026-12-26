# Gastón, tu compañero académico

Gastón resuelve profesores, NRC, aula, hora y componentes consultando `ServicioAcademico` sobre el snapshot publicado que usa FastAPI. Una consulta por materia puede ofrecer varias secciones. Si se indica el NRC en la pregunta, se busca esa sección. Para lugares y bloques se muestra lo registrado por la fuente. Los horarios históricos quedan en «Mis horarios» y se excluyen de la comprobación conversacional de cruces con la oferta vigente.


Gastón es el asistente de USFQ Schedule: una mascota flotante y una ventana de conversación que responden preguntas académicas frecuentes y consultan el motor con el progreso del estudiante.

**No es un sistema RAG completo ni usa un modelo de lenguaje.** Recupera respuestas verificadas de una base de conocimiento, reconoce intenciones con reglas sobre el texto normalizado y llama a los servicios Python existentes. No simula una conexión a un modelo que no existe.

## Planificación y datos personales en la versión 3

- «¿Qué me falta para graduarme?» usa las aprobadas de la sesión. Separa créditos, casillas pendientes y
  materias sin ubicar. «¿Qué materias debo priorizar?» consulta las cadenas de requisitos de esa malla.
- «Compara mis horarios» vuelve a validar hasta tres opciones del período. Un horario con un NRC retirado,
  cruces o componentes incompletos queda fuera de la recomendación. La oferta y los cupos son históricos.
- «Doble carrera con 1MAC» y después «¿Y con 1PSC?» contrastan códigos concretos y créditos potenciales.
  El reconocimiento de equivalencias requiere confirmación oficial. Los dos minor con guía enlazada son
  Computación y Emprendimiento. Para los demás, consulta a la coordinación.
- «¿Cuál es mi GPA?» se resuelve en el navegador. Solo una solicitud directa en la vista del simulador
  lee sus tres promedios visibles. Al limpiar notas o cambiar de ruta se retiran esas filas del chat.
  Ingresa tus calificaciones únicamente en el simulador. El resto de preguntas puede viajar a la API.
- Las acciones de navegación admiten destinos específicos de Mi plan para grafo, historial, GPA, auditoría
  y carreras. La conversación solo mantiene referencias validadas. Las aprobadas y horarios provienen de
  la sesión incluso si un mensaje o una fuente pide suplantarla.

Se conserva el motor determinista y el proveedor opcional queda desactivado. Un modelo podría ampliar la
comprensión de lenguaje libre, pero introduciría transferencia de datos, coste y respuestas que habría
que volver a contrastar por herramienta. Ninguna regla necesita una API de pago. El [MCP](mcp.md)
comparte servicios de lectura y permite un resumen voluntario en un proceso local dedicado. No ofrece
acciones de matrícula, edición de cuentas o cambios de notas.

## Identidad

- **Nombre y descripción:** «Gastón» y «Tu compañero académico», en la cabecera de la ventana y en las etiquetas accesibles.
- **Personaje:** el cerdito rosado con saco rojo y el dragón del GIF que entregó el equipo. No se redibujó ni se alteró su logotipo.
- **Personalidad:** amigable, cercana, paciente y servicial; humor moderado y sin infantilizar.
  - Responde a saludos, presentaciones, agradecimientos, despedidas y charla breve con 3 a 5 variantes por intención, sin repetir la anterior.
  - No inventa: cuando no sabe, lo dice con amabilidad y sugiere alternativas.
- **Inspiración:** el estado cerrado sigue la idea de Codex Pet: un personaje flotante con fondo transparente en lugar de un botón circular, que reacciona con discreción y no interrumpe.
  - **Límite:** las imágenes de referencia mencionadas en el encargo no llegaron adjuntas. Se tomó solo esa idea general; no se copió el robot de Codex ni ningún recurso suyo.

## Mascota (`public/js/asistente.js`, `public/app.css`)

### Recursos

| Archivo | Uso | Tamaño |
|---|---|---|
| `assets/asistente/cerdito-original.gif` | Fuente original, 720×720, 3 fotogramas de 180 ms, **sin cambios** | 327 KB |
| `assets/asistente/gaston-reposo.webp` / `.png` | Fotograma 0 (boca cerrada) con fondo transparente, 240×240 | 18 KB / 63 KB |
| `assets/asistente/gaston-habla.webp` | Los 3 fotogramas con fondo transparente, animados como el original | 53 KB |

Los recursos transparentes se generan con `scripts/recursos/recortar_mascota.py`. El procedimiento es reproducible y no redibuja nada:
1. **Fondo:** es la región clara conectada con el borde de la imagen (relleno por inundación). Se suman los huecos casi blancos rodeados de línea negra, como el rizo de la cola.
2. **Interior intacto:** los blancos del dibujo (brillos y logotipo) no se tocan, porque los rodea color y no línea negra.
3. **Bordes:** se aplica «color a alfa» respecto del blanco en el fondo y en una franja de 2 px. Así el antialias del contorno queda suave y la sombra dibujada bajo las patas queda translúcida.
4. **Verificación (`--verificar`):** comprueba que las esquinas sean transparentes, que no haya halo blanco opaco en el contorno (menos del 2 %) y que el cuerpo siga opaco (al menos el 95 % del centro).
5. **Escalado:** Lanczos sobre alfa premultiplicado, para no generar halos.

Requiere Pillow, NumPy y SciPy solo para regenerar los recursos; no son dependencias de la aplicación.

### Estado cerrado

- **Aspecto:** solo el personaje, sin círculo rojo ni recuadro blanco, abajo a la derecha, con `drop-shadow` suave.
- **Tamaño:** se adapta con `clamp(84px, 7vw, 112px)`; 72 px en móvil.
- **Para no tapar contenido:**
  - `main` reserva un margen inferior al menos igual al alto de la mascota;
  - la barra fija del onboarding deja espacio a la derecha;
  - no se imprime.
- **Ocultar:** el botón «×» (visible al pasar el cursor, con el foco o siempre en táctil) deja una pestaña «Gastón» en el borde. La elección se recuerda en `localStorage`; si el almacenamiento no está disponible, solo dura esa visita.

### Máquina de estados (`data-estado` en `#asis`)

| Estado | Cuándo | Qué se ve |
|---|---|---|
| IDLE `reposo` | Por defecto | Fotograma de reposo con una «respiración» CSS muy leve (escala ±1,2 % cada 4,5 s). |
| HOVER `hover` | Cursor o foco sobre la mascota | Se eleva 4 px y se inclina 3°. |
| GREETING `saludo` | Al cargar (una vez por sesión del navegador) y al abrir por primera vez | Animación original más un leve balanceo; globo «¡Hola!». |
| THINKING `pensando` | Mientras se espera la respuesta | Tres puntos, estado «Un momento, estoy revisando…» y un balanceo suave. |
| TALKING `hablando` | Mientras el texto aparece en tramos (≤ 2,5 s) | Animación original (los 3 fotogramas). |
| SUCCESS `exito` | Respuesta del motor con resultado (`animo: "exito"`) | Dos saltos breves. Si la ventana está cerrada, globo «¡Listo!» o «Encontré algunas opciones». |
| ERROR `error` | Error de red o del servidor | Inclinación quieta durante 1,6 s y estado de conexión en rojo. |

- **Animaciones inventadas:** ninguna. Solo saludo y hablando reproducen los fotogramas del GIF; el resto son transformaciones CSS (`transform`, `filter`) del fotograma de reposo.
- **Movimiento reducido (`prefers-reduced-motion`):** no hay animaciones CSS, la animación de hablar ni siquiera se descarga y el texto aparece completo.

### Globos de texto

- **Frases:** «¡Hola!», «¿Armamos tu horario?», «Estoy por aquí si necesitas ayuda», «Un momento, estoy revisando», «¡Listo!» y «Encontré algunas opciones».
- **Frecuencia:** el saludo aparece una vez por sesión del navegador. Solo hay **un** globo espontáneo, a los 25 s, y únicamente si nadie abrió a Gastón.
- **Comportamiento:**
  - duran 4,5 s y se cierran al pulsarlos (pulsarlos abre la ventana);
  - nunca aparecen con la ventana abierta ni con Gastón oculto;
  - la mascota no se desplaza por la pantalla.
- **Accesibilidad:** los globos son decorativos (`aria-hidden`). El estado real se anuncia en la ventana.

## Ventana de conversación

- **Cabecera:**
  - avatar transparente sobre un círculo blanco;
  - «Gastón» y «Tu compañero académico»;
  - estado de conexión: «Listo para ayudarte», «Un momento, estoy revisando…» o «Sin conexión con el servidor»;
  - botones «Conversación nueva», «Minimizar» y «Cerrar».
- **Mensajes:**
  - las burbujas de Gastón son blancas y las del estudiante, rojas;
  - las fuentes van plegadas y las acciones son botones;
  - el indicador de procesamiento es accesible (`role="status"`).
- **Sugerencias:**
  - al abrir se ofrecen 4 preguntas, distintas con sesión y sin ella;
  - las aclaraciones («¿A cuál materia te refieres?») y las respuestas desconocidas proponen consultas que se pueden pulsar;
  - las 22 preguntas frecuentes están en un desplegable.
- **Entrada:** Enter envía y Mayús+Enter agrega una línea. Hay contador de caracteres y el área de texto crece hasta 96 px.
- **Minimizar** conserva la conversación y deja un aviso rojo en la mascota. **Cerrar** también la conserva en memoria; **Conversación nueva** borra los mensajes y el contexto.
- **Cerrar sesión** borra la conversación y el contexto ligero (evento `usfq:salir`). Si la ventana estaba abierta, queda abierta con la bienvenida anónima. Una respuesta que llega después del cierre de sesión se descarta: lo corrigió I2 en #61 (`1bf66c8`), porque antes la entrada quedaba bloqueada.
- **Móvil:** hoja inferior de ancho completo (86 % del alto). La mascota se oculta mientras la ventana está abierta, y una acción que abre otra pantalla minimiza la ventana.

## Arquitectura

```
web (asistente.js) ── POST /api/v1/assistant/messages {mensaje, conversacion?} ──► API (FastAPI de I2 o adaptador)
                                                                                     │ contexto académico desde la SESIÓN
                                                                                     ▼
          services/asistente/asistente.py: Asistente(servicio, semilla=None).responder(mensaje, contexto, conversacion)
           1. normalización (minúsculas, sin tildes ni signos, letras repetidas reducidas)
           2. intención: seguridad → académica (prioritaria) → social → desconocida
           3. contexto: sesión (ServicioAcademico) + conversación ligera validada
           4. FAQ (BM25 sobre conocimiento.json)        5. ServicioAcademico cuando corresponde
           6. respuesta amable (+ saludo breve si el mensaje también saluda)
           7. fuentes y acciones                         8. desconocido: variantes amables + alternativas
```

### 1. Capa social (`services/asistente/conversacion.py`)

Se reconocen estas intenciones, de la más específica a la más general:

| Intención | Ejemplos |
|---|---|
| Despedida | chao, adiós, hasta luego, nos vemos, eso es todo |
| Agradecimiento | gracias, muchas gracias, gracias Gastón, perfecto, excelente, genial, me sirvió |
| Presentación | quién eres, cómo te llamas, qué eres, qué puedes hacer, para qué sirves |
| No entiendo | no entiendo, explícame mejor |
| Qué hago | qué hago ahora, por dónde empiezo |
| Ayuda | me puedes ayudar |
| ¿Estás ahí? | estás ahí |
| ¿Cómo estás? | cómo estás |
| Saludo | hola, holaa, buenas, buenos días, buenas tardes, buenas noches, hey, qué tal, hola Gastón |

- **Tolerancia:**
  - mayúsculas, tildes, signos y espacios extra;
  - letras repetidas («Hooolaaa», «graciias»);
  - formas coloquiales («ola», «holi», «buenaas»).
- **Falsos positivos evitados:** no se confunde con palabras como «olas», «Holanda», «calendario» o «carrera».
- **Variantes:** entre 3 y 5 por intención, sin repetir la anterior (el índice viaja en la conversación). Con `semilla` fija, la selección es determinista en las pruebas.
- **Nickname:** solo se usa con sesión («¡Hola, Ana!») y llega desde el perfil, nunca desde el mensaje.

### 2. Prioridad académica

Si un mensaje combina un saludo o un agradecimiento con una consulta, se responde la consulta con un prefijo breve. Por ejemplo, «Hola Gastón, ¿qué materias puedo tomar?» devuelve «¡Hola! Según tu progreso, tienes…».

### 3. Intenciones académicas (con sesión, todas salen de `ServicioAcademico`)

| Intención | Ejemplos | Qué hace |
|---|---|---|
| materias disponibles | ¿qué materias puedo tomar?, ¿qué puedo coger el próximo semestre? | `elegibilidad`, separando las materias con NRC y sin NRC |
| materias faltantes | ¿qué materias me faltan? | Materias pendientes; las casillas electivas se cuentan aparte |
| materias bloqueadas | ¿qué materias tengo bloqueadas? | Lista con el motivo de cada una |
| tomar primero | ¿qué debería tomar primero?, ¿qué necesito aprobar primero? | Habilitadas con NRC ordenadas por semestre de la malla. **No es una recomendación oficial.** |
| prerrequisitos | ¿cuáles son los prerrequisitos de MAT 1202?, «MAT 1202» | Requisito legible («requiere A o B») y, con sesión, si ya lo cumples |
| ¿puedo tomar? / ¿por qué está bloqueada? | ¿puedo tomar Inglés 5?, ¿por qué no puedo tomar MAT 1202? | Estado de la materia según tu progreso |
| inglés | ¿qué inglés me toca?, ya aprobé Inglés 3, ¿qué sigue?, ¿por qué está bloqueado mi inglés? | Niveles aprobados, exonerados, disponibles y bloqueados. Avisa si declaras uno que no consta. |
| componentes | ¿qué ejercicios van con el NRC 4348? | Componentes vinculados por «Agrupado con» |
| profesores | ¿quién da Cálculo Integral?, ¿y qué profesores la dan? | Docentes de la oferta por NRC, **sin valoraciones ni rankings** |
| horarios de un profesor | ¿qué horarios tiene el profesor …? | `oferta(profesor=…)` |
| preferencia de profesor | quiero tomar clases con…, quiero evitar a… | Explica dónde indicarlo en «Generar». **No cambia preferencias.** |
| generar | hazme un horario, sin viernes, que termine antes de las 3, no quiero clases antes de las 9, de preferencia, opciones variadas, menos huecos, salir temprano | `generar_horarios(k=3)` con `planificador.leer`: «sin X» bloquea el día; la hora de entrada o salida es **obligatoria** salvo que digas «de preferencia»; «temprano» o «salir temprano» sin hora son preferencias del puntaje. Sin horarios, ofrece las sugerencias verificadas del generador como botones; **ninguna se aplica sin tu clic** |
| ¿tengo cruces? | ¿tengo cruces? | `validar_horario` sobre tu primer horario guardado o el último propuesto |
| horarios guardados | ¿dónde están mis horarios? | Lista de horarios guardados |

### 3 b. Carreras y mallas (bloque 4, con o sin sesión; `services/asistente/carreras.py`)

| Pregunta | Respuesta |
|---|---|
| ¿Qué carreras hay?, ¿qué carreras tiene el Colegio de …? | Las 66 mallas por colegio, cuáles están verificadas a mano y cuáles se extrajeron automáticamente |
| ¿Qué es 1PSC?, ¿cuántos créditos tiene la carrera de …? | Título, modalidad, colegio, entradas de la malla y suma de créditos (materias y casillas). Si la malla publica un total, se compara con la suma; si no coinciden, se recomienda confirmar con Registro |
| ¿Qué materias tiene … en primer semestre?, «¿y en segundo?» | Las materias de ese semestre con código y créditos. El seguimiento usa `ultima_carrera` |
| ¿La malla de … está verificada? | Procedencia y fecha de consulta, y cuántos requisitos son desconocidos |

- La carrera se reconoce por código o por nombre. Si hay varias con el mismo nombre (dos «Arquitectura», tres «Administración de Empresas»), Gastón pregunta cuál, con botones.
- Una materia cuyo requisito cambia según la carrera recibe todas las variantes (hasta 3), nunca una elegida en silencio. Un nombre de materia que existe en varias carreras («Recursos Humanos») pide aclaración.
- Sin sesión, los nombres se buscan en el JSON de las mallas, sin construir las 66 reglas. Antes, la primera pregunta construía todas (153 ms y unos 8 MB); ahora construye solo las necesarias.

### 4. Sin sesión

- **Lo público:**
  - requisitos según la malla pública, con la carrera indicada;
  - docentes y horarios de la oferta;
  - componentes de un NRC;
  - preguntas frecuentes.
- **Lo personal** (disponibles, faltantes, bloqueadas, inglés, generar, cruces, horarios): invitación amable a iniciar sesión, con la acción «Iniciar sesión» (`#/entrar`). Por ejemplo: «¡Claro! Para decirte exactamente qué materias puedes tomar, necesito conocer tu carrera y cuáles materias ya aprobaste. Inicia sesión y lo revisamos juntos.» Nunca inventa progreso: `datos` es `null`.

### 5. Contexto conversacional ligero

Gastón recuerda la última materia, la última intención, el último profesor, el último horario propuesto y la última variante de cada respuesta social.
- **Dónde vive:** en la memoria de la página. Viaja en cada petición como `conversacion` y vuelve validado en la respuesta. No hay memoria permanente ni tablas nuevas.
- **Validación en el servidor (`Conversacion.desde_dict`):**
  - un código de materia con formato válido;
  - una intención conocida;
  - un nombre de hasta 120 caracteres;
  - hasta 20 NRC.

  Lo demás se descarta. El cuerpo de `conversacion` está limitado a 4000 bytes.
- **Límite:** **nunca reemplaza el contexto académico verificado.** Carrera, aprobadas y horarios salen de la sesión; un campo como `aprobadas` en `conversacion` se ignora.
- **Referencias** («la», «esa materia», «¿y…?», o una pregunta corta después de una materia): usan la última materia. Si no hay ninguna, o el nombre es ambiguo (como «Cálculo»), Gastón pide aclaración con opciones que se pueden pulsar.
- **Limpieza:** se borra con «Conversación nueva», al cerrar sesión o al recargar la página.

### 6. Desconocido

Hay tres variantes amables, por ejemplo «Mmm, no tengo información suficiente para responder eso…» o «No quiero darte información incorrecta…». Gastón remite a Registro y sugiere preguntas que sí sabe responder.

### 7. Base de conocimiento

Las 22 entradas verificadas se conservan, con BM25 (k1 = 1,2; b = 0,75) y un umbral de 2,2.
- **Variantes nuevas:** se agregaron formulaciones del encargo (cambiar laboratorio, clase llena, actualizar progreso, qué significa parcial, cómo me exonero del inglés…). **No se agregaron políticas nuevas.**
- **Profesores:** la entrada ya no afirma que los nombres sean seudónimos, porque depende del catálogo cargado (ver `docs/privacidad_docentes.md`).

### 8. Modelo de lenguaje (futuro)

`herramientas.py` define las 12 herramientas de solo lectura con esquemas JSON y un ejecutor que valida los argumentos e inyecta el contexto de la sesión. El proveedor es `ProveedorNulo`. Ver `docs/contratos_asistente.md`.

## Seguridad

- **Contexto académico:** lo arma la API desde la sesión (carrera, aprobadas, exoneraciones, equivalencias, nivel, preferencias, horarios y nickname), nunca desde el mensaje ni desde `conversacion`. Un usuario no puede pedir datos de otro (prueba de aislamiento).
- **Entrada:**
  - mensaje de hasta 500 caracteres, sin caracteres de control;
  - `conversacion`, si llega, debe ser un objeto de hasta 4000 bytes;
  - `extra='forbid'` en FastAPI;
  - límite de 30 mensajes por minuto;
  - CSRF obligatorio con sesión.
- **Salida:**
  - siempre texto (`textContent`), nunca HTML;
  - los enlaces de fuentes solo se muestran para dominios de la USFQ;
  - las acciones se limitan a `abrir` (ruta `#/[a-z]+`), `preguntar` (envía una consulta) y `guardar_horario` (con confirmación).
- **Sin cambios por su cuenta:** no modifica el progreso, las preferencias ni los horarios sin confirmación explícita.
- **Bloqueos y datos:** las peticiones de contraseñas, tokens, SQL o perfiles ajenos se rechazan con un mensaje fijo. Ningún texto recuperado se interpreta como instrucción, y nada se envía a servicios externos.
- **Compatibilidad:** si un backend anterior al contrato responde 422 `INVALID_INPUT` a una petición con `conversacion`, la web la reintenta una vez sin contexto y deja de enviarlo.

## Accesibilidad

- **Etiquetas:**
  - mascota: «Abrir a Gastón, tu compañero académico», con `aria-expanded`;
  - ventana: `dialog` con título y descripción;
  - historial: `role="log" aria-live="polite"`;
  - cada respuesta lleva el prefijo oculto «Gastón:».
- **Teclado:** Escape cierra y devuelve el foco a la mascota; Enter la abre; los botones tienen foco visible.
- **Contraste:**
  - texto blanco sobre el rojo USFQ `#c8102e`: 5,9:1;
  - texto gris `#6b6b70` sobre blanco: 5,3:1;
  - estado de conexión verde o rosado sobre negro: más de 10:1.
- **Rendimiento:** solo se animan `transform` y `filter`. La animación de hablar (53 KB) se descarga la primera vez que se usa.

## Pruebas

| Archivo | Qué comprueba |
|---|---|
| `tests/test_i1_gaston.py` (25 pruebas) | Saludos tolerantes; presentación (incluida la frase de referencia); agradecimientos, despedidas y charla; sin falsos positivos; variantes que no se repiten en 10 semillas y que son deterministas con semilla; nickname solo con sesión; saludo más pregunta académica; desconocidas sin inventar; FAQ con formulaciones nuevas; sin sesión, invitación a iniciar sesión para 9 consultas personales y respuesta a lo público; con sesión, bloqueadas, inglés, generación sin viernes y preferencias; cruces del último horario; referencia a la última materia; aclaración ante ambigüedad; último profesor; conversación manipulada descartada; el contexto no declara aprobadas; adaptador con conversación, nickname y cierre de sesión. |
| `tests/test_i1_asistente.py` | Base de conocimiento, 22 FAQ, motor, seguridad, herramientas y aislamiento (actualizado al nuevo comportamiento sin sesión). |
| `tests/e2e/test_asistente.py` | Apertura, animación al hablar, FAQ con fuentes, inyección de HTML, teclado, saludo con nickname, **contexto** («MAT 1201» → «¿y qué profesores la dan?»), agradecimiento, respuestas personalizadas, guardar con confirmación, backend caído, cierre de sesión, movimiento reducido y móvil. **También corre en U4 contra FastAPI + PostgreSQL.** |
| `tests/test_b4_gaston.py` (17 pruebas) | Ida y vuelta del planificador (1500 casos), frases de horas y días, sugerencias limitadas a lo que Gastón puede pedir, listado y colegios, semestre con fuente y seguimiento, homónimas con botones, créditos sin inventar, códigos de materia que no son carreras, requisito que cambia por carrera, materia de otra carrera, sin construir todas las mallas, nombres repetidos, coincidencias excesivas sin adivinar, `ultima_carrera` validada, plan infactible con sugerencias que piden exactamente el cambio y son verdaderas, hora de salida cumplida y fuentes de la carrera del usuario |
| `tests/e2e/test_gaston_b4.py` | Sin sesión: colegio, semestre con enlace a la malla digital, «¿y en segundo semestre?» y homónimas resueltas con un clic. Con sesión: plan infactible → sugerencias sin cambios → clic en «Quitar la hora de salida» → opciones → guardar con confirmación (cancelar no guarda) |
| `tests/e2e/test_gaston.py` | Mascota sin círculo ni borde y con sombra; posición; saludo único por sesión; hover; pensando → hablando → reposo; invitación a iniciar sesión; aclaración pulsable; minimizar sin perder mensajes; acceso a `#/entrar`; conversación nueva; ocultar y mostrar recordado; reintento sin `conversacion` ante 422; movimiento reducido (sin animación ni descarga); móvil sin tapar el contenido. |

Capturas: `docs/capturas/11` a `13` (asistente) y `14-gaston-flotante.png`, `15-gaston-conversacion.png`, `16-gaston-movil-cerrado.png` y `17-gaston-movil-abierto.png`.

## Limitaciones

- **Fuentes y calendario:**
  - el Manual del Estudiante citado es la versión 2023-2024;
  - no hay cifras oficiales de carga de créditos;
  - las fechas solo cubren el período 202620.
- **Lenguaje:**
  - reglas sobre patrones, no comprensión general: no maneja negaciones complejas ni varias consultas académicas en un mismo mensaje;
  - un nombre de materia muy genérico pide aclaración.
- **Preferencias de horario:** «temprano», «las siete» y «salir temprano», cuando no se indica una hora, se traducen a rangos que se intentan evitar en el puntaje (07:00–08:30 y desde las 16:00). No son restricciones duras. Con una hora («antes de las 3») la restricción sí es dura, salvo que digas «de preferencia». Una hora de 1 a 6 sin «am» se entiende por la tarde.
- **Carreras extraídas automáticamente:** Gastón lo dice en cada respuesta. Sus mallas pueden tener errores de lectura y requisitos desconocidos; no reemplazan a Registro.
- **Oferta:** la oferta del repositorio solo cubre las materias de 1CMP y 1MAC, así que Gastón puede describir cualquier malla, pero solo planifica horarios con NRC de esa oferta.
- **«Tomar primero»** ordena por semestre de la malla. No reemplaza la asesoría académica.
- **Memoria:** el contexto ligero se pierde al recargar la página, y es intencional.
