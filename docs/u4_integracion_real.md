# U4: integración real en revisión

La rama conjunta parte de #48 y aplica los cambios de #49 mediante commits
revisables; no incorpora los commits históricos con docentes reales. Conserva
`ServicioAcademico` y sus algoritmos en `domain/`; FastAPI lee la instantánea de
PostgreSQL mediante `CatalogRepository` y delega las reglas a ese servicio.

```mermaid
flowchart LR
  B[Navegador] -->|HTTPS mismo origen| P[Caddy]
  P -->|estáticos| F[Frontend]
  P -->|API| A[FastAPI]
  A --> R[Repositorio]
  R --> D[(PostgreSQL)]
  A --> S[ServicioAcademico]
  S --> M[Grafo, AVL, CSP, B&B, Top-K]
  A --> Q[Asistente sin proveedor de pago]
```

Las rutas del contrato incluyen carreras, malla, prerrequisitos, oferta,
docentes, componentes, elegibilidad, validación, generación, horarios guardados
y asistente. Las rutas personalizadas derivan el perfil de la sesión. Los
horarios se validan antes de guardar, conservan la clave del snapshot y se
recuperan solo por su propietario; una puntuación enviada por el cliente no se
confía ni se almacena. Cuando la malla del perfil no coincide con el catálogo
consultado se devuelve `CURRICULUM_MISMATCH`, no se mezclan versiones.

El CSRF malformado se rechaza con 403. El cambio de contraseña verifica la
anterior y revoca todas las sesiones. Se aceptan prerrequisitos externos que
estén expresamente registrados en grupos de la malla, sin asumir equivalencias.
Puede seleccionarse una malla histórica por su versión; si dos versiones tienen
el mismo identificador textual se devuelve un error de ambigüedad. Los accesos
al progreso y cambio de perfil comparten bloqueo de fila; las búsquedas tienen
un límite por usuario y dos espacios concurrentes por proceso. La utilidad
`python -m api.maintenance` elimina sesiones expiradas e intentos con más de 24
horas; requiere programación operacional externa y no se activa sola.

Las restricciones de campus, colegio y claves desconocidas se comunican como
no verificadas. La vinculación entre componentes sigue siendo una deducción
empírica. El importador rechaza discordancias `liga`/`vinculos`, correos, cadenas
numéricas de diez dígitos y ciertos patrones obvios de secreto en todos los
campos; esto no garantiza detectar nombres reales o toda información personal.
No se declara U2 cerrada sin una revisión humana de fuente y metadatos.

## Prueba local

Las pruebas `tests/e2e/test_web_cuentas.py` y `test_asistente.py` se ejecutaron
con `USFQ_WEB_URL` sobre FastAPI y PostgreSQL reales, HTTPS local temporal,
cuentas inventadas y malla/oferta generadas por `scripts/synthetic_e2e_catalog.py`.
El código/NRC usado para activar los escenarios no es una oferta institucional.
La prueba de navegador verificó registro, login, progreso, componentes, Inglés 4
y 5, curso de cero créditos, generación, guardado, aislamiento, asistente,
móvil y consola sin errores reportados. El certificado autofirmado se acepta
solo cuando `USFQ_TEST_HTTPS=1` en las pruebas. El asistente no contacta modelos
externos. El estado parcial del generador no se forzó en el navegador.

`compose.u4.yml` crea PostgreSQL, migración, importador, API, frontend y proxy.
Solo el proxy publica un puerto ligado a `127.0.0.1`; PostgreSQL no publica
puertos. En el homelab se probó como proyecto temporal con datos sintéticos:
perfil y aprobadas persistieron tras reiniciar PostgreSQL y API, y se retiraron
los recursos de ese proyecto. Una prueba adicional de navegador contra Compose
comprobó que la sesión, el progreso y un horario con una materia de cero créditos
seguían disponibles después del reinicio de ambos servicios. El proxy usa CA interna para pruebas; no instalar
su CA en dispositivos reales ni usar certificados de prueba como producción.

## Proxy y Tailscale

> **Retirado (13 de diciembre de 2026).** El producto usa solo Vercel y Supabase; `compose.tailscale.yml` y
> `deploy/Caddyfile.tailscale` se eliminaron y quedan en el historial de Git. Ver [`despliegue.md`](despliegue.md).

El contenedor API arranca con `--no-proxy-headers`: nunca confía en una
cabecera `X-Forwarded-For` enviada por el cliente. Detrás de Caddy las IP se
agrupan como IP del proxy, por lo que el límite por IP es compartido. Para una
instalación multiusuario se debe revisar y probar una identificación por proxy
confiable antes de considerarla lista para producción.

`compose.tailscale.yml` y `deploy/Caddyfile.tailscale` preparan un proxy HTTP
adicional ligado únicamente a loopback para que Tailscale Serve termine HTTPS.
No están activados. Antes de cualquier despliegue hay que comprobar conflictos
con `tailscale serve status`, reglas de la tailnet y habilitación de certificados,
y configurar `USFQ_ALLOWED_ORIGIN` exactamente al origen HTTPS de la tailnet.
La configuración debe revisarse y autorizarse antes de ejecutarla; no se ha
probado un cliente remoto ni configurado Serve. Tailscale no reemplaza las
cuentas de la aplicación. Referencia oficial: https://tailscale.com/docs/reference/tailscale-cli/serve.

## Límites de aceptación

No hay revisión independiente de seguridad ni garantía de privacidad para nuevas
fuentes. La política de retención no está automatizada; no se ha verificado la IP
real a través del proxy. El resultado remoto del nuevo workflow E2E real debe consultarse en el head
correspondiente; la prueba de navegador tras reinicio también se ejecutó localmente
contra Compose remoto aislado. Las búsquedas parciales, el acceso desde
Tailscale y el despliegue permanente permanecen sin verificar. El MCP completo
se implementará después de aceptar API y persistencia.
