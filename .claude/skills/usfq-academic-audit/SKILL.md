---
name: usfq-academic-audit
description: Revisa el avance, los prerrequisitos y los requisitos pendientes de graduación de USFQ Schedule. Úsala para contrastar escenarios de carga, cambio de carrera, segunda carrera o minor con la malla disponible.
---

# Auditoría y proyección de la malla

Trabaja desde la raíz de USFQ Schedule. Distingue el catálogo, el período de oferta, la versión de la
malla y la cohorte confirmada. Si la carrera es ambigua, busca su código en el catálogo. Si falta una
fuente que vincule el año de ingreso y la versión, informa que la cohorte está sin confirmar.

- Para una consulta personal, usa **Mi plan → Auditoría** con la sesión del estudiante o el proceso
  MCP local que él ya autorizó. Sigue `docs/mcp.md`. No solicites nombres, notas, documentos, claves,
  identificadores ni el JSON de cuenta. Si solo dispones del modo sintético, limita las conclusiones a
  la simulación de ejemplo. Nunca declares como sintéticos los datos de un estudiante.
- Consulta `get_progress` y luego `audit_graduation`. Contrasta los créditos de malla con el total
  publicado, las casillas genéricas, los niveles de cero créditos y las exoneraciones. Mantén separados
  el historial de otra carrera y las equivalencias declaradas. Inspecciona `get_prerequisites` para los
  cursos bloqueados. Hace falta cumplir todos los grupos y una alternativa de cada grupo.
- Usa `plan_semesters` con distintas cargas para comparar duración, cursos sin ubicar y supuestos.
  Indica qué depende de alternativas o requisitos desconocidos. Detalla el motivo de cada bloqueo.
  Cuando queden materias sin ubicar, evita asignar una fecha de finalización.
- En `#/plan?ver=carreras` compara el escenario con las fuentes referenciadas en `docs/estudios_v3.md`.
  Una coincidencia de código entre carreras requiere confirmación institucional. Limita los minor a
  las guías disponibles. El GPA se calcula localmente en `#/plan?ver=gpa`.

Presenta fuentes, fecha del corte, avances, incertidumbres y verificaciones para la coordinación.
La auditoría orienta y no certifica una graduación. Para reproducir el cálculo con datos sintéticos usa
`python -m unittest tests.test_asistente_v3 tests.test_plan_carrera`.
