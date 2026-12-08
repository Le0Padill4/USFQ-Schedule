# Propuesta — USFQ Schedule

Ampliada el 8 de diciembre de 2026 al formato de una página que pide el enunciado (sección 5, fase 1). La versión inicial del 24 de noviembre (`bc13726`) se conserva en el historial de Git; el alcance no cambia.

## Problema

Para armar un semestre, un estudiante cruza a mano la malla de su carrera (prerrequisitos Y/O, electivas y la secuencia de inglés de 0 créditos), la oferta del período (NRC, teoría con su ejercicio o laboratorio «Agrupado con», restricciones por carrera y cupos) y sus preferencias (días libres, horas a evitar, docentes). Un error se paga en la matrícula: una materia sin el requisito cumplido, un cruce de horario o un ejercicio que no corresponde a su teoría.

## Usuarios

- **Principal:** estudiantes de Ingeniería en Ciencias de la Computación (1CMP) e Ingeniería en Matemáticas Aplicadas y Computación (1MAC) de la USFQ que planifican su próximo semestre.
- **Secundario:** agentes de IA que consultan el catálogo mediante el servidor MCP de solo lectura.

## MVP

1. Cuenta de demostración con sesión segura (R1).
2. Malla por carrera con el estado de cada materia (aprobada, habilitada, bloqueada o exonerada) y el motivo del bloqueo (R2, R3, R9, R10, R18).
3. Oferta del período con NRC, docentes, horarios y cupos de una fuente registrada (R4, R14).
4. Generación de horarios sin cruces que respeta los componentes vinculados, las restricciones y las materias de 0 créditos, ordenados por preferencias y con el puntaje explicado (R5, R6, R11–R13, R15, R17, R19).
5. Progreso y horarios guardados en PostgreSQL, aislados por usuario (R16).
6. Servidor MCP de solo lectura (R7, R23–R27) y CI con linter, pruebas y build (R8).

**Flujo principal:** registro → carrera → materias aprobadas → malla → oferta → generación → guardado.

## Fuera de alcance

- Inscripción real o conexión con el sistema de matrícula de la universidad.
- Carreras distintas de 1CMP y 1MAC.
- Modelos de lenguaje de pago: el asistente Gastón funciona con reglas.
- Notificaciones y aplicaciones móviles nativas.

## Datos y privacidad

- **Estudiantes:** las cuentas, perfiles y fixtures son sintéticos. No se guardan datos de estudiantes reales.
- **Catálogo:** la oferta pública del período 202620 y la malla oficial, con fuente y fecha de consulta (`docs/fuentes_academicas.md`).
- **Docentes:** con su nombre real solo en el catálogo funcional autorizado, por solicitud del profesor del curso; el repositorio usa seudónimos (`docs/privacidad_docentes.md`).

## Tecnología y costo

Python (FastAPI y el motor de Estructuras de Datos), PostgreSQL y una web en HTML, CSS y JavaScript; la justificación está en `docs/arquitectura.md`. Todo corre sin costo: en local con Docker Compose y en producción con los planes gratuitos de Vercel y Supabase.

## Equipo

- **I1 Soaks2112:** experiencia de usuario, importación académica, elegibilidad y generador.
- **I2 Le0Padill4:** PostgreSQL, FastAPI, autenticación, MCP e infraestructura.

La división completa está en `docs/DIVISION_TRABAJO.md`.
