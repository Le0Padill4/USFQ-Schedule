# Interfaz web (PAA)

La web (`public/`) es una aplicación de una sola página en HTML, CSS y JavaScript sin dependencias. Conserva el diseño USFQ de la entrega: blanco, negro y rojo, con el logo. **No calcula reglas académicas**: elegibilidad, vinculaciones, cruces, restricciones y generación vienen de la API, que llama a `services.ServicioAcademico` (motor Python). Así se eliminó `public/logic.js`, que duplicaba la elegibilidad en JavaScript.

| Archivo | Qué hace |
|---|---|
| `public/index.html`, `styles.css`, `app.css` | Estructura y estilos, responsive desde 390 px. |
| `public/config.js` | URL de la API (`apiBase`). Con `null` la web avisa que el backend no está configurado. |
| `public/js/api.js` | Cliente de `docs/contratos_paa.md`. La sesión va en una cookie HttpOnly y el token CSRF en memoria; no guarda contraseñas ni tokens en `localStorage`. |
| `public/js/ui.js` | Calendario semanal, avisos, confirmaciones dentro de la página, estados de carga, vacío y error. |
| `public/js/app.js` | Rutas y pantallas. |

## Pantallas

| Ruta | Pantalla |
|---|---|
| `#/entrar`, `#/registro` | Inicio de sesión y registro. Avisa que no se use la contraseña institucional. |
| `#/onboarding` | Carrera; materias aprobadas por semestre; inglés exonerado; nivel de Banner opcional; exoneración por posgrado. |
| `#/panel` | Avance en créditos; aprobadas, disponibles y bloqueadas; horarios guardados; reglas que no se pueden verificar. |
| `#/malla` | Malla interactiva con filtros por estado. Cada materia muestra su requisito y el **motivo** si está bloqueada. Desde aquí se marca o quita una aprobada o equivalencia, y la elegibilidad se recalcula al instante. |
| `#/clases` | Materias disponibles (las bloqueadas, con un filtro) y sus NRC. |
| `#/generar` | Configuración del generador y resultados. |
| `#/horarios` | Horarios guardados: se revalidan contra la oferta actual y se pueden eliminar. |
| `#/perfil` | Nickname, carrera (cambiarla limpia las materias de otra malla), inglés, nivel y posgrado; volver al onboarding. |

### Clases y NRC (`#/clases`)

- **Filtros:** búsqueda por materia y por profesor.
- **Datos de cada NRC:** código, materia, docentes (o «Sin docente asignado»), componente, cupos, días y horas, aula y códigos «Agrupado con».
- **Constructor manual:**
  - al elegir una teoría, la API selecciona sus ejercicios o laboratorios vinculados;
  - se pueden cambiar por otra alternativa compatible;
  - quitar la materia quita también sus componentes;
  - los motivos de incompatibilidad se muestran al lado.
- **Validación:** créditos (12–16, una vez por materia) y calendario. Antes de guardar se valida con la API, que rechaza horarios con problemas.

### Generador (`#/generar`)

- **Opciones:**
  - materias obligatorias u opcionales y NRC fijados;
  - profesores preferidos y a evitar, con autocompletado;
  - día libre y días sin clases;
  - franjas preferidas y a evitar;
  - menos huecos o menos días;
  - créditos, cantidad de horarios y algoritmo.
- **Resultados:**
  - se marcan como «Óptimos verificados» o «Resultados parciales»;
  - muestran la puntuación explicada término por término y los profesores preferidos que se cumplieron;
  - traen un calendario y botones para guardar o editar a mano;
  - dicen qué materias no tuvieron opciones y por qué (llenas, sin horario, restringidas, vinculación desconocida).

## Desarrollo y pruebas

```bash
USFQ_DEV=1 python scripts/dev/servidor_dev.py --puerto 8780   # adaptador de prueba (solo desarrollo)
python tests/e2e/test_web_cuentas.py docs/capturas            # Playwright + Chromium
```

El adaptador sirve `public/` y una API en memoria que sigue el contrato. Usa cuentas sintéticas que se pierden al reiniciar, solo escucha en `127.0.0.1` y exige `USFQ_DEV=1`. **No es el backend del producto**: el backend real lo implementa I2 (FastAPI + PostgreSQL). Para probar contra él, define `USFQ_WEB_URL`.

La prueba e2e comprueba:
- registro y onboarding (1CMP con Inglés 1–3);
- Inglés 4 disponible, Inglés 5 bloqueado con su motivo y el filtro de bloqueadas;
- que la lista de clases no ofrece materias bloqueadas;
- que la teoría de MAT 1201 añade su ejercicio vinculado;
- el generador con cinco obligatorias y sin viernes;
- guardar un horario y recargar la página;
- cerrar sesión y que otro usuario no ve el horario (responde «no existe»);
- volver a entrar sin repetir el onboarding;
- la vista móvil;
- que no hay errores de consola.

Capturas en `docs/capturas/`.

## Oferta y docentes

La oferta y sus campos están en `docs/importacion_oferta.md`; las vinculaciones, en `docs/vinculos_componentes.md`. En el repositorio y la demo los docentes son seudónimos sintéticos (`docs/privacidad_docentes.md`).
