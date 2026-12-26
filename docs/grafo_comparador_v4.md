# Explorar la malla y comparar horarios

## Mapa de prerrequisitos

En **Mi plan → Prerrequisitos**, elige una materia y usa **−**, **+** o **Restaurar**. La escala va de 80 % a 160 % en pasos de 20 puntos. Restaurar vuelve al 100 % y conserva la materia seleccionada. La escala afecta al mapa y deja los controles a su tamaño habitual.

Los botones **Requisitos**, **Centro** y **Dependientes** llevan el foco al grupo deseado. Los grupos sin materias seleccionables quedan desactivados. Las condiciones externas siguen visibles y no abren fichas ficticias.

| Tecla | Acción dentro del mapa |
| --- | --- |
| ←, → | Cambiar de grupo |
| ↑, ↓ | Recorrer las materias del grupo |
| Inicio, Fin | Ir a la primera o última materia del grupo |
| Intro, espacio | Abrir la materia enfocada y mover el foco al nuevo centro |
| Tab, Mayús + Tab | Seguir el recorrido normal de la página |

La escala y el foco son locales a esta vista. Se usan atributos de datos, CSS externo y eventos del módulo. No se escribe en el perfil.

## Comparación de dos o tres horarios

Las tres tarjetas resumen qué opción ofrece más días libres de lunes a viernes, menos minutos sin clases entre reuniones de un mismo día y una salida máxima más temprana. Para este último criterio se toma la última hora de fin de cada horario en toda la semana y se elige la menor.

La tabla muestra **Mejor**, **Mejor · empate** o **Empate**, además de las diferencias en días o minutos respecto al mejor valor. Si alguna sección carece de reuniones, el resumen avisa que faltan datos y evita otorgar ventajas. Los nombres de horario se presentan como texto escapado. En móvil se pueden leer las tarjetas sin desplazar la tabla, que conserva el nombre de cada fila al desplazarse horizontalmente.

## Pruebas locales

Con cuenta sintética y Chromium se verifican el teclado, el cambio de escala y la adaptación del mapa a cuatro anchos en `tests/e2e/test_estudios_v3.py`. El comparador de horarios guardados se prueba en `tests/e2e/test_comparador.py`, con casos de empate parcial y total, diferencias numéricas y ausencia de horas. `tests/e2e/test_motor_v3.py` verifica la comparación desde el generador.

Los comandos aceptan una carpeta de capturas como primer argumento. Los chequeos de foco y tamaño no sustituyen una auditoría con lectores de pantalla.

En la verificación de esta rama pasaron los tres recorridos de navegador, las nueve pruebas de `node --test tests/estudios_v3.mjs` y las nueve de `python -m unittest tests.test_b5_diseno`. También pasaron `node --check` en los dos módulos y Ruff en las pruebas modificadas.
