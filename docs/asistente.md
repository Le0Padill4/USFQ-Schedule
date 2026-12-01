# Asistente académico (mascota)

Es un chatbot dentro de USFQ Schedule que responde preguntas académicas frecuentes y consulta el motor con el progreso del estudiante. **No es un sistema RAG completo ni usa un modelo de lenguaje**: recupera respuestas verificadas de una base de conocimiento y llama a los servicios Python existentes.

## Mascota y animaciones (`public/js/asistente.js`, `public/app.css`)

Se usa el GIF original que entregó el equipo: un cerdito con suéter rojo y el dragón, de 3 cuadros y 540 ms. No se redibujó ni se tocó su logotipo.

| Archivo | Uso | Tamaño |
|---|---|---|
| `assets/asistente/cerdito-original.gif` | Original, 720×720, sin cambios (referencia) | 327 KB |
| `assets/asistente/cerdito-habla.gif` | Mismo GIF reducido a 240×240 (suficiente para pantallas 2× con el avatar de 48–64 px), con los mismos cuadros y duraciones | 85 KB |
| `assets/asistente/cerdito-reposo.webp` / `.png` | Primer cuadro (boca cerrada) como imagen estática | 12 KB / 65 KB |

Estados:

| Estado | Qué se ve |
|---|---|
| Reposo | Cuadro estático en el botón flotante y en la cabecera. |
| Apertura | El panel entra con una animación breve y el cerdito «habla» el saludo. |
| Procesando | Tres puntos animados y un pulso rojo en el avatar. |
| Respuesta | El GIF se reproduce mientras el texto aparece en tramos (como máximo unos 2,5 s). |
| Finalización | Vuelve al cuadro estático. |

Otros comportamientos:
- **Carga:** el GIF animado se descarga solo la primera vez que hace falta; el botón usa el WebP estático.
- **Movimiento reducido** (`prefers-reduced-motion`): no se usa el GIF (la prueba e2e comprueba que ni siquiera se descarga), no hay animaciones CSS y el texto aparece completo.
- **Teclado y lectores de pantalla:**
  - el botón tiene `aria-expanded` y el panel es un `dialog` con historial `role="log" aria-live`;
  - Escape cierra y devuelve el foco al botón;
  - Enter envía y Mayús+Enter agrega una línea.
- **Minimizar** deja una marca en el botón y conserva el historial; **cerrar sesión** borra la conversación.
- **Diseño:**
  - en computador es una ventana de 380 px en la esquina inferior derecha;
  - en móvil es una hoja inferior de ancho completo y el botón se oculta mientras está abierta;
  - los avisos (toasts) y la barra fija del onboarding dejan espacio al botón;
  - no se imprime.

## Arquitectura

```
web (asistente.js) ── POST /api/v1/assistant/messages {mensaje} ──► API (I2; hoy el adaptador de prueba)
                                                                      │ contexto desde la SESIÓN
                                                                      ▼
                                         services/asistente/asistente.py: Asistente.responder(mensaje, contexto)
                                          ├─ Nivel 1: BaseConocimiento (conocimiento.json) + BM25
                                          ├─ Nivel 2: intenciones → ServicioAcademico (elegibilidad, componentes,
                                          │           generar_horarios, oferta) con el progreso del usuario
                                          └─ Nivel 3 (preparado): herramientas.py → Proveedor (ProveedorNulo)
```

1. **Preguntas frecuentes:** 22 entradas verificadas, cada una con su pregunta, variantes, respuesta, tipo (política oficial, función de la app o mixta), fuentes, limitaciones y a quién remitir.
   - **Recuperación:** BM25 (k1 = 1,2; b = 0,75) sobre la pregunta y sus variantes, después de normalizar el texto: minúsculas, sin tildes ni palabras vacías, stemming ligero y sinónimos (curso → materia, docente → profesor, baja → retiro…).
   - **Desambiguación:** algunas preguntas se distinguen con patrones explícitos; por ejemplo, «cuántas materias…» va a créditos y no a materias disponibles.
   - **Umbral:** por debajo de 2,2 se responde «No tengo información verificada…» y se remite a Registro.
   - **Por qué BM25:** es sencillo, sin dependencias, explicable y suficiente para 22 entradas con variantes redactadas a mano. Embeddings o un modelo exigirían dependencias o servicios de pago sin evidencia de que mejoren con esta base.
2. **Consultas al motor:** intenciones detectadas con patrones:
   - materias disponibles;
   - por qué está bloqueada una materia y prerrequisitos (reconoce códigos, «inglés 5» y nombres de la malla);
   - nivel de inglés;
   - componentes de un NRC de teoría;
   - generar horario (reconoce «sin clases los viernes»);
   - horarios guardados;
   - profesores de una materia.

   Cada respuesta sale de `ServicioAcademico`; el asistente no repite reglas. Sin sesión, responde la pregunta frecuente equivalente y pide iniciar sesión.
3. **Modelo de lenguaje (futuro):** `herramientas.py` define las 8 herramientas de solo lectura con esquemas JSON y un ejecutor que valida argumentos e inyecta el contexto de la sesión; también las reglas del sistema. El proveedor actual es `ProveedorNulo`. Ver `docs/contratos_asistente.md`.

## Seguridad

- **Contexto:** carrera, aprobadas, exoneraciones, equivalencias, nivel, preferencias y horarios los arma la API desde la sesión, nunca desde el mensaje. Un usuario no puede pedir datos de otro (prueba de aislamiento).
- **Entrada:**
  - texto de hasta 500 caracteres, sin caracteres de control;
  - el cuerpo de la petición está limitado a 200 KB;
  - 30 mensajes por minuto por usuario o IP en el adaptador;
  - CSRF obligatorio con sesión.
- **Salida:**
  - siempre texto (`textContent`), nunca HTML: la prueba e2e envía `<img onerror>` y `<script>` y comprueba que no se crean elementos;
  - los enlaces de fuentes solo se muestran para `https://www.usfq.edu.ec/` y `https://catalogodecursos.usfq.edu.ec/`.
- **Acciones:** solo abrir una sección (`#/ruta` validada) o guardar un horario generado, **con confirmación** dentro de la página. El asistente no modifica el progreso ni las preferencias.
- **Peticiones bloqueadas:** contraseñas, tokens, SQL, «perfil de otro usuario» y similares se rechazan con un mensaje fijo.
- **Contenido como datos:** las respuestas son plantillas sobre datos del motor; ningún texto recuperado se interpreta como instrucción.

## Pruebas

| Archivo | Qué comprueba |
|---|---|
| `tests/test_i1_asistente.py` | Estructura y fuentes oficiales de la base; créditos presentados como configuración y no como política; 22 formulaciones distintas; las 22 preguntas frecuentes; preguntas desconocidas; inglés, bloqueo, disponibles, componentes y generación sin viernes contra el motor; respuestas sin sesión; entradas maliciosas y límites; herramientas autorizadas y argumentos inválidos; aislamiento entre usuarios con CSRF. |
| `tests/e2e/test_asistente.py` | Apertura y cierre, GIF mientras responde y reposo después, preguntas frecuentes con fuentes, inyección de HTML, teclado, minimizar, respuestas personalizadas, guardar con confirmación, backend caído (petición abortada), cierre de sesión, movimiento reducido (sin GIF) y móvil. |

Capturas: `docs/capturas/11-asistente-faq.png`, `12-asistente-personalizado.png` y `13-asistente-movil.png`.

## Limitaciones

- **Fuentes:** el Manual del Estudiante citado es la versión 2023-2024. No se encontró la tabla de créditos vigente, así que el asistente no da cifras oficiales de carga.
- **Calendario:** las fechas solo cubren el período 202620.
- **Comprensión de lenguaje:**
  - entiende preguntas cercanas a las variantes y entidades simples (códigos, «inglés N», nombres de la malla, NRC, días);
  - no entiende negaciones complejas ni preguntas compuestas.
- **Conversación:** el historial es por sesión del navegador y no se guarda en el servidor.
- **Integración:** probada solo contra el adaptador de prueba. Falta la API real de I2.
