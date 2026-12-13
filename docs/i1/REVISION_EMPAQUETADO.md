# Revisión I1 del empaquetado (#24)

En un worktree, .git es un archivo con la ruta al directorio común, no una
carpeta. El filtro anterior excluía .git/config pero incluía ese archivo.
También incluía cachés web (.next, coverage, .test-build, test-results y
playwright-report), presentes en la copia local de USFQ.

La propuesta excluye esos nombres y poda carpetas antes de descender, en lugar
de recorrer primero todos sus archivos. Conserva el orden determinista y los
CSV de benchmarks. No sigue enlaces simbólicos. Rechaza los nombres "." y ".."
para evitar entradas con esos segmentos en el ZIP.

Se agregaron primero regresiones; fallaron el nombre y la selección de archivos.
Después pasaron los tres tests de empaquetado, sin omisiones. La verificación
es del empaquetador, no del motor completo ni de la integridad académica del
informe. No se acredita como ZIP final un paquete generado desde una rama con
el diferencial omitido. Deben revisarlo I3/I2 en un PR contra docs/i3-informe.
