# U2: primera migración de catálogo (propuesta)

Esta rama se apila sobre #46 y no incorpora el historial de #39–#42. La migración
crea períodos, instantáneas, ofertas, reuniones y docentes por oferta. La clave
(snapshot, período) impide mezclar períodos; NRC es texto. Una versión publicada
por período se impone mediante índice parcial. El JSON original exige objeto;
una oferta sin reuniones no se interpreta como horario libre. Los docentes de
prueba son sintéticos. El formato final de vínculos y docentes requiere revisión
con Soaks; no se infieren relaciones académicas.

SQLAlchemy proporciona conexiones y transacciones parametrizadas; Alembic aporta
migraciones versionadas y psycopg es el controlador PostgreSQL. Este incremento
no contiene importador, repositorios, validación de publicación, mallas,
perfiles, API ni control de acceso. El índice no garantiza que una publicación
haya superado validaciones: se requiere un servicio transaccional posterior.
Nunca aplicar a bases existentes sin autorización y respaldo.

En una base PostgreSQL **descartable y vacía**, instalar `requirements-u2.txt`,
definir `USFQ_DATABASE_URL=postgresql+psycopg://...` y ejecutar
`alembic upgrade head`. Para pruebas, `USFQ_TEST_DATABASE_URL` debe apuntar a la
misma base descartable migrada y ejecutar `python -m unittest discover -s integration_tests -v`.
Nunca insertar credenciales en Git o evidencias. El downgrade elimina tablas y
solo debe utilizarse en una base descartable.

## Comprobación local del 1 de diciembre de 2026

PostgreSQL 16 local temporal, base vacía por socket Unix sin puerto TCP ni datos
reales: `alembic upgrade head`, prueba de integración (1 test), downgrade y
upgrade repetido, correctos. La prueba comprueba dos períodos con NRC `001`,
dos docentes, referencia cruzada inválida, intervalo inválido y unicidad de
catálogo publicado. El ejecutor estricto del motor de esta rama ejecutó 136
pruebas sin omisiones. Esto no demuestra importaciones, persistencia tras
reinicio, concurrencia, backend, despliegue o ejecución en el homelab.

La continuación de esta propuesta, su estado y sus límites se documentan en
`docs/u2_importacion.md`. Las limitaciones que describe este archivo para 0001
siguen aplicando a la primera migración, no al alcance completo de la rama.
