# Selección explícita de la entrega

El empaquetador requiere un manifiesto UTF-8 con rutas relativas explícitas, una
por línea. No descubre automáticamente todos los archivos del repositorio.
Se rechazan rutas ausentes, repetidas, absolutas o con segmentos `.` o `..`,
enlaces simbólicos, directorios excluidos, nombres de credenciales y formatos
de ejecutable comunes. La escritura mantiene creación exclusiva y no reemplaza
un ZIP anterior. La interfaz `build_zip` requiere ahora el argumento `files`.

Esta selección reduce inclusiones accidentales, pero no inspecciona el contenido
de los archivos en busca de datos personales o secretos, ni detecta todos los
formatos binarios. El equipo debe revisar cada ruta y contenido seleccionado,
comprobar el archivo final desde un directorio limpio y confirmar que contiene
el motor, informe, pruebas y resultados académicos. No se proporciona aquí un
manifiesto definitivo porque la integración de los PR aún está pendiente.
