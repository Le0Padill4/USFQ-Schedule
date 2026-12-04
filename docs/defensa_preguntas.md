# Preguntas técnicas probables y respuestas fundamentadas

Cada respuesta remite al código o a una evidencia que existe en el repositorio. Si algo no está verificado, se dice.

**Reparto sugerido:** I1 responde lo de motor, servicios, web, asistente, MCP y skill; I2, lo de API, PostgreSQL, autenticación y despliegue.

## Estructuras y algoritmos

**1. ¿Por qué un AVL y no un diccionario para los índices?**
- Un diccionario no mantiene orden. `CourseAVL` (`domain/course_index/avl.py`) garantiza O(log n) en `get` e inserción y además ofrece `range_items`, una consulta por rango ordenado.
- `NRCIndex` usa clave `(periodo, NRC)`, conserva los ceros a la izquierda y **rechaza duplicados** en lugar de sobrescribirlos.
- En la entrega de Estructuras de Datos se comparó con una lista ordenada con búsqueda binaria (`docs/informe_equipo_borrador.md`): la lista ganó en lecturas y el AVL en lotes grandes con muchas inserciones.

**2. ¿Qué complejidad tiene la generación? ¿El B&B es polinomial?**
- No. En el peor caso es exponencial: el producto de los paralelos de cada materia.
- `best_schedules_bnb` (`domain/scheduling/optimize.py`) poda con una cota optimista y el CSP (`generate_csp`) usa forward checking con MRV.
- **Medido** (`docs/benchmarks_generador.md`, `docs/optimizacion_generador.md`):
  - la preferencia «menos días» poda bien: 680 nodos frente a 4204 con 5 obligatorias;
  - sin preferencias, con «menos huecos» o con «viernes libre» hay **0 podas**, porque los empates no se podan (regla estricta) y las cotas de esas preferencias no superan el umbral.
- Por eso existe el presupuesto de 400 000 nodos (`services/academico.py`). Si se agota, el resultado se marca «parcial» y nunca «óptimo».

**3. ¿Cómo saben que el Top-K es correcto?**
- **Dos candidatos independientes:** CSP con heap (`best_schedules_all` más `top_k_heap`) y B&B. El benchmark da los mismos puntajes con los dos, y B&B usa entre 0,2 y 0,8 MiB de pico frente a unos 3,4 MiB.
- **La poda es conservadora:** solo poda si la cota es *estrictamente* menor que el peor puntaje del Top-K, porque con empate el desempate por NRC podría admitir la rama.
- **El heap se autoverifica:** `BoundedHeap` comprueba su invariante (`topk.py`).

**4. ¿Cómo entran las materias de 0 créditos si el motor exige créditos ≥ 1?**
- `services/academico.py` escala los créditos: c pasa a c·100 y 0 pasa a 1.
- El límite superior pasa a ser 16·100 + n_cero. Como n_cero ≤ 8 (`MAX_PEDIDAS`) y 8 < 100, el rango 12–16 no cambia.
- Se verificó contra fuerza bruta en 200 instancias (`tests/test_i1_cero_creditos.py`).
- En la demo MCP, ESL 0004 entra con 0 créditos y el total sigue en 15.

**5. ¿De dónde sale la regla «Agrupado con»?**
- Se **deduce** de los datos publicados (`liga`): la teoría y el ejercicio o laboratorio son compatibles si comparten al menos un código.
- No apareció ningún contraejemplo en 1164 NRC (`docs/vinculos_componentes.md`), pero no es una norma oficial, y así se declara.

**6. ¿Cómo manejan los prerrequisitos O y los desconocidos?**
- El grafo (`CourseGraph`) modela las dependencias Y. Los grupos O los evalúa `services/requisitos.py`.
- Una regla desconocida **bloquea**, no habilita.
- Las materias **sin requisito publicado** en la malla pública salen habilitadas (por ejemplo, CMP 5992), y el resultado lo advierte en `reglas_desconocidas`. Es una limitación de la fuente.

## Datos y persistencia (I2)

**7. ¿Por qué guardan el catálogo como snapshots?**
- Un horario guardado referencia el `snapshot_id` con el que se validó, así que una publicación nueva no reinterpreta datos viejos sin avisar.
- **Efecto observado** (H1 en la revisión de I1 a #52): al publicar una malla nueva, los usuarios existentes recibían 409 `CURRICULUM_MISMATCH`.
- **Resuelto en #61 para el catálogo autorizado:**
  - la elegibilidad usa la malla vigente;
  - los códigos que ya no están en ella vuelven en `historial` y no se borran;
  - los horarios de un snapshot anterior se marcan `historico`.

  Lo prueba `integration_tests/test_catalogo_funcional.py`.

**8. ¿Qué pasa si se guardan dos horarios a la vez?**
- `POST /me/schedules` abre una transacción con un `pg_advisory_xact_lock` por período y bloquea el perfil (`FOR UPDATE`) mientras valida e inserta (`api/academic.py`).

**9. ¿Cómo se protege la sesión?**
- Argon2id, y la cookie es `HttpOnly; Secure; SameSite=Lax`.
- Hay un CSRF por sesión y se controla `Origin` en las escrituras.
- Los límites cuentan solo los fallos: 10 por usuario y 100 por IP por minuto, más 30 registros por IP y por minuto.
- Los recursos ajenos responden 404.
- Verificado con 13/13 escenarios HTTP contra #52.

**10. ¿Se puede falsificar el puntaje de un horario?**
- No. El puntaje generado se firma con HMAC sobre el usuario, el snapshot, los NRC y el puntaje.
- Verificado por I1 contra #52:
  - un puntaje alterado da 422;
  - el comprobante de otro usuario da 422;
  - sin comprobante, el puntaje se guarda como `null`.

## Asistente, MCP y agentes

**11. ¿Gastón es un RAG o un modelo de lenguaje?**
- Ninguna de las dos cosas. Usa recuperación BM25 sobre 22 respuestas redactadas y verificadas a mano, con su fuente oficial y fecha (`services/asistente/conocimiento.json`), más reglas deterministas que llaman a `ServicioAcademico`.
- No hay un modelo generativo activo, así que no puede inventar normas. Si no sabe, lo dice y remite a Registro.

**11b. Entonces, ¿cómo «conversa»?**
- `services/asistente/conversacion.py` normaliza el texto: minúsculas, sin tildes ni signos y letras repetidas reducidas («Hooolaaa» pasa a «hola»). Después reconoce intenciones sociales con patrones.
- Cada intención tiene de 3 a 5 variantes, y no repite la anterior porque el índice viaja en la conversación. Con `semilla` fija es determinista: así lo prueban 10 semillas en `tests/test_i1_gaston.py`.
- **Lo académico gana:** «Hola Gastón, ¿qué materias puedo tomar?» responde la consulta con un saludo breve delante.

**11c. ¿Cómo recuerda «la materia» de la pregunta anterior sin guardar nada?**
- La web envía un objeto `conversacion` con la última materia, la intención, el profesor, el horario y las variantes, y el servidor lo devuelve validado. No hay tablas nuevas ni memoria permanente.
- `Conversacion.desde_dict` descarta todo lo que no tenga el formato esperado, y el cuerpo está limitado a 4000 bytes.
- **No puede declarar progreso:** carrera, aprobadas y horarios salen siempre de la sesión. Hay una prueba que envía `aprobadas` en la conversación y comprueba que se ignora.
- **Compatibilidad:** si el backend todavía no acepta el campo (422), la web reintenta sin él.

**11d. ¿Qué pasa si pregunto algo personal sin iniciar sesión?**
- Gastón responde lo público: requisitos de la malla pública, docentes de la oferta y preguntas frecuentes. Para lo personal invita a iniciar sesión con un botón. `datos` va en `null`, así que no se inventa ningún progreso; lo prueban 9 consultas en `SesionTest`.

**11e. ¿Cómo hicieron la mascota transparente sin redibujarla?**
- Con `scripts/recursos/recortar_mascota.py`: un relleno por inundación desde el borde sobre los píxeles claros, más los huecos blancos rodeados de línea negra (el rizo de la cola). Luego se aplica «color a alfa» en una franja de 2 px.
- `--verificar` comprueba que las esquinas sean transparentes, que no haya halo blanco en el contorno y que el cuerpo siga opaco.
- El GIF original se conserva intacto. Solo saludo y hablando usan sus 3 fotogramas; el resto es CSS. Con `prefers-reduced-motion` no se anima ni se descarga la animación.

**11f. ¿Gastón puede guardar o cambiar algo por su cuenta?**
- No. Sus únicas acciones son abrir una sección (ruta validada con `#/[a-z]+`), enviar una consulta sugerida o guardar un horario generado, y esta última **con confirmación** en la página.
- La «preferencia de profesor» solo explica dónde se configura y no la cambia. Las preferencias de horario («menos huecos», «evitar las 7») afectan solo a esa generación y son preferencias del puntaje, no garantías.

**12. ¿Cómo evita el MCP que un agente lea datos de otros o modifique algo?**
- **Sin identidad:** los esquemas rechazan `user_id` y `usuario`, y el perfil es sintético y explícito.
- **Base de datos:** el rol `usfq_mcp_lectura` solo puede leer `catalog_snapshot` y `curriculum_snapshot`, y sus transacciones son de solo lectura.
- **Herramientas fijas:** no hay SQL ni lectura de archivos.
- **Verificado con un cliente MCP real** (`tests/mcp/test_protocolo_mcp.py`):
  - `test_07` y `test_09`: argumentos y herramientas no permitidas;
  - `test_13` y `test_14`: `permission denied` y `read-only transaction`.

**12b. ¿Qué pasa si una generación del MCP tarda más que el tiempo máximo?**
- **Defecto encontrado:** antes, `anyio.to_thread.run_sync(..., abandon_on_cancel=True)` devolvía `TIMEOUT` al cliente, pero el hilo seguía corriendo y el `CapacityLimiter` ya había liberado su cupo. Con timeouts repetidos llegó a haber 8 generaciones activas con un límite de 2.
- **Corrección (`aa4cf90`, #54):** la clase `Cupos` lleva la cuenta con un lock y solo libera el cupo cuando el hilo termina de verdad (`_Trabajo.correr`). La espera para obtener cupo está acotada (10 s, como máximo 16 en espera) y, si se agota, responde `SERVER_BUSY`. Un trabajo cancelado antes de empezar no se ejecuta ni libera dos veces.
- `tests/mcp/test_concurrencia_mcp.py` lo prueba con 5 pruebas deterministas basadas en `threading.Event`. Resultado: como máximo 2 activas, 2 `TIMEOUT` y 14 `SERVER_BUSY`, con los cupos liberados al terminar.

**13. ¿Por qué el servidor MCP de bajo nivel y no los decoradores?**
- El SDK no valida `arguments` contra el esquema (documentación «Low-level server»). Con el servidor de bajo nivel se publican exactamente los esquemas de `HERRAMIENTAS` y se valida antes de ejecutar.
- No se duplica lógica: todo pasa por `ejecutar()`. `test_03` comprueba la **equivalencia exacta** con `ServicioAcademico`.

**14. ¿La demo del MCP la hizo un agente de verdad?**
- Las 10 invocaciones pasaron por el protocolo MCP real (cliente del SDK, stdio, PostgreSQL) y están en un JSONL.
- El agente que eligió las herramientas fue Claude, en la sesión de I1. Un Claude Code anidado no pudo autenticarse en ese entorno. Está documentado en `docs/evidencias/mcp/demo_agente.md`, sin conversaciones inventadas.

**15. ¿Cómo midieron el Agent Skill?**
- Con 19 defectos sembrados en fixtures sintéticos y un evaluador de verdaderos positivos, falsos negativos y falsos positivos.
- Con el skill: 19/19 sin falsos positivos en 34,5 s. Sin el skill: 18/19 con 2 falsos positivos en 55,3 s.
- Fue una ejecución por condición, así que no es una muestra estadística.

## Calidad y proceso

**16. El E2E falló en #52. ¿Subieron el tiempo de espera?**
- No. La causa era que la vista de login seguía activa mientras el router esperaba `/auth/session`, y Playwright escribía el usuario allí.
- `tests/e2e/test_transicion_rutas.py` lo reproduce de forma determinista, retrasando la respuesta 1,5 s: falla sin la corrección y pasa con ella.
- **Correcciones:** #55 en la web (I1) y #53 en la prueba (I2).

**17. ¿Qué errores cometieron los agentes de IA?**
- Están en `docs/bitacora_ia.md`, con su corrección. Ejemplos:
  - `CapacityLimiter` duplicado en el MCP, que hacía responder `INTERNAL` a todo;
  - `ruff --fix` sobre archivos históricos ajenos, que se revirtió;
  - afirmaciones sin verificar en borradores, que se corrigieron ejecutando;
  - un conteo de escenarios BDD mal hecho (50 en vez de 104).

**17b. ¿Por qué ahora aparecen nombres reales de docentes?**
- Porque el profesor del curso lo pidió. Se cargan en el **catálogo funcional autorizado** con `--docentes-autorizados` (#60), tal como los publica el catálogo de la USFQ, sin correos ni IDs.
- El repositorio público conserva los seudónimos, porque tener acceso al catálogo no es una autorización para redistribuirlo. No se reescribió el historial. Ver `docs/privacidad_docentes.md`.

**18. ¿Hay datos personales en el repositorio?**
- En las ramas integradas, no. Se revisaron los 223 docentes del historial contra todos los archivos y capturas, con 0 coincidencias.
- **Pero** hubo una exposición en ramas antiguas (#39–#42), documentada sin reproducir los datos (`docs/privacidad_docentes.md`). Su remediación remota (borrar referencias) **espera autorización**.

**19. ¿Con qué licencia publican?**
- `LICENSE` (MIT) y `NOTICE.md` están preparados para el código propio. Excluyen:
  - el logo y la marca de la USFQ;
  - los datos académicos institucionales;
  - la mascota Gastón (el GIF lo entregó el equipo y falta confirmar su autor);
  - las dependencias, cada una con su licencia.
- Entran en vigor solo con la aprobación de Le0Padill4, Soaks2112 y josef3883, este último por la parte de Estructuras de Datos.

## Preguntas que ambos integrantes deben poder responder

**20. ¿Cómo lo ejecuta el profesor sin pagar nada?**
- **Modo desarrollo:** `USFQ_DEV=1 python scripts/dev/servidor_dev.py` usa el adaptador en memoria con el catálogo sintético.
- **Sistema completo:** `docker compose -f compose.u4.yml up --build --wait` levanta PostgreSQL, las migraciones, el importador, FastAPI, nginx y Caddy en loopback.
- Instrucciones en el README. El CI arranca ese mismo Compose en cada PR (`u4-e2e-real.yml`).

**21. ¿Por qué el catálogo real no está en el repositorio si la app lo usa?**
- Tener acceso al catálogo (con una sesión institucional) no autoriza a redistribuirlo.
- El archivo vive fuera de Git y se importa con `--catalog-mode authorized`, que exige la procedencia oficial.
- El repositorio tiene fixtures sintéticos para CI. Que la app funcional usara el catálogo sintético fue un error, y #61 lo corrigió.

**22. ¿Cómo saben que FastAPI, Gastón y el MCP responden con los mismos datos?**
- Los tres eligen el snapshot con `CatalogRepository.published_snapshot(term, source)` y construyen el mismo `ServicioAcademico` con `service_catalog_snapshot(id)`.
- El MCP tiene una prueba de **equivalencia exacta** con el servicio (`test_03`), y Gastón usa el servicio que le pasa la ruta de la API.

**23. ¿Qué privilegios tiene cada credencial de base de datos?**
- **Migraciones e importador:** el dueño del esquema.
- **API:** `usfq_api`, que solo lee el catálogo y escribe en 9 tablas de usuario. Lo prueba `test_rol_api.py` con 10 operaciones prohibidas (`SQLSTATE 42501`).
- **MCP:** `usfq_mcp_lectura`, con `SELECT` en 2 tablas y solo lectura.
- **Pendiente (I2):** adoptar `usfq_api` en Compose y en producción.

**24. ¿Qué cambiaron en las dependencias al final y por qué?**
- `pip-audit` encontró 6 avisos en Starlette 0.50.0. Se actualizó a FastAPI 0.135.4 con Starlette 1.10.0, la última versión de FastAPI sin una dependencia nueva (`opentelemetry-api`).
- Después se repitieron las 28 pruebas de integración, la aceptación 13/13 y los E2E contra FastAPI + PostgreSQL.

**25. ¿Qué es lo que más les enseñó un error de un agente?**
- Que una prueba que pasa contra un adaptador no demuestra nada sobre el sistema real: 13/13 contra el adaptador frente a 4/13 contra FastAPI.
- Que cancelar una tarea asíncrona no detiene un hilo: el MCP llegó a 8 generaciones activas con un límite de 2.
- Detalle en `docs/retrospectiva.md`.
