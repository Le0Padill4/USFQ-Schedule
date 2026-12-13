# Evidencias

Índice de lo que no se ve desde el código, como pide el enunciado (sección 7: «evidencias/: capturas que no se ven desde el código»). Las evidencias que ya existían se quedan donde están y aquí solo se enlazan.

## CI en `main` tras la fusión de v1.0

Consultado el 8 de diciembre de 2026 con `gh run list --branch main --commit dad7611…`. El commit `dad7611` es la fusión de #62.

| Workflow | Resultado | Run |
|---|---|---|
| `validate` | success | <https://github.com/Le0Padill4/USFQ-Schedule/actions/runs/48113988251> |
| Calidad PAA (linter y cobertura) | success | <https://github.com/Le0Padill4/USFQ-Schedule/actions/runs/48113988327> |
| MCP de solo lectura (I1) | success | <https://github.com/Le0Padill4/USFQ-Schedule/actions/runs/48113988099> |
| Web con cuentas (e2e) | success | <https://github.com/Le0Padill4/USFQ-Schedule/actions/runs/48113988072> |
| Python tests for all contributors | success | <https://github.com/Le0Padill4/USFQ-Schedule/actions/runs/48113987902> |

Los demás workflows (`Artefacto de la aplicación`, `I1 contract documentation`, `I1 period boundary`, `I2 Python tests`, `U2 PostgreSQL integration` y `U4 real backend E2E`) se ejecutan en los PR.

## Artefacto de la aplicación

El workflow `artefacto.yml` corrió en verde en #64 ([run 48122811268](https://github.com/Le0Padill4/USFQ-Schedule/actions/runs/48122811268)). Generó el artefacto `usfq-schedule-v1.0-db611c822cf0` (4.896.917 bytes, con expiración el 7 de enero de 2027). El job que lo adjunta al release se omitió, como corresponde a un PR.

## Checks del PR definitivo (#62)

<https://github.com/Le0Padill4/USFQ-Schedule/pull/62>: aprobado por Le0Padill4 y fusionado el 8 de diciembre de 2026. Sus 13 checks terminaron en verde:
- `calidad`, `documentation` y `docs`;
- `scheduling (3.11)`, `scheduling (3.13)`, `i2-python` y `python-all`;
- `mcp`;
- `postgres` (U2) y `browser-postgres` (U4, E2E contra FastAPI y PostgreSQL);
- `web-e2e`;
- `Vercel` y `Vercel Preview Comments`.

## Protección de `main`

Extracto de `gh api repos/Le0Padill4/USFQ-Schedule/branches/main`, consultado el 8 de diciembre de 2026:

```json
{"protected": true,
 "protection": {"enabled": true,
   "required_status_checks": {"contexts": ["docs"], "enforcement_level": "everyone"}}}
```

El único check obligatorio es `docs`. Además se exige una revisión aprobada: el 8 de diciembre, #63 sin aprobar aparecía con `reviewDecision: REVIEW_REQUIRED` y `mergeStateStatus: BLOCKED`.

## Otras evidencias del repositorio

| Qué | Dónde |
|---|---|
| Capturas de la aplicación, con datos sintéticos (01–17, incluidas las de móvil) | [`docs/capturas/`](../docs/capturas/) |
| Demostración del servidor MCP con un agente (10 invocaciones) | [`docs/evidencias/mcp/`](../docs/evidencias/mcp/) |
| Comparación con y sin el Agent Skill | [`.claude/skills/usfq-catalog-validator/evidencias/`](../.claude/skills/usfq-catalog-validator/evidencias/) |
| Resultados de pruebas, cobertura y CI | [`docs/calidad.md`](../docs/calidad.md) y [`docs/entrega/release_v1.0.md`](../docs/entrega/release_v1.0.md) |
| Errores reales de los agentes | [`docs/bitacora_ia.md`](../docs/bitacora_ia.md) |

## Pendiente (humano)

- Capturas de pantalla de GitHub Actions en verde, de la configuración de protección de `main` (requiere ser administrador) y de la página del release `v1.0` una vez publicado.
- La constancia escrita de la solicitud del profesor sobre los nombres de los docentes (ver [`docs/privacidad_docentes.md`](../docs/privacidad_docentes.md)).
