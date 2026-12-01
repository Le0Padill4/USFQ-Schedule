# USFQ-Schedule: paquete académico de revisión

Motor Python para reglas curriculares y horarios sintéticos de 1CMP y 1MAC.
Incluye grafo, AVL/índices, barrido/contadores, generación, Top-K, mejores K,
referencias lentas, pruebas y mediciones conservadas. Es una combinación para
revisión: no acredita que los PR pendientes estén fusionados o aprobados.
Informe conjunto: `docs/informe_equipo_borrador.md`; aporte y límites nuevos:
`docs/i1/DIFERENCIAL_CIERRE.md`.

## Pruebas desde una extracción limpia

Requiere Python >=3.11 (se verificó con 3.12.14) y la dependencia de gráficos
declarada por los benchmarks; la prueba de gráficos es obligatoria en la suite.

```sh
python -m pip install -r requirements-i3-bench.txt
python scripts/run_unittest_ci.py
```

El runner rechaza tests ausentes, cero tests, fallos y omisiones. La prueba
`test_i1_motor_cierre.py` compara una secuencia de 10.000 pasos de los módulos
integrados, con NRC por período, AND/OR, progreso y todos los métodos de horario.
Sus límites están documentados; otras secuencias conservan sus propios conteos.

## Repetir mediciones

Los comandos siguientes reemplazan resultados: conservar las corridas
anteriores antes de comparar máquinas o versiones.

```sh
python experimentos/i1_dependencias/benchmark.py
python experimentos/i1_habilitadas/benchmark.py
python -m benchmarks.run_all --repeats 3
```

Los README de `experimentos/i2_*/` indican los comandos de rangos y bajas.
Los experimentos I1 conservados miden el código AND anterior; no se atribuyen
esos tiempos a los candidatos AND/OR nuevos. La corrida inicial descartada de
dependencias queda identificada separadamente. No se suman tiempos entre máquinas.

## Contenido y cierre

`entrega/manifest.txt` enumera los archivos seleccionados. Este README se copia
también a la raíz del ZIP. No se incluyen Git, entornos, ejecutables, cachés ni
el frontend PAA. El nombre con apellidos se decidirá después, según indicó el
usuario. Se requiere revisión colectiva del contenido, operaciones e informe
antes de convertir este paquete de revisión en entrega definitiva.

La copia reúne contrato #25 e informe I3 con la corrección propuesta en #34.
Desde esta extracción se puede volver a crear un ZIP en una carpeta externa,
con un nombre nuevo (no sobrescribe uno existente):

```sh
python scripts/empaquetar_zip.py proyecto-revision --manifest entrega/manifest.txt --salida ../paquetes
```
