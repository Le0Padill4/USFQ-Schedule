# Integración PAA sanitizada: revisión en curso

Rama creada desde `post-entrega` en `8573a45`. Se copió el árbol de #45
(`49437419e648b383dc4135d80007ef738f87f259`) sin sus metadatos Git ni los
commits de #39–#42. La implementación de Soaks conserva su autoría; se usó un
commit revisable con atribución. Las 13 capturas de `docs/capturas` se excluyen
provisionalmente: no se ha completado su revisión visual o textual. El árbol
requiere integrar el trabajo de #46/#47 y una revisión humana antes de publicarse
como propuesta definitiva o fusionarse.

Se contrastaron las 223 etiquetas de docentes de la instantánea histórica de
#39 contra 234 archivos de texto del árbol descargado de #45: cero coincidencias
literales. El control no detecta variaciones, otros datos personales, imágenes,
metadatos binarios, artefactos de CI o copias externas. Se comprobó que las
etiquetas del catálogo coinciden con el patrón de docentes sintéticos. Esto no
constituye aprobación de privacidad ni sanea ramas, referencias ni despliegues
existentes. No se borraron ni reescribieron referencias remotas.

## Comprobación de la integración

Se incorporaron los cambios de #46 y #47 mediante commits nuevos sobre el árbol
sanitizado, sin añadir como ancestros los commits de Soaks con datos reales.
La copia de `services/requisitos.py` de #45 difiere del archivo previo de #47
solo en la anotación de tipo `Nodo`; se conserva la versión más reciente de #45.
El ejecutor estricto del árbol de Soaks pasó 229 pruebas antes de la integración.
La prueba `integration_tests/test_u2_service_equivalence.py` usa un catálogo
inventado y compara carreras, mallas, prerrequisitos, oferta, docentes,
elegibilidad, componentes, restricciones, validación y generación con B&B y
backtracking, incluido un curso de cero créditos y Top-K. Forma parte del job
PostgreSQL en esta rama. No sustituye pruebas de navegador ni la API real.

Se inspeccionaron con OCR 13 capturas del árbol y las 13 del artefacto `capturas-web`
del workflow de #45. No se encontró ninguna coincidencia literal con las 223
etiquetas históricas; las imágenes PNG examinadas no reportaron metadatos de
texto. OCR puede omitir o confundir texto y no identifica otros datos personales.
No se incorporaron esas capturas. El artefacto remoto permanece sin cambios.

La importación también rechaza discrepancias entre el texto original `liga` y
la lista normalizada `vinculos`. Esta comprobación estructural no convierte la
regla de compatibilidad en una norma verificada. Se comprobó con la versión de
oferta de #43 y un caso sintético manipulado; una discrepancia no altera la
versión publicada.
