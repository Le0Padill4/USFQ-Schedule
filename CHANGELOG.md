# Historial de cambios

## v4.5 · Diseño de la agenda

- Panel muestra el porcentaje de cada carrera en un anillo junto a los créditos.
- En el celular cada propuesta con horas conocidas tiene un gráfico de siete días. Los gráficos de una búsqueda comparten la escala horaria.
- Tocar un día del gráfico en **Mis horarios** abre la agenda del horario principal. Al cerrar se recupera el foco.
- Los controles de navegación y los selectores comparten un indicador que respeta la preferencia de movimiento reducido.

## v4.5 · Controles táctiles y Gastón

- La ficha de materia se abre desde abajo en el celular. La ficha y el chat se pueden cerrar o minimizar desde la cabecera con un gesto o con sus botones.
- Las sugerencias iniciales de Gastón dependen de la pantalla. Al tocarlo se puede leer antes de abrir el teclado. La navegación respeta la preferencia de movimiento reducido.
- El primer ingreso permite elegir otra carrera compatible y el nivel en Banner. Se puede posponer la selección de aprobadas.

## v4.4 · Horario principal

- La estrella fija un horario por cuenta. Panel y Horarios priorizan la selección. Hay accesos al día de Quito, los NRC y la actualización del progreso según las fechas disponibles.
- Se reutiliza la tabla de preferencias. El cambio no requiere migración.

## v4.3 · Malla por semestres

- Se recuerda el semestre, el filtro y la posición por carrera. La búsqueda incluye semestres cerrados.
- Se pueden ocultar aprobadas, cambiar una aprobación directa con un toque y deshacer la última edición.

## v4.2 · Generador móvil

- Materias, Preferencias y Resultados separan la búsqueda en tres pasos. Una barra inferior mantiene la generación al alcance del pulgar.
- Las propuestas resumen la carga y el horario. Se conservan las advertencias, el comparador y el detalle de NRC bajo demanda.

## v4.1 · Continuidad entre pantallas

- El generador conserva un borrador en memoria al consultar otras secciones. El Panel permite retomarlo y el generador permite reiniciarlo.
- La selección de carrera y la revisión de aprobadas comienzan en el título del nuevo paso.

## v4.0 · Mis carreras y vista móvil

- Guarda la segunda carrera en **Perfil**. En el panel y en **Malla** puedes ver el progreso de cada una y alternar entre ambas.
- **Generar** empieza con la pareja y el avance guardados. Las simulaciones se mantienen independientes.
- En el celular, los ajustes, informes y datos de cuenta se despliegan cuando los necesitas. Toca una materia para abrir su ficha en el mismo lugar.
- La migración `0012_perfil_doble` agrega el historial privado por pareja con revisión para evitar sobreescribir cambios.

## v4.0 · Horarios de doble carrera

- **Generar → Doble carrera** combina materias de dos mallas en un horario. Puedes filtrar por carrera, ver coincidencias y declarar aprobadas adicionales sin cambiar tu perfil.
- **Mis horarios** conserva la combinación y permite volver a generar. El enlace compartido omite las carreras declaradas y las aprobadas adicionales.
- El listado y la exportación privada de horarios requieren la migración `0011_horario_doble`.

## v4.0 · Mapa, agenda y preparación de matrícula

- **Malla → Mapa** muestra las conexiones entre materias de distintos semestres.
- **Panel** reúne la próxima clase, los pendientes de hoy y los próximos exámenes en hora de Quito.
- **Generar** permite buscar materias sin perder la selección y consultar los créditos fijos y posibles.
- **Pantalla completa** ofrece vistas por día y semana con colores por materia. **Modo matrícula** permite copiar los NRC de horarios válidos sin realizar inscripciones.
- Puedes elegir entre cuatro estilos de Gastón desde el chat o **Perfil**. El ícono instalado se conserva.

## v4.0 · Gastón y el árbol de prerrequisitos

- En **Malla → Árbol** puedes desplegar los requisitos de una materia por niveles, distinguir alternativas y ver qué otras materias la piden.
- Las vistas **Semestres** y **Árbol** comparten la búsqueda y el filtro por estado. Las ramas conservan los requisitos que quedan fuera del filtro.
- Gastón con su libreta identifica la pestaña del navegador, el acceso a la aplicación en la pantalla de inicio y el botón del asistente en el celular.

## v4.0 · Actualización móvil

- La cabecera reserva espacio para Gastón y la barra inferior da acceso a cinco destinos.
- La portada y el panel reúnen los controles principales. El avance en créditos se muestra en un anillo.
- En el celular, la malla se recorre por semestres en vertical y las fichas de las secciones conservan los NRC, horarios y cupos históricos.
- El generador y el constructor incorporan accesos directos. Los horarios admiten una lista por día además de la vista semanal.
- Se adaptan el calendario, las actividades, el perfil y el comparador. La actualización de la caché solo incluye recursos públicos.

## v4.0 · [Mi semestre](docs/entrega/release_v4.0.md)

- La agenda privada incluye actividades, calendario, metas de nota y asistencia. El panel muestra el avance semanal y la próxima clase.
- Se añadió la comparación voluntaria de horarios con amigos, el constructor por arrastre, el zoom y la navegación por teclado del grafo.
- Hay una suscripción de fechas públicas independiente de las descargas personales de calendario.
- La migración 0010 agrega control de revisión por cuenta y período. Se incluye la agenda en la transferencia voluntaria, la exportación y el borrado.

## v3.3 · [Gastón y las rutas académicas](docs/gaston_v33.md)

- Simula una reprobación, un retiro o un aplazamiento y contrasta los semestres con la ruta inicial.
- Compara topes de créditos, revisa la carga por semestre y consulta qué materia habilita más opciones.
- Solicita un horario compatible con el trabajo por las tardes o indica una hora de salida.

## v3.1 · Visitas, simulaciones y navegación móvil

- La [transferencia a una cuenta nueva](docs/conservar_visita_v31.md) requiere consentimiento y admite reintentos.
- Una sección históricamente llena se guarda como simulación privada con la migración 0009.
- La barra inferior facilita el uso en teléfonos. El generador permite reintentar si está ocupado.
- Se midió la generación con [hasta mil sesiones locales](docs/infraestructura_v3.md).

## v3.0 · Planificación académica

- Se habilitaron recuperación por códigos, escenarios, reportes y administración. Se corrigió la detección de plataforma al arrancar una instancia.
- Las 66 mallas tienen control de cambios y cobertura histórica por carrera. El cotejo actualizó una alternativa de Ciencias en 1ARM y conservó los 1.181 NRC autorizados.
- Mi plan incorpora grafo de dependencias, ruta crítica, auditoría orientativa, CSV revisable, GPA local y simulaciones de cambio, doble carrera y dos minors documentados.
- El generador incorpora prioridades, bloqueos semanales, respaldos y sustitución de NRC. El motor contrasta los cruces optimizados con la referencia exhaustiva.
- Gastón ofrece orientación determinista. El servidor MCP local admite 12 herramientas de lectura. La transferencia del progreso requiere una exportación explícita.
- Se puede explorar sin cuenta, compartir horarios con caducidad y revocación, y elegir avisos para el semestre regular 202620.
- El panel muestra actividad agregada. La migración 0008 añade índices, enlaces y recuentos diarios con RLS. Se amplió CI con auditorías de dependencias, secretos, accesibilidad y restauración de PostgreSQL.

Consulta el [manual](docs/manual_v3.md), las [notas de la versión](docs/entrega/release_v3.0.md)
y la [verificación de mallas](docs/evidencias/catalogo_v3_2026-12-26.md).

## v2.0

[Resumen de diciembre y límites de la entrega anterior](docs/entrega/release_v2.0.md).
