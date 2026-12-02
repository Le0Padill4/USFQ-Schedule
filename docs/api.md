Los endpoints y modelos REST de la primera versión están en [CONTRATOS_INTEGRACION.md](CONTRATOS_INTEGRACION.md). Se añadirá OpenAPI generado y ejemplos cuando la API exista.

## U3 inicial (propuesta en rama independiente)

La aplicación se construye con `api.main:app` solo cuando se proporciona URL
PostgreSQL, origen HTTPS autorizado y secreto de límite de intentos. Implementa
registro, login, logout y sesión en `/api/v1/auth/`, y perfil, aprobadas y
preferencias en `/api/v1/me/`. Las mutaciones exigen Origin coincidente; las de
una sesión exigen además `X-CSRF-Token`. La sesión usa cookie HttpOnly, Secure,
SameSite=Lax; las cuentas son de demostración. Los errores de entrada se
normalizan, pero el contrato completo requiere revisión y pruebas E2E reales.

Pendientes: horarios guardados y endpoints académicos y del asistente; carga de
catálogo, despliegue HTTPS, cambio de contraseña, políticas de retención, y
validación del flujo web real. `PATCH /profile` solo selecciona la versión de
malla de un catálogo publicado; no permite seleccionar una versión histórica.

## API académica U4 en revisión

La rama conjunta implementa las rutas académicas y del asistente propuestas en
`docs/contratos_paa.md` y `docs/contratos_asistente.md`. Las rutas personalizadas
usan la sesión y el catálogo de PostgreSQL; un desajuste de malla responde 409.
`POST /api/v1/auth/change-password` comprueba la contraseña anterior y CSRF y
revoca las sesiones. Los horarios guardados usan su snapshot y no aceptan el
puntaje del cliente como dato confiable. El límite y los controles pendientes
constan en `docs/u4_integracion_real.md`.
