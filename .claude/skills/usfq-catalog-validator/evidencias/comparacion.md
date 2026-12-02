# Agente con y sin el skill `usfq-catalog-validator`

**Fecha:** 2026-12-01.
**Agentes:** dos subagentes `general-purpose` de Claude Code. Ambos usan el mismo modelo que la sesión principal (Claude Opus 5.5).
**Casos:** los 7 archivos de `fixtures/`, copiados en una carpeta aparte (`/tmp/eval_casos`) **sin** `esperado.json`.
**Defectos sembrados:** 19 (`fixtures/esperado.json`), en 5 archivos con errores y 2 limpios.

## Procedimiento
1. **Ambos agentes recibieron la misma tarea**, con las mismas categorías y el mismo formato de salida (JSON).
   - Al agente **sin skill** se le prohibió leer fuera de `/tmp/eval_casos`.
   - Al agente **con skill** se le pidió leer `SKILL.md` y seguirlo, sin mirar `fixtures/` ni `esperado.json`.
2. **Evaluación:** sus respuestas se compararon con `scripts/evaluar.py`.
   - Un hallazgo es verdadero positivo si coinciden archivo, categoría y la clave del defecto (NRC, línea o código).
   - Solo cuentan los hallazgos de severidad «error».
3. **Respuestas guardadas:** `sin_skill.json` y `con_skill.json`. Al transcribirlas se **acortaron los textos de `detalle`**. Se conservaron sin cambios `archivo`, `categoria`, `severidad` y los NRC o códigos citados.

## Resultados (una ejecución por condición)

| Condición | VP | FN | FP | Precisión | Exhaustividad | Tiempo | Tokens del subagente | Herramientas usadas |
|---|---|---|---|---|---|---|---|---|
| Sin skill | 18 | 1 | 2 | 0,90 | 0,947 | 55,3 s | 72 987 | 5 |
| Con skill | 19 | 0 | 0 | 1,00 | 1,000 | 34,5 s | 73 446 | 4 |
| Solo el script (sin agente) | 19 | 0 | 0 | 1,00 | 1,000 | 0,05 s | — | — |

**Diferencias concretas del agente sin skill:**
- **Falso negativo:** marcó el docente con nombre real (NRC 9201) como «advertencia», no como error. Sin la política de seudónimos del proyecto no sabía que es bloqueante.
- **Falsos positivos:** clasificó la sección sin vínculos de SYN 1006 también como `COMPONENTE` y la teoría huérfana de SYN 1007 también como `VINCULO`. Son defensibles, pero no siguen la taxonomía del proyecto, que separa la vinculación desconocida (`VINCULO`) de la falta de pareja (`COMPONENTE`).
- **Advertencias propias útiles:** encontró dos que el script no cubre: un mismo docente y aula a la misma hora en dos NRC, y columnas faltantes en el CSV.

**Calidad:**
- Con skill, cada error sigue la tabla de códigos y no reproduce valores personales.
- Sin skill, tampoco reprodujo valores, pero los textos son más largos y menos uniformes.

## Limitaciones
- Una sola ejecución por condición, con 19 defectos: no es una muestra estadística. Las diferencias pueden variar entre ejecuciones.
- El tiempo incluye leer `SKILL.md` y ejecutar el script; los tokens son similares porque ambos agentes leen los mismos archivos.
- **Activación:** la prueba **indicó** al agente que leyera `SKILL.md`; no se midió la activación automática por la `description`. Para observarla en Claude Code, abre el repositorio y pide, por ejemplo: «valida public/data/oferta.json antes de subirlo». El skill está en `.claude/skills/usfq-catalog-validator/`.
