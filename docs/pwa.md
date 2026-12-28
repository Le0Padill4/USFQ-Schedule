# PWA, modo oscuro e idioma

## PWA (`public/manifest.webmanifest`, `public/sw.js`, `public/js/pwa.js`)

- **Instalable:** manifiesto con nombre, colores e íconos de Gastón con libreta de 192 y 512 px y una variante *maskable* de 512 px.
  Se incluye un Apple Touch de 180 px, los PNG para pestañas, un ICO de 16, 32 y 48 px y rutas convencionales en la raíz.
  En el celular el mismo dibujo abre el asistente. El personaje animado se conserva dentro del chat y en escritorio.
  El botón «Instalar la app» del pie solo aparece cuando el navegador lo ofrece (`beforeinstallprompt`).
- **Privacidad:** el service worker **nunca** intercepta `/api/`, `/ready` ni `/health`. Tampoco intercepta
  peticiones que no sean GET, de otro origen, con `Authorization` o respuestas con `Set-Cookie`. Solo guarda
  recursos públicos y estáticos del mismo origen (HTML, CSS, JS, íconos, logo). Sesiones, progreso, horarios,
  planes y reportes no entran nunca en una caché compartida. No usa `localStorage` ni IndexedDB.
- **Red primero:** con conexión se sirve siempre lo desplegado; la caché solo responde sin conexión. Por eso
  un despliegue nunca mezcla módulos viejos y nuevos.
- **Sin conexión:** la estructura carga desde la caché y la banda «Sin conexión» lo avisa; no se guarda nada
  hasta volver a conectarse.
- **Actualización controlada:** una versión nueva del service worker queda en espera. El aviso «Hay una
  versión nueva» la activa solo cuando el estudiante pulsa «Actualizar» (`ACTUALIZAR` → `skipWaiting`) y luego
  recarga. Vercel sirve `sw.js` con `Cache-Control: no-cache`. **Al cambiar la lista de estáticos, sube `VERSION`.**

## Modo oscuro (`public/tema-oscuro.css`, `public/js/tema.js`)

- Tres opciones: sistema (sigue `prefers-color-scheme`), claro y oscuro, con el botón «Tema» de la cabecera.
  La elección se guarda en `localStorage` (solo la preferencia).
- `tema.js` corre en `<head>` sin `type=module` y fija `data-tema` antes de pintar, sin parpadeo.
- Solo cambian tokens y superficies; la barra usa el fondo del tema y se mantiene el rojo USFQ. Sobre fondo oscuro, el texto
  rojo usa `--link`. Los pares AA de ambos temas se prueban en `tests/test_b5_diseno.py`.

## Idioma (`public/js/i18n.js`)

- Español por defecto; el botón «EN» cambia a inglés y se recuerda. Se traducen la navegación, la cabecera, el
  pie, el acceso y registro, los avisos y la actualización.
- Los nombres de materias, requisitos, la malla, los documentos legales y las respuestas de Gastón se muestran
  como los publica la USFQ, en español. Las claves sin traducción caen al español.

## Pruebas

- `tests/test_pwa.py`: manifiesto, tamaños de íconos, service worker sin `/api/`, precarga de solo estáticos
  existentes, actualización controlada y encabezado `no-cache`.
- `tests/e2e/test_pwa_tema.py` (i3-web): tema persistente y según el sistema, inglés, service worker activo sin
  respuestas de `/api/` en caché después de usar la app con sesión, y arranque sin conexión.

## Recordatorios y reportes de error (con consentimiento)

- **Recordatorios:** al exportar un horario a `.ics`, el estudiante puede elegir un aviso de 10, 15, 30 o 60
  minutos antes de cada clase (`VALARM`). Viene apagado («Sin recordatorio»). Lo muestra su propio
  calendario: USFQ Schedule no envía notificaciones push, no guarda suscripciones y **no vigila cupos** de la
  fuente institucional.
- **Reportes de error:** si la página falla con sesión iniciada, aparece una vez por carga el aviso «Algo falló
  en esta pantalla». Solo si el estudiante pulsa «Revisar reporte», el texto técnico se precarga en «Reportar un
  problema», con la ruta sin parámetros y sin correos ni números de 7 o más dígitos. Se envía únicamente al
  pulsar «Enviar reporte». No se guarda en ningún almacenamiento ni viaja en la URL, y los errores de la API, que
  ya se muestran en pantalla, no lo activan.
- Pruebas: `tests/e2e/test_recordatorios_errores.py` (i3-web) y la comprobación de que el `.ics` por defecto no
  trae `VALARM` en `tests/e2e/test_ux_b5.py`.
