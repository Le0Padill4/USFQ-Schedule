# Comparar horarios con un amigo

En **Mis horarios** puedes saber si comparten alguna sección y buscar un momento
para estudiar juntos. Necesitas un horario propio y un enlace de lectura que la
otra persona decida compartir. Los dos horarios deben corresponder al mismo período.

1. La otra persona abre un horario guardado en su cuenta, selecciona **Compartir
   horario → Crear enlace** y te envía el enlace de lectura por un canal privado.
2. Abre tu horario en **Mis horarios**. Puedes usar una cuenta o una visita temporal.
   Se excluyen los horarios históricos propios y las simulaciones de cupo.
3. Despliega **Comparar con un amigo**, pega el enlace completo de este mismo sitio y
   pulsa **Comparar**. Verás las secciones que tienen el mismo código de materia y NRC.
   Una materia compartida con algún NRC diferente se señala por separado.
4. Ajusta **Desde**, **Hasta** y **Duración mínima**. El cálculo empieza de lunes a
   viernes, entre las 08:00 y las 18:00, con un mínimo de 30 minutos. Puedes incluir
   sábado y domingo. Por ejemplo, si tu clase termina a las 10:00 y la de tu amigo
   empieza a las 11:00, ese intervalo aparece para un mínimo de 60 minutos.
5. Pulsa **Borrar comparación** o cierra el apartado al terminar.

El resultado representa una semana habitual según las reuniones publicadas. No
consulta tu agenda personal, traslados, asistencia, fechas de módulos o excepciones
del calendario. Acuerda la hora directamente con la otra persona. Si falta el
horario de alguna sección, la comparación conserva las coincidencias de NRC y
omite las sugerencias de tiempo libre.

## Acceso y privacidad

Cualquier persona con el enlace puede consultar el horario compartido durante siete
días. El titular puede revocarlo o crear uno nuevo para invalidar el anterior.
Cada consulta nueva verifica el enlace. Al cambiar los filtros se calcula de nuevo
en el navegador sin consultar al servidor. La revocación no retira un resultado que
otra persona ya esté viendo ni copias que haya hecho.

El formulario acepta únicamente el formato generado por el sitio actual.
La lectura envía el token a `POST /api/v1/shared-schedules` sin cookies, redirecciones,
credenciales de cuenta ni los datos de tu horario. La comparación muestra únicamente
las coincidencias, los intervalos comunes y los avisos pertinentes. No guarda una
lista de contactos, el enlace o los resultados en la cuenta, el historial de la
aplicación ni el almacenamiento local del navegador. Los datos se descartan al
borrar la comparación, cerrar el apartado o salir de la vista. El portapapeles
y las capturas de pantalla quedan bajo control de cada persona.

## Verificación local

```sh
node --test tests/amigos.mjs
USFQ_WEB_URL=https://127.0.0.1:18443 USFQ_TEST_HTTPS=1 python tests/e2e/test_amigos.py
```

La primera orden comprueba cinco casos, incluido un cotejo con una referencia minuto
a minuto para 128 pares de horarios. El segundo comando requiere la API FastAPI con
PostgreSQL y el catálogo sintético mínimo de [U4](../.github/workflows/u4-e2e-real.yml).
Ajusta el puerto a tu servidor de prueba en loopback. El adaptador en memoria carece
de los enlaces revocables.

En Chromium se verificaron dos cuentas de prueba independientes, el cuerpo y las
cabeceras de la consulta, las coincidencias, los filtros locales, el borrado, la
revocación y el rechazo de una respuesta alterada en la prueba. La vista no tuvo
desbordamiento horizontal en 320, 390, 768 y 1 366 píxeles. Se usó HTTPS local,
PostgreSQL 17 y siete secciones sintéticas, con el service worker deshabilitado.
