# Plan maestro — PAA (cierre)

Actualizado el 8 de diciembre de 2026. **El alcance está congelado:** no se agregan funcionalidades, pantallas, algoritmos, carreras, modelos de lenguaje ni infraestructura.

## Hitos

| Hito | Estado | Evidencia |
|---|---|---|
| Especificación SDD (R1–R27) y BDD (109 escenarios en 20 archivos `.feature`) | Hecho | `spec/` |
| Servicios académicos sobre el motor de Estructuras de Datos | Hecho | #38, #48; `services/` |
| Oferta, vinculaciones «Agrupado con», restricciones y materias de 0 créditos | Hecho | #40, #42; `docs/vinculos_componentes.md`, `docs/generador_cero_creditos.md` |
| PostgreSQL, importador transaccional y snapshots | Hecho | #48, #52; `docs/u2_importacion.md` |
| Autenticación y API FastAPI | Hecho | #48, #52, #58 |
| Flujo E2E contra el backend real y persistencia tras reiniciar | Hecho | #52, #53, #55; `u4-e2e-real.yml` |
| Gastón | Hecho | #59, #61 |
| Servidor MCP y su corrección de concurrencia | Hecho | #54 |
| Agent Skill e investigación | Hecho | #45, #56 |
| Catálogo real autorizado y nombres de docentes | Hecho | #60, #61 |
| Seguridad final (rol `usfq_api`, dependencias, secretos) | Hecho, adopción del rol pendiente de I2 | `release/v1.0`, `docs/seguridad.md` |
| Documentación, retrospectiva, matriz PAA, artefacto y notas del release | Hecho | `docs/entrega/` |
| Fusión de `release/v1.0` a `main` | Hecho (8 de diciembre de 2026, aprobada por I2) | #62, `dad7611` |
| Contraste con el enunciado oficial (`Proyecto_Final.pdf`) | Hecho; pendientes listados en la matriz | [`entrega/matriz_paa.md`](entrega/matriz_paa.md) |
| Tag `v1.0` y release con el artefacto | **Pendiente de aprobación humana** | [`entrega/release_v1.0.md`](entrega/release_v1.0.md) |
| Vercel con el catálogo real | **En curso, a cargo de I2** | — |

## Reglas que siguen vigentes

- No hacer push directo a `main`: toda integración pasa por PR con la revisión del otro integrante.
- No reescribir el historial ni cerrar PR antiguos sin comprobar que sus contribuciones están preservadas y sin autorización.
- Los fixtures y las cuentas de prueba son sintéticos. El catálogo con docentes reales vive fuera de Git.
- I1 no modifica la configuración, las variables ni los secretos de Vercel o del homelab; los administra I2.
