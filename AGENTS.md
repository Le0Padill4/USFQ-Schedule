# Instrucciones para agentes

- Lee `docs/ESTADO_PROYECTO.md`, `docs/PLAN_MAESTRO.md` y la especificación antes de cambiar código.
- La fuente del producto es USFQ-Schedule. No crear ni usar un proyecto llamado CurriculumEngine.
- No usar datos personales reales ni scraping hasta documentar fuente, permiso y límites. Fixtures siempre sintéticos.
- Docentes (decisión definitiva, 2026-12-02): por solicitud del profesor del curso, los nombres reales de los docentes, tal como los publica el catálogo de cursos de la USFQ, pueden mostrarse asociados a sus clases en el **catálogo funcional autorizado** de la aplicación (importación con `--docentes-autorizados`; validación con `--catalogo-autorizado`). No se exigen seudónimos ahí, y la búsqueda, el filtro y las preferencias por docente se mantienen. Nunca se publican correos, IDs Banner ni otros datos de docentes. El acceso al catálogo no autoriza a redistribuirlo: `public/data/`, las pruebas, los fixtures y las capturas del repositorio público siguen con seudónimos («Docente Sintético NNN») salvo que el propietario decida otra cosa. Estudiantes, cuentas de prueba y fixtures son siempre sintéticos. No se reescribe el historial. Ver `docs/privacidad_docentes.md`.
- Conserva las interfaces de `docs/CONTRATOS_INTEGRACION.md`; propón cambios allí primero y coordínalos en PR.
- Trabaja en ramas pequeñas; no hagas push directo a `main`. Toda contribución requiere PR y revisión de otro integrante.
- Añade primero criterios/escenarios BDD y pruebas para cambios funcionales; registra comandos y resultados reales.
- No afirmes que pruebas, benchmarks, scraping, despliegues, errores de IA o aportes ocurrieron si no hay evidencia.
- MCP usa herramientas explícitas, validación de entrada y acceso de solo lectura. No exponer SQL arbitrario ni secretos.
- No añadas dependencias sin justificar su mantenimiento, licencia y costo.
