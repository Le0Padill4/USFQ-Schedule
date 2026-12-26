# language: es
Característica: Servidor MCP de solo lectura sobre el motor académico (R23–R27)

  Antecedentes:
    Dado un servidor MCP con el catálogo sintético 202620 publicado
    Y un perfil sintético de 1CMP con ESL 0001, ESL 0002 y ESL 0003 aprobadas

  Escenario: Inicialización y listado de herramientas
    Cuando un cliente MCP inicializa la sesión por stdio
    Entonces el servidor anuncia la capacidad de herramientas
    Y lista exactamente get_curriculum, search_courses, get_prerequisites, get_eligible_courses, list_offerings, get_linked_components, validate_schedule, generate_schedules, get_progress, audit_graduation, plan_semesters y compare_schedules
    Y cada esquema de entrada rechaza propiedades adicionales

  Escenario: Materias habilitadas después de Inglés 3
    Cuando el agente invoca get_eligible_courses con el perfil sintético
    Entonces ESL 0004 aparece habilitada y ESL 0005 bloqueada por ESL 0004
    Y el resultado estructurado es igual al de ServicioAcademico con el mismo contexto

  Escenario: Teoría y ejercicios ligados
    Cuando el agente invoca get_linked_components con el NRC de una teoría de MAT 1201
    Entonces recibe una teoría y un ejercicio que comparten un código «Agrupado con»

  Escenario: Cinco horarios sin viernes y con una materia de cero créditos
    Cuando el agente invoca generate_schedules con k = 5, el viernes bloqueado y ESL 0004 requerida
    Entonces cada horario incluye ESL 0004 sin sumar créditos y ninguna reunión el viernes
    Y el resultado indica si es «optimo» o «parcial»

  Escenario: Argumentos inválidos y herramientas desconocidas
    Cuando el agente envía un parámetro desconocido, un user_id o un argumento demasiado grande
    Entonces la herramienta responde con error INVALID_TOOL_ARGS sin ejecutar nada
    Cuando el agente invoca una herramienta no registrada
    Entonces el servidor responde con un error de protocolo

  Escenario: Perfil no sintético o con códigos ajenos a la malla
    Cuando el perfil declara una carrera no publicada o un código que no existe en la malla
    Entonces la herramienta responde INVALID_PROFILE y no consulta el motor

  Escenario: PostgreSQL de solo lectura
    Dado el rol de solo lectura del MCP
    Cuando el servidor consulta el catálogo publicado
    Entonces obtiene los mismos resultados que con los archivos sintéticos
    Y ese rol no puede leer app_user, user_session ni login_attempt
    Y ese rol no puede escribir en ninguna tabla

  Escenario: Streamable HTTP restringido
    Cuando se intenta arrancar el transporte HTTP sin USFQ_MCP_HTTP_PRUEBAS=1 o fuera de loopback
    Entonces el servidor se niega a arrancar
    Cuando se arranca en loopback para pruebas
    Entonces un cliente MCP por Streamable HTTP lista e invoca las 12 herramientas

  Escenario: Un estudiante comparte solo su resumen de progreso con un proceso local
    Dado un archivo privado con autorización explícita para una versión publicada de su malla
    Cuando su cliente inicia el servidor stdio con --progreso-local
    Entonces get_progress devuelve los agregados de la malla autorizada
    Y audit_graduation informa qué queda por verificar sin certificar una graduación
    Y plan_semesters simula la carga sin guardarla
    Y compare_schedules descarta del ranking los horarios inválidos
    Y ninguna herramienta admite cambiar de perfil ni leer otra ruta
    Y el transporte HTTP rechaza el resumen personal incluso en modo de pruebas
