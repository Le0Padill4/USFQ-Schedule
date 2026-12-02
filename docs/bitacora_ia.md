# Bitácora de IA

| Fecha | Uso | Evidencia/revisión |
|---|---|---|
| 2026-11-24 | Codex ayudó a interpretar los documentos y redactó el primer borrador de contratos, arquitectura, planificación y guías del repositorio. | El equipo aún debe revisar y aceptar/rechazar cada decisión mediante PR. No se registran pruebas ejecutadas ni errores del agente observados durante la implementación. |

Añadir solo usos, errores observados y correcciones reales; nunca inventar casos para satisfacer el mínimo de la guía.

### U3 — cambio de carrera desde el onboarding

El primer borrador de I2 rechazaba `carrera: null`, pero el frontend de Soaks lo
usa para volver a escoger carrera. Se detectó al contrastar `public/js/app.js`
con el adaptador y el contrato. Habría impedido regresar al selector de carrera.
Se corrigió para limpiar la selección y marcar onboarding incompleto sin borrar
silenciosamente el progreso; la prueba HTTP de perfil y progreso verifica el
caso. La prueba E2E de la interfaz contra la API real todavía está pendiente.
