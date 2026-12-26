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
