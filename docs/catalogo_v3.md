# Catálogo y verificación de mallas en v3

## Qué puede comprobar un estudiante

En **Malla → Oferta histórica** se ve qué parte de la carrera tiene secciones en el
período cargado y cuántos NRC suman. Las materias genéricas quedan fuera del
denominador. Una sección registrada puede estar llena, no tener horario o tener
restricciones. Los cupos son históricos. Para contrastar otra carrera, se puede elegir
**Comparar carreras**. Solo se consultan totales agregados del mismo snapshot. La
lectura no construye todos los grafos ni transfiere secciones, personas o lugares.

El detalle identifica las materias sin secciones cargadas, los prerrequisitos dudosos,
las notas mínimas publicadas y los ajustes por ciclos. Las 18 entradas con conectores
ambiguos corresponden a 13 materias distintas. Se mantienen como desconocidas.
En 1ARF aparece DIC 1101 dos veces en la fuente. Se cuenta una sola vez y se advierte
que la suma es 146 frente a 149 créditos publicados. En 1PCA se conservan CCO 4001 y
DIC 2102 con la etiqueta «sin nombre publicado». Las reglas cíclicas en 1MAK, 2ADM
y 2MAK conservan la advertencia del motor sobre la alternativa excluida.

**Año de ingreso → Consultar versión** consulta la correspondencia documentada con la
carrera. La consulta es opcional y no modifica el perfil, la selección de carrera ni el
historial. Cuando la fuente no identifica la cohorte, se informa «sin confirmar».
Las 66 mallas disponibles no especifican una relación verificable por año de ingreso.
La fecha de extracción y el número de semestre no demuestran esa relación.

## API pública

| Ruta de lectura | Resultado |
|---|---|
| `GET /api/v1/careers/coverage?term=202620` | `periodo` y `carreras` con `id`, `titulo`, `materias`, `con_oferta` y `nrc`. Un período inexistente da 404. |
| `GET /api/v1/careers/1ARM/curriculum/cohorts/2025` | `carrera`, `ingreso`, `estado` y `malla`. Un año no válido da 422 y una carrera inexistente da 404. |

El estado `documentada` incluye la versión por carrera, la malla, la fecha de
consulta y el enlace a la fuente. El estado `sin_confirmar` devuelve `malla: null`.
El adaptador de desarrollo admite la versión del catálogo local. Para leer archivos
históricos se necesita PostgreSQL.

## Cómo registrar una cohorte

El importador admite el campo opcional `cohortes` en cada carrera. Las claves son
años de ingreso de cuatro cifras. Cada valor debe contener los tres campos siguientes.

| Campo | Contenido |
|---|---|
| `version` | `actual` cuando aplica la malla que se está importando, o el digest SHA-256 completo de un `curriculum_snapshot` publicado previamente en el mismo período y origen y que incluya la misma carrera. |
| `fuente` | URL HTTPS de la malla digital de esa carrera o de la página oficial de USFQ que documente la correspondencia. No se descarga esta URL. |
| `consultado` | Fecha de consulta del documento, en formato `AAAA-MM-DD`. |

Quien importa debe revisar la evidencia oficial antes de anotar una cohorte. El
validador comprueba estructura, dominio y referencias en PostgreSQL. No certifica
el contenido de un documento externo. El JSON público actual no asigna cohortes.
El ejemplo sintético se encuentra en `integration_tests/test_v3_cohortes.py`.

La huella de una carrera se calcula sobre su contenido curricular, sin metadatos de
consulta o de revisión. Es distinta del digest de todo el snapshot. Por ello dos
versiones descargadas el mismo día pueden diferenciarse y una actualización de otra
carrera no cambia la identidad de la primera. Al reconstruir, una malla con cohortes
y cambios de contenido requiere revisar el vínculo antes de actualizar.

## Verificación reproducible

Desde la raíz del repositorio, Python 3.11 o posterior permite comprobar localmente
el formato, los conteos y los grafos de todas las carreras. Este control y el validador
del repositorio corren en cada PR sin consultar servidores de la universidad.

```sh
python -m scripts.mallas.verificar --local
python .claude/skills/usfq-catalog-validator/scripts/validar_catalogo.py public/data/mallas.json
```

Para una revisión nueva se usa una caché distinta por corrida. La consulta en línea
se limita al [inventario de grado y los servicios de mallas de USFQ](https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/).
No se siguen redirecciones ni se usan cookies. El cliente admite solo tres rutas
e impone una espera mínima de un segundo, en forma secuencial. Registra el estado
de los errores HTTP sin el cuerpo y detiene las solicitudes ante 401, 403 o 429.
La opción predeterminada contrasta las páginas de las carreras y los prerrequisitos
dudosos. `--requisitos todos` amplía el cotejo a los códigos reales sin repetirlos.

```sh
CACHE="data/cache/mallas-$(date -u +%Y%m%d-%H%M%S)"
python -m scripts.mallas.verificar --cache "$CACHE" --requisitos todos --salida "$CACHE/verificacion.json"
python -m scripts.mallas.verificar --sin-red --cache "$CACHE" --requisitos todos --salida "$CACHE/repeticion.json"
cmp "$CACHE/verificacion.json" "$CACHE/repeticion.json"
```

La salida distingue altas y bajas del inventario, cambios en el HTML estable, cambios
de contenido, errores de consulta y códigos que siguen sin malla. Una diferencia
o una verificación incompleta devuelve 1. Los HTTP 500 ya registrados para carreras
sin malla se mantienen visibles como `sigue_pendiente`. Si pasan a publicar una
malla son un alta que requiere revisión. El verificador nunca publica.

## Importación y reversión

1. Revisar el informe y regenerar los archivos en un directorio de trabajo mediante
   `scripts.mallas.extraer_mallas --sin-red` y `scripts.mallas.construir_catalogo`. El constructor
   rechaza la pérdida de carreras existentes y los créditos que no puedan representarse.
   Comparar con la última versión mediante la opción `--comparar` del validador.
2. Antes de publicar, comprobar permisos del rol importador, respaldo y restauración
   de ensayo, recuentos y huellas según [el procedimiento de publicación](publicacion_66_mallas.md).
3. Para actualizar solo las mallas, reutilizar la oferta publicada con el comando
   siguiente. Los períodos nuevos solo se incorporan mediante archivo autorizado.
4. Verificar publicación, huella de la oferta, recuentos de usuarios y progreso. Una
   versión previa se puede volver a publicar mediante el panel administrativo autorizado
   si es compatible con los perfiles. Registrar motivo y comparar las huellas de nuevo.
   No eliminar snapshots ni ejecutar un downgrade de tablas de usuarios.

```sh
python -m persistence.import_cli --catalog-mode authorized --mallas public/data/mallas.json \
    --reutilizar-oferta-publicada 202620 --expected-offerings 1181 \
    --expected-courses @data/mallas/conteos.json
```

La transacción usa un bloqueo por período. Comprueba la versión de la oferta base,
las asociaciones de cohorte y las carreras en uso. La misma entrada reutiliza el
snapshot y no duplica la importación. El registro de una nueva publicación se conserva en
`import_run`. Los rechazos dentro del importador se clasifican en `import_failure`
sin copiar el JSON. La CLI también rechaza claves JSON duplicadas antes de importar.
