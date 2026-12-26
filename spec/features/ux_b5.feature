# language: es
# Bloque 5 (2026-12-13). Pruebas: tests/e2e/test_ux_b5.py, tests/test_b5_diseno.py, tests/e2e/test_web_cuentas.py.
Característica: Interfaz multicarrera, consistente y accesible

  Escenario: Encontrar la carrera sin conocer su código
    Dado un estudiante sintético recién registrado
    Cuando escribe «psicologia» sin tilde
    Entonces ve 1PSC Psicología Clínica entre los resultados
    Cuando filtra por el Colegio de Ciencias de la Salud
    Entonces solo ve carreras de ese colegio
    Cuando ninguna carrera coincide
    Entonces ve un estado vacío con «Limpiar filtros» que devuelve el foco a la búsqueda

  Escenario: Confirmar la malla antes de marcar aprobadas
    Cuando elige 1CMP
    Entonces ve la versión de la malla, su procedencia «Verificada a mano» y el enlace a la malla digital
    Y puede buscar materias, marcar un semestre completo y ver cuántas materias y créditos marcó

  Escenario: Consultar toda la oferta y a un docente
    Cuando abre «Oferta y docentes» y busca MAT 1201
    Entonces ve los NRC de MAT 1201 de todas las carreras
    Cuando pulsa el nombre de un docente
    Entonces ve sus NRC y su calendario, sin valoraciones ni rankings

  Escenario: Llevar el horario a su calendario
    Dado un horario guardado
    Cuando indica el primer y el último día de clases
    Entonces descarga un .ics con un evento semanal por reunión, en America/Guayaquil
    Y si el último día es anterior al primero, ve un error sin descargar nada

  Escenario: Usar la aplicación con teclado y lector de pantalla
    Entonces lo primero enfocable es «Saltar al contenido» y no cambia la ruta
    Y el detalle de una materia recibe el foco y Escape lo cierra devolviendo el foco
    Y en la confirmación de eliminar, Tab no sale del diálogo y Escape cancela
    Y el calendario tiene una alternativa textual
    Y todos los controles visibles tienen nombre accesible

  Escenario: Estados de error, sin conexión y móvil
    Cuando falla la red al cargar una vista
    Entonces ve «Sin conexión con el servidor» y un botón «Reintentar» que la recupera
    Cuando el navegador pierde la conexión
    Entonces ve un aviso global hasta que vuelve
    Y ninguna vista se desborda horizontalmente a 375 px

  Escenario: Contraste de los tokens
    Entonces los 15 pares de texto y fondo del sistema de diseño cumplen 4,5:1

  Escenario: Entrar y consultar el semestre desde el celular
    Dado un celular de 320 a 430 píxeles de ancho
    Cuando abro la portada y toco a Gastón
    Entonces puedo cerrar el chat y acceder a los botones de visita e inicio sin que Gastón los cubra
    Cuando elijo una carrera en modo visita
    Entonces veo el aviso temporal, la opción de conservar, los créditos y las acciones del panel
    Y la barra inferior ofrece cinco destinos visibles con un área táctil mínima de 44 por 44 píxeles
    Y al rotar la pantalla puedo usar la navegación completa sin perder el progreso ni desplazar la página lateralmente

  Escenario: Conversar y volver a la portada con el teclado en el teléfono
    Dado que Gastón cubre la página al abrirlo en un teléfono
    Cuando avanzo con Tab tras el último control o retrocedo desde el primero
    Entonces el foco permanece dentro del diálogo
    Y al cerrar con Escape el foco vuelve al botón de Gastón

  Escenario: Empezar desde Mis horarios vacío
    Dado que mi visita no tiene horarios guardados
    Cuando toco Horarios en la barra del celular
    Entonces puedo ir directamente al generador o al constructor manual sin elegir un horario inexistente

  Escenario: Identificar el planificador en el inicio del teléfono
    Dado que abrí el planificador en el navegador
    Cuando consulto los iconos del documento y del manifiesto
    Entonces veo a Gastón con libreta en los iconos del navegador, la instalación y el botón móvil del asistente
    Y los PNG tienen las dimensiones anunciadas, además de una variante con margen para el recorte del sistema
    Y la caché pública incluye los iconos, sin guardar datos de la cuenta
