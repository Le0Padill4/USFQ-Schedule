# NOTICE — USFQ Schedule

## Proyecto

USFQ Schedule es un proyecto académico de Programación Asistida de Aplicaciones (CMP 3002) y de Estructuras de Datos de la Universidad San Francisco de Quito. **No es un sistema oficial de la USFQ** ni está avalado por ella.

## Autores

- **Programación Asistida de Aplicaciones:** Le0Padill4 (I2) y Soaks2112 (I1).
- **Estructuras de Datos (motor histórico en `domain/` e interfaz inicial):** Le0Padill4, Soaks2112 y josef3883 (Jose Francisco Diaz).

La autoría detallada se conserva en el historial de Git, los PR y `docs/DIVISION_TRABAJO.md`. La asistencia de herramientas de IA (Claude y Codex) está registrada en `docs/bitacora_ia.md`.

## Licencia del código propio

El archivo `LICENSE` contiene la licencia **MIT propuesta** para el código y la documentación propios del equipo.

**Aprobación.** La licencia entra en vigor solo cuando la aprueben todos sus titulares:
- Le0Padill4, propietario del repositorio;
- Soaks2112;
- josef3883, por la parte de Estructuras de Datos.

Hasta entonces, el repositorio se considera **sin licencia** (todos los derechos reservados por defecto). La entrega histórica de Estructuras de Datos no se relicencia sin el acuerdo de sus autores.

## Elementos excluidos de la licencia

| Elemento | Titular o procedencia | Condición |
|---|---|---|
| `public/assets/logo-usfq.png`, nombre y marca USFQ | Universidad San Francisco de Quito | Marca de terceros. El equipo no tiene derechos sobre ella; se usa solo para identificar el contexto académico. |
| Datos académicos: mallas, oferta, NRC, docentes, aulas y cupos | USFQ (`wsexternal.usfq.edu.ec/MallaCurricular-USFQ/`, `catalogodecursos.usfq.edu.ec`) | Hechos de una fuente institucional. El acceso no implica autorización de redistribución; el catálogo con docentes reales no está en el repositorio. Los datos de `public/data/` y los fixtures son sintéticos o seudonimizados para pruebas. |
| Mascota Gastón: `public/assets/asistente/cerdito-original.gif` y sus derivados `gaston-*` | GIF entregado por el equipo («Chibi Pig Talking Animation»); **autor y términos de uso sin documentar** | Excluido hasta documentar su procedencia. Los derivados transparentes se obtienen con `scripts/recursos/recortar_mascota.py`, sin redibujar. El nombre «Gastón» y la descripción «Tu compañero académico» son del equipo. |
| Dependencias de Python e imágenes de contenedor | Sus autores | Cada una con su licencia; ver la tabla en `docs/licencias_y_procedencia.md`. Las principales son FastAPI (MIT), Starlette (BSD-3-Clause), SQLAlchemy (MIT), Alembic (MIT), psycopg (LGPL-3.0, usada como biblioteca sin modificar), argon2-cffi (MIT), uvicorn (BSD-3-Clause), SDK `mcp` (MIT), jsonschema (MIT), Playwright (Apache-2.0), PostgreSQL (PostgreSQL License), nginx (BSD-2-Clause) y Caddy (Apache-2.0). |

## Marcas mencionadas

USFQ, Claude, Codex, GitHub, Vercel, Supabase y Playwright son marcas de sus respectivos titulares. Su mención no implica afiliación ni aval.
