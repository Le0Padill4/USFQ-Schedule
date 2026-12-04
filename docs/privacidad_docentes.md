# Privacidad de los docentes

## Decisión definitiva (2026-12-02)

El catálogo funcional se carga con `--catalog-mode authorized` en un entorno de acceso autorizado. El nombre docente viaja por FastAPI, Gastón y MCP porque es un campo académico de la sección. Las capturas con nombres o registros completos se conservan de forma privada. Mantener los archivos fuera de Git también exige cuidar dónde se publica la API. La instancia pública de Vercel tenía un catálogo de CI en la comprobación de esta restauración. El catálogo recuperado se verificó localmente.



**Solicitud.** El profesor del curso pidió que los nombres reales de los docentes aparezcan asociados a sus clases en la aplicación. La solicitud se recibió a través del equipo (I1). No hay un documento escrito del profesor en el repositorio; si existe uno, debe enlazarse aquí.

**Fuente de los nombres.** Son los que publica el catálogo de cursos de la USFQ (`catalogodecursos.usfq.edu.ec`) para el período, junto a cada NRC. No se agrega ningún otro dato del docente: ni correo, ni ID Banner, ni foto, ni valoraciones.

**Qué cambia:**

| Dónde | Docentes |
|---|---|
| Catálogo funcional autorizado de la aplicación (PostgreSQL del entorno privado) | **Nombres reales**, tal como los publica el catálogo. Se importan con `python -m persistence.import_cli … --catalog-mode authorized` y se validan con el skill en modo `--catalogo-autorizado`. |
| Búsqueda, filtro y preferencias por docente; Gastón | Funcionan igual con nombres reales o con seudónimos: usan la etiqueta del catálogo cargado. |
| `public/data/oferta.json`, pruebas, fixtures y capturas del repositorio público | Siguen con seudónimos («Docente Sintético NNN»). |
| Estudiantes, cuentas de prueba y fixtures | Siempre sintéticos. |

**Acceso frente a redistribución.** Que el catálogo sea consultable y que el profesor pida ver los nombres en la aplicación no equivale a una autorización para redistribuir el catálogo completo en un repositorio público. Por eso el archivo con nombres reales vive fuera de git (`data/privado/`, ignorado) y se carga en la base de la aplicación. Publicarlo en el repositorio es una decisión del propietario del repositorio, no de este cambio.

**Cómo se carga** (el archivo nunca entra a git):

```bash
python scripts/oferta/normalizar_oferta.py exportacion.json --docentes reales --salida data/privado/oferta_202620.json
python .claude/skills/usfq-catalog-validator/scripts/validar_catalogo.py data/privado/oferta_202620.json \
    --malla public/data/mallas.json --catalogo-autorizado
USFQ_DATABASE_URL=postgresql+psycopg://… python -m persistence.import_cli --mallas public/data/mallas.json \
    --oferta data/privado/oferta_202620.json --expected-offerings N --expected-courses '{"1CMP":…}' --catalog-mode authorized
```

El modo sintético de la CLI, sin la bandera histórica `--docentes-autorizados`, exige las etiquetas seudónimas (`DATO_PERSONAL`). La prueba `integration_tests/test_u2_import.py::test_authorized_teacher_names_only_with_explicit_flag` lo verifica con nombres inventados.

**Lo que no se hace:**
- No se reescribe el historial de Git ni se eliminan referencias remotas.
- No se exigen seudónimos en el catálogo funcional: la anonimización no bloquea la entrega.
- El importador sigue rechazando correos, números de 10 dígitos, credenciales y cualquier etiqueta que no tenga forma de nombre, incluso en modo autorizado.

## Política anterior (desde la rama `feat/i1-catalogo-sintetico`; vigente para el repositorio público)

| Dónde | Docentes |
|---|---|
| `public/data/oferta.json` (repositorio, Vercel, demo PAA) | Seudónimos «Docente Sintético NNN». |
| Pruebas y fixtures | Nombres inventados («Prof Alfa, Ana», «Docente sintético 3»…). |
| Capturas de `docs/capturas/` | Generadas con la oferta sintética. |
| Importación privada (`data/privado/`, ignorado por git) | Nombres reales, solo si la universidad o el equipo lo autorizan. Nunca correo, ID Banner ni fotos. |

Los seudónimos conservan la estructura de los datos:
- el mismo docente en varios NRC recibe el mismo seudónimo;
- 3 NRC tienen dos docentes;
- 74 NRC no tienen docente asignado.

Así siguen funcionando la búsqueda, el filtro y las preferencias por profesor. El orden de asignación es aleatorio y la semilla no se guarda, de modo que un seudónimo no revela el nombre ni su posición alfabética.

## Cómo se usa cada versión

```bash
# Repositorio y demo (por defecto)
python scripts/oferta/normalizar_oferta.py exportacion.json --salida public/data/oferta.json
# Importación privada: el script se niega a escribir nombres reales dentro del repo salvo en data/privado/
python scripts/oferta/normalizar_oferta.py exportacion.json --docentes reales --salida data/privado/oferta_202620.json
USFQ_OFERTA=data/privado/oferta_202620.json USFQ_DEV=1 python scripts/dev/servidor_dev.py
```

`tests/test_i1_importacion_oferta.py` comprueba tres cosas:
- la oferta del repositorio solo contiene seudónimos;
- el script de normalización no escribe nombres reales dentro del repositorio;
- los seudónimos conservan la estructura.

## Exposición existente

Este documento no reproduce los datos. Entre el 2026-12-01 y este cambio, se subieron nombres reales de docentes de 202620 a ramas del repositorio público `Le0Padill4/USFQ-Schedule`. Ninguna de esas ramas está fusionada.

| Commit | Rama / PR | Archivos con nombres |
|---|---|---|
| `cdc8365` | `feat/docentes-visibles` (#39) | `public/data/oferta.json` |
| `f547a63` | `feat/i1-oferta-vinculos` (#40) | `public/data/oferta.json` |
| `a14e5cb` | `feat/i1-web-cuentas` (#41) | `public/data/oferta.json`, `docs/capturas/06-constructor-vinculos.png`, `07-generador.png`, `08-horario-guardado.png` |
| (heredados) | `feat/i1-cero-creditos` (#42) | Los mismos, por estar apilada sobre #41 |

Además:
- **Ramas sin nombres:** `main` y `post-entrega` no los contienen.
- **Correos e IDs:** no se publicaron en ningún momento; el procedimiento de exportación los descarta antes de guardar nada.
- **Datos de estudiantes:** no se publicaron.

## Remediación propuesta (requiere autorización del equipo; no se ejecutó)

1. **No fusionar los nombres reales en `post-entrega` ni en `main`.**
   - Cerrar #39 sin fusionar.
   - Fusionar el resto de la pila (#38, #40, #41, #42 y el PR de este cambio) con **squash** y en orden. O bien fusionar solo el último PR con squash, después de reapuntarlo.
   - Lo importante es que ningún commit resultante en `post-entrega` contenga la oferta con nombres reales. Hay que comprobarlo antes de cada fusión con `git grep` sobre el resultado.
2. **Borrar las ramas** `feat/docentes-visibles`, `feat/i1-oferta-vinculos`, `feat/i1-web-cuentas` y `feat/i1-cero-creditos` después de fusionar o cerrar.
3. **Referencias de los PR.** GitHub conserva `refs/pull/N/head` de los PR cerrados. Para eliminarlas hay que pedirlo a GitHub Support («remove sensitive data»), indicando el repositorio, los PR #39–#42 y los commits de la tabla.
4. **Copias en cachés.** Las copias en forks o cachés de terceros no se pueden retirar desde el repositorio.
5. **Historial.** No se reescribió: hacerlo exigiría `push --force`, que está prohibido sin autorización.

## Revisión de la rama sanitizada (#48 y el PR de cierre de I1), 2026-12-01

Esta sección no reproduce datos. Las comprobaciones cargan las etiquetas históricas en memoria desde el commit `cdc8365` y solo informan conteos y rutas.

| Comprobación | Resultado |
|---|---|
| 258 archivos de texto versionados contra los 223 docentes del historial (nombre completo y par de apellidos, sin tildes ni mayúsculas) | 0 coincidencias |
| Correos | Solo direcciones institucionales (`usfq.edu.ec`) y de ejemplo (`ejemplo.edu`, `b.c`) en pruebas y fixtures |
| Cédulas de 10 dígitos, IDs Banner `00…` y teléfonos `09…` | 0 coincidencias |
| `public/data/oferta.json` con el validador del skill en modo estricto (**sin** `--privado`, que exige seudónimos) | 0 errores y 0 advertencias: solo seudónimos «Docente Sintético NNN», sin correos, IDs ni cédulas |
| Metadatos PNG | Las 13 capturas nuevas solo tienen `IHDR`, `IDAT` e `IEND`. Los 3 gráficos de `benchmarks/results` (Estructuras de Datos) solo tienen `Software: Matplotlib`. |
| Capturas `docs/capturas/01–13` | Regeneradas con el adaptador y cuentas sintéticas. Al tomar cada una, se comparó el texto visible de la página (`document.body.innerText`) con los 223 docentes: 0 coincidencias. Los seudónimos aparecen en las capturas 06, 07 y 08. |

**Límites:**
- La comparación es de texto, así que no detecta variantes de escritura ni otros datos personales que no sean docentes.
- Las capturas se verificaron por el texto de la página que se fotografió, no por OCR.
- Las referencias y artefactos remotos anteriores (`refs/pull/39–42`, artefactos de CI) **no se tocaron**. Su remediación sigue pendiente de autorización.
