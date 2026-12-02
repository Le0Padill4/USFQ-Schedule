# U3 inicial — estado de revisión

La migración `0004_users` crea usuarios, perfiles vinculados a malla/carrera,
sesiones con vencimiento, intentos de acceso, aprobadas, equivalencias
registradas por el usuario, preferencias y tablas para horarios con claves
foráneas al snapshot. Los horarios aún no tienen endpoints ni validación; la
existencia de tablas no implica que se puedan usar. No almacena contraseñas ni
cookies en texto plano: la contraseña es Argon2id y la sesión se identifica por
un hash SHA-256 del token aleatorio.

FastAPI ofrece las diez rutas iniciales de `docs/contratos_paa.md`: registro,
login, logout, sesión, lectura y edición de perfil, aprobadas y preferencias. La
selección de carrera utiliza la última versión publicada de una malla disponible;
no acepta selección arbitraria de versiones históricas. Los cursos se validan
contra la malla del perfil. El historial de sesiones e intentos todavía requiere
políticas de limpieza. La API no se ha conectado a la web, a los endpoints de
horarios ni al asistente de #44.

En PostgreSQL 16 temporal y HTTP con TestClient HTTPS se verificaron registro,
hash Argon2id, login correcto e incorrecto, expiración, logout, cookie, origen,
CSRF, límite de intentos, progreso, preferencias y separación entre dos
usuarios. El job de PostgreSQL instala las dependencias de U3 y ejecuta estas
pruebas; comprobar el resultado del head remoto. No se ha probado un navegador
contra backend real, reinicio conjunto o un despliegue, ni se ha realizado una
revisión independiente de seguridad. El alcance aún es borrador.
