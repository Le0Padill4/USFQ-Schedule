# USFQ Schedule v2.0 — notas del release

**Tag:** `v2.0` sobre `main` después de la evolución 2 (PR #73 a #80), con el CI en verde. El artefacto
(`usfq-schedule-v2.0-<sha>.zip` y su SHA-256) lo genera y adjunta `.github/workflows/artefacto.yml` con
`scripts/entrega/empaquetar.sh`. Solo incluye archivos versionados, conserva `LICENSE`, `NOTICE.md` y los
créditos del README, y verifica que no haya archivos sensibles. La v1.0 se preparó, pero nunca se publicó
como release; v2.0 la incluye.

## Novedades respecto a v1.0

| Área | Qué hay de nuevo |
|---|---|
| Cobertura académica | Mallas oficiales de 66 carreras (snapshot 3), validadas y con su procedencia |
| Cuentas | Códigos de recuperación de un solo uso (sin correo), sesiones activas, exportación de datos, eliminación de la cuenta, privacidad y términos |
| Mi plan de carrera | Proyección orientativa semestre a semestre con prerrequisitos, carga, en curso, fijadas, ruta crítica y escenarios guardados |
| Horarios | Comparador de 2 o 3 horarios con explicación; duplicar y editar en el constructor; `.ics` con recordatorio opcional |
| Gastón | Preguntas compuestas, créditos pendientes, prioridades, comparación, plan de carrera y guía de la app, sin modelo de lenguaje |
| Administración | Panel protegido por rol (`app_role`): métricas agregadas con k-anonimato, reportes de estudiantes, auditoría, validación en seco y publicación auditada de snapshots |
| Web | PWA instalable con actualización controlada (sin datos privados en caché), modo oscuro AA, español/inglés, reporte de error con consentimiento |
| Infraestructura | Migración `0007_plataforma`, opcional para desplegar: sin ella las funciones nuevas responden `503 FEATURE_NOT_READY` y el resto sigue funcionando |

## Cómo se verificó

- Cada PR entró con todos sus checks en verde, sin desactivar pruebas: Python sin dependencias, calidad
  (ruff y cobertura), PostgreSQL de integración, E2E web con el adaptador, E2E contra FastAPI y PostgreSQL
  reales con HTTPS, MCP y artefacto.
- Producción en <https://usfq-schedule.vercel.app/>: `/ready` responde 200 con `snapshot 3`,
  `fuente authorized` y período 202620 después de cada fusión.

## Límites conocidos

Ver «Limitaciones conocidas» en el README. Las funciones que dependen de `0007` quedan inactivas en producción
hasta que se aplique la migración ([`../despliegue.md`](../despliegue.md#aplicar-la-0007-y-nombrar-administradores)).

## Créditos

Proyecto académico de CMP 3002 (PAA), USFQ. Autoría e historial en Git; dependencias y recursos en
[`NOTICE.md`](../../NOTICE.md). La marca y el logo de la USFQ, los datos académicos institucionales y el
dibujo de la mascota no están cubiertos por la licencia del código.
