# Operación v3

El 26 de diciembre de 2026 se restauró un respaldo cifrado con age en PostgreSQL 17
aislado. Tras normalizar a UTC, las 23 huellas de tablas persistentes coincidieron antes y después de
0007. Se excluyen versión de esquema, sesiones y ventanas de intentos. La revisión anterior era 0006.
El procedimiento en Supabase usa la conexión del propietario con search_path usfq_schedule_private y
la revisión Alembic en línea. En la misma transacción se aplican los permisos para el rol de producción
de [plataforma_privada.sql](../persistence/sql/plataforma_privada.sql). Evitar el script genérico para public.
La API no puede asignar roles ni editar la auditoría. No conceder admin sin verificar la cuenta.
Usar el último despliegue compatible para retroceder y conservar las tablas aditivas. Un downgrade destructivo
solo se ensaya con datos sintéticos. El cron diario exige una variable sensible CRON_SECRET de producción.

## Carga local

Crear una base desechable llamada carga en un clúster aislado con socket Unix propio y sin escucha TCP.
Preparar las migraciones con alembic upgrade head y las dos carreras y siete secciones de
scripts/synthetic_e2e_catalog.py mediante persistence.import_cli. Con PGHOST en el socket y descriptores
suficientes, ejecutar python benchmarks/carga_v3.py. No admite una URL externa. Una ráfaga por nivel,
un GET /api/v1/careers por cliente, caché caliente, una instancia Uvicorn, PostgreSQL 17 y pool local.
La CPU incluye arranque y muestreo. El máximo de conexiones y RSS se muestrea cada 25 ms.
No representa 1.000 sesiones sostenidas, generación de horarios ni capacidad de Supabase o Vercel.

| Clientes | p50/p95/p99 antes (ms) | p50/p95/p99 después (ms) | Errores antes/después | RSS KiB antes/después | CPU s antes/después |
|---|---|---|---|---|---|
|100|61,3 / 83,5 / 84|54,8 / 59,2 / 59,4|0 / 0|106432 / 105360|0,449 / 0,355|
|500|256,2 / 1039,7 / 1047,6|207,8 / 299,6 / 301,9|0 / 0|120400 / 121968|1,068 / 0,740|
|1000|442,1 / 1144,6 / 1167|375,6 / 571,8 / 575,6|0 / 0|133632 / 142000|1,713 / 1,166|

El pico observado fue 15 conexiones en cada caso. La consulta de publicación incluye ahora el digest y evita
un segundo viaje por solicitud. El conjunto de ocho cerrojos evita reconstrucciones concurrentes duplicadas.
Cada lectura vuelve a consultar la publicación y distingue base, id y digest. Una muestra no aísla la
variabilidad del sistema operativo ni permite prometer ese porcentaje de mejora en producción.

La auditoría completa del PR 81 detectó CVE-2026-137940 en Pillow 13.0.0 por Matplotlib.
Los gráficos de los tres benchmarks conservan PNG, ejes logarítmicos, marcadores y bandas mediante
SVG escapado generado en memoria y resvg-py 0.6.0 (MIT, solo desarrollo). La prueba valida la firma
y el tamaño del PNG, incluso si falta el renderizador. No hay exclusiones de vulnerabilidades.

## Medición con sesiones distintas

El mismo entorno y tamaños de ráfaga se probaron con `python benchmarks/carga_v3.py --perfiles`.
El script exige el socket Unix, la base local `carga` y snapshots exclusivamente sintéticos.
Genera 1.000 cuentas efímeras con sesiones distintas antes de medir. Cada cliente solicita una vez
`GET /api/v1/me/profile` y se comprueba que llegue el apodo sintético propio. Al salir elimina sus
propias cuentas de prueba. No mide registro, Argon2, altas en paralelo, ni generación.

| Clientes | p50/p95/p99 antes (ms) | p50/p95/p99 después (ms) | Errores antes/después | RSS KiB antes/después | CPU s antes/después |
|---|---|---|---|---|---|
|100|61,3 / 89,7 / 90,6|62,5 / 90,3 / 91,8|0 / 0|106224 / 107872|0,489 / 0,444|
|500|281,3 / 449,7 / 460,5|268,2 / 427,2 / 436,7|0 / 0|122752 / 122912|1,101 / 1,088|
|1000|508,8 / 842,0 / 866,7|503,4 / 835,7 / 862,4|0 / 0|143584 / 141808|1,874 / 1,823|

Quince conexiones de pico en cada muestra. Se sustituyó la transferencia del currículo JSON completo
por la extracción del campo de fecha en SQL. Con el catálogo sintético pequeño la diferencia es
modesta e incluso subió el p95 a 100 clientes. Al repetir la prueba de carreras en la última rama,
los p95 fueron 58,2 / 299,4 / 594,2 ms sin errores. Los límites del pool local y del equipo de prueba
no se trasladan a la infraestructura alojada. La API en Vercel utiliza NullPool por instancia y el
pooler de Supabase. El motor admite dos búsquedas en curso por instancia. Los presupuestos por
usuario o por dirección se sincronizan en PostgreSQL en producción.

## Índices y migración

Para aislar la selección por dueño y fecha se ejecutó
`psql -X -v ON_ERROR_STOP=1 -f benchmarks/indices_v3.sql` en PostgreSQL 17 local. En una tabla
temporal con 20.000 filas y 1.000 propietarios, el recorrido secuencial filtró 19.980 filas y
tocó 228 bloques en 0,504 ms. Con el índice de 0008, el plan eligió Bitmap Index Scan y Bitmap
Heap Scan con 20 aciertos y dos lecturas locales en 0,031 ms. Es una muestra del filtro de
horarios, no del tiempo de la petición completa con vínculos y agregaciones.

Se restauró el respaldo de 0007 en una instancia local sin red. Como el volcado excluye privilegios,
se reaplicaron los permisos del rol de la API antes de ensayar 0008. Coincidieron las 29 huellas
de las tablas persistentes anteriores al cambio dentro de la transacción y después del commit.
La 0008 incorpora ocho índices, enlaces y contadores. El procedimiento y la marcha atrás se
detallan en [despliegue](despliegue.md). El CI prueba también restauración de una base sintética
en PostgreSQL 16 y coteja versión, digest del catálogo, digest de la oferta, secciones y RLS.

## v3.1 · Generación concurrente

Ejecutamos el mismo controlador de carga de v3.1 contra los servidores locales de v3.0 y v3.1
con PostgreSQL y el catálogo sintético U4. El modo `python benchmarks/carga_v3.py --generar`
crea sesiones de prueba independientes y valida la generación con cinco materias y componentes vinculados.
Ejecutar exclusivamente en una base de pruebas aislada según las condiciones del script.

| Sesiones | p95 v3.0 (ms) | p95 v3.1 (ms) | Respuestas válidas por versión |
| ---: | ---: | ---: | ---: |
| 100 | 416,2 | 1001,1 | 100 |
| 500 | 3171,2 | 2644,4 | 500 |
| 1000 | 5925,8 | 4532,9 | 1000 |

Una corrida por combinación. Pico observado de 15 conexiones, cero errores y cero 429 en ambas versiones.
La espera acotada favorece la admisión durante ráfagas. Se observó mayor latencia en la ráfaga menor.
Los resultados dependen del equipo y del tamaño de la búsqueda. No miden capacidad de Vercel ni Supabase.
En el navegador se hicieron 264 comprobaciones de ruta, tema y ancho sin hallazgos automáticos ni desbordes.
En 152 combinaciones hubo puntos de revisión manual. La prueba no acredita conformidad WCAG completa.

## Preparación de v4.0

El 26 de diciembre se restauró el respaldo cifrado anterior a 0009 en PostgreSQL 17. Las 31
huellas de tablas persistentes coincidieron antes y después de aplicar 0009 en producción.
Se generó un nuevo respaldo cifrado desde 0009 y se verificó su restauración en otra base privada.
El ensayo de 0010 conservó 32 huellas y verificó RLS y permisos. Los respaldos, datos y claves
quedan fuera del repositorio. Los ensayos de carga y las pruebas de integración utilizan datos sintéticos.
