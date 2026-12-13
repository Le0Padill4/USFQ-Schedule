# language: es
Característica: Infraestructura y seguridad de USFQ Schedule en Vercel y Supabase

  Escenario: Un preview sin base propia no escribe en producción
    Dado un despliegue de Vercel con VERCEL_ENV "preview" y sin USFQ_PREVIEW_DATABASE_URL
    Cuando alguien intenta registrarse
    Entonces la API responde 503 con el código "PREVIEW_READ_ONLY"
    Y PostgreSQL rechaza cualquier escritura de esa conexión
    Pero el catálogo publicado se puede consultar

  Escenario: La Data API de Supabase no ve las tablas de usuarios
    Dado que se aplicó la migración "0005_rls_supabase"
    Cuando el rol "anon" consulta "app_user"
    Entonces PostgreSQL deniega el permiso
    Y aunque alguien vuelva a concederle SELECT, la política RLS no devuelve filas

  Escenario: El importador no lee datos de estudiantes
    Dado el rol "usfq_importador"
    Cuando importa un catálogo sintético
    Entonces la importación se publica
    Pero leer "app_user" o "user_session" falla con permiso denegado

  Escenario: Los encabezados de seguridad son los mismos en todos los despliegues
    Entonces FastAPI, vercel.json y nginx declaran la misma CSP sin scripts en línea
    Y la web no contiene manejadores de eventos en línea

  Escenario: Los logs sirven para diagnosticar sin exponer datos personales
    Cuando la API atiende una solicitud
    Entonces escribe una línea JSON con la plantilla de la ruta, el estado, la duración y el código de error
    Y nunca escribe usuarios, IP, cookies, cuerpos ni el texto de las excepciones
    Y la respuesta incluye "X-Request-ID" para correlacionar

  Escenario: La base de datos no está disponible
    Cuando PostgreSQL no responde
    Entonces la API responde 503 "DATABASE_NOT_READY" sin trazas
