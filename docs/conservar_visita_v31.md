# Conservar una visita en una cuenta nueva · v3.1

## Antes de recargar la pestaña

1. Después de elegir carrera y revisar tus materias, pulsa **Crear cuenta y conservar**
   en la franja de la visita temporal. Si prefieres seguir explorando, selecciona
   **Volver a la visita**.
2. Revisa el código de carrera, el número de aprobadas y los horarios. Puedes descargar
   la visita en un archivo JSON privado. Guárdalo solo en un dispositivo de confianza.
   Sirve para consultar los valores y los NRC si tienes que reconstruir la selección.
3. Elige un usuario nuevo, apodo y contraseña propia del planificador, diferente de la
   institucional. Marca la casilla que autoriza la copia y pulsa **Crear cuenta**.
   Un nombre que ya esté ocupado no permite anexar los datos a esa cuenta.
4. Mantén abierta la pestaña. Al terminar, comprueba las aprobadas en **Malla**, las
   preferencias en **Generar** y cada opción en **Mis horarios**. Activa los códigos
   de recuperación en **Perfil**.

Se copian la carrera, el nivel declarado, las exoneraciones, las aprobadas, las preferencias
guardadas expresamente y los horarios compatibles. A partir de v4.0 también se incluyen la
agenda privada, los pesos, las notas, la asistencia y las metas. La copia de un semestre solo
escribe en una agenda vacía y verifica su contenido después de guardarla. El servidor comprueba cada horario con
las reglas de la cuenta. Si la única dificultad era el cupo y la sección sigue llena en el catálogo,
se conserva como simulación privada. Si deja de estar llena y el horario cumple todas las
reglas, el servidor lo registra como un horario válido. Los reintentos reconocen ambas opciones
y respetan la cantidad de horarios guardados. El puntaje
temporal no se acredita. Quedan fuera los formularios sin guardar, las notas del simulador
de GPA, la conversación y las búsquedas temporales. No se copian contraseñas en el archivo.

## Si la copia se interrumpe

- **Registro sin confirmar.** Sigue en la visita y descarga el archivo privado. Si hubo
  un corte al enviar el registro, la cuenta puede haber llegado a crearse. Comprueba el
  acceso en otra pestaña antes de repetir el alta. Si la aplicación no recibió la
  confirmación del registro, conserva la visita separada y tendrás que introducir los
  datos de la copia manualmente en esa cuenta.
- **Cuenta creada y copia incompleta.** Conserva la pestaña y pulsa **Reintentar copia**
  al recuperar la conexión. No vuelvas a registrarte. Se verifican los horarios que
  ya llegaron antes de repetir un guardado. La copia se hace por etapas. Lo que ya
  aceptó el servidor permanece en la cuenta incluso si cancelas.
- **Horarios sin guardar.** Revisa el nombre y los NRC de cada opción pendiente.
  Puedes descargar la visita privada, reintentar o elegir **Omitir horarios incompatibles**
  y confirmar. Las demás opciones compatibles permanecen en la cuenta.
- **Otra sesión.** Si ya había una cuenta abierta en otra pestaña, ciérrala antes
  de empezar. Si la sesión cambia durante la copia, se bloquean nuevos envíos a una
  identidad distinta. Descarga la visita y revisa el avance de tu cuenta nueva.
  **Volver a la visita** cancela el reintento y conserva temporalmente los originales.

Los datos académicos de la visita y el estado del reintento se mantienen en memoria.
Recargar, cerrar o salir de la pestaña descarta ese estado. El aviso del navegador
al salir depende del dispositivo. Los archivos descargados quedan bajo tu control.

## Comprobaciones técnicas

El navegador usa los contratos existentes. Antes del alta verifica que no haya sesión.
Contrasta el usuario devuelto por el registro con la sesión nueva y fija su token CSRF
en memoria para las escrituras. Vuelve a comprobar la sesión al reintentar y al concluir.
No inicia sesión automáticamente ante un conflicto de nombre. La importación de aprobadas
es aditiva. Las preferencias guardadas y el perfil se contrastan con los datos devueltos
por la API. Los horarios se cotejan por nombre, período, origen, conjunto de NRC y condición
de simulación. Se respeta la cantidad de horarios guardados aunque tengan igual contenido.

No existe una transacción única para toda la visita. Si se pierde una respuesta, el
reintento consulta los horarios ya confirmados. No hay garantía de ejecución única
si dos escrituras sobre el mismo horario siguen en curso a la vez.

```sh
node --test tests/conservar_visita.mjs
python tests/e2e/test_conservar_visita.py
```

Se ejecutaron seis pruebas de Node.js y la prueba de navegador en Chromium con el adaptador
local y con FastAPI mediante HTTPS local, PostgreSQL 17 y el catálogo sintético de U4 de
dos carreras y siete secciones. Para repetir esta última ejecución usa `USFQ_WEB_URL`
en localhost y `USFQ_TEST_HTTPS=1` para el certificado de prueba. El flujo comprueba
consentimiento, cancelación, rechazo de preferencias inválidas sin reemplazar las anteriores,
usuario ocupado, identidad cambiada, respuesta perdida
después de guardar, verificación tras recarga, omisión confirmada y descarga en pantalla
de 320 píxeles. Las respuestas de identidad cambiada y rechazo de una sección se simulan
en Playwright. La pérdida de respuesta ocurre después de verificar el guardado HTTP 201.
