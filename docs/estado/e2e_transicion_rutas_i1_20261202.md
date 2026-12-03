# Causa raíz del fallo E2E U4 de #52 (I1, 2026-12-02)

**Fallo:** workflow `browser-postgres`, commit `f6ef1ec`, en `tests/e2e/test_web_cuentas.py:165` (`registrar` del segundo usuario). No aparece «¿Cuál es tu carrera?».

**Evidencia del log de CI:**
- En el árbol de accesibilidad del registro, `Nickname`, `Contraseña` y `Repite la contraseña` están llenos, pero `Usuario` está **vacío**.
- El registro muestra la alerta «Revisa los datos ingresados» (400).

**Causa raíz: frontend y prueba.**
1. Tras «Salir», la pantalla muestra `#f-entrar`, que tiene su propio `input[name=usuario]`.
2. `registrar()` hace `page.goto(base + "/#/registro")`. Como solo cambia el hash, no se recarga la página: se dispara `hashchange`.
3. `enrutar()` espera `cargarBase()` y `api.sesion()` **antes** de pintar el registro. Durante esa espera, el formulario de inicio de sesión sigue en pantalla y acepta escritura.
4. `page.fill("input[name=usuario]")` escribe en el formulario viejo. Los demás campos solo existen en el registro, así que Playwright los espera y los llena allí. Al pintarse el registro, el usuario escrito se pierde.

El defecto de la web: la vista anterior sigue activa durante una transición asíncrona. Un usuario rápido o con red lenta también podría perder lo que escribe.

**Reproducción determinista:** `tests/e2e/test_transicion_rutas.py` retrasa `/auth/session` 1,5 s.
- **Sin la corrección**, el formulario anterior sigue presente (`unexpected value "1"`). Con la forma de escribir de #52, el registro queda con `usuario: ''` y lo rechaza la validación.
- **Con la corrección**, la prueba pasa.

**Correcciones complementarias:**
- **#53 (I2):** la prueba espera `form#f-reg` y limita los selectores a ese formulario. Así la prueba deja de depender del tiempo.
- **Este cambio (I1):** `enrutar()` reemplaza la vista por «Cargando…» en cuanto cambia la ruta (`vistaPintada`), antes de cualquier espera de red. Las navegaciones duplicadas a la misma ruta no borran el formulario, porque se conserva la guarda de `test_navigation_race.py`.

**Regresión ejecutada** (2026-12-02, adaptador en memoria):
- `test_transicion_rutas.py`: OK, y falla sin la corrección;
- `test_web_cuentas.py` (#53) y la **versión de #52**: OK;
- `test_asistente.py`: OK;
- `test_navigation_race.py`: OK.

Contra FastAPI y PostgreSQL lo comprueba el CI de I2 (`browser-postgres`).
