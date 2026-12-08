# Integración de cuentas en Vercel

Esta rama parte de #55 e incluye la API, el registro, el inicio de sesión y el
asistente académico existentes. No incluye el servidor MCP de #54, cuya revisión
de concurrencia continúa abierta. La vista publicada anteriormente de consultas
generales sigue en producción mientras esta integración se valida por separado.

La entrada `main.py` sirve API y frontend en el mismo origen. En Vercel se usa
`NullPool` y solo el adaptador explícito de esa plataforma acepta una dirección
IP reenviada válida; el servidor local no confía en esas cabeceras. La base de
datos requiere una URL PostgreSQL de un rol de aplicación sin privilegios de
administración y un secreto de HMAC, ambos gestionados fuera del repositorio.

La API entrega un comprobante para el puntaje de horarios generados por el
asistente y el frontend lo envía al guardar. La base gratuita dedicada usa un
esquema privado y roles separados para la aplicación y la importación. La
disponibilidad, el catálogo sintético, los permisos efectivos y el flujo de
Vercel deben comprobarse en el entorno antes de publicar: el CI local no los
certifica. No utilizar credenciales institucionales en una demo académica.
