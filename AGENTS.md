# Instrucciones para agentes

- Lee `docs/ESTADO_PROYECTO.md`, `docs/PLAN_MAESTRO.md` y la especificación antes de cambiar código.
- La fuente del producto es USFQ-Schedule. No crear ni usar un proyecto llamado CurriculumEngine.
- No usar datos personales reales. Fixtures siempre sintéticos.
- Scraping (decisión definitiva, 2026-12-13): solo de las **mallas curriculares** públicas de la malla digital de la USFQ, con `scripts/mallas/` (secuencial, espera ≥ 1 s, caché, sin sesión). **Nunca** volver a extraer la oferta: NRC, docentes, horarios, aulas, edificios, lugares ni cupos; se reutiliza el catálogo real ya importado. Fuente y límites en `docs/fuentes_academicas.md`.
- Infraestructura (decisión definitiva, 2026-12-13): Vercel + Supabase. Sin homelab, Tailscale ni servidores personales; Docker solo para desarrollo y pruebas. Ningún preview escribe en la base de producción (`api/entorno.py`). No modificar producción ni ejecutar operaciones irreversibles sin aprobación de I2; las migraciones se aplican a mano (`docs/despliegue.md`).
- Docentes (decisión definitiva, 2026-12-02): por solicitud del profesor del curso, los nombres reales de los docentes, tal como los publica el catálogo de cursos de la USFQ, pueden mostrarse asociados a sus clases en el **catálogo funcional autorizado** de la aplicación (importación con `--docentes-autorizados`; validación con `--catalogo-autorizado`). No se exigen seudónimos ahí, y la búsqueda, el filtro y las preferencias por docente se mantienen. Nunca se publican correos, IDs Banner ni otros datos de docentes. El acceso al catálogo no autoriza a redistribuirlo: `public/data/`, las pruebas, los fixtures y las capturas del repositorio público siguen con seudónimos («Docente Sintético NNN») salvo que el propietario decida otra cosa. Estudiantes, cuentas de prueba y fixtures son siempre sintéticos. No se reescribe el historial. Ver `docs/privacidad_docentes.md`.
- Conserva las interfaces de `docs/CONTRATOS_INTEGRACION.md`; propón cambios allí primero y coordínalos en PR.
- Trabaja en ramas pequeñas; no hagas push directo a `main`. Toda contribución entra por PR con CI en verde. Desde la evolución posterior a PAA no se exige revisión cruzada por requisito académico; se recomienda cuando el cambio toca contratos compartidos.
- Añade primero criterios/escenarios BDD y pruebas para cambios funcionales; registra comandos y resultados reales.
- No afirmes que pruebas, benchmarks, scraping, despliegues, errores de IA o aportes ocurrieron si no hay evidencia.
- MCP usa herramientas explícitas, validación de entrada y acceso de solo lectura. No exponer SQL arbitrario ni secretos.
- No añadas dependencias sin justificar su mantenimiento, licencia y costo.
