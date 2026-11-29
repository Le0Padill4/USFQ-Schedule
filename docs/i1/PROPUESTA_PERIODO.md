# Politica de periodo propuesta para I3 (#19)

Coordinacion con la observacion de I2 y su adaptador #26: filtrar las ofertas
por `offering.term == request.term` antes de construir identidades NRC, fijar
paralelos, generar y puntuar. Ambos son strings exactos, sin normalizacion.
Un periodo vacio, no string o con espacios exteriores devuelve INVALID_RANGE.

El mismo NRC puede existir en otro periodo. Los duplicados del periodo
consultado siguen siendo DUPLICATE_NRC. Un paralelo fijado que solo existe en
otro periodo devuelve UNKNOWN_NRC. Una materia requerida sin oferta del periodo
no produce horarios. El catalogo del llamador no se modifica.

Se propone el mismo comportamiento en la referencia lenta sin reutilizar el
filtrado de produccion. Se filtran tambien las ofertas al puntuar para evitar
contar dos veces un NRC reutilizado entre periodos. El orden de validacion es
carrera, max_results, periodo y las validaciones existentes.

Cinco regresiones se escribieron antes de corregir: solo oferta extranjera,
NRC reutilizado, fijacion extranjera, duplicado local y periodo invalido. La
primera corrida produjo tres fallos y un error; despues pasaron las 71 pruebas
del head con la correccion, sin omisiones. Esta politica requiere aprobacion
de I2/I3 en el PR; no modifica su rama ni el contrato compartido por cuenta propia.
