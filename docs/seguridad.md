# Seguridad

## Amenazas
Acceso a datos de otro usuario, inyección SQL, secretos en Git, oferta alterada, scraping abusivo y herramientas MCP que escriban o consulten fuera de alcance.

## Controles
Datos sintéticos; hash seguro de contraseñas; autorización por recurso; queries parametrizadas; rol MCP read-only; validación y límites; allowlist de herramientas; `.env` ignorado; revisión de dependencias y permisos mínimos. No se afirman controles hasta implementarlos y verificarlos.

## Sesiones de U3 (propuesta, pendiente de revisión)

La contraseña se almacena como Argon2id. La cookie contiene un token aleatorio;
PostgreSQL guarda solo su SHA-256, un CSRF por sesión, expiración y propiedad.
El límite de 10 intentos por minuto registra huellas HMAC de IP y usuario, con
bloqueo transaccional; también limita registros. No se confía en cabeceras de IP
reenviada. Detrás de un proxy debe definirse una configuración de cliente fiable;
de lo contrario se limitarán conjuntamente las solicitudes de ese proxy. Falta
política de limpieza para intentos antiguos y sesiones expiradas, auditoría de
seguridad independiente y pruebas de carga. El límite no acredita protección
contra ataques distribuidos. No guardar el secreto HMAC ni contraseñas en Git.

Las pruebas HTTP se realizaron con PostgreSQL temporal, no con navegador ni el
frontend. No constituye aceptación de seguridad de producción.

## U4 en revisión

El CSRF no ASCII se rechaza de forma controlada. El servidor no confía en
cabeceras de IP reenviadas; tras el proxy la cuota se comparte por IP del proxy.
La purga de sesiones e intentos vencidos está disponible, pero no programada.
La revisión de privacidad de fuentes nuevas sigue siendo necesaria: los filtros
de correo, números y credenciales obvias no identifican todos los datos reales.
Las pruebas y los riesgos restantes se documentan en `docs/u4_integracion_real.md`.
