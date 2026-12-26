# Mi semestre

Abre **Mi semestre** desde el panel. Los datos de la cuenta son privados y corresponden al período seleccionado. Las visitas se descartan al salir o recargar. Nada de lo anotado aquí modifica una inscripción, la malla, el GPA o el expediente.

## Actividades y calendario

1. Pulsa **Nueva actividad** y elige tarea, entrega, examen o evento. Escribe un título, una fecha y una hora de Quito. La materia es opcional para un recordatorio personal.
2. Para evaluaciones elige el código de la materia o escribe su nombre. Usa el mismo identificador en todos sus registros. Añade el peso porcentual y deja la nota vacía mientras no la conozcas.
3. Filtra por materia o por estado. Desde **Panel → Abrir agenda** puedes volver a la lista completa.
4. En **Calendario** usa las flechas para cambiar de mes, selecciona el día y añade una actividad con esa fecha. El contador diario respeta los filtros. Pulsa el círculo junto al título para completar o reabrir una actividad. En **Editar** puedes corregirla o eliminarla tras confirmar.

### Tu día en el panel

**Panel** usa la hora de Quito. Muestra hasta tres pendientes de hoy y dos próximos exámenes. Un examen de hoy aparece una sola vez. **Otras fechas** muestra un pendiente, o hasta tres si los dos primeros grupos están vacíos. Despliega cada grupo para ver el resto.

El avance semanal cuenta las actividades completadas de lunes a domingo. El total de atrasos incluye pendientes de semanas anteriores.

### Recordatorios personales

Indica cuántos minutos antes debe sonar la alarma, entre 0 y 10 080. El cero la desactiva. **Exportar pendientes (.ics)** crea en el navegador un archivo con los vencimientos pendientes de la materia seleccionada o de toda la agenda. Incluye los atrasados y abarca todos los meses, aunque el calendario muestre un día o un filtro de estado. El archivo incluye el título, la materia y la hora. Omite notas, metas, asistencias y actividades completadas.

Importa el archivo en un calendario de confianza y revisa sus ajustes de notificaciones. Cada actividad tiene un identificador estable y corresponde a un instante, sin reserva de duración. Este archivo es una copia. Al editar o completar una actividad actualiza su entrada importada para evitar avisos obsoletos.

## Notas y asistencia

En **Notas y asistencia**, elige una materia y abre **Fijar metas**. Introduce tus dos metas sobre 100 según el programa del curso. Son criterios personales y admiten dos decimales. Al escribir tu meta de nota, la vista previa recalcula el promedio necesario antes de guardar. Una actividad completada puede seguir sin nota. Un cero registrado sí se calcula.

Cada evaluación aporta su nota multiplicada por su peso y dividida para 100. La suma de contribuciones son los puntos acumulados. El promedio calificado usa solo el peso que ya tiene nota. El promedio necesario distribuye la diferencia hasta la meta entre el porcentaje restante y se redondea hacia arriba a la centésima. Por ejemplo, un 80 con peso del 40 % aporta 32 puntos. Para llegar a 85 hace falta un promedio de 88,34 en el 60 % restante. El cálculo distingue metas ya cubiertas, inalcanzables y evaluaciones cerradas. Si falta asignar peso, supone que el total final será del 100 % y avisa de ello. Revisa por separado requisitos mínimos de exámenes y reglas especiales del curso.

Usa **Registrar asistencia** para indicar la fecha y el estado de cada clase. El porcentaje personal divide las presencias entre presencias y faltas. Las justificadas aparecen aparte. Consulta el criterio de tu profesor antes de tomar decisiones. Puedes corregir y eliminar cada registro.

El período admite 250 actividades, 500 registros de asistencia y 30 pares de metas. Si dos pestañas guardan versiones distintas, copia tus cambios antes de descartar la edición y recargar la versión más reciente.

## Próxima clase

El panel usa un horario guardado del período actual. El selector permite elegir otro sin combinar sus NRC. Las simulaciones y los horarios históricos quedan fuera. Un horario que ya no es válido requiere revisión.

El cálculo en hora de Quito da prioridad a cada bloque con sus propias fechas. Solo como referencia para el semestre regular de grado 202620 usa el inicio y el último día de clases del calendario ya transcrito en `public/js/fechas.js`. Para módulos o períodos sin límites confirmados muestra el patrón semanal sin asignar una fecha. Si no quedan reuniones con fecha válida, comprueba tu horario. El panel no descuenta feriados ni acredita inscripción ni asistencia.

## Pruebas

```sh
node --test tests/semestre_v4.mjs tests/proxima_clase_v4.mjs
python tests/e2e/test_semestre_v4.py /tmp/semestre-capturas
```

El E2E requiere las variables `USFQ_WEB_URL` del backend de pruebas HTTPS en loopback con catálogo sintético y `AXE_CORE_JS` de axe-core 4.14.1 instalado en pruebas. El análisis de Chromium cubre el editor, la agenda, el calendario, el seguimiento por materia y la próxima clase con dos horarios alternativos. Una ejecución sin infracciones automáticas no acredita conformidad completa con WCAG.

### Comprobación local del 26 de diciembre de 2026

- Pasaron las 10 pruebas de Node, también con `TZ=Pacific/Kiritimati` y `TZ=America/Los_Angeles`.
- El E2E pasó en Chromium con FastAPI y PostgreSQL sintéticos. Verificó la visita temporal, la persistencia en la cuenta, la descarga con alarma, la edición concurrente desde dos pestañas y la elección entre dos horarios. Para comparar horarios se fijó el reloj del navegador al lunes 11 de enero de 2027 a las 07:30 de Quito.
- En las cinco vistas probadas se revisaron 320 y 768 px en tema oscuro, 375 y 1280 px en tema claro. Las 20 combinaciones terminaron sin infracciones automáticas detectadas por axe-core ni desborde horizontal del documento. Quedan fuera de este resultado los lectores de pantalla, los dispositivos físicos y los clientes externos de calendario.

### Uso en el teléfono

Con la sesión abierta o durante una visita, **Más** abre las vistas secundarias. Toca
**Mi semestre** para cambiar de vista, pulsa Escape para volver al botón o toca fuera
del menú para cerrarlo. En el panel, **Fechas académicas** permite copiar la suscripción
al calendario regular. Esta URL pública no incluye eventos que hayas registrado.

El recorrido táctil de `tests/e2e/test_movil_v4.py` se comprobó con Chromium y WebKit sobre la
API local en HTTPS. Se corrigió el cierre prematuro del menú al perder el foco en WebKit.
La transferencia con reintentos y la comparación con revocación se probaron también en ambos motores.
