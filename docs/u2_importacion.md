# U2: importación y repositorio del catálogo

## Mallas multicarrera (bloque 2, 2026-12-13)

`public/data/mallas.json` contiene ahora las mallas públicas de **66 carreras** de grado (1CMP y 1MAC
verificadas a mano en v1.0; las demás extraídas de la malla digital oficial con `scripts/mallas/`).
El inventario, la procedencia y la cobertura están en [mallas_importacion.md](mallas_importacion.md).
Los conteos por carrera que exige `--expected-courses` se generan junto con el catálogo en
`data/mallas/conteos.json` y se pasan como `@archivo`.

**Republicar solo las mallas, sin tocar la oferta** (no se vuelve a extraer ni a importar NRC, docentes,
aulas, horarios ni cupos: se reutiliza la oferta del snapshot publicado):

```sh
python -m persistence.import_cli --catalog-mode authorized \
  --mallas public/data/mallas.json --reutilizar-oferta-publicada 202620 \
  --expected-courses @data/mallas/conteos.json
```

- Crea un snapshot nuevo con la **misma** oferta (mismo `offer_digest`, migración `0006`) y retira el
  anterior en la misma transacción. Si la oferta publicada cambió entre la lectura y la escritura, falla
  con `CATALOGO_CAMBIO` y no publica nada. Repetir el comando con la misma malla es idempotente.
- Los horarios guardados del snapshot anterior **no** pasan a «históricos»: su oferta sigue publicada.
- Rechaza (`CARRERA_EN_USO`) cualquier catálogo que quite una carrera elegida por algún usuario
  (antes se exigían 1CMP y 1MAC fijas). Con el rol `usfq_importador`, eso requiere
  `GRANT SELECT (career_code) ON user_profile`, incluido en `persistence/sql/rol_importador.sql`.
- Requiere la migración `0006_oferta_equivalente` aplicada antes (I2, ver `docs/despliegue.md`).

Para importar oferta y mallas juntas (base vacía o período nuevo), `--expected-offerings` sigue siendo
obligatorio: `--oferta <archivo> --expected-offerings <N> --expected-courses @data/mallas/conteos.json`.

## Ejecución funcional autorizada

Configura en un archivo privado las variables de conexión y HTTPS y añade las del catálogo. Usa el mismo proyecto y volumen existentes cuando actualices una instalación privada. El directorio debe ser legible para el importador del contenedor.

```dotenv
USFQ_CATALOG_MODE=authorized
USFQ_ACADEMIC_TERM=202620
USFQ_CATALOG_DIR=/ruta/privada/catalogo
USFQ_EXPECTED_OFFERINGS=1181
USFQ_EXPECTED_COURSES='{"1CMP":54,"1MAC":53}'  # mallas v1.0; con las 66 carreras: contenido de data/mallas/conteos.json
```

```sh
docker compose --env-file /ruta/privada/runtime.env -f compose.u4.yml up -d --build --wait
```

También puedes importar los mismos archivos en una base privada migrada, con la conexión en `USFQ_DATABASE_URL`:

```sh
python -m persistence.import_cli --catalog-mode authorized \
  --mallas /ruta/privada/catalogo/mallas.json --oferta /ruta/privada/catalogo/oferta.json \
  --expected-offerings 1181 --expected-courses @data/mallas/conteos.json
python -m scripts.oferta.verificar_publicacion /ruta/privada/catalogo https://host-privado
```

Los conteos corresponden a la versión recuperada. La importación transaccional registra la procedencia, usa bloqueo por período, reutiliza el identificador si el contenido es idéntico y conserva la versión anterior como retirada. Al fallar, la transacción se revierte y la versión publicada permanece. Una carga de pruebas se rechaza si intentara sustituir un snapshot autorizado publicado. Los archivos de CI solo se cargan con `USFQ_CATALOG_MODE=synthetic`.

Las secciones siguientes documentan el trabajo histórico de U2 con fixtures.



La migración `0002_catalog_structure` agrega versión de malla, carreras y
materias con expresión de requisito original y grupos AND de alternativas OR; amplía oferta con cupos,
componentes y estados `known/unknown` para reuniones y restricciones; crea
códigos de vinculación y restricciones por oferta y un registro de importación
exitosa. La relación entre componentes se mantiene como códigos observados;
la compatibilidad de #40/#42 es una hipótesis empírica, no norma oficial.

La importación valida estructura, etiquetas de docentes sintéticos, NRC
únicos, horas, cruces internos y cantidades esperadas proporcionadas por el
operador. Un conteo es una comparación con una referencia revisada: no prueba
por sí solo que la fuente sea completa. No usa una cifra fija en el código.
La versión se crea y publica en una transacción con bloqueo asesor por período;
el contenido idéntico conserva su identidad. Un error de validación o escritura
no debe retirar la versión publicada. Se conservan documentos JSON para el
adaptador y procedencia; el importador usa consultas parametrizadas.

**Privacidad:** únicamente se aceptan etiquetas de docente `Docente Sintético
NNN` y el campo concatenado debe coincidir. La revisión de #43 sustituyó los
nombres en el árbol, pero validar esas etiquetas no demuestra que otros campos
libres, metadatos o JSON no contengan datos personales. Antes de importar un
archivo distinto se requiere una revisión de privacidad de todos sus campos;
no usar este importador para datos reales. No imprime filas ni valores de error,
y la CLI oculta parámetros de consultas. No se verificó de forma independiente
la lista de nombres reales que Soaks usó para su revisión. Los logs externos
del servidor de base de datos también requieren configuración privada.

Ejemplo solo en una base **descartable vacía** ya migrada:

```sh
python -m persistence.import_cli \
  --mallas integration_tests/fixtures/mallas.json \
  --oferta integration_tests/fixtures/oferta.json \
  --expected-offerings 2 --expected-courses '{"1CMP":2}'
```

Requiere `USFQ_DATABASE_URL=postgresql+psycopg://...` y `alembic upgrade head`.
No pegar credenciales en comandos compartidos, Git, capturas ni logs. El Compose
`compose.u2.yml` define un PostgreSQL propio sin puertos publicados; se probó en el homelab en un proyecto descartable y aislado; el dato de
prueba sobrevivió al reinicio y se retiraron sus propios recursos. Para importar dentro de esa red falta
preparar y probar un contenedor de aplicación/importador.

`CatalogRepository.service_catalog` reconstruye los tipos existentes con los
constructores de Soaks, sin reemplazar el motor por SQL. Para funcionar necesita
el árbol sanitizado y revisado que contiene `services/`; esa rama no está
integrada a #47. En una copia local de #43 se comprobaron siete consultas
comparando JSON y PostgreSQL tras reiniciar PostgreSQL. Esto no demuestra todas
las operaciones, generación, ni integración en CI.

## Evidencia local — 1 diciembre 2026

Las fuentes de mallas y oferta coincidieron con los blobs del head #43
`e201d4864adf4e44197b7c04d32d488dd6ed78e8`; el archivo sintético contenía
631 ofertas y las mallas 54 y 53 entradas respectivamente. PostgreSQL 16 local
se ejecutó de forma temporal, por socket, con base aislada. Migraciones desde
cero, cuatro pruebas de integración, downgrade y nuevo upgrade pasaron; dos
importaciones devolvieron el mismo snapshot y persistieron 631 ofertas tras
reiniciar el servidor. Se compararon carreras, ambas mallas, prerrequisitos,
oferta, profesores y elegibilidad, en siete llamadas. La prueba de rollback
inyecta un error durante inserción; las pruebas de concurrencia usan dos hilos
tanto con el mismo contenido como con contenido diferente.

Dos errores reales durante el trabajo: un cambio a la validación causó una
sangría inválida detectada por la suite; se corrigió y repitió la suite. Una
consulta con parámetro opcional nulo provocó `AmbiguousParameter` en psycopg;
se añadió el tipo SQL explícito y se repitió la prueba PostgreSQL.

## Limitaciones que impiden cerrar U2

- Hay tablas para equivalencias y relaciones entre NRC con procedencia, pero
  el importador no las puebla: la fuente no verifica esas equivalencias ni
  confirma oficialmente las relaciones. Los grupos AND/OR reutilizan el
  analizador de #43, cuya copia sanitizada mantiene sus bytes originales.
- No se han validado todas las restricciones y relaciones cruzadas, ni una
  muestra de horario vinculada con Registro. Reuniones/restricciones vacías se
  conservan como desconocidas.
- La comprobación de privacidad no garantiza detectar datos personales en texto
  libre. La migración 0003 registra categorías de validación o almacenamiento sin datos
  recibidos. Fallos anteriores a la invocación del importador y una caída de
  PostgreSQL que impida registrar el evento aún no quedan en ese historial.
- Las pruebas de equivalencia del servicio no forman parte de CI porque #43 no
  está integrado a la base. Las pruebas CI con PostgreSQL se han configurado,
  pero su resultado remoto debe comprobarse sobre el nuevo head.
- U3 (usuarios, perfiles y sesiones) se deja pendiente hasta cerrar U2. No se
  han publicado puertos ni desplegado infraestructura permanente.

Para integrar #38–#45, construir un árbol sanitizado independiente basado en
`post-entrega`, comparar el diff y el historial resultante con los autores y
revisar archivos, capturas y datos antes de solicitar su integración humana.
No incorporar los commits con docentes reales; la estrategia no borra las
referencias, vistas previas ni copias existentes y no reemplaza la remediación
acordada con el equipo y GitHub.

El asistente de #44 propone `GET /api/v1/assistant/faq` y
`POST /api/v1/assistant/messages`; las consultas personalizadas deben derivar
su contexto de la sesión y requieren CSRF. El MCP futuro debe aplicar autorización
específica al progreso; no se ha implementado ninguno de esos endpoints aquí.

`services/requisitos.py` procede del árbol sintético de Soaks. En esta rama
se conserva la versión posterior de #45: difiere del blob de #43 únicamente
en una anotación de tipo. No se incorporaron los commits de esa pila. La
autoría y la integración definitiva deben revisarse con su autor.

La primera prueba Compose no verificó reinicio: `docker compose exec` consumió
la entrada estándar del script SSH. Se corrigió cerrando stdin con `/dev/null`;
la repetición comprobó el valor sintético 42 tras reiniciar, y eliminó únicamente
los recursos del proyecto temporal. No se usó la base PostgreSQL existente.
