# Estado del proyecto

## Evolución integral (13 de diciembre de 2026)

Seis PR apilados: #65 (B1 infraestructura y seguridad) → #66 (B2 mallas de 66 carreras)
→ #67 (B3 generador) → #68 (B4 Gastón) → #69 (B5 UX/UI) → #70 (flujo completo y documentación).
- **#65 está fusionado y desplegado** (13 de diciembre de 2026). #66 a #70 siguen abiertos: se fusionan después de aplicar la migración 0006 en Supabase.
- **Estado real, pruebas, CI y acciones pendientes de I2:** [`entrega/evolucion_integral_2026-12.md`](entrega/evolucion_integral_2026-12.md).
- **Producción:** corre el B1. Las migraciones 0005 y 0006 y la republicación de mallas son acciones de I2.

## Versión v1.0 (histórico)

**Actualizado:** 3 de diciembre de 2026, candidato a la versión **v1.0**, rama `release/v1.0`.

## Estado

- **Producto:** completo dentro del alcance congelado de PAA.
  - Cuentas y progreso persistente en PostgreSQL.
  - Malla con prerrequisitos.
  - Oferta real 202620 con docentes, aulas y cupos.
  - Componentes vinculados, restricciones y materias de 0 créditos.
  - Generador Top-K y horarios guardados.
  - Gastón y servidor MCP de solo lectura.
  - Agent Skill.
- **Integración:** la rama `release/v1.0` reúne todos los PR de PAA de ambos integrantes; parte de #61 en `1bf66c8`. La propuesta de integración a `main` está en [`entrega/integracion_final.md`](entrega/integracion_final.md).
- **Producción:** <https://usfq-schedule.vercel.app/>, administrada por I2. I2 está actualizando el despliegue con el catálogo real; la verificación final de la versión desplegada queda a su cargo.
- **Release v1.0:** preparado, no publicado. Requiere fusionar a `main`, CI en verde en `main` y la aprobación de ambos integrantes. Ver [`entrega/release_v1.0.md`](entrega/release_v1.0.md).

## Comandos disponibles

| Qué | Comando |
|---|---|
| Web en modo desarrollo | `USFQ_DEV=1 python scripts/dev/servidor_dev.py --puerto 8780` |
| Stack completo | `docker compose -f compose.u4.yml up -d --build --wait` (ver README) |
| Pruebas | `python scripts/run_unittest_ci.py`; `python -m unittest discover -s integration_tests` (requiere `USFQ_TEST_DATABASE_URL`); `python tests/e2e/*.py` |
| MCP | `USFQ_MCP_DATABASE_URL=... python -m servidor_mcp` |
| Linter | `ruff check .` |

**Resultados verificados:** [`calidad.md`](calidad.md) y [`entrega/release_v1.0.md`](entrega/release_v1.0.md).
**Cumplimiento de la rúbrica:** [`entrega/matriz_paa.md`](entrega/matriz_paa.md).
