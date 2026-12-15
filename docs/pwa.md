# PWA, modo oscuro e idioma

## PWA (`public/manifest.webmanifest`, `public/sw.js`, `public/js/pwa.js`)

- **Instalable:** manifiesto con nombre, colores e íconos 192/512 y *maskable* (logo USFQ con la franja roja).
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
- Solo cambian tokens y superficies; se mantienen la barra negra y el rojo USFQ. Sobre fondo oscuro, el texto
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
