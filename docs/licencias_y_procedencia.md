# Procedencia y licencias (propuesta de I1, 2026-12-02)

Este documento **no** publica una licencia. El propietario del repositorio (Le0Padill4) y los autores deben aprobarla antes de crear un archivo `LICENSE`. Las licencias de las dependencias se leyeron de los metadatos de los paquetes instalados (`importlib.metadata`), no de memoria.

## 1. Dependencias de Python (versiones fijadas en `requirements-*.txt` y en los workflows)

| Paquete | Versión | Licencia | Uso |
|---|---|---|---|
| mcp, mcp-types | 2.3.0 | MIT | Servidor MCP (`requirements-mcp.txt`) |
| jsonschema | 4.25.1 | MIT | Validación de los argumentos del MCP |
| SQLAlchemy | 2.0.44 | MIT | Acceso a PostgreSQL |
| psycopg, psycopg-binary | 3.2.12 | **LGPL-3.0-only** | Controlador de PostgreSQL, usado como biblioteca **sin modificar**. Si se redistribuye la imagen, se debe permitir reemplazar la biblioteca y conservar su aviso de licencia. |
| alembic | 1.17.2 | MIT | Migraciones (I2) |
| fastapi | 0.121.3 | MIT | API (I2) |
| starlette | 0.50.0 (API) / 1.10.0 (MCP) | BSD-3-Clause | Dependencia transitiva |
| pydantic | 2.14.4 | MIT | Dependencia transitiva |
| argon2-cffi | 25.1.0 | MIT | Hash de contraseñas (I2) |
| httpx / httpx2 | 0.28.1 / 2.17.0 | BSD-3-Clause | Pruebas y cliente MCP |
| uvicorn | 0.38.0 (API) / 0.55.0 (MCP) | BSD-3-Clause | Servidor ASGI |
| anyio | 4.16.0 | MIT | Concurrencia del MCP |
| matplotlib | 3.11.2 | Licencia de Matplotlib (basada en la PSF) | Gráficos de benchmarks (solo para desarrollo) |
| playwright | 1.63.0 | Apache-2.0 | E2E (solo CI y desarrollo) |
| ruff | 0.14.10 | MIT | Linter (solo CI y desarrollo) |
| coverage | 7.10.7 | Apache-2.0 | Cobertura (solo CI y desarrollo) |

No se usan fuentes tipográficas externas: `public/app.css` solo usa fuentes del sistema.

## 2. Imágenes de contenedor (las fija el Compose de I2 y los Dockerfile)

| Imagen | Licencia del software principal |
|---|---|
| `python:3.12-slim` (MCP) y `python:3.13.9-slim` (API, `Dockerfile` de I2) | Python: PSF License. La base Debian incluye paquetes con sus propias licencias. |
| `postgres:16.11` | PostgreSQL License |
| `nginx:1.27.5-alpine` | BSD-2-Clause |
| `caddy:2.11.7-alpine` | Apache-2.0 |

Las imágenes oficiales traen software de terceros con licencias variadas. Quien redistribuya una imagen derivada debe conservar sus avisos.

## 3. Recursos que el equipo **no** posee

| Recurso | Procedencia conocida | Estado y riesgo | Recomendación |
|---|---|---|---|
| `public/assets/logo-usfq.png` | Lo proporcionó el equipo (`public/assets/README.md`). Es la **marca de la Universidad San Francisco de Quito**. | El equipo no tiene derechos sobre la marca. Su uso en un trabajo académico interno es distinto de una publicación abierta. | Pedir autorización a la USFQ o **excluirlo** de cualquier licencia del código. Si el repositorio se publica fuera del curso, reemplazarlo por un texto («USFQ Schedule»); la web ya muestra ese texto si falta la imagen. |
| Mascota `public/assets/asistente/cerdito-*.gif/png/webp` | GIF que entregó el equipo («Chibi Pig Talking Animation»): un cerdito con suéter rojo y un **emblema de dragón**. `docs/asistente.md` dice que no se redibujó. | **Procedencia y licencia sin documentar.** No consta quién la creó, si fue generada con IA ni bajo qué términos. El emblema del dragón podría asociarse a la identidad gráfica de la USFQ. | Que el equipo documente el autor, la herramienta y los términos de uso antes de la defensa pública. Mientras tanto, **no** atribuirse derechos sobre ella ni incluirla en la licencia del código. |
| Datos académicos (`public/data/mallas.json`, `oferta.json`) | Mallas públicas y catálogo de cursos 202620 de la USFQ (`docs/fuentes_academicas.md`), con docentes **seudonimizados**. | Son hechos académicos de una fuente institucional. Los términos de uso de esas fuentes no se revisaron para una redistribución abierta. | Excluirlos de la licencia del código. Citar la fuente y la fecha de consulta, y aclarar que son datos de demostración. |
| Textos de `services/asistente/conocimiento.json` | Redacción propia con enlaces y fechas de fuentes oficiales de la USFQ. | Son resúmenes propios, no copias. | Pueden ir con el código, manteniendo las citas. |

## 4. Propuesta de licencia para el código propio

- **Código:** `domain/`, `services/`, `api/`, `persistence/`, `servidor_mcp/`, `public/js`, `public/*.html`, `public/app.css`, `scripts/`, `tests/`, `.claude/skills/` y la documentación técnica.
  - **Propuesta: MIT.** Es simple, compatible con todas las dependencias anteriores (MIT, BSD, Apache-2.0 y LGPL usada como biblioteca) y la usan el SDK MCP y FastAPI.
  - Alternativa: Apache-2.0, si el equipo quiere una concesión explícita de patentes.
- **Fuera de la licencia**, con un `NOTICE` que lo indique:
  - el logo de la USFQ;
  - la mascota, hasta documentar su procedencia;
  - los datos académicos de `public/data/`.
- **Titulares:** los autores reales según el historial de git y los PR:
  - PAA: Le0Padill4 y Soaks2112;
  - entrega de Estructuras de Datos: también josef3883 (Jose Francisco Diaz).

  La entrega histórica de Estructuras de Datos no se relicencia retroactivamente sin el acuerdo de sus autores.
- **Aprobación necesaria:** el propietario del repositorio y los autores. Hasta entonces el repositorio queda **sin licencia**, lo que significa todos los derechos reservados por defecto, y este documento es solo una propuesta.
