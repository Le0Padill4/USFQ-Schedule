# Componentes vinculados («Agrupado con»)

## Qué publica el catálogo

El catálogo de cursos (`catalogodecursos.usfq.edu.ec`, la página que el equipo llama Workplace) devuelve en cada NRC el campo `liga`. Por ejemplo:

```
"liga": "| VJ | | VK | "
```

La interfaz del catálogo lo muestra debajo del paralelo como *«Curso de: Ejercicios (Agrupado con | VJ | | VK | )»*. El texto aparece en el componente `Home` del propio sitio. El catálogo no usa la etiqueta «Ligados a» ni tiene otro campo de vinculación. La tabla principal, el detalle del curso y la respuesta de `POST /Cursos?periodo=` traen el mismo valor. No se inventaron endpoints: la consulta es la misma que hace la página al buscar.

## Lo que se comprobó (oferta 202620, consulta del 2026-12-01 19:11 UTC)

Datos: todas las secciones de las 19 áreas consultadas, 1164 NRC de 284 materias.

- **Formato.** Cuando hay vinculación, el texto trae exactamente **dos códigos** de dos caracteres. Sin vinculación, el texto es `|  | `.
- **Materias con varios componentes:** 52. Ninguna tiene un componente sin códigos. Se reparten así:

  | Combinación | Materias |
  |---|---|
  | Teoría + Laboratorio | 30 |
  | Teoría + Ejercicios | 13 |
  | Teoría + Ejercicios + Laboratorio | 9 |
  | Servicios + Práctica | 1 (GST 2001) |

- **Los demás tipos.** Formación Integral, Artes y Humanidades, Segunda Lengua, Práctica Deportiva y Prácticas Profesionales nunca traen códigos y siempre son la materia completa.
- **Regla comprobada:** dos NRC de componentes distintos de la misma materia van juntos si **comparten al menos un código**. En las 360 secciones de esas 52 materias, cada sección tiene al menos una pareja de cada otro componente bajo esta regla.

Casos reales que la regla explica:

| Materia | Teoría | Otros componentes | Lectura |
|---|---|---|---|
| MAT 1201 | 4348 `VJ\|VK`, 4349 `VL\|VM`… | Ejercicios 4355 `VJ\|VK`, 4356 `VL\|VM`… | Cada teoría va con un único ejercicio. |
| CMP 1101 | 4090–4096 `OJ\|OK` | Ejercicios 4097–4101 `OJ\|OK` | Cualquier teoría con cualquier ejercicio. |
| IEE 2001 | 3722 `RG\|RH`, 3751 `RE\|RF` | Labs `RE\|RF` o `RG\|RH` | Dos grupos separados. |
| FIS 2701 | 5 teorías `PG\|PH`, `PG\|PK`… | Labs `PG\|PI`, ejercicios `PH\|PI`, `PI\|PK`… | Cualquier lab; un único ejercicio por teoría. |
| FIS 2202 | `PD\|PE` | Lab `PD\|PF`, ejercicio `PE\|PF` | Cada par de componentes comparte su propio código. |

Con tres componentes, la regla se exige **entre cada par**. En FIS 2701, la teoría `PG|PH` con el lab `PG|PI` y el ejercicio `PI|PK` no es válida, porque la teoría y el ejercicio no comparten código.

## Lo que no se pudo verificar

- **Significado oficial.** El catálogo no documenta los códigos. Banner suele usar un «identificador de enlace» propio y un «conector» que apunta al componente requerido, pero aquí los dos códigos vienen ordenados por su secuencia (`PV|P2`, `O9|PA`), no como (propio, conector). Por eso la regla se aplica de forma simétrica. Conviene confirmarla con Registro.
- **Componentes opcionales.** No apareció ninguno: si una materia publica un componente, todas sus combinaciones lo incluyen.
- **Vinculaciones entre materias distintas:** ninguno de los códigos se repite fuera de su materia en 202620 (comprobado sobre los 1164 NRC el 2026-12-01).
- **Vinculación desconocida.** Si en otro período una materia con varios componentes publica alguno sin códigos, la vinculación es **desconocida**. Esa materia no se combina automáticamente y el estudiante ve el aviso.

## Búsqueda de contraejemplos (2026-12-01, 1164 NRC)

**Materias con dos componentes:** se revisaron 941 pares de NRC de componentes distintos.
- 251 pares comparten **los dos** códigos.
- Ningún par comparte uno solo.
- El resto no comparte ninguno.

Aquí la regla «comparten al menos un código» y la alternativa más estricta «tienen exactamente el mismo par» dan el mismo resultado: no hay contraejemplo que las distinga.

**Materias con tres componentes:** de 565 pares, 473 comparten **exactamente un** código. La regla estricta dejaría estas materias sin ninguna combinación posible, así que se descarta. La regla «al menos uno, entre cada par» es la más simple que explica todos los datos.

**Otros hallazgos:**
- Dentro de un mismo componente, varias secciones comparten un código; por ejemplo, las cinco teorías de FIS 2701 comparten `PG`. No es un problema, porque la regla solo se aplica entre componentes distintos.
- Ningún NRC trae más de dos códigos.
- Ningún código conecta materias distintas.

**Sigue sin poderse distinguir** si los códigos son (identificador propio, conector requerido), como en Banner. La regla simétrica da los mismos resultados en todos los datos observados, pero podría diferir en un período futuro con otra estructura.

Las pruebas de `tests/test_i1_reglas_y_vinculos.py` cubren:
- dos y tres componentes;
- componentes incompatibles y sin cupo;
- cruces con la selección;
- vinculación desconocida;
- cambio manual de ejercicio (alternativas);
- validación de pares no vinculados.

Quitar una teoría en la web quita también sus componentes (prueba e2e).

## Dónde se aplica

| Lugar | Qué hace |
|---|---|
| `services/vinculos.py` | `compatibles`, `combinaciones`, `motivo_incompatible`. |
| `ServicioAcademico.componentes()` | Elige el ejercicio o laboratorio vinculado a una teoría con cupo, sin cruces ni restricciones. Devuelve alternativas, combinaciones rechazadas e incompatibles con su motivo. |
| `ServicioAcademico.generar_horarios()` | Cada opción que ve el motor es una combinación vinculada. Los créditos se cuentan una vez por materia. |
| `ServicioAcademico.validar_horario()` | Informa `no_vinculados` cuando dos componentes elegidos no comparten código. |

## Error corregido

Antes de este cambio el servicio (PR #38) y la web combinaban **cualquier** teoría con **cualquier** ejercicio sin cruce. Con la oferta real eso producía horarios inválidos. Por ejemplo, la teoría 4348 de MAT 1201 con los ejercicios 4356, que Registro no aceptaría. Además inflaba la búsqueda:

- 6 opcionales pasaron de ~20 s a 0,8 s;
- 8 opcionales pasaron de cortar por límite a terminar en 5 s con resultado parcial.
