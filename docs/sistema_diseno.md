# Sistema de diseño (bloque 5)

La web sigue sin framework ni paso de compilación. El sistema de diseño son **tokens CSS** en el `:root` de `public/styles.css`, componentes en `public/styles.css` y `public/app.css`, y utilidades en `public/js/ui.js`. La identidad no cambia: blanco, negro y rojo USFQ, el logo y Gastón.

## Tokens (`public/styles.css`, `:root`)

| Grupo | Tokens | Uso |
|---|---|---|
| Marca | `--red` `#c8102e`, `--red-dark` `#9e0b23`, `--red-soft` `#fbe9ec`, `--black` `#111111` | Acción principal, enlaces, selección, avisos |
| Neutros | `--ink`, `--muted` `#5f5f66`, `--line`, `--line-strong`, `--paper`, `--bg`, `--on-dark`, `--on-dark-muted` | Texto, bordes y fondos |
| Estados | `--ok`/`--ok-soft`, `--warn`/`--warn-soft`, `--error`/`--error-soft`, `--info`/`--info-soft` | Éxito, advertencia, error, información |
| Espaciado | `--s-1`…`--s-6` (4, 8, 12, 16, 24, 32 px) | Márgenes y separaciones (múltiplos de 4) |
| Tipografía | `--fs-xs`…`--fs-xl` (12 a 28 px) | Tamaños de texto |
| Forma | `--radius`, `--radius-sm`, `--radius-pill`, `--shadow-1` | Tarjetas, etiquetas y botones |
| Foco | `--focus` (3 px rojo, separado 2 px) | Todo elemento enfocable con `:focus-visible` |
| Movimiento | `--dur-fast`, `--dur` | Transiciones. Con `prefers-reduced-motion: reduce` se anulan animaciones y transiciones en toda la página |

`--muted` pasó de `#6b6b70` a `#5f5f66`: sobre `--red-soft` el anterior quedaba en 4,54:1, casi en el límite AA. Ahora da 5,42:1.

### Contraste verificado (`tests/test_b5_diseno.py`)

La prueba calcula el contraste WCAG 2.x de 15 pares de tokens y exige 4,5:1 (AA, texto normal). Algunos ejemplos:
- `--ink` sobre `--paper`: 16,8:1;
- `--muted` sobre `--bg`: 5,9:1;
- texto blanco sobre `--red`: 5,9:1;
- `--red-dark` (enlaces) sobre `--paper`: 8,3:1;
- `--warn` sobre `--warn-soft`: 6,3:1.

También comprueba que toda `var(--x)` usada esté definida, que la página tenga `lang="es"`, que lo primero enfocable sea «Saltar al contenido», que `<main>` sea enfocable y que no haya manejadores de eventos en línea (la CSP los bloquea).

## Componentes

| Componente | Clases | Notas |
|---|---|---|
| Tarjeta | `.card`, `.hero` | `.hero` lleva el borde rojo superior |
| Botones | `.btn`, `.btn-red`, `.btn-ghost`, `.btn-sm` | Un solo `.btn-red` por pantalla para la acción principal |
| Etiquetas | `.tag`, `.tag-red`, `.tag-black`, `.tag-aviso` | `.tag-aviso` = «Extraída automáticamente» |
| Filtros | `.filtros`, `.field`, `.field.crece`, `.check` | Cada control con su `<label>`; búsquedas sin tildes (`coincide()` en `ui.js`) |
| Selector segmentado | `.segmentado` + `aria-pressed` | «Materias y NRC» / «Docentes» |
| Chips de filtro | `.chips` + `role="group"` + `aria-pressed` | Antes eran `role="tab"` sin panel, lo que confundía a los lectores de pantalla |
| Ficha de malla | `.ficha-malla`, `.datos` | Versión, procedencia y fuente oficial |
| Progreso | `.progress`, `.barra` con `role="progressbar"` | Cada barra dice «Semestre N: x de y créditos» |
| Calendario | `calendario()` en `ui.js` → `<figure class="cal">` | El dibujo es `aria-hidden`; la misma información va en una lista para lectores de pantalla |
| Modal | `confirmar()` en `ui.js` | Escape cancela, el foco no sale del diálogo y vuelve al botón que lo abrió |
| Estados | `cargando()`, `vacio()`, `errorHtml(e, {reintentar})` | El error ofrece «Reintentar» (salvo backend sin configurar); hay un aviso global sin conexión (`#banda-red`) |
| Enlace de salto | `.saltar` | Visible al recibir el foco; no cambia la ruta |

## Reglas

- **Sin colores sueltos:** los componentes nuevos usan tokens, y los colores literales antiguos se reemplazarán cuando se toque cada componente.
- **`hidden` siempre oculta:** `[hidden] { display: none !important; }`, aunque el componente fije su `display`.
- **Controles:** todo control tiene nombre accesible (etiqueta o `aria-label`). Los botones de solo ícono llevan `aria-label`.
- **Foco tras navegar:** al cambiar de ruta, el foco va al `<main>`. Al abrir un detalle, va a su título, y al cerrarlo, vuelve al elemento que lo abrió.
- **Ancho mínimo:** 320 px sin desplazamiento horizontal de la página. Las tablas anchas se desplazan dentro de su contenedor.

## Agenda y movimiento

En pantalla, `agenda.css` unifica el relieve de los controles, la cabecera y las superficies del Panel.
Los anillos usan el mismo conteo de créditos y la misma información accesible que el texto.
El gráfico de Resultados y Horarios reutiliza `prepararSemana`. Los días del horario principal son
botones con nombre accesible que abren la misma agenda que la vista de día.

El indicador de selección se coloca en la primera celda de la cuadrícula y se desplaza por anchos
de celda. La transición de 300 ms afecta solo a la transformación. Un nuevo toque puede cambiar su
destino y la preferencia de movimiento reducido evita el desplazamiento animado. No se cargan
bibliotecas, fuentes o recursos desde terceros.

## Verificación automática y sus límites

`tests/e2e/test_ux_b5.py` recorre 7 vistas a 1366 px y a 375 px y comprueba:
- que los controles tengan nombre accesible y las imágenes `alt`;
- que no haya IDs duplicados y que haya un único `h1`;
- que la página no se desborde horizontalmente.

Las pruebas táctiles de `test_movil_v4.py` recorren la navegación, la apertura del chat, el foco y el giro de pantalla en Chromium y WebKit. Los recorridos `test_movil_academico.py`, `test_movil_horarios.py` y `test_movil_semestre.py` usan datos sintéticos. Las auditorías de Chromium con axe-core comprueban el contraste y la estructura en los dos temas. Los resultados automáticos requieren revisión manual y no certifican conformidad WCAG.

## Pantallas de celular

Hasta 720 px, `movil.css` reserva una fila para la marca, el idioma, el tema y Gastón. La barra inferior respeta el espacio para gestos y el área de desplazamiento del documento. El chat también aprovecha la pantalla táctil en orientación horizontal cuando su altura es de 520 px o menos. La navegación amplia permanece disponible al girar.

Las hojas `movil-academico.css`, `movil-horarios.css` y `movil-semestre.css` se limitan a sus vistas. Todas reutilizan los tokens de los dos temas. La meta de los controles principales es 44 × 44 píxeles CSS. En teléfonos de 320 px, las siete columnas del selector semanal conservan los siete días visibles con celdas algo más estrechas. Las tablas de comparación y la cuadrícula semanal permiten desplazamiento interno. La opción por día reutiliza la lista accesible del mismo calendario.
