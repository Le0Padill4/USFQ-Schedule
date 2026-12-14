# Publicación de las 66 mallas en producción

**Estado:** **publicado.** Leonardo (I2) ejecutó el procedimiento en Supabase el 14 de diciembre de 2026. I1 no tiene credenciales de Supabase ni de Vercel y no escribió nada en producción; lo verificó desde fuera, solo con lecturas (sección 0).

## 0. Verificación después de publicar (14 de diciembre de 2026, 22:12 UTC)

Medido por I1 con la API pública y el sitio, sin credenciales:

| Comprobación | Antes | Después |
|---|---|---|
| `/ready` | 200, snapshot 2, `202620`, `authorized` | 200, **snapshot 3**, `202620`, `authorized` |
| `/api/v1/careers` | 2 carreras | **66** carreras: las mismas de `public/data/mallas.json`, 3518 materias, 2 verificadas a mano y 64 extraídas |
| `/api/v1/careers/{código}/curriculum` | — | 66 de 66 responden 200 con el número de materias del repositorio |
| Huella de la oferta (`catalogo_publico huella`) | 1181 NRC, 352 docentes, 1182 bloques, `747d760a…d7ea` | **idéntica, campo por campo** |
| Gastón como visitante en el sitio | 2 carreras | «¿Qué carreras hay?» → 66 mallas por colegio; responde con la malla de 1PSC y 1ODT y dice que fueron extraídas automáticamente |

No hubo redespliegue en Vercel: la API tomó el snapshot 3 sola.

**Prueba con una cuenta sintética en el sitio de producción** (`prueba.mallas66.i1`; la contraseña la escribió Leonardo):

| Paso | Resultado |
|---|---|
| Onboarding | La búsqueda «psicologia», sin tilde, muestra 3 de 66: 1PSI, 2PSI y 1PSC, con modalidad, materias y «Extraída automáticamente». Al elegir 1PSC se ven la versión de la malla, su procedencia y el enlace a la fuente oficial |
| Progreso | Con el semestre 1 marcado (7 materias, 15 créditos), el panel muestra 7 aprobadas, 26 disponibles y 16 bloqueadas. 7 de las disponibles tienen NRC en 202620 |
| Generador | 10 horarios **óptimos verificados** de 12 créditos con NRC reales de producción. Avisa de 61 restricciones sin verificar |
| Horario guardado | Se guardó, aparece en «Mis horarios» como vigente (no histórico) y se eliminó desde la interfaz |
| Gastón con sesión | «¿Qué materias puedo tomar?» responde con la malla y el progreso de 1PSC: 17 disponibles, de las cuales 7 tienen NRC |

Observaciones:
- **26 frente a 17 disponibles.** El panel cuenta como disponibles 9 marcadores de electivas (ARTE, ELECTIVA 1…), y Gastón solo cuenta materias con código. No es un error de datos, pero las dos cifras pueden confundir.
- **Gastón cortaba la lista de materias sin secciones en 8 sin decir que había más.** Corregido en el PR #72: ahora añade «y N más» (`test_gaston_avisa_cuantas_materias_sin_secciones_no_lista`).
- **No se puede borrar una cuenta desde la aplicación.** Se eliminó el horario y se cerró la sesión. Para borrar la cuenta, Leonardo debe ejecutar como dueño la orden de abajo; las tablas del usuario se borran en cascada.

```sql
DELETE FROM app_user WHERE username = 'prueba.mallas66.i1' RETURNING id;  -- debe devolver una fila
```

**No verificado por I1:**
- Las secciones 1 a 6 de `verificar_catalogo.sql` antes y después: solo las tiene Leonardo. En particular, los conteos de usuarios y que los horarios guardados previos sigan vigentes.
- La repetición del comando para comprobar la idempotencia.
- El nuevo texto para materias sin secciones: llega a producción cuando se fusione el PR #72. Hoy producción todavía muestra «Sin NRC en este período».

La republicación ya está implementada (PR #66): reutiliza la oferta publicada, no vuelve a extraer NRC, docentes,
aulas, horarios ni cupos, y no toca datos de usuarios. Este documento es el procedimiento exacto para ejecutarla de
forma segura.

## 1. Estado actual de producción (verificado desde fuera)

Medido el 14 de diciembre de 2026 por la API pública del propio despliegue, solo con lecturas
(`python -m scripts.produccion.catalogo_publico huella --url https://usfq-schedule.vercel.app`):

| Dato | Valor | Referencia histórica |
|---|---|---|
| Período activo | `202620` | 202620 |
| Snapshot publicado | `2` (`/ready`) | — |
| Modo del catálogo | `authorized` | authorized |
| Carreras publicadas | **2** (1CMP, 1MAC) | objetivo: 66 |
| NRC | **1181** (todos distintos) | 1.181 |
| Docentes | **352** | 352 |
| Bloques horarios publicados | **1182** | 1.182 |
| NRC con horario semanal | 1150 | 1.150 (`fuentes_academicas.md`) |
| Reuniones por día (bloques expandidos) | 2369 | — |
| Códigos de materia en la API | 280 | 285 «códigos de catálogo» en la fuente |
| Vínculos entre componentes | 734 | — |
| NRC con restricciones | 1160 | — |
| Huella SHA-256 de la oferta pública | `747d760a2702d38980658540da29fc7661a7cd1e0f737507f80c9678a386d7ea` | — |

Diferencias investigadas:
- **1182 frente a 2369:** son 1182 bloques publicados; la API los expande por día. No es una discrepancia.
- **280 frente a 285:** son 280 códigos normalizados en la API frente a 285 códigos de catálogo en la fuente. Lo más probable es que la diferencia venga de `codigo_catalogo` frente al código normalizado, pero no se pudo verificar sin acceso a la base. No afecta a la republicación, que copia la oferta tal cual.

**Desde fuera no se puede ver:** la revisión de Alembic, la huella `offer_digest`, los roles en uso ni los conteos de usuarios. Los mide el paso 2 con `scripts/produccion/verificar_catalogo.sql`.

## 2. Qué se probó antes de pedir la operación

| Prueba | Dónde | Resultado |
|---|---|---|
| Republicación con **el mismo comando** y el rol `usfq_importador`, con RLS activo: oferta idéntica (NRC, docentes, horarios, cupos, restricciones, vínculos y `offer_digest`), usuarios idénticos, horario guardado vigente, snapshot anterior `retired`, idempotencia y rechazo de un conteo de NRC distinto | `integration_tests/test_mallas_multicarrera.py::RepublicacionComoImportadorTest` | Corre en CI (`u2-postgres`): no hay PostgreSQL en el entorno de I1 |
| `verificar_catalogo.sql` antes y después: secciones de oferta y usuarios iguales, carreras 2 → 3 | La misma prueba | Corre en CI |
| Idempotencia, `CATALOGO_CAMBIO` y cambio de carrera sin perder historial | `test_mallas_multicarrera.py` (PR #66) | En verde en CI |
| Materias sin secciones: el generador y Gastón lo dicen sin fabricar NRC | `tests/test_produccion_mallas.py` | OK en local |
| Generador y Gastón en 12 carreras de colegios distintos, con la oferta del repositorio (631 NRC) | Sección 8 | OK en local |
| Las 66 mallas pasan la validación del importador | `test_mallas_y_oferta_del_repositorio_son_importables` | En verde |

## 3. Procedimiento para Leonardo

Todo en PowerShell, desde la raíz del repositorio en `main` actualizado y con el entorno virtual activo
(`pip install -r requirements.txt`). Las claves van en variables de entorno de esa ventana, **nunca** en archivos
del repositorio. Los respaldos y salidas van **fuera** del repositorio, por ejemplo en `$HOME\usfq-respaldos`.

```powershell
git switch main; git pull
New-Item -ItemType Directory -Force $HOME\usfq-respaldos
$env:ADMIN_URL = '<URL del dueño: postgresql://postgres.<ref>:<clave>@<pooler>:5432/postgres>'
```

Use el **pooler en modo sesión (puerto 5432)** o la conexión directa. El modo transacción (6543) no admite las sentencias preparadas que usa el importador.

### Paso 1. Confirmar que es la base de producción

El `<ref>` de `ADMIN_URL` debe ser el mismo que el de `USFQ_DATABASE_URL` en Vercel → Settings → Environment Variables → Production. Así se evita repetir lo que pasó con la migración 0006, que se aplicó primero en otra base.

### Paso 2. Verificación inicial (solo lectura)

```powershell
psql $env:ADMIN_URL -X -v ON_ERROR_STOP=1 -f scripts/produccion/verificar_catalogo.sql > $HOME\usfq-respaldos\antes.txt
python -m scripts.produccion.catalogo_publico huella --url https://usfq-schedule.vercel.app > $HOME\usfq-respaldos\huella_antes.json
```

Antes de seguir, comprueba en `antes.txt`:

| Sección | Esperado | Si no |
|---|---|---|
| 1 `alembic` | `0006_oferta_equivalente` | Ver «Migraciones» abajo |
| 1 `columna_0006`, `indice_0006` | `t`, `t` | Ver «Migraciones» |
| 1 `tablas_sin_rls` | `0` (0005 aplicada) | Aplicar 0005 (ver abajo) |
| 3 `nrc`, `docentes` | `1181`, `352` | **No publicar.** Investigar la diferencia; nunca sobrescribir datos nuevos con anteriores |
| 2 | Un solo snapshot `published` de `202620`/`authorized` (hoy el 2) | No publicar |
| 5 `career_code` | Solo carreras que estén entre las 66 (hoy 1CMP y 1MAC) | El importador lo rechazaría (`CARRERA_EN_USO`) |

**Migraciones.** Si `alembic` dice `0004_users` pero `columna_0006` es `t` (la columna se añadió a mano), **no** ejecutes `alembic upgrade head`: fallaría al intentar crear otra vez la columna, aunque sin aplicar nada. En su lugar:

```powershell
$env:USFQ_DATABASE_URL = $env:ADMIN_URL -replace '^postgresql://', 'postgresql+psycopg://'
alembic upgrade 0005_rls_supabase
```

Después, si `indice_0006` es `t`, ejecuta `alembic stamp 0006_oferta_equivalente`. Si es `f`, crea primero el índice:

```sql
CREATE INDEX catalog_snapshot_offer_digest ON catalog_snapshot(term_id, source, offer_digest);
```

Con `alembic` en `0005_rls_supabase` y sin la columna, basta `alembic upgrade head`. En cualquier caso, repite el paso 2 al terminar.

### Paso 3. Respaldo y prueba de restauración

```powershell
$fecha = Get-Date -Format 'yyyyMMdd-HHmm'
pg_dump $env:ADMIN_URL -Fc --no-owner --no-privileges -f "$HOME\usfq-respaldos\usfq-$fecha.dump"
pg_restore --list "$HOME\usfq-respaldos\usfq-$fecha.dump" | Measure-Object -Line
```

- **Versión de `pg_dump`:** debe ser igual o mayor que la del servidor (Supabase → Settings → Infrastructure).
- **Prueba de restauración:** restaura en una base desechable, nunca en producción. Puede ser una rama de Supabase o un PostgreSQL local con Docker, solo para esta prueba:
  ```powershell
  docker run -d --name usfq-restauracion -e POSTGRES_PASSWORD=solo-local -p 55432:5432 postgres:17
  pg_restore -d "postgresql://postgres:solo-local@localhost:55432/postgres" --no-owner "$HOME\usfq-respaldos\usfq-$fecha.dump"
  psql "postgresql://postgres:solo-local@localhost:55432/postgres" -X -f scripts/produccion/verificar_catalogo.sql
  ```
  Las secciones 3 y 5 deben coincidir con `antes.txt`. Después: `docker rm -f usfq-restauracion`.
- **Protección:** el `.dump` contiene datos de usuarios. Guárdalo cifrado o en un lugar privado; nunca en Git ni en un chat.
- **Respaldos de Supabase:** el plan también hace respaldos automáticos (Database → Backups). Comprueba que exista uno reciente.

### Paso 4. Rol del importador

```powershell
psql $env:ADMIN_URL -v ON_ERROR_STOP=1 -v clave="$env:USFQ_IMPORTER_DB_PASSWORD" -f persistence/sql/rol_importador.sql
```

El script es idempotente. Da al rol solo lo necesario: el catálogo y la columna `user_profile.career_code`. No puede leer usuarios, ejecutar DDL ni `TRUNCATE`. Comprueba que `verificar_catalogo.sql` muestre `importador_lee_career_code = t` e `importador_lee_usuarios_debe_ser_false = f`.

### Paso 5. Republicar las 66 mallas

```powershell
$env:USFQ_DATABASE_URL = 'postgresql+psycopg://usfq_importador.<ref>:<clave>@<pooler>:5432/postgres'
python -m persistence.import_cli --catalog-mode authorized --mallas public/data/mallas.json --reutilizar-oferta-publicada 202620 --expected-offerings 1181 --expected-courses '@data/mallas/conteos.json'
Remove-Item Env:USFQ_DATABASE_URL
```

En PowerShell, `'@data/mallas/conteos.json'` va entre comillas: `@` al inicio de un argumento es un operador.

Salida esperada:

```
Oferta reutilizada del snapshot 2
Importación publicada: snapshot <N>, ofertas 1181, carreras 66
```

Todo ocurre en **una transacción**, con un bloqueo por período. Si algo falla, no se publica nada y el snapshot 2 sigue activo:

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| `CATALOGO_CAMBIO` | La oferta publicada cambió durante la operación | No forzar. Repetir el paso 2 y ver qué cambió |
| `CONTEO_OFERTAS` | El snapshot publicado no tiene 1181 NRC | No publicar. Investigar con la sección 3 |
| `CONTEO_MALLAS` | `mallas.json` y `conteos.json` no coinciden | Usar los dos archivos de `main` sin editar |
| `CARRERA_EN_USO` | Un usuario eligió una carrera que no está en las 66 | Ver la sección 5 de `antes.txt` |
| `PROCEDENCIA` / `DOCENTE_SINTETICO` | La oferta publicada no tiene la forma de un catálogo autorizado | No forzar. Avisar a I1 |
| `permission denied` | Falta el paso 4 | Ejecutar el paso 4 |
| `prepared statement … already exists` | Se usó el pooler en modo transacción | Usar el puerto 5432 |

### Paso 6. Idempotencia

Repite **el mismo comando** del paso 5. Debe imprimir el **mismo** `snapshot <N>` sin crear otro. La prueba de CI lo comprueba igual.

### Paso 7. Verificación

```powershell
psql $env:ADMIN_URL -X -v ON_ERROR_STOP=1 -f scripts/produccion/verificar_catalogo.sql > $HOME\usfq-respaldos\despues.txt
Compare-Object (Get-Content $HOME\usfq-respaldos\antes.txt) (Get-Content $HOME\usfq-respaldos\despues.txt)
python -m scripts.produccion.catalogo_publico huella --url https://usfq-schedule.vercel.app > $HOME\usfq-respaldos\huella_despues.json
Compare-Object (Get-Content $HOME\usfq-respaldos\huella_antes.json) (Get-Content $HOME\usfq-respaldos\huella_despues.json)
```

Solo deben cambiar:
- la sección 2: aparece el snapshot `<N>` como `published` y el 2 pasa a `retired`;
- la columna `snapshot` de la sección 3;
- la sección 4: `carreras` pasa de 2 a **66** y `entradas_malla` a **3518**;
- la sección 6, solo por el uso normal.

**La huella pública no debe cambiar**, y en la sección 3 deben ser idénticos `offer_digest`, los conteos y las huellas de NRC, horarios y docentes. Los horarios guardados no pasan a históricos porque `offer_digest` es el mismo. Además:
- `https://usfq-schedule.vercel.app/ready` muestra `"snapshot": <N>`;
- `https://usfq-schedule.vercel.app/api/v1/careers` devuelve **66** carreras.

**No hace falta volver a desplegar en Vercel.** La API busca el snapshot publicado en cada petición, y su caché se indexa por el digest del snapshot.

### Paso 8. Prueba funcional con una cuenta sintética

En `https://usfq-schedule.vercel.app/` comprueba:
- registro;
- onboarding buscando «psicología», «1PSC» o un colegio;
- malla y materias aprobadas;
- cambio de carrera;
- generar y guardar un horario;
- Gastón: «¿Qué materias puedo tomar?».

Después borra la cuenta de prueba. Pásale a I1 las capturas y las secciones 3 y 4 de `despues.txt`, sin datos de usuarios.

## 4. Rollback

La republicación no borra nada: el snapshot 2 queda `retired`, con su oferta y su malla. Para volver atrás, como dueño y en una transacción:

```sql
BEGIN;
UPDATE catalog_snapshot SET status = 'retired' WHERE id = <N> AND status = 'published';
UPDATE catalog_snapshot SET status = 'published' WHERE id = 2 AND status = 'retired';
SELECT id, status FROM catalog_snapshot WHERE term_id = '202620' ORDER BY id;  -- un solo published
COMMIT;
```

**Antes de revertir**, mira la sección 5 de `verificar_catalogo.sql`:
- Si algún estudiante ya eligió una carrera nueva, por ejemplo 1PSC, al revertir su carrera dejaría de existir en el catálogo publicado. Su perfil sigue intacto, pero la API respondería error hasta volver a publicar.
- En ese caso es mejor corregir hacia adelante: publicar un snapshot nuevo con el mismo comando y las mallas corregidas.

Los horarios guardados con el snapshot `<N>` siguen siendo vigentes tras revertir, porque comparten `offer_digest`.

Como última opción está el respaldo del paso 3. Restaurarlo **reemplaza** todo lo que haya cambiado después, incluidas cuentas nuevas, así que solo debe usarse si los datos se dañaron.

## 5. Cobertura y carreras pendientes

- **Cobertura con los 1181 NRC de producción:** [`mallas_cobertura_produccion.md`](mallas_cobertura_produccion.md). Lo generó `catalogo_publico cobertura` sin extraer nada de la universidad. Las 66 carreras tienen al menos una materia con NRC:
  - **10** tienen una cobertura de 80 % o más; las primeras son 1CMP y 1MAC (98 %), 1ECO (95 %) y 1ICV (94 %);
  - **18** están entre 50 y 79 %;
  - **38** están por debajo del 50 %; las más bajas son 1MED (16 %) y 1ODT (14 %).

  Con cobertura baja la malla, el progreso y Gastón funcionan igual; lo que se reduce son las materias que el generador puede usar.
- **Mallas no publicadas:** 1ADG, 1PMP, 2EDU y 2PER. La malla digital oficial respondió **HTTP 500** otra vez el 14 de diciembre de 2026 a las 14:04 UTC, con una sola petición por código. No se inventan y no bloquean las otras 66.
- **Requisitos no interpretables:** las 18 entradas, las discrepancias de créditos y los demás avisos de la fuente están en [`mallas_importacion.md`](mallas_importacion.md). Esas materias se tratan como de requisito desconocido, nunca como «sin requisitos».

## 6. Lo que la aplicación ya hace con 66 carreras

- **Onboarding y perfil:** búsqueda por nombre (sin tildes), código o colegio. Las carreras homónimas se distinguen por código, colegio y modalidad. La ficha de la malla indica si fue extraída automáticamente o verificada a mano. Hay una versión publicada por carrera y no se inventan otras.
- **Cambio de carrera:** conserva el historial. Las materias que no están en la nueva malla quedan como historial y vuelven si regresas; no se inventan equivalencias.
- **Materias sin oferta:** cuando una materia no tiene NRC en el catálogo cargado, la malla, «Clases y NRC», el generador y Gastón muestran «Esta materia no tiene secciones disponibles en el catálogo académico cargado». No se afirma que la universidad no la ofrezca, y el generador no fabrica NRC ni relaja restricciones.
- **Distinciones de estado:** la aplicación separa malla disponible, materia habilitada, materia con NRC y horario generable.

## 7. Generador y Gastón en varias carreras (oferta del repositorio)

Medido con `ServicioAcademico()` y la oferta del repositorio (631 NRC): sin materias aprobadas, el motor elige las materias. **Con los 1181 NRC de producción la cobertura es mayor**: ver la sección 5.

| Código | Carrera | Habilitadas | Con NRC | Horarios | Créditos del primero | Estado |
|---|---|---|---|---|---|---|
| 1CMP | Ingeniería en Ciencias de la Computación | 17 | 16 | 10 | 12 | óptimo |
| 1MAC | Matemáticas Aplicadas y Computación | 17 | 16 | 10 | 12 | óptimo |
| 1IIN | Ingeniería Industrial | 21 | 14 | 10 | 12 | óptimo |
| 1ICV | Ingeniería Civil | 17 | 13 | 10 | 12 | óptimo |
| 1ADM | Administración de Empresas | 17 | 10 | 10 | 12 | óptimo |
| 1FIN | Finanzas | 16 | 10 | 10 | 12 | parcial (presupuesto de tiempo) |
| 1PSC | Psicología Clínica | 19 | 8 | 10 | 12 | óptimo |
| 1MED | Medicina | 21 | 8 | 10 | 12 | óptimo |
| 1JUR | Derecho | 17 | 10 | 10 | 12 | óptimo |
| 1ARQ | Arquitectura | 15 | 10 | 10 | 12 | óptimo |
| 1GST | Gastronomía | 19 | 10 | 10 | 12 | óptimo |
| 1ODT | Odontología | 21 | 10 | 10 | 12 | óptimo |

En las 12, Gastón responde «¿Qué materias puedo tomar?» con la malla de la carrera del contexto.
