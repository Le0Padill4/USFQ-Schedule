# Preservación del ZIP — seguimiento de #24 y #30

La revisión I2 de #24 identificó una sobrescritura reproducible. #30 resolvió
el archivo .git de worktrees, las cachés y la exclusión de enlaces, pero aún
abría el ZIP con modo w. Esta corrección usa creación exclusiva (modo x): un
archivo existente, incluso si aparece entre la selección y la apertura, causa
FileExistsError y conserva sus bytes. No se añade una opción de reemplazo.

La función build_zip también valida la salida resuelta y rechaza la raíz y
sus descendientes, como ya exigía el CLI. --salida sigue permitiendo elegir
explícitamente una carpeta externa. El CLI valida antes de crear directorios
y comunica el rechazo con código 2. No garantiza transacciones ante fallos
del disco ni admite cambios concurrentes del árbol fuente durante el recorrido.

Se escribieron primero dos regresiones: antes del arreglo hubo cinco fallos
de aserción entre ambas; después pasaron los cinco tests de empaquetado, sin
omisiones, en Python 3.12.14/Windows. Se conservaron las pruebas de inclusión
de fuentes/CSV y exclusión de metadatos/cachés. Los escenarios Gherkin son
especificación y no se ejecutó un runner BDD.

Este PR se propone contra docs/i3-informe para revisión de I2/I3. Solo valida
el empaquetador; el informe y el ZIP académico completo siguen pendientes de
integración y verificación colectiva.
