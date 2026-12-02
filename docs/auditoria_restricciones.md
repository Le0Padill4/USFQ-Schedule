# Auditoría de restricciones académicas (1CMP y 1MAC)

Generado por `scripts/auditoria/auditar_restricciones.py` con la malla pública y la oferta 202620 (consultada 2026-12-01T19:11:09.786Z). Duración: 1.8 s.

## Estructura de requisitos

| Carrera | Materias | Con requisito | Con O | Con Y de varios grupos | Condiciones de inglés/posgrado | Requisitos externos | Casillas genéricas | 0 créditos | Cadena más larga |
|---|---|---|---|---|---|---|---|---|---|
| 1CMP | 54 | 29 | 21 | 3 | ESLEXO>=1, ESLEXO>=2, ESLEXO>=3, ESLEXO>=4, ESLEXO>=5, ESLEXO>=6 | CMP 2103, CMP 4002E, CMP 4005E, CMP 4201, CMP 4201E, CMP 5006E, ENG 1001E, ESL 0007, FIS 1201, FIS 2101, FIS 2102, FIS 2202, IEE 3010, IEE 3080, MAC 4002E, MAT 1203, MAT 1301, MAT 2004E, MAT 2010, MAT 3005, MAT 3005E | 8 | 6 | 6 |
| 1MAC | 53 | 29 | 23 | 4 | ESLEXO>=1, ESLEXO>=2, ESLEXO>=3, ESLEXO>=4, ESLEXO>=5, ESLEXO>=6, GREXO>=1 | ADM 3080, CMP 1002, ENG 1001E, ESL 0007, FIS 1201, FIS 2101, IEE 3010, IEE 3080, MAC 4002E, MAT 1202E, MAT 1203, MAT 1301, MAT 1302, MAT 1302E, MAT 1303, MAT 1303E, MAT 2002E, MAT 2003E, MAT 2004, MAT 2004E, MAT 2008, MAT 3005E, MAT 4080 | 7 | 6 | 6 |

## Secuencia de inglés

| Escenario (1CMP) | ESL 0001 | ESL 0002 | ESL 0003 | ESL 0004 | ESL 0005 | ESL 0006 |
|---|---|---|---|---|---|---|
| Sin niveles | habilitada | bloqueada | bloqueada | bloqueada | bloqueada | bloqueada |
| Inglés 1–3 aprobados | aprobada | aprobada | aprobada | habilitada | bloqueada | bloqueada |
| Exonerado hasta nivel 3 | exonerada | exonerada | exonerada | habilitada | bloqueada | bloqueada |
| Inglés 1–4 aprobados | aprobada | aprobada | aprobada | aprobada | habilitada | bloqueada |
| Exonerado hasta nivel 6 | exonerada | exonerada | exonerada | exonerada | exonerada | habilitada |

Inglés 4 requiere `ESL 0003 | ESLEXO>=3`; Inglés 5 requiere `ESL 0004 | ESLEXO>=4`. Con Inglés 3 aprobado, Inglés 4 queda habilitado e Inglés 5 bloqueado.

«Exonerada»: la malla acepta `ESLEXO>=k` en lugar de `ESL 000k`, así que con exoneración hasta k esos niveles no se ofrecen. Para el nivel 6 la malla no tiene esa equivalencia (`ESLEXO>=6` solo aparece en CMP 4004E junto a otras alternativas), por eso ESL 0006 sigue habilitado con exoneración 6: no se infiere lo que la malla no dice.

## Invariantes comprobados

- Estudiantes aleatorios: 300 (semilla 20261201); materias revisadas: 16045; estados bloqueados vistos: 3904.
- Estado de cada materia = evaluación independiente de la expresión de la malla: sin diferencias.
- Intentos de pedir una bloqueada al generador: rechazados 300.
- Validación manual de un NRC de una bloqueada: marcada `no_habilitada` 300 veces.
- Selección de componentes de una bloqueada: rechazada 300 veces.
- Generaciones sugeridas: 30, horarios: 84; ninguno incluye materias no habilitadas.
- Fallos: 0

## Restricciones de registro del catálogo

| Bloque del catálogo | NRC | Cómo se aplica |
|---|---|---|
| `campus_incluidos` | 631 | Se muestra; no se conoce el campus del estudiante (sin verificar). |
| `carreras_incluidos` | 17 | Se aplica: el NRC no se ofrece a otras carreras. |
| `clases_excluidos` | 67 | Se aplica si el estudiante declara su nivel; si no, aviso «sin verificar». |
| `clases_incluidos` | 2 | Igual que el anterior. |
| `colegios_incluidos` | 2 | Se muestra; no se conoce el colegio del estudiante (sin verificar). |

## Reglas que no se verifican (desconocidas)

- Correquisitos: la malla pública no los publica.
- Notas mínimas, requisitos de graduación y cupos reservados: no se modelan.
- Equivalencias oficiales: solo las que declara el estudiante.
- Restricciones de campus y colegio: se muestran, no se aplican.
- Semántica oficial de «Agrupado con»: inferida (ver `docs/vinculos_componentes.md`).
