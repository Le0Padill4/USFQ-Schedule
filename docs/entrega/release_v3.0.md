# USFQ Schedule v3.0

[Explorar sin cuenta](https://usfq-schedule.vercel.app/) · [Manual para estudiantes](https://github.com/Le0Padill4/USFQ-Schedule/blob/v3.0/docs/manual_v3.md)

En **Mi plan** puedes ver los requisitos que te faltan, seguir sus dependencias, estimar tu carga por semestre y probar un cambio de carrera. El CSV de aprobadas se revisa antes de guardar. Las calificaciones del simulador de GPA permanecen en la página.

En **Generar** puedes reservar tiempo para otras actividades, priorizar materias y docentes y comparar un horario con sus respaldos. Si una sección deja de servirte, prueba una sustitución sin modificar el horario guardado. Puedes compartir una copia de lectura por siete días y revocarla antes.

Gastón conserva su personaje y responde con reglas y fuentes del catálogo. El MCP de lectura funciona localmente. No se requiere contratar un modelo de lenguaje.

## Datos y límites

La aplicación es independiente y orientativa. La oferta histórica 202620 contiene 1.181 NRC. Confirma los cupos, las equivalencias y la inscripción con la universidad. Se cotejaron 66 mallas y 1.031 prerrequisitos. Las fuentes de 1ADG, 1PMP, 2EDU y 2PER devolvieron HTTP 500. Trece expresiones siguen siendo ambiguas y falta evidencia para asignar las mallas por año de ingreso. Se muestran estas limitaciones dentro del planificador.

La agenda corresponde al [calendario del semestre regular de grado](https://www.usfq.edu.ec/sites/default/files/2026-01/calendario_academico_usfq_segundo_semestre_2026-2027_202620.pdf?itok=VmPMlq3kjP). Puedes activar avisos al abrir el panel o importar alarmas en tu calendario.

## Operación y pruebas

Para instalaciones propias se requieren las migraciones 0007 y 0008, permisos mínimos del esquema privado y el secreto de mantenimiento. Revisa [despliegue](https://github.com/Le0Padill4/USFQ-Schedule/blob/v3.0/docs/despliegue.md) antes de actualizar. El ZIP contiene el código versionado y datos para pruebas. La base de producción y sus credenciales quedan fuera.

Las pruebas de carga se hicieron en un entorno sintético aislado con ráfagas de hasta 1.000 clientes de lectura. La auditoría de accesibilidad automatizada cubrió 34 vistas en cuatro anchos y dos temas. Quedan comprobaciones manuales. No se certifican capacidad de producción ni conformidad WCAG completa.

Proyecto académico CMP 3002 de la USFQ. La autoría y las licencias se detallan en el historial y en NOTICE.md.
